variable "environment" {
  description = "Nombre del entorno (dev o prod). Se añade como etiqueta a los logs."
  type        = string
}

variable "prefix" {
  description = "Prefijo de los recursos del entorno (por ejemplo aquarium-prod). Debe coincidir con el de los contenedores a monitorizar."
  type        = string
}

variable "grafana_port" {
  description = "Puerto del host (solo 127.0.0.1) donde se publica Grafana."
  type        = number
}

variable "grafana_admin_password" {
  description = "Contraseña del usuario admin de Grafana."
  type        = string
  sensitive   = true
  nullable    = false

  validation {
    condition     = length(var.grafana_admin_password) >= 8
    error_message = "La contraseña de admin de Grafana debe tener al menos 8 caracteres."
  }
}

variable "enable_alerts" {
  description = "Si es true, despliega Alertmanager y Mailpit y carga las reglas de alerta en Prometheus."
  type        = bool
  default     = false
}

variable "alertmanager_port" {
  description = "Puerto del host (solo 127.0.0.1) donde se publica Alertmanager."
  type        = number
  default     = 9093
}

variable "mailpit_port" {
  description = "Puerto del host (solo 127.0.0.1) donde se publica Mailpit."
  type        = number
  default     = 8025
}

variable "critical_containers" {
  description = "Nombres de los contenedores esenciales: la alerta ContenedorCaido salta si alguno desaparece."
  type        = list(string)
  default     = []
}