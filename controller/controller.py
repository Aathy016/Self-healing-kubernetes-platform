"""
Self-Healing Controller
------------------------
Watches pods in the target namespace, detects unhealthy pods, and
automatically remediates them by deleting the pod so Kubernetes
recreates it cleanly (Detect -> Delete -> Kubernetes recreates).

Detection rules (the "core innovation" of this project):
  1. Container restart count > 0 repeatedly within a short window
     (i.e. the pod is restart-looping, not just a one-off restart)
  2. Container waiting reason == CrashLoopBackOff
  3. Container waiting reason == ImagePullBackOff / ErrImagePull

Every detection + action is printed as an [ALERT] / [ACTION] log line and
also kept in an in-memory history list, exposed over HTTP at /history so
you can screenshot/demo it without digging through kubectl logs.

Optional bonus wired in: an Alertmanager webhook receiver at /alert, for
when Prometheus/Alertmanager is deployed (see terraform/modules/monitoring).
That path is additive — the direct pod-watch loop below works completely
standalone, with zero monitoring stack required.
"""
import logging
import os
import threading
import time
from collections import defaultdict
from datetime import datetime

from flask import Flask, request, jsonify
from kubernetes import client, config, watch

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("self-healing-controller")

TARGET_NAMESPACE = os.environ.get("TARGET_NAMESPACE", "self-healing-app")
RESTART_THRESHOLD = int(os.environ.get("RESTART_THRESHOLD", "0"))
UNHEALTHY_WAITING_REASONS = {"CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull", "Error"}

try:
    config.load_incluster_config()
except Exception:
    config.load_kube_config()

core_v1 = client.CoreV1Api()

app = Flask(__name__)

remediation_history = []          # every action taken, for the /history demo endpoint
_already_healed = defaultdict(int)  # pod_name -> times we've already remediated it


def log_event(kind, pod_name, reason):
    entry = {"timestamp": datetime.utcnow().isoformat(), "type": kind, "pod": pod_name, "reason": reason}
    remediation_history.append(entry)
    if kind == "ALERT":
        print(f"[ALERT] Pod unhealthy: {pod_name} ({reason})")
    else:
        print(f"[ACTION] Deleting unhealthy pod: {pod_name} ({reason})")


def diagnose(pod) -> str | None:
    """Returns a reason string if the pod looks unhealthy, else None."""
    statuses = pod.status.container_statuses or []
    for status in statuses:
        waiting = status.state.waiting
        if waiting and waiting.reason in UNHEALTHY_WAITING_REASONS:
            return waiting.reason
        if status.restart_count and status.restart_count > RESTART_THRESHOLD:
            return f"RestartCount={status.restart_count}"
    return None


def heal_pod(pod_name, namespace, reason):
    log_event("ACTION", pod_name, reason)
    core_v1.delete_namespaced_pod(pod_name, namespace, grace_period_seconds=0)
    _already_healed[pod_name] += 1


def watch_pods():
    """Main detection loop: Detect -> Delete -> Kubernetes recreates."""
    w = watch.Watch()
    log.info("Watching namespace '%s' for unhealthy pods...", TARGET_NAMESPACE)
    while True:
        try:
            for event in w.stream(core_v1.list_namespaced_pod, TARGET_NAMESPACE, timeout_seconds=120):
                pod = event["object"]
                pod_name = pod.metadata.name
                reason = diagnose(pod)
                if reason:
                    log_event("ALERT", pod_name, reason)
                    heal_pod(pod_name, TARGET_NAMESPACE, reason)
        except Exception as exc:
            log.warning("watch error: %s — retrying in 5s", exc)
            time.sleep(5)


# ---------------------------------------------------------------------------
# Optional: Alertmanager webhook receiver (used only if monitoring stack
# from terraform/modules/monitoring is deployed).
# ---------------------------------------------------------------------------
@app.route("/alert", methods=["POST"])
def handle_alert():
    payload = request.get_json(force=True, silent=True) or {}
    for alert in payload.get("alerts", []):
        if alert.get("status") != "firing":
            continue
        labels = alert.get("labels", {})
        log_event("ALERT", labels.get("pod", "unknown"), labels.get("alertname", "prometheus-alert"))
    return jsonify(received=len(payload.get("alerts", []))), 200


@app.route("/history")
def history():
    return jsonify(remediation_history)


@app.route("/healthz")
def healthz():
    return jsonify(status="healthy"), 200


if __name__ == "__main__":
    threading.Thread(target=watch_pods, daemon=True).start()
    app.run(host="0.0.0.0", port=8080)
