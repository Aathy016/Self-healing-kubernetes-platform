#!/usr/bin/env bash
# Installs Kind + kubectl if missing, then leaves cluster creation to Terraform.
set -euo pipefail

echo "==> Checking prerequisites..."
command -v docker >/dev/null || { echo "Docker is required: https://docs.docker.com/get-docker/"; exit 1; }

if ! command -v kind >/dev/null; then
  echo "==> Installing kind..."
  curl -Lo ./kind "https://kind.sigs.k8s.io/dl/v0.23.0/kind-$(uname)-amd64"
  chmod +x ./kind
  sudo mv ./kind /usr/local/bin/kind
fi

if ! command -v kubectl >/dev/null; then
  echo "==> Installing kubectl..."
  curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
  chmod +x kubectl
  sudo mv kubectl /usr/local/bin/kubectl
fi

echo "==> Prerequisites ready. Run: cd terraform && terraform init && terraform apply"
