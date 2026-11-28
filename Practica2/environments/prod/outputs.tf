output "web_url" {
  description = "URL de la aplicación PROD."
  value       = module.aquarium.web_url
}

output "grafana_url" {
  value = module.aquarium.grafana_url
}

output "storage_endpoint" {
  description = "URL de la API S3 de este entorno (solo accesible desde tu máquina)."
  value       = module.aquarium.storage_endpoint
}

output "storage_credentials" {
  description = "Credenciales de la identidad \"app\" del almacén S3."
  value       = module.aquarium.storage_credentials
  sensitive   = true
}