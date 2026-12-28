package consumer

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"time"
	"unicode/utf8"

	"github.com/jackc/pgx/v5/pgconn"
	"github.com/twmb/franz-go/pkg/kgo"

	"github.com/event-contract-guardian/gateway-go/internal/metrics"
	"github.com/event-contract-guardian/gateway-go/internal/store"
	"github.com/event-contract-guardian/gateway-go/internal/validator"
)

type EventEnvelope struct {
	EventType    string          `json:"event_type"`
	EventVersion string          `json:"event_version"`
	Producer     string          `json:"producer"`
	Payload      json.RawMessage `json:"payload"`
}

const (
	retryMinDelay = 200 * time.Millisecond
	retryMaxDelay = 10 * time.Second
)

// eventStore is the part of store.Store the consumer needs. Tests replace it.
type eventStore interface {
	WriteQuarantineBundle(ctx context.Context, vr store.ValidationResultRow, qe store.QuarantinedEventRow, el store.EventLineageRow) error
	WriteValidLineage(ctx context.Context, vr store.ValidationResultRow, el store.EventLineageRow) error
}

type Consumer struct {
	client       *kgo.Client
	producer     *kgo.Client
	store        eventStore
	validator    *validator.Validator
	metrics      *metrics.Emitter
	validPrefix  string
	consumeTopic string
	logger       *slog.Logger

	// publish sends one record and waits until Kafka confirms it.
	publish    func(ctx context.Context, rec *kgo.Record) error
	retryDelay time.Duration
}

type Deps struct {
	Store        *store.Store
	Validator    *validator.Validator
	Metrics      *metrics.Emitter
	Brokers      []string
	ConsumeTopic string
	GroupID      string
	ValidPrefix  string
	Logger       *slog.Logger
}

func New(ctx context.Context, d Deps) (*Consumer, error) {
	consumerClient, err := kgo.NewClient(
		kgo.SeedBrokers(d.Brokers...),
		kgo.ConsumerGroup(d.GroupID),
		kgo.ConsumeTopics(d.ConsumeTopic),
		kgo.DisableAutoCommit(),
	)
	if err != nil {
		return nil, fmt.Errorf("new consumer client: %w", err)
	}

	producerClient, err := kgo.NewClient(
		kgo.SeedBrokers(d.Brokers...),
		kgo.AllowAutoTopicCreation(),
	)
	if err != nil {
		consumerClient.Close()
		return nil, fmt.Errorf("new producer client: %w", err)
	}

	return &Consumer{
		client:       consumerClient,
		producer:     producerClient,
		store:        d.Store,
		validator:    d.Validator,
		metrics:      d.Metrics,
		validPrefix:  d.ValidPrefix,
		consumeTopic: d.ConsumeTopic,
		logger:       d.Logger,
		publish: func(ctx context.Context, rec *kgo.Record) error {
			return producerClient.ProduceSync(ctx, rec).FirstErr()
		},
		retryDelay: retryMinDelay,
	}, nil
}

// Run reads events until ctx is cancelled.
//
// Offsets are committed only after every event in the batch has been stored and
// routed. If the process dies first, Kafka delivers the batch again on restart.
// Row IDs are derived from the Kafka record, so a second delivery does not
// create a second database row.
func (c *Consumer) Run(ctx context.Context) error {
	c.logger.Info("consumer loop started", "topic", c.consumeTopic)
	for {
		fetches := c.client.PollFetches(ctx)
		if ctx.Err() != nil {
			return ctx.Err()
		}
		if errs := fetches.Errors(); len(errs) > 0 {
			for _, e := range errs {
				c.logger.Error("fetch error", "topic", e.Topic, "partition", e.Partition, "err", e.Err)
			}
		}

		if err := c.processBatch(ctx, fetches.Records()); err != nil {
			return err // not committed: Kafka will deliver this batch again
		}

		if err := c.client.CommitUncommittedOffsets(ctx); err != nil {
			c.logger.Error("commit offsets failed", "err", err)
		}
	}
}

