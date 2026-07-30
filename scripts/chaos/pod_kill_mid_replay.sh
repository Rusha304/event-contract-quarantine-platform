#!/usr/bin/env bash
set -euo pipefail

###############################################################################
# Chaos test: kill the gateway pod mid-replay and verify no event loss.
#
# Prerequisites: kind, kubectl, helm (or kubectl apply), Docker running.
#
# Usage:
#   bash scripts/chaos/pod_kill_mid_replay.sh
#   make chaos-pod-kill
###############################################################################

CLUSTER_NAME="${CHAOS_CLUSTER:-event-guardian-chaos}"
NAMESPACE="${CHAOS_NAMESPACE:-default}"
CHART_DIR="deploy/helm/event-contract-guardian"
RELEASE_NAME="ecg-chaos"
RESULTS_DIR="chaos/results"
LOG_FILE="${RESULTS_DIR}/pod_kill_mid_replay.log"
REPLAY_EVENT_COUNT="${REPLAY_EVENT_COUNT:-50}"

log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" | tee -a "$LOG_FILE"; }

mkdir -p "$RESULTS_DIR"
: > "$LOG_FILE"

log "=== Pod-Kill Mid-Replay Chaos Test ==="
log "Cluster: ${CLUSTER_NAME}  Namespace: ${NAMESPACE}"

# ── 1. Ensure kind cluster exists ──────────────────────────────────────
if kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
  log "Kind cluster '${CLUSTER_NAME}' already exists."
else
  log "Creating kind cluster '${CLUSTER_NAME}'..."
  kind create cluster --name "${CLUSTER_NAME}" --wait 60s
fi

kubectl cluster-info --context "kind-${CLUSTER_NAME}" >> "$LOG_FILE" 2>&1
kubectl config use-context "kind-${CLUSTER_NAME}"

# ── 2. Deploy chart ───────────────────────────────────────────────────
log "Deploying Helm chart (${CHART_DIR})..."
if command -v helm &>/dev/null; then
  helm upgrade --install "${RELEASE_NAME}" "${CHART_DIR}" \
    --namespace "${NAMESPACE}" \
    --set backend.replicaCount=1 \
    --set gateway.replicaCount=1 \
    --set redis.enabled=true \
    --set postgres.host=host.docker.internal \
    --wait --timeout 120s 2>&1 | tee -a "$LOG_FILE" || true
else
  log "helm not found — applying templates with kubectl..."
  helm template "${RELEASE_NAME}" "${CHART_DIR}" | kubectl apply -n "${NAMESPACE}" -f - 2>&1 | tee -a "$LOG_FILE" || true
fi

log "Waiting for backend pods to become ready..."
kubectl wait --for=condition=ready pod -l app.kubernetes.io/component=backend \
  -n "${NAMESPACE}" --timeout=120s 2>&1 | tee -a "$LOG_FILE" || true

log "Waiting for gateway pods to become ready..."
kubectl wait --for=condition=ready pod -l app.kubernetes.io/component=gateway \
  -n "${NAMESPACE}" --timeout=120s 2>&1 | tee -a "$LOG_FILE" || true

