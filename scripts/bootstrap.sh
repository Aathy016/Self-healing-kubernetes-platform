#!/usr/bin/env bash
# Deploys the sample app and self-healing controller into the cluster
# that Terraform already created.
set -euo pipefail

NAMESPACE="self-healing-app"

echo "==> Applying namespace..."
kubectl apply -f ../k8s/namespace.yaml

echo "==> Deploying self-healing controller (RBAC + Deployment)..."
kubectl apply -f ../k8s/controller/rbac.yaml
kubectl apply -f ../k8s/controller/deployment.yaml

echo "==> Deploying demo app + HPA..."
kubectl apply -f ../k8s/app-deployment.yaml
kubectl apply -f ../k8s/hpa.yaml

echo "==> Waiting for rollout..."
kubectl -n "$NAMESPACE" rollout status deployment/demo-app
kubectl -n "$NAMESPACE" rollout status deployment/self-healing-controller

echo "==> Done. Try: ./chaos/chaos_test.sh"
