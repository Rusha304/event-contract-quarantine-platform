package consumer

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"testing"
	"time"

	"github.com/jackc/pgx/v5/pgconn"
	"github.com/twmb/franz-go/pkg/kgo"

	"github.com/event-contract-guardian/gateway-go/internal/metrics"
	"github.com/event-contract-guardian/gateway-go/internal/store"
	"github.com/event-contract-guardian/gateway-go/internal/validator"
)

const schema = `{"type":"object","properties":{"sku":{"type":"string"}},"required":["sku"]}`

// fakeStore fails with the queued errors first, then keeps rows by ID the way
// "ON CONFLICT (id) DO NOTHING" does.
type fakeStore struct {
	errs        []error
	quarantined map[string]store.QuarantinedEventRow
	lineage     map[string]store.EventLineageRow
}

func (f *fakeStore) nextErr() error {
	if len(f.errs) == 0 {
		return nil
	}
	err := f.errs[0]
	f.errs = f.errs[1:]
	return err
}

func (f *fakeStore) WriteQuarantineBundle(_ context.Context, _ store.ValidationResultRow, qe store.QuarantinedEventRow, el store.EventLineageRow) error {
	if err := f.nextErr(); err != nil {
		return err
	}
	f.quarantined[qe.ID] = qe
	f.lineage[el.ID] = el
	return nil
}

func (f *fakeStore) WriteValidLineage(_ context.Context, _ store.ValidationResultRow, el store.EventLineageRow) error {
	if err := f.nextErr(); err != nil {
		return err
	}
	f.lineage[el.ID] = el
	return nil
}

func newTestConsumer(t *testing.T, storeErrs ...error) (*Consumer, *fakeStore, *[]*kgo.Record) {
	t.Helper()
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))
	met, err := metrics.New(context.Background(), "us-west-2", "", "test", logger)
	if err != nil {
		t.Fatal(err)
	}
	v := validator.New()
	if err := v.LoadSchemas([]validator.SchemaInput{{
		ContractVersionID: "ver_1", EventType: "stock", Version: "1.0", SchemaJSON: json.RawMessage(schema),
	}}); err != nil {
		t.Fatal(err)
	}
	fs := &fakeStore{
		errs:        storeErrs,
		quarantined: map[string]store.QuarantinedEventRow{},
		lineage:     map[string]store.EventLineageRow{},
	}
	published := &[]*kgo.Record{}
	c := &Consumer{
		store: fs, validator: v, metrics: met, validPrefix: "events.valid.", logger: logger,
		publish: func(_ context.Context, r *kgo.Record) error {
			*published = append(*published, r)
			return nil
		},
		retryDelay: time.Millisecond,
	}
	return c, fs, published
}

func record(offset int64, value string) *kgo.Record {
	return &kgo.Record{Topic: "events.raw", Offset: offset, Value: []byte(value), Timestamp: time.UnixMilli(1000)}
}

const (
	validEvent   = `{"event_type":"stock","event_version":"1.0","producer":"p","payload":{"sku":"a"}}`
	invalidEvent = `{"event_type":"stock","event_version":"1.0","producer":"p","payload":{}}`
)

func TestDatabaseFailureIsRetriedNotSkipped(t *testing.T) {
	c, fs, _ := newTestConsumer(t, errors.New("connection refused"), errors.New("connection refused"))
	if err := c.processBatch(context.Background(), []*kgo.Record{record(1, invalidEvent)}); err != nil {
		t.Fatal(err)
	}
	if len(fs.quarantined) != 1 {
		t.Fatalf("want the event quarantined after retries, got %d rows", len(fs.quarantined))
	}
}

func TestKafkaFailureIsRetriedNotSkipped(t *testing.T) {
	c, _, published := newTestConsumer(t)
	ok, calls := c.publish, 0
	c.publish = func(ctx context.Context, r *kgo.Record) error {
		if calls++; calls < 3 {
			return errors.New("broker unavailable")
		}
		return ok(ctx, r)
	}
	if err := c.processBatch(context.Background(), []*kgo.Record{record(1, validEvent)}); err != nil {
		t.Fatal(err)
	}
	if len(*published) != 1 || (*published)[0].Topic != "events.valid.stock" {
		t.Fatalf("want 1 event on events.valid.stock, got %v", *published)
	}
}

// Run commits offsets only when processBatch returns nil, so an unfinished
// batch must return an error.
func TestShutdownDuringFailureReportsUnfinishedBatch(t *testing.T) {
	c, fs, _ := newTestConsumer(t)
	ctx, cancel := context.WithCancel(context.Background())
	c.publish = func(context.Context, *kgo.Record) error {
		cancel()
		return errors.New("broker unavailable")
	}
	err := c.processBatch(ctx, []*kgo.Record{record(1, validEvent), record(2, invalidEvent)})
	if !errors.Is(err, context.Canceled) {
		t.Fatalf("want context.Canceled, got %v", err)
	}
	if len(fs.quarantined) != 0 {
		t.Fatal("later events must wait for the failed one")
	}
}

func TestRedeliveredEventIsStoredOnce(t *testing.T) {
	c, fs, _ := newTestConsumer(t)
	batch := []*kgo.Record{record(1, invalidEvent), record(2, invalidEvent)}
	for range 2 {
		if err := c.processBatch(context.Background(), batch); err != nil {
			t.Fatal(err)
		}
	}
	if len(fs.quarantined) != 2 {
		t.Fatalf("want 2 rows for 2 events delivered twice, got %d", len(fs.quarantined))
	}
}

func TestUnreadableEventIsKept(t *testing.T) {
	c, fs, _ := newTestConsumer(t)
	if err := c.processBatch(context.Background(), []*kgo.Record{record(1, "{not json"), record(2, "\xff\xfe")}); err != nil {
		t.Fatal(err)
	}
	if len(fs.quarantined) != 2 {
		t.Fatalf("want 2 rows, got %d", len(fs.quarantined))
	}
	for _, row := range fs.quarantined {
		if !json.Valid(row.RawPayloadJSON) {
			t.Fatalf("payload cannot be stored in a JSON column: %q", row.RawPayloadJSON)
		}
	}
}

func TestValueRejectedByPostgresDoesNotBlockTheQueue(t *testing.T) {
	c, fs, _ := newTestConsumer(t, &pgconn.PgError{Code: "22001", Message: "value too long"})
	if err := c.processBatch(context.Background(), []*kgo.Record{record(1, invalidEvent)}); err != nil {
		t.Fatal(err)
	}
	for _, row := range fs.quarantined {
		if row.EventType != "unknown" || string(row.RawPayloadJSON) != invalidEvent {
			t.Fatalf("want the original event kept as unknown, got %+v", row)
		}
	}
	if len(fs.quarantined) != 1 {
		t.Fatalf("want 1 row, got %d", len(fs.quarantined))
	}
}
