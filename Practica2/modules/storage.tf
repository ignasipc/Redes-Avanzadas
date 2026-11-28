# Almacenamiento de archivos: S3 simulado con SeaweedFS (sustituto de MinIO, que ya no se mantiene).
#
# Guarda SOLO las imágenes de los peces, en un bucket por entorno:
#   seed/     imágenes de ejemplo; las sube la tarea "images_uploader" desde db/images
#   uploads/  imágenes subidas desde la web; las sube la propia aplicación
#
# MySQL guarda únicamente la URL de cada imagen (/images/...) y el balanceador sirve
# /images/* desde el bucket (ver haproxy.cfg.tftpl). Así, las imágenes no se leen de la
# carpeta local en tiempo de ejecución: la aplicación las obtiene siempre del almacenamiento.
#
# Usa el provider "random" (credenciales); se declara en versions.tf, junto al de Docker,
# porque un módulo solo puede tener un bloque required_providers.

variable "storage_port" {
  description = "Puerto del host (solo 127.0.0.1) donde se publica la API S3, para inspeccionar el bucket con un cliente S3."
  type        = number
}

locals {
  images_bucket = "${local.prefix}-images"
  images_dir    = "${local.db_dir}/images"

  # Hash de las imágenes de ejemplo: si cambia alguna, la tarea de subida se vuelve a ejecutar.
  images_hash = sha1(join("", [for f in fileset(local.images_dir, "**") : filesha1("${local.images_dir}/${f}")]))

  # Quién puede hacer qué en el almacén:
  #  - "anonymous": solo LEER objetos del bucket (es lo que hace el navegador, a través del balanceador).
  #  - "app": leer, escribir y listar solo ese bucket (la web sube imágenes; la tarea de subida las siembra).
  s3_config = jsonencode({
    identities = [
      {
        name    = "anonymous"
        actions = ["Read:${local.images_bucket}"]
      },
      {
        name = "app"
        credentials = [{
          accessKey = random_string.storage_access_key.result
          secretKey = random_password.storage_secret_key.result
        }]
        actions = ["Read:${local.images_bucket}", "Write:${local.images_bucket}", "List:${local.images_bucket}"]
      },
    ]
  })
}

# Credenciales de la identidad "app", generadas por Terraform (se guardan en el estado).
resource "random_string" "storage_access_key" {
  length  = 20
  upper   = true
  lower   = false
  numeric = true
  special = false
}

resource "random_password" "storage_secret_key" {
  length  = 40
  special = false
}

resource "docker_image" "seaweedfs" {
  name         = "chrislusf/seaweedfs:4.37"
  keep_locally = true
}

resource "docker_image" "aws_cli" {
  name         = "amazon/aws-cli:2.34.22"
  keep_locally = true
}

# Persistencia de los objetos del bucket.
resource "docker_volume" "storage_data" {
  name = "${local.prefix}-storage-data"
}

# Servidor S3. "mini" arranca todos los componentes de SeaweedFS en un solo contenedor
# y "-bucket" crea el bucket al iniciar.
resource "docker_container" "storage" {
  name          = "${local.prefix}-storage"
  image         = docker_image.seaweedfs.image_id
  restart       = "unless-stopped"
  memory        = 512
  security_opts = ["no-new-privileges:true"]
  command       = ["mini", "-dir=/data", "-s3.config=/etc/seaweedfs/s3config.json", "-bucket=${local.images_bucket}"]

  upload {
    file    = "/etc/seaweedfs/s3config.json"
    content = local.s3_config
  }

  volumes {
    volume_name    = docker_volume.storage_data.name
    container_path = "/data"
  }

  # API S3 accesible solo desde tu máquina.
  ports {
    internal = 8333
    external = var.storage_port
    ip       = "127.0.0.1"
  }

  networks_advanced {
    name = docker_network.internal.name
  }
}

# Tarea de un solo uso: espera a que el bucket exista y "sube a la nube" las imágenes de
# db/images (seed/). attach = true hace que Terraform espere a que termine y falle si la subida falla.
resource "docker_container" "images_uploader" {
  name          = "${local.prefix}-images-uploader"
  image         = docker_image.aws_cli.image_id
  restart       = "no"
  must_run      = false
  attach        = true
  logs          = true
  memory        = 256
  security_opts = ["no-new-privileges:true"]
  entrypoint    = ["/bin/sh", "-c"]

  command = [<<-EOT
    for i in $(seq 1 60); do
      aws s3 ls "s3://${local.images_bucket}" --endpoint-url "$S3_ENDPOINT" >/dev/null 2>&1 && break
      sleep 2
    done
    aws s3 sync /images "s3://${local.images_bucket}/seed" --delete --no-progress --endpoint-url "$S3_ENDPOINT"
  EOT
  ]

  env = [
    "S3_ENDPOINT=http://${docker_container.storage.name}:8333",
    "AWS_ACCESS_KEY_ID=${random_string.storage_access_key.result}",
    "AWS_SECRET_ACCESS_KEY=${random_password.storage_secret_key.result}",
    "AWS_DEFAULT_REGION=us-east-1",
    "AWS_REQUEST_CHECKSUM_CALCULATION=when_required",
    "AWS_RESPONSE_CHECKSUM_VALIDATION=when_required",
    "IMAGES_HASH=${local.images_hash}",
  ]

  volumes {
    host_path      = local.images_dir
    container_path = "/images"
    read_only      = true
  }

  networks_advanced {
    name = docker_network.internal.name
  }
}

output "storage_endpoint" {
  description = "Endpoint de la API S3 en el host (solo 127.0.0.1)."
  value       = "http://localhost:${var.storage_port}"
}

output "storage_credentials" {
  description = "Credenciales de la identidad \"app\" del almacén S3."
  sensitive   = true
  value = {
    access_key = random_string.storage_access_key.result
    secret_key = random_password.storage_secret_key.result
  }
}