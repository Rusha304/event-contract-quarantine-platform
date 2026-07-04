# AWS Integration

## Why AWS Is Included

AWS is part of the platform design because event quality workflows often need operational export paths and durable report storage. In local development, those integrations run through LocalStack so the default demo does not require a paid cloud account.

## LocalStack Services Used

### S3 Report Storage

Generated reports are written locally and then uploaded to the LocalStack S3-compatible bucket:
- quarantine summaries
- producer quality reports
- schema compatibility reports
- validation summaries
- replay audit reports

### SQS Quarantine Export

When an invalid event is detected, the platform sends a message to the LocalStack-backed quarantine queue. Replay status can also flow through replay queues and dead-letter queues.

### CloudWatch-Compatible Metrics

The platform publishes event metrics such as:
- `EventsIngested`
- `EventsValid`
- `EventsInvalid`
- `EventsQuarantined`
- `EventsReplayed`
- `ProducerQualityScore`
- `ValidationLatencyMs`

## Local Development

Start infrastructure:

```bash
make infra-up
make init-aws-local
```

Default local values:
- `AWS_ENABLED=true`
- `AWS_LOCALSTACK=true`
- `AWS_ENDPOINT_URL=http://localhost:4566`
- `AWS_ACCESS_KEY_ID=test`
- `AWS_SECRET_ACCESS_KEY=test`

No real AWS credentials are required for the local-first workflow.

## Real AWS Mode

To use real AWS instead of LocalStack:
- set `AWS_LOCALSTACK=false`
- provide real credentials through environment variables or a secret manager
- provision optional infrastructure from `infra/aws/terraform/`

## Terraform Add-Ons

Terraform files define optional real AWS resources for:
- reports bucket
- quarantine queue
- replay queue
- replay dead-letter queue
- CloudWatch log group
- least-privilege IAM policy

They do not deploy compute or a full cloud application stack.
