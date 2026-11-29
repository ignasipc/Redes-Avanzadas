import json
import os
import socket
import uuid
from decimal import Decimal, InvalidOperation

import boto3
import mysql.connector
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from flask import Flask, jsonify, render_template, request
from mysql.connector import Error as MySQLError
from redis import Redis
from redis.exceptions import RedisError

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 MiB por imagen

APP_ENV = os.getenv('APP_ENV', 'dev').strip().lower()
# Nombre de esta instancia: lo define Terraform y se muestra en la web para ver cuál ha respondido.
INSTANCE_NAME = os.getenv('INSTANCE_NAME') or socket.gethostname()
CACHE_ENABLED = os.getenv('CACHE_ENABLED', 'false').strip().lower() in {'1', 'true', 'yes', 'on'}
CATALOG_CACHE_KEY = 'aquarium:catalog:v1'
CACHE_TTL = int(os.getenv('CACHE_TTL_SECONDS', '0'))  # 0 = sin caducidad
IMAGE_EXTENSIONS = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
# Debe coincidir con el tipo INT UNSIGNED de la columna fish.stock en MySQL.
MAX_STOCK = 4_294_967_295

# Las imágenes viven en el almacenamiento de archivos (S3) y MySQL solo guarda su URL.
# El balanceador sirve IMAGES_URL_PREFIX/<clave> desde el bucket.
IMAGES_URL_PREFIX = os.getenv('IMAGES_URL_PREFIX', '/images').rstrip('/')
S3_BUCKET = os.getenv('S3_BUCKET', '')
UPLOADS_PREFIX = 'uploads/'  # imágenes subidas desde la web; las de ejemplo están en seed/
_s3_client = None


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('MYSQL_HOST', 'db'),
        port=int(os.getenv('MYSQL_PORT', '3306')),
        user=os.environ['MYSQL_USER'],
        password=os.environ['MYSQL_PASSWORD'],
        database=os.environ['MYSQL_DATABASE'],
        connection_timeout=3,
    )


def get_cache():
    if not CACHE_ENABLED:
        return None
    return Redis(
        host=os.getenv('REDIS_HOST', 'cache'),
        port=int(os.getenv('REDIS_PORT', '6379')),
        socket_connect_timeout=1,
        socket_timeout=1,
        decode_responses=False,
    )


def get_s3():
    """Cliente del almacenamiento S3 (se crea una vez por proceso)."""
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client(
            's3',
            endpoint_url=os.environ['S3_ENDPOINT'],
            aws_access_key_id=os.environ['S3_ACCESS_KEY'],
            aws_secret_access_key=os.environ['S3_SECRET_KEY'],
            region_name='us-east-1',
            config=Config(
                s3={'addressing_style': 'path'},
                connect_timeout=3,
                read_timeout=10,
                retries={'max_attempts': 2},
            ),
        )
    return _s3_client


def image_matches_type(data, mime_type):
    """Comprueba la firma del archivo: no basta con fiarse del Content-Type que envía el cliente."""
    if mime_type == 'image/jpeg':
        return data.startswith(b'\xff\xd8\xff')
    if mime_type == 'image/png':
        return data.startswith(b'\x89PNG\r\n\x1a\n')
    if mime_type == 'image/webp':
        return data[:4] == b'RIFF' and data[8:12] == b'WEBP'
    return False


def delete_uploaded_image(image_url):
    """Borra del almacenamiento una imagen subida desde la web.

    Las imágenes de ejemplo (seed/) las comparte la base de datos inicial y no se tocan.
    """
    prefix = f'{IMAGES_URL_PREFIX}/{UPLOADS_PREFIX}'
    if not image_url or not image_url.startswith(prefix):
        return
    try:
        get_s3().delete_object(Bucket=S3_BUCKET, Key=image_url[len(IMAGES_URL_PREFIX) + 1:])
    except (BotoCoreError, ClientError, KeyError):
        app.logger.warning('No se ha podido borrar la imagen del almacenamiento', exc_info=True)


