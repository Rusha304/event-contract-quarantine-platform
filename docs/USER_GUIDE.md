# User Guide

## Start the Platform

```bash
make setup
make infra-up
make db-migrate
make init-aws-local
make seed
```

Run the app locally:

```bash
make backend-dev
make frontend-dev
```

Open:
- <http://localhost:5173>
- <http://localhost:8000/docs>

## Register a Contract

Use the Contracts page to inspect existing contracts and the Register Contract page to create a new one. Provide:
- event type
- owner team
- version
- contract status
- JSON Schema payload definition
- valid and invalid examples

## Send Events

Use the Event Demo page or CLI commands to send:
- valid events
- invalid events
- batch scenarios

The platform immediately shows:
- whether the payload is valid
- where it was routed
- validation latency
- plain-English failures when invalid

## Review Quarantine

Open the Quarantine Inbox to see:
- event type
- producer
- severity
- first seen / last seen timestamps
- export status to SQS
- affected consumers

Open a detail page to inspect payloads and evidence.

## Revalidate and Replay

On the Quarantine Detail page:
1. update the payload in the editor
2. click revalidate
3. inspect the validation result
4. click replay only after the payload passes

## Review Producer Quality

The Producer Quality page helps identify:
- most reliable producers
- weakest producers
- recurring validation failures
- anomaly-style invalid-rate spikes

## Generate Reports

Use the Reports page or CLI to generate:
- quarantine summaries
- producer quality reports
- schema compatibility reports
- validation summaries
- replay audit reports

## Inspect AWS Integration

Use the AWS Integration page to verify:
- LocalStack health
- S3 bucket status
- SQS queue depth
- CloudWatch-compatible metric publishing
