output "metrics_network" {
  description = "Red interna de métricas. HAProxy se une a ella para que Prometheus pueda consultarlo."
  value       = docker_network.metrics.name
}

output "grafana_url" {
  description = "URL de Grafana en el host."
  value       = "http://localhost:${var.grafana_port}"
}

output "mailpit_url" {
  description = "URL de Mailpit (bandeja de las alertas); null si las alertas están desactivadas."
  value       = var.enable_alerts ? "http://localhost:${var.mailpit_port}" : null
}

output "alertmanager_url" {
  description = "URL de Alertmanager; null si las alertas están desactivadas."
  value       = var.enable_alerts ? "http://localhost:${var.alertmanager_port}" : null
}