// processBatch returns nil only when every record has been fully handled.
func (c *Consumer) processBatch(ctx context.Context, recs []*kgo.Record) error {
	for _, rec := range recs {
		if err := c.handleWithRetry(ctx, rec); err != nil {
			return err
		}
	}
	return nil
}

// handleWithRetry keeps trying one record until it succeeds or ctx is cancelled.
// Skipping it would lose the event once a later offset is committed.
func (c *Consumer) handleWithRetry(ctx context.Context, rec *kgo.Record) error {
	delay := c.retryDelay
	for attempt := 1; ; attempt++ {
		err := c.handleRecord(ctx, rec)
		if isDataError(err) {
			// Postgres will never accept these values, so retrying cannot help.
			// Keep the original bytes under an "unknown" event instead.
			err = c.writeParseError(ctx, rec, err)
		}
		if err == nil {
			return nil
		}
		if ctx.Err() != nil {
			return ctx.Err()
		}
		c.logger.Error("event not handled, will retry",
			"topic", rec.Topic, "partition", rec.Partition, "offset", rec.Offset,
			"attempt", attempt, "err", err)

		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(delay):
		}
		if delay *= 2; delay > retryMaxDelay {
			delay = retryMaxDelay
		}
	}
}

// isDataError reports whether Postgres rejected the values themselves
// (SQLSTATE class 22, such as text that is too long or badly encoded).
func isDataError(err error) bool {
	var pgErr *pgconn.PgError
	return errors.As(err, &pgErr) && len(pgErr.Code) == 5 && pgErr.Code[:2] == "22"
}

func (c *Consumer) handleRecord(ctx context.Context, rec *kgo.Record) error {
	start := time.Now()
	logger := c.logger.With(
		"topic", rec.Topic,
		"partition", rec.Partition,
		"offset", rec.Offset,
	)

	var env EventEnvelope
	if err := json.Unmarshal(rec.Value, &env); err != nil {
		logger.Error("unmarshal envelope failed", "err", err)
		return c.writeParseError(ctx, rec, err)
	}

	if env.EventType == "" {
		logger.Error("missing event_type in envelope")
		return c.writeParseError(ctx, rec, fmt.Errorf("missing event_type"))
	}
	if env.Producer == "" {
		env.Producer = "unknown"
	}
	if env.EventVersion == "" {
		env.EventVersion = "1.0"
	}

	var payloadForValidation any
	if env.Payload != nil && len(env.Payload) > 0 {
		if err := json.Unmarshal(env.Payload, &payloadForValidation); err != nil {
			payloadForValidation = nil
		}
	}
	if payloadForValidation == nil {
		var full any
		_ = json.Unmarshal(rec.Value, &full)
		payloadForValidation = full
	}

	result := c.validator.Validate(env.EventType, env.EventVersion, payloadForValidation)
	elapsed := time.Since(start)
	elapsedMs := float64(elapsed.Microseconds()) / 1000.0

	logger = logger.With("event_type", env.EventType, "version", env.EventVersion, "producer", env.Producer)

	if result.Valid {
		return c.handleValid(ctx, rec, env, result, elapsedMs, logger)
	}
	return c.handleInvalid(ctx, rec, env, result, elapsedMs, logger)
}

