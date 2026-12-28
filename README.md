# Event Contract Quarantine Platform

Production-style event contract validation, bad-event quarantine, replay, producer quality analytics, and AWS-backed reporting for event-driven systems.

This project is local-first. The browser UI is not hosted by GitHub. To use the platform, clone the repository, start the local services, run the backend and frontend locally, and open the local URLs in your browser.

## Overview

Event Contract Quarantine Platform protects event-driven systems from malformed or incompatible payloads before they break downstream consumers, analytics models, finance pipelines, dashboards, or ML feature generation.

It combines a versioned contract registry, deterministic JSON Schema validation, quarantine and replay workflows, producer quality analytics, and LocalStack-backed AWS integrations for S3, SQS, and CloudWatch-compatible metrics.

## What the Platform Does

- Registers versioned event contracts for producers and downstream consumers.
- Validates incoming events deterministically with JSON Schema.
- Routes valid payloads to Redpanda/Kafka-compatible topics.
- Quarantines malformed events in PostgreSQL with plain-English error details.
- Exports quarantined events to SQS through LocalStack.
- Lets operators correct payloads, revalidate them, and replay them safely.
- Scores producer quality based on invalid-rate, severity, repeated errors, and unknown version usage.
- Generates reports and uploads them to S3-compatible storage.
- Publishes operational metrics to CloudWatch-compatible endpoints.

## Architecture

```mermaid
flowchart LR
  producers[Producers] --> gateway[EventGateway]
  gateway --> registry[ContractRegistry]
  registry --> postgres[(PostgreSQL)]
  gateway --> validator[JSONSchemaValidator]
  validator -->|Valid| validTopic[ValidEventTopic]
  validator -->|Invalid| quarantine[QuarantineStore]
  quarantine --> sqs[SQSQuarantineQueue]
  quarantine --> replay[ReplayWorkflow]
  replay --> validTopic
  gateway --> metrics[CloudWatchMetrics]
  reports[ReportGenerator] --> s3[S3Reports]
  frontend[BrowserUI] --> gateway
  cli[CLI] --> gateway
```

## Core Features

- Versioned event contract registry with status tracking and version history.
- Compatibility checks that classify schema changes as safe, risky, or breaking.
- Deterministic validation with field-level, plain-English errors.
- Quarantine inbox for malformed events with consumer impact context.
- Replay workflow that blocks invalid replays until revalidation passes.
- Producer quality scoring and recurring-error grouping.
- Consumer impact analysis for schema changes and bad events.
- LocalStack-backed S3 report storage, SQS quarantine export, and CloudWatch metric publishing.
- React dashboard for operations, investigation, demos, and reporting.
- Typer CLI for local workflows, validation, demo traffic, and inspection.

## Tech Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy, Alembic, Pydantic, Typer, jsonschema, structlog
- Frontend: React, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts, Lucide
- Streaming: Redpanda, Kafka-compatible topics, aiokafka
- Data: PostgreSQL
- AWS local integration: LocalStack, boto3-compatible S3/SQS, CloudWatch-compatible metrics
- Infra: Docker Compose, Terraform add-ons for optional real AWS resources
- Testing: pytest, Vitest, React Testing Library

## AWS Integration

AWS is part of the local developer experience through LocalStack.

- Reports are uploaded to an S3-compatible bucket.
- Invalid events are exported to SQS quarantine queues.
- Replay queues and replay dead-letter queues are provisioned locally.
- CloudWatch-compatible metrics are published and exposed through the app.
- Real AWS mode is supported through environment variables and Terraform, but is optional.

No real AWS credentials are required for the default local demo.

## Project Structure

```text
backend/                  FastAPI app, domain services, CLI, storage, AWS integrations
frontend/                 React browser UI
docs/                     Architecture, user, CLI, AWS, troubleshooting, roadmap
examples/                 Contracts, events, scenarios, sample reports, producers, consumers
scripts/                  LocalStack, Redpanda, demo, smoke-test, report helper scripts
tests/                    Backend and frontend automated tests
infra/aws/terraform/      Optional real AWS resource definitions
```

## Quick Start

```bash
git clone https://github.com/<username>/event-contract-quarantine-platform.git
cd event-contract-quarantine-platform
make setup
make infra-up
make db-migrate
make init-aws-local
make seed
make dev
```

## Run Locally