def cache_set(key, value, ex=None):
    if not CACHE_ENABLED:
        return False
    client = None
    try:
        client = get_cache()
        client.set(key, value, ex=(ex or CACHE_TTL) or None)
        return True
    except RedisError:
        app.logger.warning('No se ha podido actualizar la caché Redis', exc_info=True)
        return False
    finally:
        if client:
            client.close()


def cache_get(key):
    if not CACHE_ENABLED:
        return None
    client = None
    try:
        client = get_cache()
        return client.get(key)
    except RedisError:
        app.logger.warning('No se ha podido leer la caché Redis', exc_info=True)
        return None
    finally:
        if client:
            client.close()


def ensure_image_columns(connection):
    """Migración automática: añade fish.image_url si la base de datos es anterior al almacenamiento S3."""
    cursor = connection.cursor()
    try:
        cursor.execute('''
            SELECT COLUMN_NAME FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'fish'
              AND COLUMN_NAME = 'image_url'
        ''')
        if not cursor.fetchall():
            cursor.execute('ALTER TABLE fish ADD COLUMN image_url VARCHAR(500) NULL')
        connection.commit()
    finally:
        cursor.close()


def serialize_fish(row):
    fish = dict(row)
    fish['id'] = int(fish['id'])
    fish['price'] = float(fish['price'])
    fish['stock'] = int(fish['stock'])
    return fish


def cache_catalog(fish_list):
    if CACHE_ENABLED:
        cache_set(CATALOG_CACHE_KEY, json.dumps(fish_list, ensure_ascii=False).encode('utf-8'))


def get_all_fish(connection=None):
    owns_connection = connection is None
    connection = connection or get_db_connection()
    cursor = None
    try:
        ensure_image_columns(connection)
        cursor = connection.cursor(dictionary=True)
        cursor.execute('''SELECT id, name, species, water_type, temperature, price, stock,
                                 description, image_url
                          FROM fish ORDER BY name ASC, id ASC''')
        rows = [serialize_fish(row) for row in cursor.fetchall()]
        cache_catalog(rows)
        return rows
    finally:
        if cursor:
            cursor.close()
        if owns_connection:
            connection.close()