func (c *Consumer) handleValid(ctx context.Context, rec *kgo.Record, env EventEnvelope, result validator.Result, elapsedMs float64, logger *slog.Logger) error {
	valID := recordID("val_", rec)
	linID := recordID("lin_", rec)
	now := time.Now().UTC()
	destTopic := c.validPrefix + env.EventType

	cvID := ptrStr(result.ContractVersionID)

	vr := store.ValidationResultRow{
		ID:                   valID,
		EventType:            env.EventType,
		EventVersion:         env.EventVersion,
		Producer:             env.Producer,
		Valid:                true,
		Severity:             "info",
		SchemaVersionID:      cvID,
		ValidationErrorsJSON: json.RawMessage("[]"),
		ValidationTimeMs:     elapsedMs,
		RoutedTo:             destTopic,
		RedpandaTopic:        &rec.Topic,
		CreatedAt:            now,
	}

	el := store.EventLineageRow{
		ID:                 linID,
		EventType:          env.EventType,
		EventVersion:       env.EventVersion,
		Producer:           env.Producer,
		KafkaTopic:         rec.Topic,
		KafkaPartition:     rec.Partition,
		KafkaOffset:        rec.Offset,
		ContractVersionID:  cvID,
		ValidationResultID: &valID,
		Outcome:            "valid",
		RoutedTo:           destTopic,
		RawPayloadJSON:     storableJSON(rec.Value),
		CreatedAt:          now,
	}

	if err := c.store.WriteValidLineage(ctx, vr, el); err != nil {
		return fmt.Errorf("write valid lineage: %w", err)
	}

	outRec := &kgo.Record{
		Topic: destTopic,
		Key:   rec.Key,
		Value: rec.Value,
	}
	if err := c.publish(ctx, outRec); err != nil {
		c.metrics.CountWith("ProducerErrors", 1, producerDimensions(env, "kafka_produce_error"))
		return fmt.Errorf("produce to %s: %w", destTopic, err)
	}

	c.metrics.CountWith("EventsValid", 1, producerDimensions(env, "info"))
	logger.Info("event valid, routed", "dest", destTopic)
	return nil
}

func (c *Consumer) handleInvalid(ctx context.Context, rec *kgo.Record, env EventEnvelope, result validator.Result, elapsedMs float64, logger *slog.Logger) error {
	valID := recordID("val_", rec)
	qID := recordID("q_", rec)
	linID := recordID("lin_", rec)
	now := time.Now().UTC()

	errJSON, _ := json.Marshal(result.Errors)
	cvID := ptrStr(result.ContractVersionID)
	partition := rec.Partition
	offset := rec.Offset

	vr := store.ValidationResultRow{
		ID:                   valID,
		EventType:            env.EventType,
		EventVersion:         env.EventVersion,
		Producer:             env.Producer,
		Valid:                false,
		Severity:             "high",
		SchemaVersionID:      cvID,
		ValidationErrorsJSON: errJSON,
		ValidationTimeMs:     elapsedMs,
		RoutedTo:             "quarantine",
		RedpandaTopic:        &rec.Topic,
		CreatedAt:            now,
	}

	qe := store.QuarantinedEventRow{
		ID:                   qID,
		ValidationResultID:   valID,
		EventType:            env.EventType,
		EventVersion:         env.EventVersion,
		Producer:             env.Producer,
		RawPayloadJSON:       storableJSON(rec.Value),
		ValidationErrorsJSON: errJSON,
		Severity:             "high",
		Status:               "open",
		OccurrenceCount:      1,
		FirstSeenAt:          now,
		LastSeenAt:           now,
		KafkaTopic:           &rec.Topic,
		KafkaPartition:       &partition,
		KafkaOffset:          &offset,
		ContractVersionID:    cvID,
		RedpandaTopic:        &rec.Topic,
	}

	el := store.EventLineageRow{
		ID:                 linID,
		EventType:          env.EventType,
		EventVersion:       env.EventVersion,
		Producer:           env.Producer,
		KafkaTopic:         rec.Topic,
		KafkaPartition:     rec.Partition,
		KafkaOffset:        rec.Offset,
		ContractVersionID:  cvID,
		ValidationResultID: &valID,
		QuarantinedEventID: &qID,
		Outcome:            "quarantined",
		RoutedTo:           "quarantine",
		RawPayloadJSON:     storableJSON(rec.Value),
		CreatedAt:          now,
	}

	dims := producerDimensions(env, "high")
	if err := c.store.WriteQuarantineBundle(ctx, vr, qe, el); err != nil {
		c.metrics.CountWith("QuarantineWriteErrors", 1, dims)
		return fmt.Errorf("write quarantine bundle: %w", err)
	}

	c.metrics.CountWith("EventsInvalid", 1, dims)
	c.metrics.CountWith("ProducerErrors", 1, dims)
	logger.Warn("event quarantined", "errors", len(result.Errors))
	return nil
}

