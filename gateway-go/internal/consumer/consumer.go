package consumer

import (
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"time"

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

type Consumer struct {
	client         *kgo.Client
	producer       *kgo.Client
	store          *store.Store
	validator      *validator.Validator
	metrics        *metrics.Emitter
	validPrefix    string
	consumeTopic   string
	logger         *slog.Logger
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
	}, nil
}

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

		fetches.EachRecord(func(rec *kgo.Record) {
			c.handleRecord(ctx, rec)
		})

		if err := c.client.CommitUncommittedOffsets(ctx); err != nil {
			c.logger.Error("commit offsets failed", "err", err)
		}
	}
}

func (c *Consumer) handleRecord(ctx context.Context, rec *kgo.Record) {
	start := time.Now()
	logger := c.logger.With(
		"topic", rec.Topic,
		"partition", rec.Partition,
		"offset", rec.Offset,
	)

	var env EventEnvelope
	if err := json.Unmarshal(rec.Value, &env); err != nil {
		logger.Error("unmarshal envelope failed", "err", err)
		c.metrics.CountWith("EventsInvalid", 1, parseErrorDimensions())
		c.metrics.CountWith("ProducerErrors", 1, parseErrorDimensions())
		c.writeParseError(ctx, rec, err)
		return
	}

	if env.EventType == "" {
		logger.Error("missing event_type in envelope")
		c.metrics.CountWith("EventsInvalid", 1, parseErrorDimensions())
		c.metrics.CountWith("ProducerErrors", 1, parseErrorDimensions())
		c.writeParseError(ctx, rec, fmt.Errorf("missing event_type"))
		return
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
		c.handleValid(ctx, rec, env, result, elapsedMs, logger)
	} else {
		c.handleInvalid(ctx, rec, env, result, elapsedMs, logger)
	}
}

func (c *Consumer) handleValid(ctx context.Context, rec *kgo.Record, env EventEnvelope, result validator.Result, elapsedMs float64, logger *slog.Logger) {
	valID := store.NewID("val_")
	linID := store.NewID("lin_")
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
		RawPayloadJSON:     rec.Value,
		CreatedAt:          now,
	}

	if err := c.store.WriteValidLineage(ctx, vr, el); err != nil {
		logger.Error("write valid lineage failed", "err", err)
	}

	outRec := &kgo.Record{
		Topic: destTopic,
		Key:   rec.Key,
		Value: rec.Value,
	}
	dims := producerDimensions(env, "info")
	c.producer.Produce(ctx, outRec, func(r *kgo.Record, err error) {
		if err != nil {
			logger.Error("produce to valid topic failed", "dest", destTopic, "err", err)
			c.metrics.CountWith("ProducerErrors", 1, producerDimensions(env, "kafka_produce_error"))
		}
	})

	c.metrics.CountWith("EventsValid", 1, dims)
	logger.Info("event valid, routed", "dest", destTopic)
}

func (c *Consumer) handleInvalid(ctx context.Context, rec *kgo.Record, env EventEnvelope, result validator.Result, elapsedMs float64, logger *slog.Logger) {
	valID := store.NewID("val_")
	qID := store.NewID("q_")
	linID := store.NewID("lin_")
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
		RawPayloadJSON:       rec.Value,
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
		RawPayloadJSON:     rec.Value,
		CreatedAt:          now,
	}

	dims := producerDimensions(env, "high")
	if err := c.store.WriteQuarantineBundle(ctx, vr, qe, el); err != nil {
		logger.Error("write quarantine bundle failed", "err", err)
		c.metrics.CountWith("QuarantineWriteErrors", 1, dims)
	}

	c.metrics.CountWith("EventsInvalid", 1, dims)
	c.metrics.CountWith("ProducerErrors", 1, dims)
	logger.Warn("event quarantined", "errors", len(result.Errors))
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

func (c *Consumer) writeParseError(ctx context.Context, rec *kgo.Record, parseErr error) {
	valID := store.NewID("val_")
	qID := store.NewID("q_")
	linID := store.NewID("lin_")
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
		RawPayloadJSON:       rec.Value,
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
		RawPayloadJSON:     rec.Value,
		CreatedAt:          now,
	}

	if err := c.store.WriteQuarantineBundle(ctx, vr, qe, el); err != nil {
		c.logger.Error("write parse error quarantine failed", "err", err)
	}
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
