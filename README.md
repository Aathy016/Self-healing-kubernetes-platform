# Self-Healing Kubernetes Platform

[![CI](https://github.com/Aathy016/self-healing-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Aathy016/self-healing-platform/actions/workflows/ci.yml)
[![CD - Chaos Test](https://github.com/Aathy016/self-healing-platform/actions/workflows/cd.yml/badge.svg)](https://github.com/Aathy016/self-healing-platform/actions/workflows/cd.yml)

A Kubernetes platform that automatically detects and fixes unhealthy pods — restart loops, image pull failures, and soft (non-crashing) failures — without any human intervention. Infrastructure is provisioned with Terraform; a custom Python controller does the actual healing.

100% free & open-source stack — runs entirely on a local [Kind](https://kind.sigs.k8s.io/) cluster, no cloud account required.

---

## Live Demo

![Self-healing demo](docs/outputs/demo.gif)

*A pod is crashed on purpose via `/crash`. The controller detects it and deletes it, Kubernetes recreates it automatically — within seconds, no human intervention.*

---

## 1. Problem Statement

Kubernetes restarts a container automatically when it **crashes**, but it does **not** automatically replace a pod that is:
- running but reporting unhealthy (a "soft" failure — the process is alive, the app is broken)
- stuck in `CrashLoopBackOff` with backing-off restart delays growing longer each time
- stuck in `ImagePullBackOff` after a bad deploy

In real teams, these situations page an engineer, who manually runs `kubectl delete pod` after noticing the alert. That doesn't scale and depends on someone being awake.

**A concrete illustration:** running the demo app standalone (`python app.py`, no Kubernetes) and hitting `/crash` kills the process permanently — nothing restarts it until a human intervenes. Running the exact same app inside this platform, the same crash is detected and fully recovered within seconds, with zero intervention. That contrast is the entire point of this project.

## 2. Solution

A custom Python controller (`controller/controller.py`) continuously watches every pod in the target namespace via the Kubernetes API. When it detects one of the unhealthy patterns above, it deletes the pod — Kubernetes' own ReplicaSet controller immediately recreates a fresh, healthy replacement. Every detection and action is logged with a timestamp, so there's a full audit trail.

A companion Flask app (`app/app.py`) is a **failure-injectable microservice** — it exposes endpoints to trigger each failure mode on demand (`/crash`, `/fail`, `/slow`, `/recover`), so the whole detect → heal cycle can be demonstrated in under a minute.

## Architecture

![Architecture diagram](docs/outputs/architecture.png)
Terraform  ->  Kind Cluster (local Kubernetes)
|
+->  demo-app (Deployment, 3 replicas, liveness+readiness probes)
|        ^
|        |  /crash  /fail  /slow  (failure injection endpoints)
|
+->  self-healing-controller (Deployment)
|
v
watches pods -> detects unhealthy -> deletes pod -> Kubernetes recreates it
Optional add-on: `terraform/modules/monitoring` installs Prometheus + Grafana + Alertmanager via Helm, and the controller also exposes a `/alert` webhook so Alertmanager can trigger remediation the "production" way, on top of the direct pod-watch loop above.

## 4. Features

- Auto-detection of unhealthy pods: restart-count threshold, `CrashLoopBackOff`, `ImagePullBackOff`/`ErrImagePull`
- Automatic remediation: detect → delete → Kubernetes recreates
- Failure-injectable demo app: `/crash` (hard crash), `/fail` (soft/unhealthy state), `/slow` (latency), `/recover`
- Full action audit trail via `[ALERT]` / `[ACTION]` logs and a `/history` HTTP endpoint
- Infrastructure as Code: the entire cluster + monitoring stack is provisioned by Terraform, reproducible with two commands
- CI/CD: GitHub Actions lints Terraform, validates Kubernetes manifests, builds images, and (on `main`) spins up a throwaway cluster and re-runs the chaos test automatically

## 5. Repository Layout
self-healing-platform/
├── app/                  # Failure-injectable demo microservice
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
├── controller/           # Self-healing controller (the core logic)
│   ├── controller.py
│   ├── Dockerfile
│   └── requirements.txt
├── k8s/                  # Kubernetes manifests
│   ├── namespace.yaml
│   ├── app-deployment.yaml
│   ├── hpa.yaml
│   └── controller/{rbac.yaml, deployment.yaml}
├── terraform/            # Infrastructure as Code (Kind cluster + monitoring)
├── chaos/chaos_test.sh   # Automated self-healing verification script
├── scripts/              # Local setup/bootstrap helpers
├── docs/
│   ├── ARCHITECTURE.md
│   └── outputs/          # Screenshots + demo recording (see Evidence below)
└── .github/workflows/    # CI (lint/build) + CD (deploy + chaos test)

## 6. Demo Steps

```bash
# 1. Provision the cluster with Terraform
cd terraform && terraform init && terraform apply

# 2. Build images and load them into the cluster
cd ../app && docker build -t self-healing-demo-app:latest .
kind load docker-image self-healing-demo-app:latest --name self-healing-platform
cd ../controller && docker build -t self-healing-controller:latest .
kind load docker-image self-healing-controller:latest --name self-healing-platform

# 3. Deploy
cd ..
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/controller/rbac.yaml
kubectl apply -f k8s/controller/deployment.yaml
kubectl apply -f k8s/app-deployment.yaml
kubectl apply -f k8s/hpa.yaml

# 4. Break things
kubectl -n self-healing-app port-forward svc/demo-app 5000:80 &
curl http://localhost:5000/crash      # hard crash -> restart -> controller heals it
curl http://localhost:5000/fail       # soft failure -> healthz starts returning 500

# 5. Watch the controller heal it
kubectl -n self-healing-app logs -f deploy/self-healing-controller

# 6. Or run the fully automated proof
./chaos/chaos_test.sh
```

## 7. Evidence

**Automated chaos test — scripted, objective proof of self-healing:**

![Chaos test output](docs/outputs/chaos-test.png)
==> Killing pod: demo-app-68464bd897-7ppth (desired replicas: 3)
==> Watching recovery for up to 30s...
==> SELF-HEALED: 3/3 pods ready after 25s

**Controller detecting and healing a failure live:**

![Controller logs](docs/outputs/controller-logs.png)
[ALERT] Pod unhealthy: demo-app-68464bd897-8t5kb (RestartCount=1)
[ACTION] Deleting unhealthy pod: demo-app-68464bd897-8t5kb (RestartCount=1)

**Autonomous recovery, unprompted:** during local testing, the platform detected and healed a randomly-failing pod (`FAIL_RATE=0.15` simulated failures) with zero manual intervention, overnight — proof the detection loop runs continuously, not just in response to a manual demo trigger.

**Healthy cluster state:**

![Pods running](docs/outputs/pods-healthy.png)

## 8. Why This Matters vs. Manual Ops

| | Manual | This Platform |
|---|---|---|
| Detection | Someone notices / gets paged | Continuous, automatic (seconds) |
| Response | Depends on engineer availability | Immediate, 24/7, scripted |
| Consistency | Varies by person | Identical every time |
| Audit trail | Often undocumented | Logged + versioned in Git |

## 9. Known Limitations & Engineering Tradeoffs

- **HPA is configured (`k8s/hpa.yaml`) but `metrics-server` is intentionally not installed** in this local demo. During development, adding `metrics-server` to the two-node Kind cluster (already running the full Prometheus/Grafana/Alertmanager stack) pushed the machine into CPU/memory contention severe enough to crash-loop the Kubernetes control plane itself. Rather than paper over that, it was removed and documented here — in a real cluster or managed Kubernetes service with adequate headroom, it's a one-line install.
- **Remediation strategy is intentionally simple** (delete-and-recreate via ReplicaSet), which is effective but not restart-storm-aware yet — see below.

## 10. What I'd Add Next

- Restart-storm protection (stop auto-healing and alert a human if N restarts happen in N minutes)
- Convert the controller into a proper Kubernetes Operator (CRD-based) using kopf or kubebuilder
- Multi-node failure testing and node-level self-healing (cordon/drain)
- Re-introduce metrics-server + real HPA scaling once running on infrastructure with more headroom than a laptop

## License
MIT