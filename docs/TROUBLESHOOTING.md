# Troubleshooting

## Docker Desktop Not Running

Start Docker Desktop and wait until the daemon is available before running `make infra-up`.

## Postgres Connection Failure

Check:
- `docker compose ps`
- `DATABASE_URL`
- `make db-migrate`
- container logs with `docker compose logs postgres`

## Redpanda Unhealthy

If Docker reports Redpanda as unhealthy, run:

```bash
docker compose ps
docker compose exec redpanda rpk cluster health
curl http://localhost:9644/v1/status/ready
```

If the cluster is healthy but Docker status is wrong, recreate the Redpanda container so the updated healthcheck is applied.

## LocalStack Not Ready

Check:
- `docker compose logs localstack`
- `make init-aws-local`
- `curl http://localhost:4566`

## S3 Bucket Missing

Re-run:

```bash
make init-aws-local
python scripts/init_localstack.py
```

## SQS Queue Missing

Re-run LocalStack initialization and then inspect messages:

```bash
make init-aws-local
python scripts/inspect_sqs_messages.py
```

## Frontend Cannot Reach Backend

Make sure the backend is running on `http://localhost:8000` and the frontend is using the expected API base URL.

## CORS Issues

The local backend enables permissive CORS for development. If requests still fail, check browser console errors and confirm the backend process is actually running.

## Migrations Not Run

If APIs fail with missing tables, run:

```bash
make db-migrate
```

## Port Already In Use

Check for another process using:
- `5432`
- `4566`
- `5173`
- `8000`
- `8080`
- `9092` / `19092`

Then stop the conflicting process or adjust your local environment.
