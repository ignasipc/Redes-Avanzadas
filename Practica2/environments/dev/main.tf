# Entorno DEV: web + MySQL, sin Redis.
# Solo instancia el módulo con los valores propios de este entorno.

module "aquarium" {
  source = "../../modules"

  environment            = "dev"
  enable_cache           = false
  web_port               = 8081
  mysql_database         = "aquarium_db_dev"
  mysql_user             = "ignasiDev"
  mysql_password         = var.mysql_password
  mysql_root_password    = var.mysql_root_password
  web_replicas           = 2
  lb_policy              = "leastconn"
  enable_monitoring      = true
  grafana_admin_password = var.grafana_admin_password
  grafana_port           = 3001
  storage_port           = 8334
}
