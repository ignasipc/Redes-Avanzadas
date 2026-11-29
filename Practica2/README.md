# Práctica 2 🏗️ - Infraestructura como código con Terraform

## Introducción

El objetivo de esta práctica es migrar el despliegue de la Práctica 1 (Docker Compose) a **Terraform**, utilizando el *provider* de Docker para simular un despliegue en la nube. Toda la infraestructura (redes, volúmenes, imágenes y contenedores) se describe en código, se puede crear con un solo comando y se puede destruir por completo con otro.

Sobre la aplicación de la Práctica 1 (Aquarium, un inventario de peces) se han añadido los siguientes componentes:

- Un **balanceador de carga** (HAProxy) que reparte el tráfico entre varias instancias de la aplicación web.
- Un **almacenamiento de archivos compatible con S3** (SeaweedFS) que guarda las imágenes de los peces.
- **Monitorización y logs centralizados** (Prometheus, Grafana, Loki, Alloy y cAdvisor).
- **Alertas** (Alertmanager) en producción, enviadas por correo a una bandeja de pruebas (Mailpit).

Se mantienen dos entornos independientes, desarrollo (`dev`) y producción (`prod`), que pueden estar desplegados a la vez sin interferirse. Cada uno tiene su propio estado de Terraform, sus redes, sus volúmenes y sus puertos.

A lo largo de la práctica se trabajan conceptos como la infraestructura como código, los módulos reutilizables, las variables sensibles, la gestión del estado, las dependencias entre recursos, los *healthchecks*, el balanceo de carga, el almacenamiento de objetos y la observabilidad (métricas, logs y alertas).

## Guía de instalación y ejecución

Antes de empezar es necesario tener instaladas las siguientes herramientas:

- `Git`, para descargar el proyecto.
- `Docker Engine`, que es donde se crearán los contenedores. Probado con la versión 29.10 en Linux.
- `Terraform` 1.1 o superior.
- `Make`, para automatizar los comandos de despliegue.

Puedes comprobar que las tienes con:

```
git --version
docker --version
terraform version
make --version
```

