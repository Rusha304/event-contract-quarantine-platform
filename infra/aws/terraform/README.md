# Terraform Add-Ons

This Terraform module provisions the optional real AWS add-ons for Event Contract Guardian:
- S3 reports bucket
- SQS quarantine queue
- SQS replay queue
- SQS replay dead-letter queue
- CloudWatch log group
- Least-privilege IAM policy for those resources

It does not create compute, databases, or a full cloud deployment. Local development should continue to use LocalStack by default.

## Usage

```bash
cd infra/aws/terraform
terraform init
terraform plan
terraform apply
```

Destroy resources when you are done:

```bash
terraform destroy
```
