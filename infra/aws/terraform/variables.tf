variable "aws_region" {
  type        = string
  description = "AWS region for optional real AWS resources."
  default     = "us-west-2"
}

variable "project_name" {
  type        = string
  description = "Project prefix used for resource naming."
  default     = "event-contract-guardian"
}

variable "tags" {
  type        = map(string)
  description = "Tags applied to all managed resources."
  default = {
    Project = "EventContractGuardian"
    ManagedBy = "Terraform"
  }
}