⚠️ Esta práctica está pensada para Docker Engine en Linux. cAdvisor y Alloy necesitan acceder a los sockets de Docker y de containerd del equipo (ver [Seguridad y limitaciones](#seguridad-y-limitaciones)).

### 1. Descargar el proyecto

```
git clone git@github.com:ignasipc/Redes-Avanzadas.git
cd Redes-Avanzadas/Practica2/
```

### 2. Crear los archivos con las contraseñas

Las contraseñas no están en el repositorio. Cada entorno tiene una plantilla, `secrets.auto.tfvars.example`, que hay que copiar a `secrets.auto.tfvars` (este archivo está excluido por `.gitignore`):

```
cp environments/dev/secrets.auto.tfvars.example environments/dev/secrets.auto.tfvars
cp environments/prod/secrets.auto.tfvars.example environments/prod/secrets.auto.tfvars
```

Ambos deben tener el siguiente formato (⚠️ IMPORTANTE ⚠️: hay que cambiar 'XXXX' por valores adecuados; la contraseña de Grafana necesita al menos 8 caracteres):

```
mysql_password         = "XXXX"
mysql_root_password    = "XXXX"
grafana_admin_password = "XXXX"
```

Las credenciales del almacenamiento S3 no hay que escribirlas: las genera Terraform automáticamente.

### 3. Desplegar

Si tienes en marcha los contenedores de la Práctica 1, páralos antes (`make down` en `Practica1/`), porque usan los mismos puertos 8080 y 8081.

```
make up-dev
make up-prod
```

Cada comando ejecuta `terraform init`, muestra el plan de cambios, pide confirmación (`y`) y aplica ese mismo plan. La primera vez tarda unos minutos porque descarga las imágenes y construye la de la aplicación.

Una vez desplegados, se puede acceder a:

| Servicio | DEV | PROD |
|---|---|---|
| Aplicación web | [http://localhost:8081](http://localhost:8081) | [http://localhost:8080](http://localhost:8080) |
| Grafana (monitorización y logs) | [http://localhost:3001](http://localhost:3001) | [http://localhost:3000](http://localhost:3000) |
| Mailpit (bandeja de las alertas) | - | [http://localhost:8025](http://localhost:8025) |
| Alertmanager | - | [http://localhost:9093](http://localhost:9093) |
| API S3 del almacenamiento | `http://localhost:8334` | `http://localhost:8333` |

Grafana, Mailpit, Alertmanager y la API S3 solo escuchan en `127.0.0.1`, es decir, solo son accesibles desde la propia máquina. El usuario de Grafana es `admin` y la contraseña es la definida en `grafana_admin_password`.

### Comandos make

| Comando | Operación |
|---|---|
| `up-dev` | Despliega el entorno de desarrollo (init, plan, confirmación y apply) |
| `up-prod` | Despliega el entorno de producción (init, plan, confirmación y apply) |
| `destroy-dev` | Destruye el entorno de desarrollo (pide confirmación escribiendo `yes`) |
| `destroy-prod` | Destruye el entorno de producción (pide confirmación escribiendo `yes`) |

⚠️ Advertencia: `terraform destroy` elimina también los volúmenes, es decir, los datos de MySQL, de Redis, del almacenamiento y del histórico de monitorización de ese entorno. El otro entorno no se ve afectado.

Para parar un entorno sin destruirlo se pueden parar sus contenedores con Docker (`docker stop $(docker ps -q --filter name=aquarium-dev-)`) y volver a arrancarlos con `docker start $(docker ps -aq --filter name=aquarium-dev-)`.

## Preparación del proyecto

### Las tecnologías utilizadas

| Tecnología | Función |
| :--- | ---: |
| Terraform + provider `kreuzwerker/docker` | Infraestructura como código |
| Python + Flask + gunicorn | Aplicación web (varias instancias) |
| HAProxy | Balanceador de carga |
| MySQL 8.0 | Base de datos |
| Redis 7 | Caché (solo producción) |
| SeaweedFS | Almacenamiento de archivos compatible con S3 |
| Prometheus + cAdvisor | Métricas de los contenedores y del balanceador |
| Loki + Grafana Alloy | Almacenamiento y recolección de logs |
| Grafana | Visualización de métricas y logs |
| Alertmanager + Mailpit | Envío de alertas por correo (de pruebas) |
| Makefile | Automatizar el despliegue |

### Organización de carpetas

```
Practica2/
├── app/
│   ├── static/
│   │   ├── app.js
│   │   └── style.css
│   ├── templates/
│   │   └── index.html
│   ├── Dockerfile
│   ├── app.py
│   └── requirements.txt
├── db/
│   ├── images/
│   │   └── *.jpg            ;Imágenes de ejemplo que se suben al almacenamiento S3
│   └── init.sql
├── environments/
│   ├── dev/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── secrets.auto.tfvars.example
│   └── prod/
│       ├── main.tf
│       ├── variables.tfTexto inicial antes de rellenar
│       ├── outputs.tf
│       └── secrets.auto.tfvars.example
├── modules/
│   ├── versions.tf
│   ├── variables.tf
│   ├── main.tf
│   ├── outputs.tf
│   ├── loadbalancer.tf
│   ├── haproxy.cfg.tftpl
│   ├── storage.tf
│   ├── monitoring.tf
│   └── monitoring/
│       ├── versions.tf
│       ├── variables.tf
│       ├── main.tf
│       ├── outputs.tf
│       └── config/
│           ├── prometheus.yml.tftpl
│           ├── alerts.yml.tftpl
│           ├── alertmanager.yml.tftpl
│           ├── loki.yaml
│           ├── config.alloy.tftpl
│           ├── grafana-datasources.yaml.tftpl
│           ├── grafana-dashboards.yaml
│           └── dashboard.json.tftpl
├── imagesP2/
│   └── *.png                ;Capturas para el README.md
├── Makefile
├── Práctica 2 - Infraestructure as Code.pdf
└── README.md
```

Los archivos `secrets.auto.tfvars`, el estado de Terraform (`*.tfstate`), el plan (`tfplan`) y el directorio `.terraform/` se crean localmente pero no aparecen en el repositorio porque `.gitignore` los excluye. El estado y el plan contienen las contraseñas en texto plano, por lo que nunca deben subirse.

### Qué hace cada archivo de Terraform

El código está organizado en un **módulo reutilizable** (`modules/`) que describe un entorno completo, y dos **entornos** (`environments/dev` y `environments/prod`) que solo lo instancian con valores distintos. Así, la lógica está escrita una única vez.

| Archivo | Para qué sirve |
|---|---|
| `environments/<entorno>/main.tf` | Instancia el módulo con los valores propios del entorno: puertos, número de instancias web, política del balanceador, caché, monitorización y alertas |
| `environments/<entorno>/variables.tf` | Declara las contraseñas como variables sensibles (sin valor por defecto) |
| `environments/<entorno>/outputs.tf` | Muestra al terminar las URLs y las credenciales del almacenamiento |
| `environments/<entorno>/secrets.auto.tfvars.example` | Plantilla de las contraseñas |
| `modules/versions.tf` | Versiones mínimas de Terraform y de los providers (`docker` y `random`) |
| `modules/variables.tf` | Entradas del módulo: lo único que cambia entre DEV y PROD |
| `modules/main.tf` | Red, volúmenes, imágenes y contenedores de MySQL, Redis (si está activado) y de las instancias web |
| `modules/loadbalancer.tf` | Contenedor de HAProxy, que es el único que publica el puerto de la web |
| `modules/haproxy.cfg.tftpl` | Plantilla de la configuración de HAProxy: política de reparto, comprobaciones de salud y rutas |
| `modules/storage.tf` | Servidor S3 (SeaweedFS), tarea de subida de imágenes y credenciales generadas |
| `modules/monitoring.tf` | Interruptor del stack de monitorización y de las alertas |
| `modules/monitoring/` | Submódulo con Prometheus, Grafana, Loki, Alloy, cAdvisor y, si se activan, Alertmanager y Mailpit |
| `modules/outputs.tf` | Valores que devuelve el módulo (por ejemplo, la URL de la web) |

Las principales variables del módulo son:

| Variable | Función |
|---|---|
| `environment` | `dev` o `prod`. Prefija todos los recursos (`aquarium-dev-...`) |
| `web_port` | Puerto del host donde se publica la web |
| `web_replicas` | Número de instancias de la aplicación web |
| `lb_policy` | Política de reparto del balanceador: `roundrobin`, `leastconn` o `source` |
| `enable_cache` | Despliega Redis y activa la caché en la aplicación |
| `enable_monitoring` | Despliega el stack de monitorización |
| `enable_alerts` | Despliega Alertmanager y Mailpit y carga las reglas de alerta |
| `storage_port` | Puerto del host (solo `127.0.0.1`) de la API S3 |

## Arquitectura de los entornos

El siguiente esquema representa los servicios de cada entorno y cómo se comunican:

```mermaid
flowchart TD
    U(USUARIO) <-->|"localhost:8081 DEV / localhost:8080 PROD"| LB["Balanceador de carga<br/>HAProxy<br/>Puerto: 8080"]
    LB <-->|"roundrobin DEV / leastconn PROD"| W["Aplicación web<br/>Flask + gunicorn<br/>DEV: 2 instancias · PROD: 3 instancias<br/>Puerto: 5000"]
    LB <-->|"peticiones /images/*"| S["Almacenamiento de archivos<br/>SeaweedFS - API S3<br/>Puerto: 8333"]
    W -->|"subida de imágenes"| S
    W <-->|"red interna"| DB["Base de datos<br/>MySQL 8.0<br/>Puerto: 3306"]
    DB <--> V1[("Volumen MySQL")]
    W <-.->|"solo PROD"| C["Caché<br/>Redis<br/>Puerto: 6379"]
    C <--> V2[("Volumen Redis")]
    S <--> V3[("Volumen del almacén")]
```

Cada entorno utiliza sus propios contenedores, redes y volúmenes, diferenciados por el prefijo `aquarium-dev-` o `aquarium-prod-`. Por eso pueden usar los mismos puertos internos sin conflictos. Solo se publican en el host el balanceador (puerto de la web) y, únicamente en `127.0.0.1`, Grafana, la API S3 y, en producción, Alertmanager y Mailpit. MySQL, Redis y las instancias web no publican puertos: la web se alcanza siempre a través del balanceador.

### Redes y volúmenes

| Recurso | Nombre (ejemplo PROD) | Contenido |
|---|---|---|
| Red de la aplicación | `aquarium-prod-net` | Balanceador, instancias web, MySQL, Redis y almacenamiento |
| Red interna de métricas | `aquarium-prod-metrics` | HAProxy, cAdvisor, Prometheus, Alertmanager y Grafana (sin salida a Internet) |
| Red interna de logs | `aquarium-prod-logs` | Alloy, Loki y Grafana (sin salida a Internet) |
| Red de acceso | `aquarium-prod-grafana-access` | Grafana, Alertmanager y Mailpit: permite publicar sus puertos y que Alertmanager llegue a Mailpit |
| Volumen de MySQL | `aquarium-prod-db-data` | Datos de la base de datos |
| Volumen de Redis | `aquarium-prod-redis-data` | Persistencia de Redis (solo PROD) |
| Volumen del almacén | `aquarium-prod-storage-data` | Objetos del bucket de imágenes |
| Volúmenes de monitorización | `aquarium-prod-prometheus-data`, `-loki-data`, `-grafana-data` | Histórico de métricas, de logs y datos de Grafana |

### Diferencias entre entornos

| | DEV | PROD |
|---|---|---|
| Instancias web | 2 | 3 |
| Política del balanceador | `roundrobin` | `leastconn` |
| Redis (caché) | No | Sí |
| Monitorización | Sí | Sí |
| Alertas por correo | No | Sí |
| Puerto web / Grafana / API S3 | 8081 / 3001 / 8334 | 8080 / 3000 / 8333 |
| Contenedores permanentes | 10 | 14 |

Contenedores de cada entorno:

- **DEV (10)**: `web-1`, `web-2`, `db`, `lb`, `storage`, `cadvisor`, `prometheus`, `loki`, `alloy` y `grafana`.
- **PROD (14)**: `web-1`, `web-2`, `web-3`, `db`, `cache`, `lb`, `storage`, `cadvisor`, `prometheus`, `loki`, `alloy`, `grafana`, `alertmanager` y `mailpit`.
- Además, en ambos entornos existe `images-uploader`, una tarea de un solo uso que sube las imágenes de ejemplo al almacenamiento y termina. Aparece un momento como contenedor activo y después queda parada.

### Requisitos del enunciado y dónde se cumplen

| Requisito | Cómo se cumple |
|---|---|
| Aplicación web, base de datos y caché según la Práctica 1 | `modules/main.tf`, con la caché solo en PROD |
| Balanceador con varias instancias y política de reparto | `modules/loadbalancer.tf` y `haproxy.cfg.tftpl`; DEV con 2 instancias y PROD con 3 |
| Visualizar en la web en qué instancia se ha caído | Insignia `Instancia: aquarium-<entorno>-web-N` en la cabecera |
| Monitorización de contenedores, CPU y memoria | Prometheus, cAdvisor y Grafana |
| Logs centralizados consultables desde la plataforma de monitorización | Alloy, Loki y Grafana |
| Almacenamiento de archivos tipo S3 consumido por la web | SeaweedFS con las imágenes de los peces |
| Alertas en PROD, activables en la demo | Prometheus, Alertmanager y Mailpit |
| Alta disponibilidad de la web en PROD | 3 instancias, comprobaciones activas, reintentos, reinicio automático |

## Partes del proyecto

### Aplicación web

La aplicación es la misma de la Práctica 1 (Flask y gunicorn) con estos cambios:

- **Varias instancias.** Terraform crea tantos contenedores `aquarium-<entorno>-web-N` como indica `web_replicas`. Cada uno recibe su nombre en la variable `INSTANCE_NAME`.
- **Instancia visible.** La cabecera de la página muestra `Instancia: aquarium-prod-web-2`, la instancia que ha servido esa página. Al recargar varias veces, el nombre va cambiando según el reparto del balanceador.
- **Endpoint `/healthz`.** Comprobación de vida que usa el balanceador. No depende de MySQL ni de Redis, así que una instancia sana no se retira del reparto si cae la base de datos.
- **Imágenes en el almacenamiento.** Ya no se guardan en MySQL: al crear un pez con foto, la aplicación sube la imagen al almacenamiento S3 y guarda solo su URL. Antes de subirla comprueba que el contenido del archivo sea realmente JPG, PNG o WebP y que no supere los 5 MB.
- **Caché.** Redis sigue guardando una copia del catálogo para el modo de solo lectura cuando MySQL no responde. Ya no guarda los bytes de las imágenes, porque salen del almacenamiento y siguen disponibles aunque MySQL esté caído.

### Base de datos - MySQL

La tabla `fish` mantiene los mismos campos que en la Práctica 1, salvo las imágenes: las columnas `image_data` y `image_mime_type` se sustituyen por `image_url`, que contiene la URL de la imagen (por ejemplo, `/images/seed/guppy.jpg`). El script `db/init.sql` ya no carga archivos desde el disco: solo inserta esas URLs.

Los datos se conservan en el volumen `aquarium-<entorno>-db-data`. Como el script de inicialización solo se ejecuta con un volumen vacío, si se modifica `init.sql` hay que destruir y volver a crear el entorno para que se aplique.

### Caché - Redis

Redis solo se despliega en producción (`enable_cache = true`), con la misma configuración que en la Práctica 1: imagen `redis:7-alpine`, volumen propio y guardado automático (`--save 60 1`). La aplicación lo usa para conservar una copia del catálogo y mostrarlo en modo de solo lectura si MySQL deja de responder. Si es Redis el que cae, la aplicación sigue funcionando sin caché.

### Balanceador de carga - HAProxy

#### Por qué HAProxy

Se ha elegido **HAProxy** frente a otras opciones (nginx, Traefik, Caddy o Envoy) por estas razones:

- Es un balanceador especializado, con las políticas `roundrobin`, `leastconn` y `source` de serie, con los mismos nombres que usa el enunciado.
- Incluye comprobaciones de salud activas en su versión libre, lo que permite retirar y reincorporar instancias de forma automática.
- Resuelve los nombres de los servidores en caliente con el DNS de Docker, algo útil cuando los contenedores se recrean y cambian de IP.
- No necesita acceso al socket de Docker (Traefik lo necesita para descubrir servicios) y su imagen oficial no se ejecuta como root.
- Registra en sus logs qué instancia atendió cada petición, y expone métricas en Prometheus con su exporter integrado, sin contenedores adicionales.

La alternativa más cercana es nginx, que también habría sido válida: es más conocido y puede resolver nombres en caliente en sus versiones recientes, aunque en su versión libre solo detecta fallos de forma pasiva.

#### Política de reparto

| Entorno | Política | Motivo |
|---|---|---|
| DEV | `roundrobin` | Reparte por turnos. Es predecible y facilita comprobar el reparto |
| PROD | `leastconn` | Envía cada petición a la instancia con menos conexiones activas. Es mejor cuando las peticiones duran tiempos muy distintos (subir una imagen frente a mostrar el catálogo) |

La aplicación no guarda sesiones en las instancias (el estado está en MySQL y Redis), por lo que no hace falta que un mismo cliente vaya siempre a la misma instancia. La política `source`, que sí lo haría, está disponible cambiando `lb_policy`.

#### Comportamiento

- Comprueba cada instancia con una petición HTTP a `/healthz` cada 3 segundos. Tras 2 fallos la retira del reparto y tras 2 aciertos la vuelve a incluir, aumentando su carga de forma progresiva durante 20 segundos (`slowstart`).
- Si una petición falla, la reintenta en otra instancia (`retries` y `option redispatch`).
- Las peticiones a `/images/*` no van a la web: se envían al almacenamiento S3 (solo lectura, métodos GET y HEAD).
- Expone sus métricas para Prometheus en un frontend interno (`/metrics`, puerto 8404, no publicado).

### Almacenamiento de archivos - SeaweedFS

#### Por qué SeaweedFS y no MinIO

El enunciado propone MinIO, pero el repositorio de su edición comunitaria está archivado y sin mantenimiento, y ya se han publicado vulnerabilidades sin parche. Se ha sustituido por **SeaweedFS**, un almacenamiento de objetos con API compatible con S3, de código abierto (licencia Apache 2.0), que funciona con un solo nodo y se configura mediante un archivo, por lo que encaja con Terraform. Al hablar el protocolo S3, la aplicación usa la librería estándar `boto3` y el almacén se podría sustituir por otro compatible sin cambiar el código.

#### Cómo funciona

Cada entorno tiene un bucket (`aquarium-<entorno>-images`) con dos carpetas:

| Carpeta | Contenido | Quién la escribe |
|---|---|---|
| `seed/` | Imágenes de ejemplo de `db/images` | Una tarea de un solo uso (`images-uploader`), al desplegar |
| `uploads/` | Imágenes subidas desde la web | La propia aplicación |

El almacén tiene dos identidades:

- **`anonymous`**: solo puede leer objetos del bucket. Es la que usa el navegador, a través del balanceador.
- **`app`**: puede leer, escribir y listar únicamente ese bucket. La usan la aplicación y la tarea de subida. Sus credenciales las genera Terraform al azar.

El recorrido de una imagen es el siguiente:

```mermaid
sequenceDiagram
    participant N as Navegador
    participant H as HAProxy
    participant S as SeaweedFS
    N->>H: GET /images/seed/guppy.jpg
    H->>S: GET /aquarium-prod-images/seed/guppy.jpg
    S-->>H: 200 y la imagen
    H-->>N: 200 y la imagen (X-Image-Source: s3)
```

Las imágenes de ejemplo se siguen guardando en la carpeta local `db/images`, pero ahora solo se leen una vez, para subirlas al almacenamiento, que simula estar en la nube. A partir de ahí, la aplicación las obtiene siempre del almacenamiento a través de la URL guardada en MySQL.

### Monitorización y logs

El stack se despliega con el submódulo `modules/monitoring/`, activable con `enable_monitoring`. Métricas y logs siguen caminos separados, en redes internas distintas, y solo se juntan en Grafana:

```mermaid
flowchart LR
    subgraph metrics["Red interna metrics"]
        HA["HAProxy<br/>/metrics"] --> P[Prometheus]
        CA[cAdvisor] --> P
        P -->|alertas| AM[Alertmanager]
    end
    subgraph logs["Red interna logs"]
        D["Docker<br/>stdout y stderr de los contenedores"] --> AL[Grafana Alloy] --> LO[Loki]
    end
    P --> G[Grafana]
    LO --> G
    AM -->|correo| MP[Mailpit]
    G --> USR(USUARIO)
```

| Componente | Función |
|---|---|
| cAdvisor | Mide CPU, memoria y estado de cada contenedor y lo publica en `/metrics` |
| HAProxy (`/metrics`) | Exporter integrado: peticiones, errores y estado de cada instancia web. No hace falta un exporter aparte |
| Prometheus | Recoge las métricas cada 15 s y las conserva 7 días. Evalúa las reglas de alerta |
| Alloy | Lee la salida estándar de los contenedores a través de Docker, les añade etiquetas (`container`, `stream`, `environment`) y las envía a Loki |
| Loki | Almacena los logs (7 días) |
| Grafana | Muestra métricas y logs con dos orígenes de datos ya configurados, y un dashboard por entorno |

Las redes `metrics` y `logs` no tienen salida a Internet. La web no está en la red de logs: Alloy obtiene sus logs preguntando a Docker.

El dashboard **Aquarium · dev / prod** muestra:

- Contenedores activos, estado de cada instancia web en HAProxy (activa o caída) y reinicios de la última hora.
- Alertas activas y alertas en curso.
- CPU y memoria de cada contenedor.
- Peticiones por segundo de cada instancia web (el reparto del balanceador) y respuestas HTTP por código.
- Logs de acceso de HAProxy y logs de la web, MySQL y Redis, con una caja para filtrar por texto.

### Alertas (producción)

Prometheus evalúa las siguientes reglas cada 15 segundos. Cuando una se cumple durante el tiempo indicado, la envía a Alertmanager, que la agrupa y manda un correo a Mailpit (también avisa cuando se resuelve).

| Alerta | Condición | Duración | Gravedad | Cómo provocarla en la demo |
|---|---|---|---|---|
| `InstanciaWebCaida` | HAProxy da una instancia web como caída | 30 s | warning | `docker stop aquarium-prod-web-1` |
| `BalanceadorSinInstanciasWeb` | No queda ninguna instancia web activa | 15 s | critical | Parar las tres instancias web |
| `ContenedorCaido` | Desaparece MySQL, el balanceador, el almacén o la caché | 15 s | critical | `docker stop aquarium-prod-cache` |
| `CPUAlta` | Un contenedor usa más del 80 % de un núcleo | 1 min | warning | `docker exec aquarium-prod-web-1 python -c "while True: pass"` |
| `MemoriaAlta` | Un contenedor usa más del 85 % de su límite de memoria | 1 min | warning | - |
| `ErroresHTTP5xx` | Las instancias web devuelven errores 5xx | 30 s | warning | `docker stop aquarium-prod-db` con la web abierta |

Los correos son de prueba: Mailpit los captura y los muestra en [http://localhost:8025](http://localhost:8025). Para enviarlos a un correo real o a Slack haría falta un servidor SMTP o un webhook con sus credenciales.

### Alta disponibilidad de la web (producción)

| Medida | Dónde |
|---|---|
| 3 instancias de la aplicación repartidas con `leastconn` | `web_replicas = 3` |
| Comprobación HTTP activa a `/healthz` cada 3 s, con retirada tras 2 fallos y reincorporación tras 2 aciertos | `haproxy.cfg.tftpl` |
| Aumento progresivo de la carga de una instancia recuperada (`slowstart 20s`) | `haproxy.cfg.tftpl` |
| Reintento de peticiones fallidas en otra instancia | `retries` y `option redispatch` |
| Reinicio automático de una instancia que se cierra | `restart = "unless-stopped"` |
| Límite de memoria por instancia | Atributo `memory` del contenedor |
| Alerta cuando una instancia cae | `InstanciaWebCaida` |

## Pruebas y verificaciones

El objetivo de estas pruebas es comprobar que la infraestructura se despliega, que los dos entornos son independientes y que cada componente (balanceador, almacenamiento, caché, monitorización y alertas) se comporta como se espera, también cuando algún servicio falla. Los resultados que se muestran son los esperados.

### 1. Validación del código de Terraform

Desde `Practica2/`, para cada entorno:

```
terraform -chdir=environments/dev init
terraform -chdir=environments/dev validate
terraform -chdir=environments/prod init
terraform -chdir=environments/prod validate
```

Resultado esperado en ambos:

```
Success! The configuration is valid.
```

### 2. Despliegue de los entornos

Se despliegan los dos entornos con `make up-dev` y `make up-prod`, y se comprueban los contenedores:

```
docker ps --format 'table {{.Names}}\t{{.Status}}' --filter name=aquarium-prod
```

Resultado esperado en producción (14 contenedores):

```
NAMES                        STATUS
aquarium-prod-web-1          Up 3 minutes (healthy)
aquarium-prod-web-2          Up 3 minutes (healthy)
aquarium-prod-web-3          Up 3 minutes (healthy)
aquarium-prod-db             Up 3 minutes (healthy)
aquarium-prod-cache          Up 3 minutes (healthy)
aquarium-prod-lb             Up 3 minutes
aquarium-prod-storage        Up 3 minutes
aquarium-prod-cadvisor       Up 3 minutes
aquarium-prod-prometheus     Up 3 minutes
aquarium-prod-loki           Up 3 minutes
aquarium-prod-alloy          Up 3 minutes
aquarium-prod-grafana        Up 3 minutes
aquarium-prod-alertmanager   Up 3 minutes
aquarium-prod-mailpit        Up 3 minutes
```

En desarrollo se esperan 10 contenedores: los mismos, sin `web-3`, `cache`, `alertmanager` ni `mailpit`. El número se puede comprobar con:

```
docker ps --filter name=aquarium-dev -q | wc -l      # 10
docker ps --filter name=aquarium-prod -q | wc -l     # 14
```

Durante los primeros minutos puede aparecer un contenedor más, `images-uploader`, que sube las imágenes de ejemplo y termina. Para comprobar que terminó bien:

```
docker inspect -f 'salida={{.State.ExitCode}}' aquarium-prod-images-uploader
```

Resultado esperado: `salida=0`.

<p align="center">
  <img src="imagesP2/makeUpDev.png"
       alt="Despliegue del entorno Dev">
  <img src="imagesP2/makeUpProd.png"
       alt="Despliegue del entorno Prod">
  <img src="imagesP2/dockerPs.png"
       alt="Contenedores de Dev y Prod">
</p>

### 3. Estado limpio de Terraform

Tras el despliegue, el estado debe coincidir con el código:

```
terraform -chdir=environments/prod plan
```

Resultado esperado:

```
No changes. Your infrastructure matches the configuration.
```

### 4. Funcionamiento de la web y de los endpoints de estado

Se accede a [http://localhost:8081](http://localhost:8081) (DEV) y [http://localhost:8080](http://localhost:8080) (PROD) y se comprueba que se muestra el catálogo con sus imágenes, que funcionan los filtros, el incremento y decremento de stock, la eliminación de fichas y el alta de un pez con imagen. Cada entorno tiene su propio catálogo.

<p align="center">
  <img src="imagesP2/webProd.png"
       alt="Aplicación web en producción, con la insignia de la instancia">
</p>

Se comprueban los endpoints:

```
curl -s localhost:8080/status
curl -s localhost:8080/healthz
```

Resultado esperado:

```
{"cache":"connected","database":"connected","offline_cache_available":false,"read_only":false,"status":"healthy"}
{"instance":"aquarium-prod-web-1","status":"ok"}
```

En DEV, `/status` indica `"cache":"not_enabled"`. El nombre de instancia de `/healthz` puede ser cualquiera de las instancias.

### 5. Balanceo de carga y visualización de la instancia

La cabecera de la página muestra qué instancia la ha servido. Para ver el reparto sin navegador se hacen 20 peticiones y se cuentan las instancias:

```
for i in $(seq 20); do curl -s localhost:8081/ | grep -o 'Instancia: [a-z0-9-]*'; done | sort | uniq -c
```

Resultado esperado en DEV (`roundrobin`, 2 instancias; con una pestaña abierta, que consulta `/status` cada 10 s, el reparto puede variar ligeramente):

```
     10 Instancia: aquarium-dev-web-1
     10 Instancia: aquarium-dev-web-2
```

En PROD (`leastconn`, 3 instancias) se espera un reparto casi uniforme entre `aquarium-prod-web-1`, `-web-2` y `-web-3`.

<p align="center">
  <img src="imagesP2/instanciaWeb1.png"
       alt="La web servida por la instancia 1">
  <img src="imagesP2/instanciaWeb2.png"
       alt="La web servida por la instancia 2">
</p>

### 6. Tolerancia a fallos de una instancia web

Se para una instancia en producción mientras se hacen peticiones:

```
docker stop aquarium-prod-web-1
for i in $(seq 9); do curl -s -o /dev/null -w "%{http_code} " localhost:8080/; done
```

Resultado esperado: todas las peticiones responden bien aunque haya una instancia caída.

```
200 200 200 200 200 200 200 200 200
```

La instancia caída deja de aparecer en la cabecera de la web y el dashboard de Grafana la muestra como **CAÍDA**. Al volver a arrancarla (`docker start aquarium-prod-web-1`) se reincorpora al reparto de forma progresiva.

<p align="center">
  <img src="imagesP2/grafanaInstanciaCaida.png"
       alt="Panel de Grafana con una instancia web caída">
</p>

### 7. Comprobación de la conexión con MySQL

Se comprueba que MySQL acepta conexiones, que las credenciales son válidas y que las imágenes se guardan como URL:

```
docker exec aquarium-prod-db sh -c 'mysql --protocol=tcp -h127.0.0.1 -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE" -e "SELECT name, image_url FROM fish;"'
```

Resultado esperado (tras el aviso habitual de usar la contraseña en la línea de comandos):

```
+------------+------------------------------+
| name       | image_url                    |
+------------+------------------------------+
| Guppy      | /images/seed/guppy.jpg       |
| Neón chino | /images/seed/neon-chino.jpg  |
| Pez betta  | /images/seed/pez-betta.jpg   |
| Pez dorado | /images/seed/pez-dorado.jpg  |
| Pez globo  | /images/seed/pez-globo.jpg   |
| Pez payaso | /images/seed/pez-payaso.jpg  |
+------------+------------------------------+
```

### 8. Persistencia de MySQL

Se añade un pez desde la web y se para y vuelve a arrancar MySQL del entorno de desarrollo:

```
docker stop aquarium-dev-db
curl -s localhost:8081/status
docker start aquarium-dev-db
```

Mientras está parado, `/status` indica que la base de datos no está disponible y la web muestra el aviso de solo lectura:

```
{"cache":"not_enabled","database":"disconnected","offline_cache_available":false,"read_only":true,"status":"unhealthy"}
```

Al volver a arrancar MySQL, el pez añadido sigue en el catálogo, porque los datos están en el volumen `aquarium-dev-db-data`.

<p align="center">
  <img src="imagesP2/devNoSQL.png"
       alt="Web de Dev sin MySQL disponible">
  <img src="imagesP2/devSQLRestored.png"
       alt="Web de Dev con MySQL restaurado manteniendo los datos">
</p>

### 9. Caché cuando MySQL deja de estar disponible (producción)

```
docker stop aquarium-prod-db
curl -s localhost:8080/status
```

Resultado esperado: con MySQL parado, la caché guarda una copia del catálogo y sigue disponible.

```
{"cache":"connected","database":"disconnected","offline_cache_available":true,"read_only":true,"status":"unhealthy"}
```

La web sigue mostrando el catálogo en modo de solo lectura, **con sus imágenes**, porque estas se sirven desde el almacenamiento y no desde MySQL. Las operaciones de modificación están deshabilitadas. Al volver a arrancar MySQL (`docker start aquarium-prod-db`) se recupera el funcionamiento normal.

<p align="center">
  <img src="imagesP2/prodNoSQL.png"
       alt="Web de Prod sin MySQL, mostrando el catálogo desde la caché">
</p>

Se comprueba también el caso contrario, con la caché parada:

```
docker stop aquarium-prod-cache
curl -s localhost:8080/status
```

Resultado esperado: la web sigue funcionando sin caché.

```
{"cache":"disconnected","database":"connected","offline_cache_available":false,"read_only":false,"status":"unhealthy"}
```

Se recupera con `docker start aquarium-prod-cache`.

### 10. Almacenamiento de archivos: imágenes servidas desde S3

Se comprueba que una imagen de ejemplo se obtiene del almacenamiento a través del balanceador:

```
curl -sI localhost:8080/images/seed/guppy.jpg | grep -i -E "^HTTP|content-type|x-image-source"
```

Resultado esperado:

```
HTTP/1.1 200 OK
content-type: image/jpeg
x-image-source: s3
```

A continuación se añade un pez desde la web con una imagen y se comprueba que la URL guardada apunta a la carpeta `uploads/`:

```
docker exec aquarium-prod-db sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE" -e "SELECT name, image_url FROM fish WHERE image_url LIKE \"/images/uploads/%\";"'
```

Resultado esperado: una fila con una URL del tipo `/images/uploads/<identificador>.jpg`, que también responde `200` en el balanceador.

Para comprobar que las imágenes salen realmente del almacenamiento, se para este y se vuelve a cargar la web:

```
docker stop aquarium-prod-storage
curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/images/seed/guppy.jpg
curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/
```

Resultado esperado: las imágenes dejan de cargar (`503`) pero el catálogo sigue respondiendo (`200`).

```
503
200
```

Al volver a arrancarlo (`docker start aquarium-prod-storage`) las imágenes vuelven a mostrarse.

<p align="center">
  <img src="imagesP2/imagenesS3.png"
       alt="Catálogo con las imágenes servidas desde el almacenamiento">
  <img src="imagesP2/storageStop.png"
       alt="Catálogo sin imágenes con el almacenamiento parado">
</p>

### 11. Monitorización y logs

Se accede a Grafana ([http://localhost:3000](http://localhost:3000) en PROD y [http://localhost:3001](http://localhost:3001) en DEV) y se comprueba:

- **Orígenes de datos**: en *Connections > Data sources* aparecen Prometheus y Loki ya configurados.
- **Objetivos de Prometheus**: en *Explore*, con Prometheus, la consulta `up` devuelve tres series con valor 1 (`prometheus`, `haproxy` y `cadvisor`).
- **Métricas de los contenedores**: la consulta `container_last_seen{name=~"aquarium-prod-.+"}` devuelve una serie por contenedor, con su nombre.
- **Dashboard**: en *Dashboards > Aquarium · prod* se ven los paneles de estado, CPU, memoria, reparto del balanceador y logs. Para generar actividad:

```
for i in $(seq 30); do curl -s -o /dev/null localhost:8080/; done
```

- **Logs**: en *Explore*, con Loki, la consulta `{environment="prod"}` devuelve los logs de todos los contenedores. Con `{container="aquarium-prod-lb"}` se ven las peticiones del balanceador, indicando la instancia que respondió a cada una, y con `{environment="prod", stream="stderr"}` solo lo que salió por la salida de errores.

<p align="center">
  <img src="imagesP2/grafanaDashboard.png"
       alt="Dashboard de Grafana en producción">
  <img src="imagesP2/grafanaLogs.png"
       alt="Logs centralizados consultados desde Grafana">
</p>

### 12. Alertas (producción)

Con Grafana, Mailpit ([http://localhost:8025](http://localhost:8025)) y Alertmanager ([http://localhost:9093](http://localhost:9093)) abiertos, se provoca la alerta de instancia caída:

```
docker stop aquarium-prod-web-1
```

Resultado esperado, aproximadamente un minuto después:

- En Grafana, el panel **Alertas activas** pasa a 1 y la tabla muestra `InstanciaWebCaida` para `aquarium-prod-web-1`.
- En Alertmanager aparece la alerta activa.
- En Mailpit llega un correo con un asunto del tipo `[FIRING:1] InstanciaWebCaida (...)`.

Al volver a arrancar la instancia (`docker start aquarium-prod-web-1`) llega otro correo, `[RESOLVED]`, y el panel vuelve a 0. Se pueden probar también las demás alertas con los comandos de la [tabla de alertas](#alertas-producción), por ejemplo parando la caché (`ContenedorCaido`) o consumiendo CPU en una instancia (`CPUAlta`, que se detiene con Ctrl+C).

<p align="center">
  <img src="imagesP2/alertaGrafana.png"
       alt="Alerta activa en Grafana">
  <img src="imagesP2/alertaMailpit.png"
       alt="Correo de la alerta recibido en Mailpit">
</p>

### 13. Independencia entre entornos y destrucción

Con los dos entornos desplegados a la vez, se destruye el de desarrollo:

```
make destroy-dev
docker ps --filter name=aquarium-prod -q | wc -l
```

Resultado esperado: Terraform termina con un mensaje del tipo `Destroy complete! Resources: N destroyed.` y el entorno de producción sigue con sus 14 contenedores.

```
14
```

Con `make destroy-prod` se elimina el entorno de producción y, con él, sus redes, volúmenes y contenedores. Después, `docker ps -a --filter name=aquarium` no debe mostrar ninguno de sus contenedores.

## Explicación de los healthchecks

Docker y HAProxy comprueban periódicamente el estado de los servicios:

| Quién comprueba | A quién | Prueba | Frecuencia | Consecuencia |
|---|---|---|---|---|
| Docker | Aplicación web | Petición a `/status` | 30 s (3 fallos) | Marca el contenedor como `unhealthy` |
| Docker | MySQL | `mysqladmin ping` | 10 s (12 fallos) | Marca `unhealthy`. Terraform espera a que esté `healthy` antes de crear las instancias web |
| Docker | Redis | `redis-cli ping` | 10 s (5 fallos) | Marca `unhealthy`. Terraform espera a que esté `healthy` antes de crear las instancias web |
| HAProxy | Instancias web | Petición HTTP a `/healthz` | 3 s (2 fallos para retirarla, 2 aciertos para reincorporarla) | Deja de enviarle tráfico |
| HAProxy | Almacenamiento | Conexión TCP | 5 s (3 fallos para retirarlo) | Las peticiones a `/images/*` devuelven 503 |
| Prometheus | HAProxy, cAdvisor y él mismo | Petición a `/metrics` | 15 s | Estado `up` de cada objetivo |

Se usan dos comprobaciones distintas para la web a propósito: Docker usa `/status`, que refleja también el estado de MySQL y Redis, mientras que HAProxy usa `/healthz`, que solo comprueba que la instancia está viva. Así, una caída de la base de datos no retira todas las instancias del reparto y la aplicación puede seguir mostrando el catálogo desde la caché.

## Mejoras respecto a la Práctica 1

- Las imágenes ya no se guardan en MySQL ni se cargan desde el disco con `LOAD_FILE`: están en un almacenamiento de objetos y la base de datos solo guarda su URL. MySQL deja de montar una carpeta del equipo en lectura y escritura.
- La aplicación valida el contenido real de las imágenes que se suben, no solo el tipo que declara el navegador.
- La aplicación se puede escalar a varias instancias, y la web muestra cuál ha respondido.
- Las credenciales del almacenamiento se generan al azar, y la aplicación usa una identidad con permisos únicamente sobre su bucket.
- Las contraseñas son variables sensibles que no se guardan en el repositorio.
- Los paneles de administración (Grafana, Alertmanager, Mailpit) y la API S3 solo escuchan en `127.0.0.1`.
- Los contenedores de monitorización tienen límite de memoria y las redes de métricas y logs no tienen salida a Internet.

## Seguridad y limitaciones

- **Estado de Terraform y contraseñas.** El estado (`terraform.tfstate`) y el plan (`tfplan`) guardan las contraseñas en texto plano. Están en `.gitignore` y no deben subirse. En un entorno real el estado se guardaría en un servicio remoto y cifrado.
- **Acceso al host.** Alloy y cAdvisor leen los sockets de Docker y de containerd, y cAdvisor monta el sistema de archivos del equipo en solo lectura. Estos accesos equivalen a un control amplio sobre el equipo, por lo que se aceptan solo por tratarse de una práctica local.
- **Sin HTTPS.** Todo el tráfico va en HTTP. En un despliegue real se añadiría un certificado en el balanceador.
- **Puntos únicos de fallo.** La alta disponibilidad cubre las instancias web. Hay un solo balanceador, una sola base de datos MySQL (sin réplicas) y un solo equipo. Cuando se cambia el código, Terraform recrea todas las instancias web a la vez, con un corte breve (no hay actualización progresiva).
- **Alertas.** Los correos son de prueba y los captura Mailpit.
- **Destrucción de datos.** `terraform destroy` borra también los volúmenes de ese entorno.
- **Entorno probado.** Docker Engine en Linux. En Docker Desktop (Mac o Windows) cAdvisor puede no identificar los contenedores.

## Declaración de uso de inteligencia artificial
- **Herramienta**: Claude (Anthropic).

- **Finalidad del uso**: Consulta de dudas técnicas, aclaración de conceptos relacionados con Terraform, Docker, HAProxy, SeaweedFS, Prometheus, Grafana, Loki y Alertmanager, así como asistencia en la redacción y revisión de la documentación técnica y del código de los diferentes lenguajes utilizados.

- **Partes del trabajo en las que se ha aplicado**: Diseño y código de los módulos de Terraform (balanceador, almacenamiento de archivos, monitorización y alertas), cambios en la aplicación (instancia visible, imágenes en el almacenamiento S3 y endpoint `/healthz`), configuración de Prometheus, Grafana, Loki, Alloy y Alertmanager, resolución de errores durante el despliegue y redacción de este README.md.

La herramienta se ha utilizado como apoyo durante el desarrollo del proyecto. Las decisiones finales sobre la implementación y la integración de las soluciones propuestas corresponden al autor del trabajo.