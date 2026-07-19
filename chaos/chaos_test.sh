#!/usr/bin/env bash
# Minimal chaos-engineering demo:
# kill a random pod and verify the platform brings replica count back
# to the desired state within a time budget.
set -euo pipefail

NAMESPACE="self-healing-app"
DEPLOYMENT="demo-app"
TIMEOUT_SECONDS=30

DESIRED=$(kubectl -n "$NAMESPACE" get deployment "$DEPLOYMENT" -o jsonpath='{.spec.replicas}')
POD=$(kubectl -n "$NAMESPACE" get pods -l app="$DEPLOYMENT" -o jsonpath='{.items[0].metadata.name}')

echo "==> Killing pod: $POD (desired replicas: $DESIRED)"
kubectl -n "$NAMESPACE" delete pod "$POD" --grace-period=0 --force

echo "==> Watching recovery for up to ${TIMEOUT_SECONDS}s..."
START=$(date +%s)
while true; do
  READY=$(kubectl -n "$NAMESPACE" get deployment "$DEPLOYMENT" -o jsonpath='{.status.readyReplicas}' || echo 0)
  READY=${READY:-0}
  if [ "$READY" -ge "$DESIRED" ]; then
    echo "==> SELF-HEALED: $READY/$DESIRED pods ready after $(($(date +%s) - START))s"
    exit 0
  fi
  if [ $(( $(date +%s) - START )) -gt "$TIMEOUT_SECONDS" ]; then
    echo "==> FAILED: platform did not self-heal within ${TIMEOUT_SECONDS}s"
    exit 1
  fi
  sleep 2
done