If you want to follow the local workflow step by step:

```bash
make setup
make infra-up
make db-migrate
make init-aws-local
make seed
```

Then run the app in separate terminals:

Terminal 1:
```bash
make infra-up
```

Terminal 2:
```bash
make backend-dev
```

Terminal 3:
```bash
make frontend-dev
```

## Open the Browser UI

After the services are running, open:

- Frontend: <http://localhost:5173>
- Backend API docs: <http://localhost:8000/docs>
- Redpanda Console: <http://localhost:8080>
- LocalStack endpoint: <http://localhost:4566>

## Demo Workflow

Run the full local demo:

```bash
make demo
```

This seeds the platform, sends valid and invalid events, generates a report, uploads it to S3-compatible storage, and prints the local URLs.

## CLI Usage

```bash
event-guardian serve
event-guardian seed
event-guardian init-aws-local
event-guardian send-event --file examples/events/valid/order_created_valid.json --producer order-service
event-guardian send-batch --scenario examples/scenarios/bad_order_deployment.yaml
event-guardian validate --contract examples/contracts/order_created_v1.json --event examples/events/invalid/order_created_amount_string.json
event-guardian compatibility --old examples/contracts/order_created_v1.json --new examples/contracts/order_created_v2_breaking.json
event-guardian quarantine list
event-guardian aws inspect-sqs
```

## API Overview

Key API groups:

- `/api/contracts` for registry and version history
- `/api/events` for ingestion and validation results
- `/api/quarantine` for bad-event review, correction, and replay
- `/api/producers` for quality analytics
- `/api/consumers` and `/api/impact/analyze` for impact analysis
- `/api/reports` for report generation and download metadata
- `/api/aws/*` for LocalStack-backed health and queue depth
- `/api/dashboard/*` for summary cards, trends, and recent activity

## Sample Data

The repository includes:

- sample contracts under `examples/contracts/`
- valid and invalid sample events under `examples/events/`
- sample producers and consumers under `examples/producers/` and `examples/consumers/`
- reproducible demo scenarios under `examples/scenarios/`

## Sample Reports

Committed sample reports are available in `examples/reports/`:

- [Quarantine Summary Markdown](examples/reports/quarantine_summary_example.md)
- [Quarantine Summary HTML](examples/reports/quarantine_summary_example.html)
- [Producer Quality Example](examples/reports/producer_quality_example.md)
- [Schema Compatibility Example](examples/reports/schema_compatibility_example.md)
- [AWS Integration Health Example](examples/reports/aws_integration_health_example.md)
- [Validation Summary Example](examples/reports/validation_summary_example.md)
- [Replay Audit Example](examples/reports/replay_audit_example.md)

## Testing

```bash
make test
make frontend-test
make test-all
make smoke-test
make chaos-pod-kill
```

`make smoke-test` verifies the end-to-end local flow with live infrastructure when Docker services are available.

`make chaos-pod-kill` starts the platform on a local Kubernetes cluster (kind), kills pods during ingest and replay, and fails if any event is missing. It needs Docker, kind, kubectl, and helm. It also runs on GitHub under Actions, "pod-kill test", which keeps the log of each run.

## Docker Services

The local stack includes:

- `postgres`
- `redpanda`
- `redpanda-console`
- `localstack`
- optional app containers if you choose to build them through Compose

Check container state with:

```bash
docker compose ps
```

## Troubleshooting

If something is not working locally, start with:

```bash
docker compose ps
docker compose logs postgres
docker compose logs redpanda
docker compose logs localstack
curl http://localhost:8000/health
curl http://localhost:8000/api/aws/health
```

More detailed troubleshooting guidance is in [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [User Guide](docs/USER_GUIDE.md)
- [AWS Integration](docs/AWS_INTEGRATION.md)
- [AWS Cost Control](docs/AWS_COST_CONTROL.md)
- [Schema Compatibility](docs/SCHEMA_COMPATIBILITY.md)
- [Quarantine and Replay](docs/QUARANTINE_AND_REPLAY.md)
- [Producer Quality](docs/PRODUCER_QUALITY.md)
- [API Reference](docs/API_REFERENCE.md)
- [CLI Guide](docs/CLI_GUIDE.md)
- [Developer Guide](docs/DEVELOPER_GUIDE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Roadmap](docs/ROADMAP.md)

## License

MIT
