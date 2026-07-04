# AWS Cost Control

## Default Local Path

The default development path is LocalStack. It is intended to let you test S3, SQS, and CloudWatch-style behavior locally without incurring AWS charges.

## Real AWS May Cost Money

If you switch the platform to real AWS mode, costs may come from:
- S3 storage and requests
- SQS requests and retention
- CloudWatch logs and metrics
- data transfer

## Safe Terraform Workflow

Preview changes first:

```bash
cd infra/aws/terraform
terraform init
terraform plan
```

Apply only when you intend to create resources.

## Destroy Resources When Done

```bash
terraform destroy
```

## Never Commit Sensitive Files

Do not commit:
- cloud credentials
- `.env`
- `terraform.tfvars`
- `.tfstate`
- `.tfstate.*`

## Recommended Practices

- Prefer LocalStack for development and demos.
- Use least-privilege credentials for any real AWS testing.
- Use short-lived credentials or a secure secret manager.
- Review resource names and regions before `terraform apply`.
