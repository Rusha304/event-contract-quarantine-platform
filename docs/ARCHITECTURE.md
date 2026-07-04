# Architecture

## Overview

Event Contract Quarantine Platform is a local-first event quality control system for event-driven architectures. It sits between producers and downstream consumers, validates payloads against versioned contracts, routes healthy traffic forward, and quarantines malformed events for investigation and replay.

## Main Components

### Contract Registry

The contract registry stores:
- event type metadata
- owner team
- compatibility mode
- version history
- JSON Schema payload definitions
- sample valid and invalid payloads

### Event Gateway

The Event Gateway accepts individual or batched events and orchestrates:
- contract lookup
- deterministic validation
- valid-event routing
- quarantine creation
- analytics updates
- metric publishing

### Validation Engine

The validation engine uses JSON Schema as the source of truth. It does not use probabilistic models to decide validity. It produces field-level evidence and plain-English messages for:
- missing required fields
- wrong types
- invalid enums
- invalid formats
- range violations
- nested object failures
- array item failures
- unknown event types or versions

### Quarantine System

Invalid events are stored in PostgreSQL and exported to SQS. Operators can:
- inspect raw payloads
- read plain-English explanations
- update quarantine status
- correct payloads
- revalidate them
- replay only when validation succeeds

### Producer Quality Analytics

Producer quality snapshots combine:
- valid event rate
- invalid event rate
- high severity failure penalties
- repeated error penalties
- unknown contract or version usage
- recovery behavior through valid traffic

### Consumer Impact Analysis

Consumer metadata ties event types and required fields to downstream teams. This allows the platform to explain who is affected when a payload fails validation or when a schema change is risky.

### AWS LocalStack Integration

The local stack treats AWS services as first-class:
- S3-compatible storage for reports
- SQS quarantine and replay queues
- CloudWatch-compatible metric publishing and health checks

### Browser UI

The React frontend provides:
- dashboard summaries
- contract browsing
- schema comparison
- quarantine investigation
- replay actions
- producer quality monitoring
- reports and AWS health views

## Data Flow

### Valid Event Flow

1. Producer sends event to `POST /api/events`
2. Contract registry resolves schema version
3. Validation engine checks payload
4. Validation result is stored
5. Event is published to `events.valid.<event_type>`
6. Producer quality and CloudWatch-style metrics are updated
7. Dashboard summaries and trends refresh

### Invalid Event Flow

1. Producer sends malformed or incompatible event
2. Validation fails with structured evidence
3. Validation result is stored
4. Quarantine record is created in PostgreSQL
5. Event is published to `events.quarantine`
6. Message is sent to LocalStack SQS quarantine queue
7. Producer quality score is updated
8. Operators review the failure in the UI or CLI

### Replay Flow

1. Operator edits the payload
2. Backend revalidates the corrected payload
3. Replay is blocked if validation still fails
4. If valid, the event is published to the valid topic
5. Quarantine state becomes `replayed`
6. Replay job and audit log are stored
7. Replay metrics are published

## Storage Model

Core tables include:
- `event_contracts`
- `contract_versions`
- `producers`
- `consumers`
- `validation_results`
- `quarantined_events`
- `replay_jobs`
- `audit_logs`
- `reports`
- `producer_quality_snapshots`

## Redpanda Topics

Examples include:
- `events.raw`
- `events.valid.order_created`
- `events.valid.payment_completed`
- `events.valid.user_registered`
- `events.valid.inventory_reserved`
- `events.quarantine`
- `events.replay`
- `schema.changes`
- `producer.quality.events`
