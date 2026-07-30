# Event Contract Guardian — Helm Chart

Deploys the Event Contract Guardian platform on Kubernetes.

## Components

| Component | Description | Default replicas |
|-----------|-------------|-----------------|
| **backend** | FastAPI API server (contracts, quarantine, replay, reports) | 2 |
| **gateway** | Go Kafka→validation gateway (`gateway-go`) | 2 |
| **redis** | Optional in-cluster Redis for caching (disabled for prod; use ElastiCache) | 1 |

Postgres is expected to be provided externally (e.g. AWS RDS). See `postgres.*` values.

## Quick start (kind)

```bash
kind create cluster --name ecg
helm install ecg deploy/helm/event-contract-guardian \
  --set postgres.host=host.docker.internal \
  --set backend.image.tag=local \
  --set gateway.image.tag=local
```

## Health probes

| Component | Liveness | Readiness |
|-----------|----------|-----------|
| backend | `GET /health` (port 8000) | `GET /health` (port 8000) |
| gateway | `GET /healthz` (port 8081) | `GET /readyz` (port 8081) |

The backend FastAPI app exposes `GET /health` returning `{"status": "ok", ...}`.
The Go gateway is expected to serve `/healthz` and `/readyz` on its health port (8081).

## Key values

| Value | Description | Default |
|-------|-------------|---------|
| `backend.image.repository` | Backend container image | `event-contract-guardian/backend` |
| `backend.image.tag` | Backend image tag | `latest` |
| `gateway.image.repository` | Gateway container image | `event-contract-guardian/gateway-go` |
| `gateway.image.tag` | Gateway image tag | `latest` |
| `postgres.host` | Postgres hostname (RDS endpoint or in-cluster) | `""` |
| `postgres.existingSecret` | Name of an existing K8s Secret with DB password | `""` |
| `redis.enabled` | Deploy in-cluster Redis | `true` |

## Secrets

When `postgres.existingSecret` is empty, the chart creates a stub Secret
(`<release>-event-contract-guardian-db-credentials`) with a placeholder password.
**Replace the placeholder before any real deployment.**

For production, create a Secret externally (e.g. via Sealed Secrets or ExternalSecrets)
and set `postgres.existingSecret` to its name.

## Upgrading

```bash
helm upgrade ecg deploy/helm/event-contract-guardian -f my-overrides.yaml
```