// recordID builds the same ID every time the same Kafka record is processed.
// The timestamp and value are included so that a topic that was deleted and
// recreated (offsets start at 0 again) does not reuse old IDs.
func recordID(prefix string, rec *kgo.Record) string {
	h := sha256.New()
	fmt.Fprintf(h, "%s|%d|%d|%d|", rec.Topic, rec.Partition, rec.Offset, rec.Timestamp.UnixMilli())
	h.Write(rec.Value)
	return prefix + hex.EncodeToString(h.Sum(nil))[:32]
}

// storableJSON returns raw unchanged if a JSON column can hold it. Otherwise it
// wraps the original bytes, so an unreadable event is still kept in full.
func storableJSON(raw []byte) json.RawMessage {
	if utf8.Valid(raw) && json.Valid(raw) {
		return raw
	}
	wrapped, _ := json.Marshal(map[string]string{
		"unparseable_base64": base64.StdEncoding.EncodeToString(raw),
	})
	return wrapped
}

func producerDimensions(env EventEnvelope, severity string) map[string]string {
	return map[string]string{
		"Producer":  env.Producer,
		"EventType": env.EventType,
		"Severity":  severity,
	}
}

func parseErrorDimensions() map[string]string {
	return map[string]string{
		"Producer":  "unknown",
		"EventType": "unknown",
		"Severity":  "critical",
	}
}

func (c *Consumer) writeParseError(ctx context.Context, rec *kgo.Record, parseErr error) error {
	valID := recordID("val_", rec)
	qID := recordID("q_", rec)
	linID := recordID("lin_", rec)
	now := time.Now().UTC()

	errJSON, _ := json.Marshal([]validator.ValidationError{{
		Path:    "/",
		Message: parseErr.Error(),
	}})
	partition := rec.Partition
	offset := rec.Offset

	vr := store.ValidationResultRow{
		ID:                   valID,
		EventType:            "unknown",
		EventVersion:         "unknown",
		Producer:             "unknown",
		Valid:                false,
		Severity:             "critical",
		ValidationErrorsJSON: errJSON,
		ValidationTimeMs:     0,
		RoutedTo:             "quarantine",
		RedpandaTopic:        &rec.Topic,
		CreatedAt:            now,
	}

	qe := store.QuarantinedEventRow{
		ID:                   qID,
		ValidationResultID:   valID,
		EventType:            "unknown",
		EventVersion:         "unknown",
		Producer:             "unknown",
		RawPayloadJSON:       storableJSON(rec.Value),
		ValidationErrorsJSON: errJSON,
		Severity:             "critical",
		Status:               "open",
		OccurrenceCount:      1,
		FirstSeenAt:          now,
		LastSeenAt:           now,
		KafkaTopic:           &rec.Topic,
		KafkaPartition:       &partition,
		KafkaOffset:          &offset,
		RedpandaTopic:        &rec.Topic,
	}

	el := store.EventLineageRow{
		ID:                 linID,
		EventType:          "unknown",
		EventVersion:       "unknown",
		Producer:           "unknown",
		KafkaTopic:         rec.Topic,
		KafkaPartition:     rec.Partition,
		KafkaOffset:        rec.Offset,
		ValidationResultID: &valID,
		QuarantinedEventID: &qID,
		Outcome:            "parse_error",
		RoutedTo:           "quarantine",
		RawPayloadJSON:     storableJSON(rec.Value),
		CreatedAt:          now,
	}

	if err := c.store.WriteQuarantineBundle(ctx, vr, qe, el); err != nil {
		return fmt.Errorf("write parse error quarantine: %w", err)
	}
	c.metrics.CountWith("EventsInvalid", 1, parseErrorDimensions())
	c.metrics.CountWith("ProducerErrors", 1, parseErrorDimensions())
	return nil
}

func (c *Consumer) Close() {
	c.client.Close()
	c.producer.Close()
}

func (c *Consumer) Ping(ctx context.Context) error {
	return c.client.Ping(ctx)
}

func ptrStr(s string) *string {
	if s == "" {
		return nil
	}
	return &s
}
