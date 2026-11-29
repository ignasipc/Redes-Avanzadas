# Monitorización opcional del entorno (Prometheus + Grafana + Loki + Alloy + cAdvisor)
# y, si se activa, alertas (Alertmanager + Mailpit como bandeja de correo de pruebas).
# Todo el stack vive en el submódulo ./monitoring y se activa con enable_monitoring.

variable "enable_monitoring" {
  description = "Si es true, despliega el stack de monitorización. Si es false, no se crea nada."
  type        = bool
  default     = false
}

variable "enable_alerts" {
  description = "Si es true (y enable_monitoring también), Prometheus evalúa reglas de alerta y Alertmanager las envía por correo a Mailpit."
  type        = bool
  default     = false
}

variable "grafana_port" {
  description = "Puerto del host (solo 127.0.0.1) donde se publica Grafana."
  type        = number
  default     = 3000
}

variable "alertmanager_port" {
  description = "Puerto del host (solo 127.0.0.1) donde se publica Alertmanager."
  type        = number
  default     = 9093
}

variable "mailpit_port" {
  description = "Puerto del host (solo 127.0.0.1) donde se publica Mailpit, la bandeja donde llegan las alertas."
  type        = number
  default     = 8025
}

variable "grafana_admin_password" {
  description = "Contraseña del usuario admin de Grafana. Obligatoria si enable_monitoring es true."
  type        = string
  default     = null
  sensitive   = true
}

module "monitoring" {
  source = "./monitoring"
  count  = var.enable_monitoring ? 1 : 0

  environment            = var.environment
  prefix                 = local.prefix
  grafana_port           = var.grafana_port
  grafana_admin_password = var.grafana_admin_password
  enable_alerts          = var.enable_alerts
  alertmanager_port      = var.alertmanager_port
  mailpit_port           = var.mailpit_port

  # Contenedores esenciales: si alguno desaparece, salta la alerta ContenedorCaido.
  # (Las instancias web tienen su propia alerta, basada en las comprobaciones de HAProxy.)
  critical_containers = concat(
    ["${local.prefix}-db", "${local.prefix}-lb", "${local.prefix}-storage"],
    var.enable_cache ? ["${local.prefix}-cache"] : []
  )
}

output "grafana_url" {
  description = "URL de Grafana (null si la monitorización está desactivada)."
  value       = one(module.monitoring[*].grafana_url)
}

output "mailpit_url" {
  description = "URL de Mailpit, donde llegan las alertas (null si no hay alertas)."
  value       = one(module.monitoring[*].mailpit_url)
}

output "alertmanager_url" {
  description = "URL de Alertmanager (null si no hay alertas)."
  value       = one(module.monitoring[*].alertmanager_url)
}