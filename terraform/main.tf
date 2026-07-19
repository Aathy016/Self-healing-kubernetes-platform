# ---------------------------------------------------------------------------
# 1. Local Kubernetes cluster (Kind = Kubernetes in Docker, 100% free)
# ---------------------------------------------------------------------------
resource "kind_cluster" "this" {
  name           = var.cluster_name
  wait_for_ready = true

  kind_config {
    kind        = "Cluster"
    api_version = "kind.x-k8s.io/v1alpha4"

    node {
      role = "control-plane"
      extra_port_mappings {
        container_port = 30080
        host_port       = 8080
      }
    }
    node {
      role = "worker"
    }
  }
}

# ---------------------------------------------------------------------------
# 2. Namespaces
# ---------------------------------------------------------------------------
resource "kubernetes_namespace" "monitoring" {
  metadata { name = var.monitoring_namespace }
  depends_on = [kind_cluster.this]
}

resource "kubernetes_namespace" "app" {
  metadata { name = var.app_namespace }
  depends_on = [kind_cluster.this]
}

# ---------------------------------------------------------------------------
# 3. Monitoring stack: Prometheus + Grafana + Alertmanager via Helm
#    (kube-prometheus-stack — free, open-source community chart)
# ---------------------------------------------------------------------------
resource "helm_release" "kube_prometheus_stack" {
  name       = "kube-prometheus-stack"
  repository = "https://prometheus-community.github.io/helm-charts"
  chart      = "kube-prometheus-stack"
  namespace  = kubernetes_namespace.monitoring.metadata[0].name
  version    = "58.2.1"

  values = [
    file("${path.module}/modules/monitoring/values.yaml")
  ]

  depends_on = [kubernetes_namespace.monitoring]
}
