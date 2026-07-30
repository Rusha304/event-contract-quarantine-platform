resource "aws_db_subnet_group" "event_guardian" {
  name       = "${var.project_name}-db-subnet-group"
  subnet_ids = var.vpc_subnet_ids
  tags       = var.tags
}

resource "aws_db_instance" "event_guardian" {
  identifier     = "${var.project_name}-postgres"
  engine         = "postgres"
  engine_version = "16"
  instance_class = var.db_instance_class

  db_name  = "event_guardian"
  username = var.db_username
  password = var.db_password

  allocated_storage     = 20
  max_allocated_storage = 100
  storage_type          = "gp3"
  storage_encrypted     = true

  db_subnet_group_name   = aws_db_subnet_group.event_guardian.name
  vpc_security_group_ids = var.vpc_security_group_ids
  publicly_accessible    = false
  multi_az               = false

  backup_retention_period = 7
  skip_final_snapshot     = true
  deletion_protection     = false

  tags = var.tags
}
