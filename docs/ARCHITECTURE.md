# Architecture Notes

## Failure detection paths (two, for redundancy)

1. **Prometheus/Alertmanager path** — Prometheus scrapes app + cluster metrics,
   `kube-prometheus-stack` alert rules fire (e.g. `KubePodCrashLooping`),
   Alertmanager routes the firing alert to the controller's `/alert` webhook.
2. **Direct watch path** — the controller also runs a background Kubernetes
   `watch` on the target namespace's pods, so even if Alertmanager is briefly
   unavailable, crash-looping pods still get remediated.

## Remediation decision table

| Signal | Action |
|---|---|
| `KubePodCrashLooping` / `KubePodNotReady` | Rollout-restart the deployment |
| `KubeDeploymentReplicasMismatch` | Scale deployment back to desired replica count |
| Pod stuck in `CrashLoopBackOff`/`Error` (direct watch) | Force-delete the pod so the ReplicaSet recreates it |

## Guardrails

- All remediation actions are logged with a timestamp (`/history` endpoint) for auditability.
- `MAX_RESTART_LOOP_MINUTES` env var is reserved for adding restart-storm protection
  (e.g. stop auto-restarting and instead just alert a human if N restarts happen in N minutes) —
  