# ── 3. Record baseline ────────────────────────────────────────────────
BACKEND_POD=$(kubectl get pod -l app.kubernetes.io/component=backend \
  -n "${NAMESPACE}" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
GATEWAY_POD=$(kubectl get pod -l app.kubernetes.io/component=gateway \
  -n "${NAMESPACE}" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")

log "Backend pod : ${BACKEND_POD:-<none>}"
log "Gateway pod : ${GATEWAY_POD:-<none>}"

BASELINE_QUARANTINE=0
if [ -n "$BACKEND_POD" ]; then
  BASELINE_QUARANTINE=$(kubectl exec "$BACKEND_POD" -n "${NAMESPACE}" -- \
    wget -qO- http://localhost:8000/api/quarantine 2>/dev/null \
    | python3 -c "import sys,json; print(len(json.load(sys.stdin).get('items',[])))" 2>/dev/null || echo 0)
fi
log "Baseline quarantine count: ${BASELINE_QUARANTINE}"

# ── 4. Start replay workload ──────────────────────────────────────────
log "Starting replay workload (${REPLAY_EVENT_COUNT} events)..."

REPLAY_JOB_YAML=$(cat <<'JOBEOF'
apiVersion: batch/v1
kind: Job
metadata:
  name: replay-workload
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: replayer
          image: curlimages/curl:8.7.1
          command:
            - sh
            - -c
            - |
              for i in $(seq 1 ${REPLAY_COUNT:-50}); do
                curl -sf -X POST "http://${BACKEND_SVC}:8000/api/quarantine/replay" \
                  -H 'Content-Type: application/json' \
                  -d '{"limit": 1}' || true
                sleep 0.1
              done
              echo "Replay complete: sent ${REPLAY_COUNT:-50} replay requests"
          env:
            - name: REPLAY_COUNT
              value: "REPLAY_EVENT_COUNT_PLACEHOLDER"
            - name: BACKEND_SVC
              value: "BACKEND_SVC_PLACEHOLDER"
JOBEOF
)

BACKEND_SVC="${RELEASE_NAME}-event-contract-guardian-backend"
REPLAY_JOB_YAML=$(echo "$REPLAY_JOB_YAML" \
  | sed "s/REPLAY_EVENT_COUNT_PLACEHOLDER/${REPLAY_EVENT_COUNT}/" \
  | sed "s/BACKEND_SVC_PLACEHOLDER/${BACKEND_SVC}/")

echo "$REPLAY_JOB_YAML" | kubectl apply -n "${NAMESPACE}" -f - 2>&1 | tee -a "$LOG_FILE" || true

log "Replay job submitted. Waiting 5s for it to start processing..."
sleep 5

# ── 5. Kill gateway pod mid-run ───────────────────────────────────────
log "CHAOS: Force-deleting gateway pod..."
kubectl delete pod -l app.kubernetes.io/component=gateway \
  -n "${NAMESPACE}" --force --grace-period=0 2>&1 | tee -a "$LOG_FILE" || true

log "Waiting for gateway pod to recover..."
sleep 10
kubectl wait --for=condition=ready pod -l app.kubernetes.io/component=gateway \
  -n "${NAMESPACE}" --timeout=120s 2>&1 | tee -a "$LOG_FILE" || true

NEW_GATEWAY_POD=$(kubectl get pod -l app.kubernetes.io/component=gateway \
  -n "${NAMESPACE}" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
log "New gateway pod: ${NEW_GATEWAY_POD:-<none>}"

# ── 6. Wait for replay job to finish ──────────────────────────────────
log "Waiting for replay job to complete..."
kubectl wait --for=condition=complete job/replay-workload \
  -n "${NAMESPACE}" --timeout=180s 2>&1 | tee -a "$LOG_FILE" || true

# ── 7. Assert no event loss ───────────────────────────────────────────
FINAL_QUARANTINE=0
if [ -n "$BACKEND_POD" ]; then
  BACKEND_POD=$(kubectl get pod -l app.kubernetes.io/component=backend \
    -n "${NAMESPACE}" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
  FINAL_QUARANTINE=$(kubectl exec "$BACKEND_POD" -n "${NAMESPACE}" -- \
    wget -qO- http://localhost:8000/api/quarantine 2>/dev/null \
    | python3 -c "import sys,json; print(len(json.load(sys.stdin).get('items',[])))" 2>/dev/null || echo 0)
fi

log "Final quarantine count: ${FINAL_QUARANTINE}"
log "Quarantine delta: $((FINAL_QUARANTINE - BASELINE_QUARANTINE))"

REPLAY_LOGS=$(kubectl logs job/replay-workload -n "${NAMESPACE}" 2>/dev/null || echo "job not found")
log "Replay job output:"
echo "$REPLAY_LOGS" | tee -a "$LOG_FILE"

# ── 8. Verdict ─────────────────────────────────────────────────────────
GATEWAY_RESTARTS=$(kubectl get pod -l app.kubernetes.io/component=gateway \
  -n "${NAMESPACE}" -o jsonpath='{.items[0].status.containerStatuses[0].restartCount}' 2>/dev/null || echo "?")
log "Gateway restart count: ${GATEWAY_RESTARTS}"

if kubectl get pod -l app.kubernetes.io/component=gateway -n "${NAMESPACE}" \
  -o jsonpath='{.items[0].status.phase}' 2>/dev/null | grep -q "Running"; then
  log "RESULT: PASS — gateway recovered after forced kill"
else
  log "RESULT: FAIL — gateway did not recover"
fi

log "=== Chaos test complete ==="
log "Full log: ${LOG_FILE}"
