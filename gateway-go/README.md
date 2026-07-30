# Gateway-Go: Kafka Ingest Gateway

High-performance Go service that consumes events from Kafka/Redpanda, validates them
against versioned JSON Schema contracts stored in Postgres, and routes valid events
to per-type topics while quarantining invalid ones with full lineage tracking.

## Architecture

```
events.raw (Kafka) ──▶ gateway-go ──▶ events.valid.<type> (valid)
                            │
                            ├──▶ validation_results   (Postgres)
                            ├──▶ quarantined_events    (Postgres)
                            └──▶ event_lineage         (Postgres)
```

## Features

- **Kafka consumer/producer** via [franz-go](https://github.com/twmb/franz-go)
- **JSON Schema Draft 2020-12 validation** via [jsonschema/v5](https://github.com/santhosh-tekuri/jsonschema)
- **Shared Postgres storage** with the Python backend (`event_contracts`, `contract_versions`)
- **Full quarantine lineage**: `kafka_topic`, `kafka_partition`, `kafka_offset`,
  `producer`, `event_type`, `event_version`, `contract_version_id`, `raw_payload_json`
- **Health HTTP endpoints**: `/healthz` (liveness), `/readyz` (postgres + kafka readiness)
- **CloudWatch metrics**: `EventsValid`, `EventsInvalid`, `ProducerErrors`,
  `QuarantineWriteErrors` — each emitted with `Producer`, `EventType`, and
  `Severity` dimensions so per-producer / per-event-type slices are queryable
  (LocalStack-compatible via `AWS_ENDPOINT_URL`)
- **Periodic schema refresh** from Postgres (configurable interval)

## Quick Start

```bash
# From project root
docker compose up -d postgres redpanda localstack redis

# Run the gateway
cd gateway-go
go run ./cmd/gateway
```

## Configuration (Environment Variables)

| Variable | Default | Description |
|---|---|---|
| `REDPANDA_BOOTSTRAP_SERVERS` | `localhost:19092` | Kafka bootstrap brokers |
| `KAFKA_CONSUME_TOPIC` | `events.raw` | Topic to consume |
| `KAFKA_CONSUMER_GROUP` | `gateway-go` | Consumer group ID |
| `KAFKA_VALID_TOPIC_PREFIX` | `events.valid.` | Prefix for valid-event topics |
| `DATABASE_URL` | `postgres://...@localhost:5432/event_guardian` | Postgres connection |
| `GATEWAY_HEALTH_PORT` | `8081` | Health server port |
| `AWS_REGION` | `us-west-2` | AWS region |
| `AWS_ENDPOINT_URL` | _(empty)_ | LocalStack endpoint |
| `AWS_CLOUDWATCH_NAMESPACE` | `EventContractGuardian` | CloudWatch namespace |
| `SCHEMA_REFRESH_INTERVAL` | `30s` | How often to reload schemas |
| `METRIC_FLUSH_INTERVAL` | `60s` | CloudWatch flush interval |
| `LOG_LEVEL` | `info` | Log level (debug/info/warn/error) |

## Event Message Shape

```json
{
  "event_type": "order_created",
  "event_version": "1.0",
  "producer": "order-service",
  "payload": { ... }
}
```

The gateway extracts `event_type` and `event_version` from the envelope, then
validates either the nested `payload` or the full message against the matching
contract schema.

## Testing

```bash
cd gateway-go
go test ./...
```

## Docker

```bash
docker compose up gateway-go
```

## Database Tables

The gateway writes to:
- `validation_results` — every validation outcome
- `quarantined_events` — invalid events with Kafka lineage
- `event_lineage` — full end-to-end lineage for every event processed
