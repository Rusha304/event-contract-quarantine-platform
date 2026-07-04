# API Reference

## Health and Observability

- `GET /health`
- `GET /metrics`
- `GET /api/metrics/summary`

## Contracts

- `GET /api/contracts`
- `POST /api/contracts`
- `GET /api/contracts/{event_type}`
- `GET /api/contracts/{event_type}/versions/{version}`
- `POST /api/contracts/{event_type}/versions`
- `POST /api/contracts/{event_type}/compatibility-check`
- `POST /api/contracts/{event_type}/versions/{version}/validate-example`

## Events

- `POST /api/events`
- `POST /api/events/batch`
- `GET /api/events/recent`
- `GET /api/events/validation-results`

## Quarantine

- `GET /api/quarantine`
- `GET /api/quarantine/{id}`
- `POST /api/quarantine/{id}/status`
- `POST /api/quarantine/{id}/revalidate`
- `POST /api/quarantine/{id}/replay`
- `POST /api/quarantine/{id}/ignore`

## Producers

- `GET /api/producers`
- `GET /api/producers/{producer_name}`
- `GET /api/producers/{producer_name}/quality`
- `GET /api/producers/{producer_name}/errors`

## Consumers and Impact

- `GET /api/consumers`
- `GET /api/consumers/{consumer_name}`
- `POST /api/impact/analyze`

## Reports

- `POST /api/reports/generate`
- `GET /api/reports`
- `GET /api/reports/{report_id}`
- `GET /api/reports/{report_id}/download-url`

## AWS Integration

- `GET /api/aws/health`
- `GET /api/aws/s3/health`
- `GET /api/aws/sqs/health`
- `GET /api/aws/cloudwatch/health`
- `GET /api/aws/sqs/quarantine-depth`

## Dashboard

- `GET /api/dashboard/summary`
- `GET /api/dashboard/recent-activity`
- `GET /api/dashboard/trends`
