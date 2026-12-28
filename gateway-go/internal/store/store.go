package store

import (
	"context"
	"encoding/json"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type ContractSchema struct {
	ContractVersionID string
	EventType         string
	Version           string
	SchemaJSON        json.RawMessage
	Status            string
}

type Store struct {
	pool *pgxpool.Pool
}

func New(ctx context.Context, databaseURL string) (*Store, error) {
	pool, err := pgxpool.New(ctx, databaseURL)
	if err != nil {
		return nil, fmt.Errorf("pgxpool.New: %w", err)
	}
	if err := pool.Ping(ctx); err != nil {
		pool.Close()
		return nil, fmt.Errorf("ping: %w", err)
	}
	return &Store{pool: pool}, nil
}

func (s *Store) Close() {
	s.pool.Close()
}

func (s *Store) Ping(ctx context.Context) error {
	return s.pool.Ping(ctx)
}

func (s *Store) LoadActiveSchemas(ctx context.Context) ([]ContractSchema, error) {
	rows, err := s.pool.Query(ctx, `
		SELECT cv.id, ec.event_type, cv.version, cv.schema_json, cv.status
		FROM contract_versions cv
		JOIN event_contracts ec ON ec.id = cv.contract_id
		WHERE cv.status = 'active' AND cv.deprecated_at IS NULL
		ORDER BY ec.event_type, cv.version
	`)
	if err != nil {
		return nil, fmt.Errorf("query active schemas: %w", err)
	}
	defer rows.Close()

	var schemas []ContractSchema
	for rows.Next() {
		var cs ContractSchema
		var schemaRaw []byte
		if err := rows.Scan(&cs.ContractVersionID, &cs.EventType, &cs.Version, &schemaRaw, &cs.Status); err != nil {
			return nil, fmt.Errorf("scan: %w", err)
		}
		cs.SchemaJSON = schemaRaw
		schemas = append(schemas, cs)
	}
	return schemas, rows.Err()
}

type ValidationResultRow struct {
	ID                  string
	EventType           string
	EventVersion        string
	Producer            string
	Valid               bool
	Severity            string
	SchemaVersionID     *string
	ValidationErrorsJSON json.RawMessage
	ValidationTimeMs    float64
	RoutedTo            string
	RedpandaTopic       *string
	CreatedAt           time.Time
}

type QuarantinedEventRow struct {
	ID                  string
	ValidationResultID  string
	EventType           string
	EventVersion        string
	Producer            string
	RawPayloadJSON      json.RawMessage
	ValidationErrorsJSON json.RawMessage
	Severity            string
	Status              string
	OccurrenceCount     int
	FirstSeenAt         time.Time
	LastSeenAt          time.Time
	KafkaTopic          *string
	KafkaPartition      *int32
	KafkaOffset         *int64
	ContractVersionID   *string
	RedpandaTopic       *string
}

type EventLineageRow struct {
	ID                string
	EventType         string
	EventVersion      string
	Producer          string
	KafkaTopic        string
	KafkaPartition    int32
	KafkaOffset       int64
	ContractVersionID *string
	ValidationResultID *string
	QuarantinedEventID *string
	Outcome           string
	RoutedTo          string
	RawPayloadJSON    json.RawMessage
	CreatedAt         time.Time
}

func (s *Store) InsertValidationResult(ctx context.Context, r ValidationResultRow) error {
	_, err := s.pool.Exec(ctx, `
		INSERT INTO validation_results
			(id, event_type, event_version, producer, valid, severity,
			 schema_version_id, validation_errors_json, validation_time_ms,
			 routed_to, redpanda_topic, created_at)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
	`,
		r.ID, r.EventType, r.EventVersion, r.Producer, r.Valid, r.Severity,
		r.SchemaVersionID, r.ValidationErrorsJSON, r.ValidationTimeMs,
		r.RoutedTo, r.RedpandaTopic, r.CreatedAt,
	)
	return err
}

func (s *Store) InsertQuarantinedEvent(ctx context.Context, q QuarantinedEventRow) error {
	_, err := s.pool.Exec(ctx, `
		INSERT INTO quarantined_events
			(id, validation_result_id, event_type, event_version, producer,
			 raw_payload_json, validation_errors_json, severity, status,
			 occurrence_count, first_seen_at, last_seen_at,
			 kafka_topic, kafka_partition, kafka_offset,
			 contract_version_id, redpanda_topic, notes)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,'')
	`,
		q.ID, q.ValidationResultID, q.EventType, q.EventVersion, q.Producer,
		q.RawPayloadJSON, q.ValidationErrorsJSON, q.Severity, q.Status,
		q.OccurrenceCount, q.FirstSeenAt, q.LastSeenAt,
		q.KafkaTopic, q.KafkaPartition, q.KafkaOffset,
		q.ContractVersionID, q.RedpandaTopic,
	)
	return err
}

func (s *Store) InsertEventLineage(ctx context.Context, l EventLineageRow) error {
	_, err := s.pool.Exec(ctx, `
		INSERT INTO event_lineage
			(id, event_type, event_version, producer,
			 kafka_topic, kafka_partition, kafka_offset,
			 contract_version_id, validation_result_id, quarantined_event_id,
			 outcome, routed_to, raw_payload_json, created_at)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
	`,
		l.ID, l.EventType, l.EventVersion, l.Producer,
		l.KafkaTopic, l.KafkaPartition, l.KafkaOffset,
		l.ContractVersionID, l.ValidationResultID, l.QuarantinedEventID,
		l.Outcome, l.RoutedTo, l.RawPayloadJSON, l.CreatedAt,
	)
	return err
}

// WriteQuarantineBundle stores a rejected event, its validation result and its
// lineage in one transaction. Writing the same event twice has no effect.
func (s *Store) WriteQuarantineBundle(ctx context.Context, vr ValidationResultRow, qe QuarantinedEventRow, el EventLineageRow) error {
	tx, err := s.pool.BeginTx(ctx, pgx.TxOptions{})
	if err != nil {
		return fmt.Errorf("begin tx: %w", err)
	}
	defer tx.Rollback(ctx) //nolint:errcheck

	if _, err := tx.Exec(ctx, `
		INSERT INTO validation_results
			(id, event_type, event_version, producer, valid, severity,
			 schema_version_id, validation_errors_json, validation_time_ms,
			 routed_to, redpanda_topic, created_at)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
		ON CONFLICT (id) DO NOTHING
	`,
		vr.ID, vr.EventType, vr.EventVersion, vr.Producer, vr.Valid, vr.Severity,
		vr.SchemaVersionID, vr.ValidationErrorsJSON, vr.ValidationTimeMs,
		vr.RoutedTo, vr.RedpandaTopic, vr.CreatedAt,
	); err != nil {
		return fmt.Errorf("insert validation_result: %w", err)
	}

	if _, err := tx.Exec(ctx, `
		INSERT INTO quarantined_events
			(id, validation_result_id, event_type, event_version, producer,
			 raw_payload_json, validation_errors_json, severity, status,
			 occurrence_count, first_seen_at, last_seen_at,
			 kafka_topic, kafka_partition, kafka_offset,
			 contract_version_id, redpanda_topic, notes)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,'')
		ON CONFLICT (id) DO NOTHING
	`,
		qe.ID, qe.ValidationResultID, qe.EventType, qe.EventVersion, qe.Producer,
		qe.RawPayloadJSON, qe.ValidationErrorsJSON, qe.Severity, qe.Status,
		qe.OccurrenceCount, qe.FirstSeenAt, qe.LastSeenAt,
		qe.KafkaTopic, qe.KafkaPartition, qe.KafkaOffset,
		qe.ContractVersionID, qe.RedpandaTopic,
	); err != nil {
		return fmt.Errorf("insert quarantined_event: %w", err)
	}

	if _, err := tx.Exec(ctx, `
		INSERT INTO event_lineage
			(id, event_type, event_version, producer,
			 kafka_topic, kafka_partition, kafka_offset,
			 contract_version_id, validation_result_id, quarantined_event_id,
			 outcome, routed_to, raw_payload_json, created_at)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
		ON CONFLICT (id) DO NOTHING
	`,
		el.ID, el.EventType, el.EventVersion, el.Producer,
		el.KafkaTopic, el.KafkaPartition, el.KafkaOffset,
		el.ContractVersionID, el.ValidationResultID, el.QuarantinedEventID,
		el.Outcome, el.RoutedTo, el.RawPayloadJSON, el.CreatedAt,
	); err != nil {
		return fmt.Errorf("insert event_lineage: %w", err)
	}

	return tx.Commit(ctx)
}

func (s *Store) WriteValidLineage(ctx context.Context, vr ValidationResultRow, el EventLineageRow) error {
	tx, err := s.pool.BeginTx(ctx, pgx.TxOptions{})
	if err != nil {
		return fmt.Errorf("begin tx: %w", err)
	}
	defer tx.Rollback(ctx) //nolint:errcheck

	if _, err := tx.Exec(ctx, `
		INSERT INTO validation_results
			(id, event_type, event_version, producer, valid, severity,
			 schema_version_id, validation_errors_json, validation_time_ms,
			 routed_to, redpanda_topic, created_at)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
		ON CONFLICT (id) DO NOTHING
	`,
		vr.ID, vr.EventType, vr.EventVersion, vr.Producer, vr.Valid, vr.Severity,
		vr.SchemaVersionID, vr.ValidationErrorsJSON, vr.ValidationTimeMs,
		vr.RoutedTo, vr.RedpandaTopic, vr.CreatedAt,
	); err != nil {
		return fmt.Errorf("insert validation_result: %w", err)
	}

	if _, err := tx.Exec(ctx, `
		INSERT INTO event_lineage
			(id, event_type, event_version, producer,
			 kafka_topic, kafka_partition, kafka_offset,
			 contract_version_id, validation_result_id, quarantined_event_id,
			 outcome, routed_to, raw_payload_json, created_at)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
		ON CONFLICT (id) DO NOTHING
	`,
		el.ID, el.EventType, el.EventVersion, el.Producer,
		el.KafkaTopic, el.KafkaPartition, el.KafkaOffset,
		el.ContractVersionID, el.ValidationResultID, el.QuarantinedEventID,
		el.Outcome, el.RoutedTo, el.RawPayloadJSON, el.CreatedAt,
	); err != nil {
		return fmt.Errorf("insert event_lineage: %w", err)
	}

	return tx.Commit(ctx)
}
