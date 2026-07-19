"""
Self-Healing Demo App — a deliberately "failure-injectable" microservice.

This is not just a hello-world Flask app: it exposes endpoints that let you
trigger real-world failure modes on demand, so the self-healing controller
and Kubernetes probes have something realistic to detect and recover from.

Endpoints:
  GET  /          -> basic request, logged
  GET  /healthz   -> liveness probe target (reflects is_healthy flag)
  GET  /ready     -> readiness probe target
  GET  /crash     -> simulates a hard crash (process exits immediately)
  GET  /fail      -> simulates a "soft" failure (process stays up, health goes red)
  GET  /recover   -> manually clears the soft-failure state
  GET  /slow      -> simulates latency / a hanging request (probe timeout scenario)
"""
import os
import time
from flask import Flask

app = Flask(__name__)

is_healthy = True


@app.route("/")
def home():
    print(f"[LOG] request received at {time.time()}")
    return "Self-Healing Demo App Running", 200


@app.route("/healthz")
def healthz():
    """Liveness probe target — Kubernetes restarts the pod if this fails."""
    if is_healthy:
        return "OK", 200
    print("[LOG] /healthz returning FAIL (soft failure mode)")
    return "FAIL", 500


@app.route("/ready")
def ready():
    """Readiness probe target — controls whether the pod receives traffic."""
    return "Ready", 200


@app.route("/crash")
def crash():
    """Simulates a real production crash: the process dies immediately.
    Kubernetes will mark the container as terminated/CrashLoopBackOff,
    and the self-healing controller should detect and act on it."""
    print("[LOG] /crash called -> exiting process")
    os._exit(1)


@app.route("/fail")
def fail():
    """Simulates a soft failure: the app stays running but reports unhealthy.
    This is the harder case native Kubernetes restart policies don't catch
    on their own until the liveness probe fails a few times in a row."""
    global is_healthy
    is_healthy = False
    print("[LOG] app manually set to UNHEALTHY via /fail")
    return "App is now unhealthy", 200


@app.route("/recover")
def recover():
    """Clears the soft-failure state set by /fail."""
    global is_healthy
    is_healthy = True
    print("[LOG] app manually RECOVERED via /recover")
    return "App recovered", 200


@app.route("/slow")
def slow():
    """Simulates latency / a hanging dependency — useful for demonstrating
    probe timeouts and HPA/latency-based scaling discussions."""
    print("[LOG] /slow called -> sleeping 15s")
    time.sleep(15)
    return "Slow response", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, threaded=True)
