variable "cluster_name" {
  description = "Name of the local Kind Kubernetes cluster"
  type        = string
  default     = "self-healing-platform"
}

variable "monitoring_namespace" {
  description = "Namespace for Prometheus/Grafana/Alertmanager"
  type        = string
  default     = "monitoring"
}

variable "app_namespace" {
  description = "Namespace for the sample application"
  type        = string
  default     = "self-healing-app"
}
