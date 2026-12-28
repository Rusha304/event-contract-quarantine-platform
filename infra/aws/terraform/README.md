# Terraform — AWS Infrastructure

This Terraform module provisions AWS resources for Event Contract Guardian:

- **S3** reports bucket (versioned, private)
- **SQS** quarantine queue, replay queue, replay dead-letter queue
- **CloudWatch** log group (`/event-contract-guardian/application`)
- **RDS** PostgreSQL 16 instance (encrypted, private subnet, gp3 storage)
- **IAM** least-privilege policy scoped per resource

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| Terraform ≥ 1.6 | `terraform -version` |
| AWS credentials | Profile or env vars |
| VPC with subnets | Pass IDs via `vpc_subnet_ids` |
| Security group(s) | Pass IDs via `vpc_security_group_ids` |

## Usage

```bash
cd infra/aws/terraform
terraform init
terraform plan \
  -var 'db_password=CHANGEME' \
  -var 'vpc_subnet_ids=["subnet-aaa","subnet-bbb"]' \
  -var 'vpc_security_group_ids=["sg-xxx"]'
terraform apply
```

## Key variables

| Variable | Description | Default |
|----------|-------------|---------|
| `aws_region` | AWS region | `us-west-2` |
| `project_name` | Resource naming prefix | `event-contract-guardian` |
| `db_username` | RDS master username (sensitive) | `event_guardian` |
| `db_password` | RDS master password (sensitive) | — (required) |
| `db_instance_class` | RDS instance size | `db.t3.micro` |
| `vpc_subnet_ids` | Subnet IDs for DB subnet group | — (required) |
| `vpc_security_group_ids` | Security groups for RDS | — (required) |

## Outputs

| Output | Description |
|--------|-------------|
| `reports_bucket_name` | S3 bucket for generated reports |
| `quarantine_queue_url` | SQS quarantine queue URL |
| `replay_queue_url` | SQS replay queue URL |
| `replay_dlq_url` | SQS replay dead-letter queue URL |
| `iam_policy_arn` | ARN of the least-privilege IAM policy |
| `rds_endpoint` | RDS PostgreSQL connection endpoint (`host:port`) |
| `rds_db_name` | Database name on the RDS instance |

## Connecting the app

The app looks queues and the bucket up by name and never creates them on real AWS.
Its default names end in `-local`, so set these to match the Terraform names:

```bash
AWS_LOCALSTACK=false
AWS_S3_REPORTS_BUCKET=event-contract-guardian-reports
AWS_SQS_QUARANTINE_QUEUE_NAME=event-contract-guardian-quarantine
AWS_SQS_REPLAY_QUEUE_NAME=event-contract-guardian-replay
AWS_SQS_REPLAY_DLQ_NAME=event-contract-guardian-replay-dlq
```

Attach the policy in the `iam_policy_arn` output to the role or user the app runs as.
This module does not create that role.

## IAM policy details

The IAM policy is split into scoped statements:

- **S3**: `PutObject`, `GetObject`, `ListBucket` on the reports bucket only
- **SQS**: `SendMessage`, `ReceiveMessage`, `GetQueueAttributes`, `GetQueueUrl` on the three queues only
- **CloudWatch Metrics**: `PutMetricData`, `ListMetrics` — must use `*` per AWS API requirements
- **CloudWatch Logs**: `CreateLogStream`, `PutLogEvents`, `DescribeLogStreams` scoped to the specific log group ARN

## Teardown

```bash
terraform destroy
```