def get_fish_by_id(connection, fish_id):
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT id, name, species, water_type, temperature, price, stock,
                                 description, image_url
                          FROM fish WHERE id = %s''', (fish_id,))
        row = cursor.fetchone()
        return serialize_fish(row) if row else None
    finally:
        cursor.close()


def error_response(message, status_code):
    return jsonify(error=message), status_code


def cached_catalog():
    raw = cache_get(CATALOG_CACHE_KEY)
    if not raw:
        return None
    try:
        return json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        app.logger.warning('La caché del catálogo no tiene un formato válido')
        return None


@app.get('/')
def index():
    offline_mode = False
    catalog_error = None
    try:
        fish_list = get_all_fish()
    except (MySQLError, KeyError, ValueError):
        app.logger.warning('MySQL no está disponible; se intentará usar la caché', exc_info=True)
        fish_list = cached_catalog() if CACHE_ENABLED else None
        if fish_list is not None:
            offline_mode = True
            catalog_error = ('MySQL está caído. Mostrando datos en caché (nombre, stock e imágenes). '
                             'Modo de solo lectura: los cambios están deshabilitados y no se guardarían.')
        else:
            fish_list = []
            offline_mode = True
            catalog_error = ('MySQL no está disponible y todavía no hay un catálogo en caché. '
                             'No se pueden consultar ni modificar los datos.')
    return render_template('index.html', fish_list=fish_list, environment=APP_ENV,
                           instance=INSTANCE_NAME, catalog_error=catalog_error,
                           offline_mode=offline_mode)


@app.get('/healthz')
def healthz():
    """Comprobación de vida para el balanceador: no depende de MySQL ni de Redis."""
    return jsonify(status='ok', instance=INSTANCE_NAME)


@app.get('/status')
def status():
    database_status = 'disconnected'
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        try:
            cursor.execute('SELECT 1')
            cursor.fetchone()
            database_status = 'connected'
        finally:
            cursor.close()
            connection.close()
    except (MySQLError, KeyError, ValueError):
        pass

    cache_status = 'not_enabled'
    cache_available = False
    if CACHE_ENABLED:
        client = None
        try:
            client = get_cache()
            client.ping()
            cache_status = 'connected'
            cache_available = True
        except (RedisError, ValueError):
            cache_status = 'disconnected'
        finally:
            if client:
                client.close()

    # Si MySQL y Redis están disponibles pero Redis no tiene el catálogo (por ejemplo, tras
    # reiniciarse), se vuelve a guardar para poder mostrarlo si MySQL cae.
    if cache_available and database_status == 'connected' and cache_get(CATALOG_CACHE_KEY) is None:
        try:
            get_all_fish()
        except (MySQLError, KeyError, ValueError):
            app.logger.warning('No se ha podido repoblar la caché del catálogo', exc_info=True)

    read_only = database_status != 'connected'
    offline_cache_available = bool(read_only and cache_available and cache_get(CATALOG_CACHE_KEY))
    healthy = database_status == 'connected' and (not CACHE_ENABLED or cache_status == 'connected')
    return jsonify(status='healthy' if healthy else 'unhealthy', database=database_status,
                   cache=cache_status, read_only=read_only,
                   offline_cache_available=offline_cache_available), (200 if healthy else 503)


@app.post('/api/fish')
def create_fish():
    # Acepta JSON (clientes antiguos) y multipart/form-data (con imagen).
    payload = request.form if request.form else request.get_json(silent=True)
    if not hasattr(payload, 'get'):
        return error_response('Se esperaban los datos del pez.', 400)

    name = str(payload.get('name', '')).strip()
    species = str(payload.get('species', '')).strip()
    water_type = str(payload.get('water_type', '')).strip().lower()
    temperature = str(payload.get('temperature', '')).strip().lower()
    description = str(payload.get('description', '')).strip()
    if not name or len(name) > 100:
        return error_response('El nombre es obligatorio y no puede superar los 100 caracteres.', 400)
    if not species or len(species) > 150:
        return error_response('La especie es obligatoria y no puede superar los 150 caracteres.', 400)
    if water_type not in {'dulce', 'salada'}:
        return error_response("El tipo de agua debe ser 'dulce' o 'salada'.", 400)
    if temperature not in {'fria', 'calida'}:
        return error_response("La temperatura debe ser 'fria' o 'calida'.", 400)
    if len(description) > 500:
        return error_response('La descripción no puede superar los 500 caracteres.', 400)
    try:
        price = Decimal(str(payload.get('price', '')))
        if not price.is_finite() or price < 0 or price > Decimal('99999999.99'):
            raise InvalidOperation
        price = price.quantize(Decimal('0.01'))
        raw_stock = payload.get('stock')
        if isinstance(raw_stock, bool) or str(raw_stock).strip() == '':
            raise ValueError
        stock = int(raw_stock)
        if str(stock) != str(raw_stock).strip() or stock < 0 or stock > MAX_STOCK:
            raise ValueError
    except (InvalidOperation, ValueError, TypeError):
        return error_response('El precio o el stock no tienen un formato válido.', 400)

    image_type = None
    image_data = None
    image = request.files.get('image') if request.files else None
    if image and image.filename:
        image_type = image.mimetype.lower()
        if image_type not in IMAGE_EXTENSIONS:
            return error_response('La imagen debe ser JPG, PNG o WebP.', 400)
        image_data = image.read()
        if not image_data:
            return error_response('El archivo de imagen está vacío.', 400)
        if len(image_data) > MAX_IMAGE_BYTES:
            return error_response('La imagen no puede superar los 5 MB.', 413)
        if not image_matches_type(image_data, image_type):
            return error_response('El contenido del archivo no corresponde a una imagen JPG, PNG o WebP.', 400)

    # La imagen se sube al almacenamiento de archivos y en MySQL solo queda su URL.
    image_url = None
    if image_data:
        key = f'{UPLOADS_PREFIX}{uuid.uuid4().hex}.{IMAGE_EXTENSIONS[image_type]}'
        try:
            get_s3().put_object(Bucket=S3_BUCKET, Key=key, Body=image_data, ContentType=image_type)
        except (BotoCoreError, ClientError, KeyError):
            app.logger.exception('No se ha podido subir la imagen al almacenamiento de archivos')
            return error_response('No se ha podido guardar la imagen en el almacenamiento de archivos.', 503)
        image_url = f'{IMAGES_URL_PREFIX}/{key}'

    connection = None
    cursor = None
    committed = False
    try:
        connection = get_db_connection()
        ensure_image_columns(connection)
        cursor = connection.cursor()
        cursor.execute('''INSERT INTO fish
            (name, species, water_type, temperature, price, stock, description, image_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)''',
            (name, species, water_type, temperature, price, stock, description or None, image_url))
        fish_id = cursor.lastrowid
        connection.commit()
        committed = True
        fish = get_fish_by_id(connection, fish_id)
        get_all_fish(connection)  # refresca el catálogo guardado en Redis
        return jsonify(fish=fish), 201
    except MySQLError:
        if connection is not None and connection.is_connected():
            connection.rollback()
        if not committed:
            delete_uploaded_image(image_url)  # no dejar en el almacenamiento una imagen sin ficha
        app.logger.exception('No se ha podido guardar el pez en MySQL')
        return error_response('No se ha podido guardar el pez en la base de datos.', 503)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@app.patch('/api/fish/<int:fish_id>/stock')
def update_stock(fish_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or payload.get('delta') not in (-1, 1):
        return error_response('El cambio de stock debe ser +1 o -1.', 400)
    delta = int(payload['delta'])
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        if delta == 1:
            # La condición se evalúa dentro del UPDATE: evita el desbordamiento
            # de INT UNSIGNED incluso si llegan dos incrementos simultáneos.
            cursor.execute(
                'UPDATE fish SET stock = stock + 1 WHERE id = %s AND stock < %s',
                (fish_id, MAX_STOCK),
            )
        else:
            cursor.execute(
                'UPDATE fish SET stock = stock - 1 WHERE id = %s AND stock > 0',
                (fish_id,),
            )

        if cursor.rowcount != 1:
            connection.rollback()
            cursor.execute('SELECT stock FROM fish WHERE id = %s', (fish_id,))
            row = cursor.fetchone()
            if row is None:
                return error_response('No se ha encontrado ese pez en el catálogo.', 404)
            current_stock = int(row[0])
            if delta == 1 and current_stock >= MAX_STOCK:
                return error_response(
                    f'El stock ha alcanzado el máximo permitido ({MAX_STOCK} unidades).',
                    409,
                )
            if delta == -1 and current_stock <= 0:
                return error_response('El stock ya es cero; no se puede reducir más.', 409)
            return error_response('No se ha podido modificar el stock por un conflicto con su valor actual.', 409)
        connection.commit()
        fish = get_fish_by_id(connection, fish_id)
        get_all_fish(connection)  # refresca el snapshot del catálogo en Redis
        return jsonify(fish=fish)
    except MySQLError:
        if connection is not None and connection.is_connected():
            connection.rollback()
        app.logger.exception('No se ha podido actualizar el stock en MySQL')
        return error_response('MySQL no está disponible. El cambio no se ha guardado.', 503)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@app.delete('/api/fish/<int:fish_id>')
def delete_fish(fish_id):
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        ensure_image_columns(connection)
        cursor = connection.cursor()
        cursor.execute('SELECT image_url FROM fish WHERE id = %s', (fish_id,))
        found = cursor.fetchall()
        if not found:
            return error_response('No se ha encontrado ese pez en el catálogo.', 404)
        image_url = found[0][0]

        cursor.execute('DELETE FROM fish WHERE id = %s', (fish_id,))
        connection.commit()
        delete_uploaded_image(image_url)
        get_all_fish(connection)  # refresca el catálogo guardado en Redis
        return jsonify(ok=True, id=fish_id)
    except MySQLError:
        if connection is not None and connection.is_connected():
            connection.rollback()
        app.logger.exception('No se ha podido eliminar el pez de MySQL')
        return error_response('MySQL no está disponible. El cambio no se ha guardado.', 503)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@app.errorhandler(413)
def request_too_large(_error):
    return error_response('La petición supera el límite de 5 MB.', 413)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=(APP_ENV == 'dev'))
