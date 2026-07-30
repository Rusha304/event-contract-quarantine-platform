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
    Project   = "EventContractGuardian"
    ManagedBy = "Terraform"
  }
}

# ── RDS variables ──────────────────────────────────────────────────────

variable "db_username" {
  type        = string
  description = "Master username for the RDS PostgreSQL instance."
  default     = "event_guardian"
  sensitive   = true
}

variable "db_password" {
  type        = string
  description = "Master password for the RDS PostgreSQL instance."
  sensitive   = true
}

variable "db_instance_class" {
  type        = string
  description = "RDS instance class."
  default     = "db.t3.micro"
}

variable "vpc_subnet_ids" {
  type        = list(string)
  description = "List of VPC subnet IDs for the RDS subnet group."
}

variable "vpc_security_group_ids" {
  type        = list(string)
  description = "List of VPC security group IDs attached to the RDS instance."
}
