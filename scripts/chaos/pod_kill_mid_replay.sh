#!/usr/bin/env bash
###############################################################################
# Kill pods while events are being ingested and replayed, then count the events.
#
#   make chaos-pod-kill
#
# Needs Docker, kind, kubectl and helm. It creates its own kind cluster and
# deletes it at the end. Set KEEP_CLUSTER=1 to keep the cluster.
#
# Exit code 0 means that no event was lost. See scripts/chaos/event_check.py for
# what is counted.
###############################################################################
set -euo pipefail
cd "$(dirname "$0")/../.."

CLUSTER="${CHAOS_CLUSTER:-event-guardian-chaos}"
EVENTS="${EVENTS:-100}"
CTX="kind-${CLUSTER}"
LOG="chaos/results/pod_kill_mid_replay.log"
DB="event_guardian@postgres:5432/event_guardian"

mkdir -p "$(dirname "$LOG")"
: > "$LOG"
log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" | tee -a "$LOG"; }
run() { log "\$ $*"; "$@" 2>&1 | tee -a "$LOG"; }
k() { kubectl --context "$CTX" "$@"; }
check_logs() { k logs event-check 2>/dev/null || true; }
fail() { log "RESULT: FAIL - $*"; exit 1; }

for tool in docker kind kubectl helm; do
  command -v "$tool" > /dev/null || fail "$tool is not installed"
done
if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  fail "cluster $CLUSTER already exists. Remove it with: kind delete cluster --name $CLUSTER"
fi

log "Commit: $(git rev-parse --short HEAD 2>/dev/null || echo unknown)$(git diff --quiet HEAD 2>/dev/null || echo ' plus uncommitted changes')"

# ── 1. Build the images and start everything ──────────────────────────────────
run docker build -q -t event-contract-guardian/backend:chaos -f backend/Dockerfile .
run docker build -q -t event-contract-guardian/gateway-go:chaos gateway-go

cleanup() {
  if [ "${KEEP_CLUSTER:-0}" != 1 ]; then
    kind delete cluster --name "$CLUSTER" > /dev/null 2>&1 || true
  fi
}
trap cleanup EXIT
run kind create cluster --name "$CLUSTER" --wait 120s
run kind load docker-image --name "$CLUSTER" \
  event-contract-guardian/backend:chaos event-contract-guardian/gateway-go:chaos

run k apply -f scripts/chaos/deps.yaml
run k rollout status deploy/postgres --timeout=240s
run k rollout status deploy/redpanda --timeout=240s

# The seed command creates the tables.
run k run init-db --image=event-contract-guardian/backend:chaos --restart=Never \
  --env="DATABASE_URL=postgresql+asyncpg://${DB}" --command -- python -m event_guardian.cli seed
run k wait --for=jsonpath='{.status.phase}'=Succeeded pod/init-db --timeout=120s

run helm upgrade --install ecg deploy/helm/event-contract-guardian \
  --kube-context "$CTX" \
  --set fullnameOverride=ecg \
  --set backend.image.tag=chaos \
  --set gateway.image.tag=chaos \
  --set gateway.schemaRefreshInterval=2s \
  --set postgres.host=postgres \
  --set kafka.bootstrapServers=redpanda:9092 \
  --wait --timeout 240s

# ── 2. Start the event check and kill pods while it is working ────────────────
run k run event-check --image=event-contract-guardian/backend:chaos --restart=Never \
  --env="DATABASE_URL=postgresql+asyncpg://${DB}" \
  --env="REDPANDA_BOOTSTRAP_SERVERS=redpanda:9092" \
  --env="BACKEND_URL=http://ecg-backend:8000" \
  --env="EVENTS=${EVENTS}" \
  --command -- python scripts/chaos/event_check.py

progress() { check_logs | sed -n "s|^$1 \([0-9]*\)/.*|\1|p" | tail -1; }

# kill_during PHASE COMPONENT TOTAL: wait for a quarter of PHASE, kill every
# COMPONENT pod, and make sure that the phase was still running afterwards.
kill_during() {
  local phase="$1" component="$2" total="$3" done_count=0
  local selector="app.kubernetes.io/component=${component}"
  log "Waiting for ${phase} to reach $((total / 4))/${total}..."
  for _ in $(seq 1 600); do
    done_count="$(progress "$phase")"
    [ "${done_count:-0}" -ge $((total / 4)) ] && break
    if check_logs | grep -qE '^(CHECK|Traceback)'; then break; fi
    sleep 0.5
  done
  [ "${done_count:-0}" -ge $((total / 4)) ] || { check_logs | tail -20 | tee -a "$LOG"; fail "${phase} did not start"; }

  log "KILL: all ${component} pods at ${phase} ${done_count}/${total}"
  run k delete pod -l "$selector" --force --grace-period=0
  done_count="$(progress "$phase")"
  [ "$done_count" -lt "$total" ] || fail "${phase} finished before the kill, so this run proves nothing. Raise EVENTS."
  log "${phase} was at ${done_count}/${total} after the kill"
}

kill_during INGEST gateway $((EVENTS * 2))
kill_during REPLAY backend "$EVENTS"

# ── 3. Read the result ────────────────────────────────────────────────────────
log "Waiting for the event check to finish..."
for _ in $(seq 1 600); do
  phase="$(k get pod event-check -o jsonpath='{.status.phase}')"
  case "$phase" in Succeeded | Failed) break ;; esac
  sleep 1
done
check_logs | grep -vE '^(INGEST|REPLAY)' | tee -a "$LOG"
run k get pods

if [ "$phase" = Succeeded ] && check_logs | grep -qx 'CHECK PASS'; then
  log "RESULT: PASS - every event was accounted for"
else
  fail "see the summary above"
fi
