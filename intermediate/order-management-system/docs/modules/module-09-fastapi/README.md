# Módulo 09 — APIs web con FastAPI

El OMS **0.2.0** incorpora el contrato HTTP **v1**. La versión del paquete identifica la entrega del proyecto. La versión del contrato identifica la interfaz pública bajo `/api/v1`.

## Laboratorio

Desde `intermediate/order-management-system`, instala las dependencias, aplica la migración y arranca el servidor.

```bash
poetry install
export DATABASE_URL='sqlite+pysqlite:///./order_management.db'
poetry run alembic upgrade head
poetry run alembic current
export JWT_SECRET_KEY="$(poetry run python -c 'import secrets; print(secrets.token_urlsafe(48))')"
poetry run python -m order_management.api
```

Usa `http://127.0.0.1:8000/docs` para enviar solicitudes desde Swagger UI, `/redoc` para leer el contrato y `/openapi.json` para obtener el esquema. En Swagger, registra una cuenta y presiona **Authorize**. El campo `username` recibe el email registrado. Para PostgreSQL, usa la URL de Compose antes de ejecutar Alembic y la API. [Instalación y PostgreSQL](../../../README.md)

Ejecuta la secuencia desde otra terminal con una base temporal o un email disponible. Las credenciales del ejemplo son ficticias.

```bash
base=http://127.0.0.1:8000
curl -fsS "$base/health/ready"
curl -fsS "$base/api/v1/auth/register" \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","first_name":"Demo","last_name":"User","password":"demo password phrase"}'
token="$(curl -fsS "$base/api/v1/auth/login" \
  --data-urlencode 'username=demo@example.com' \
  --data-urlencode 'password=demo password phrase' |
  python3 -c 'import json, sys; print(json.load(sys.stdin)["access_token"])')"
curl -fsS "$base/api/v1/users/me" -H "Authorization: Bearer $token"
curl -fsSi "$base/api/v1/orders" -H "Authorization: Bearer $token" \
  -H 'Content-Type: application/json' \
  -d '{"currency":"MXN","items":[{"product_id":"PROD-001","product_name":"Keyboard","quantity":2,"unit_price":"450.00"}]}'
curl -fsS "$base/api/v1/orders?status=pending&limit=10&offset=0" \
  -H "Authorization: Bearer $token"
```

Usa la ruta devuelta en `Location` para consultar, reemplazar o eliminar la orden. Prueba a consultarla con el token de otra cuenta y verifica el 404. Agrega una segunda línea, actualiza su cantidad con PATCH y elimínala. Intenta eliminar la línea final para observar el error de negocio.

## Contrato HTTP

| Método | Ruta | Resultado |
|---|---|---|
| GET | `/health`, `/health/live` | 200 si el proceso responde |
| GET | `/health/ready` | 200 si la consulta a la columna migrada funciona, 503 si falla |
| POST | `/api/v1/auth/register` | 201 con el perfil público |
| POST | `/api/v1/auth/login` | 200 con el token de acceso |
| GET, PATCH | `/api/v1/users/me` | 200 con el perfil autenticado |
| POST | `/api/v1/orders` | 201 con la orden y `Location` |
| GET | `/api/v1/orders` | 200 con `items`, `limit` y `offset` |
| GET, PUT | `/api/v1/orders/{order_id}` | 200 con la orden |
| DELETE | `/api/v1/orders/{order_id}` | 204 con cuerpo vacío |
| POST | `/api/v1/orders/{order_id}/items` | 201 con la orden actualizada |
| PATCH | `/api/v1/orders/{order_id}/items/{item_id}` | 200 con la orden actualizada |
| DELETE | `/api/v1/orders/{order_id}/items/{item_id}` | 204 con cuerpo vacío |

`PUT` reemplaza moneda y líneas en una transacción. Genera nuevos UUID cuando cambia el contenido de las líneas y conserva los existentes cuando se reenvía la misma orden. `PATCH` modifica los campos enviados y conserva el ID. Los cambios requieren una orden pendiente. Los campos monetarios se serializan como cadenas JSON de `Decimal`, por ejemplo `"900.00"`. `total_units` suma cantidades, y subtotal y total se calculan con los precios normalizados del Módulo 08. Las monedas aceptadas son MXN, USD y EUR.

La capa HTTP comprueba JSON, tipos, campos adicionales, UUID, email, límites y formato. El servicio mantiene las reglas de negocio para todos sus consumidores, como conservar al menos un artículo y editar solo órdenes pendientes. Las restricciones SQL protegen las escrituras, incluida la unicidad de email ante solicitudes concurrentes.

Los errores JSON contienen `code`, `message` y `request_id`. Un 422 agrega `details` con ubicaciones y tipos de validación. Las respuestas de validación omiten los valores de entrada. El 400 indica rechazo de negocio, 401 credenciales o token inválidos, 403 cuenta inactiva, 404 recurso ausente o fuera de la vista del propietario, y 409 email duplicado o conflicto de estado. El 500 se reserva para errores inesperados. El 503 informa fallos de persistencia.

## Sesión, configuración y seguridad

La aplicación se construye con `create_app(settings)`. El lifespan valida el secreto, prepara un engine y lo cierra al terminar. Alembic administra el esquema y el seed se ejecuta desde la CLI. Las dependencias de servicios reciben una fábrica de sesiones. Los servicios mantienen sesión, commit y rollback por operación. La dependencia con `yield` cierra la sesión de readiness. Los endpoints que usan SQLAlchemy síncrono se ejecutan en threads de FastAPI.

En pruebas, `app.dependency_overrides[get_order_service] = replacement` sustituye el servicio para la instancia creada por el fixture. La suite también inyecta configuración y migra una base temporal antes del lifespan. [Arquitectura del OMS](../../ARCHITECTURE.md)

El registro admite contraseñas de 12 a 128 caracteres. Argon2id usa una sal por hash, 64 MiB, tres pasadas y cuatro hilos. La revisión `090001` añade `users.password_hash` como nullable. Las cuentas existentes siguen disponibles para la CLI y servicios y requieren una credencial para iniciar sesión por HTTP. El downgrade retira la columna y sus hashes.

PyJWT firma con HS256. La API valida firma, algoritmo, expiración, emisión, emisor, audiencia y UUID del sujeto. Por defecto los tokens duran 30 minutos. Al resolver el usuario se vuelve a consultar su estado. Una orden ajena devuelve 404 y se verifica el propietario en la consulta de persistencia, incluso dentro del lock de edición. El secreto se lee de `JWT_SECRET_KEY` y se representa como `SecretStr` en la configuración.

CORS permite orígenes HTTP(S) explícitos mediante `CORS_ALLOWED_ORIGINS`. Por ejemplo, exporta `CORS_ALLOWED_ORIGINS='["http://localhost:3000"]'`. Los clientes pueden enviar un UUID en `X-Request-ID`. La API lo valida o genera otro y devuelve el ID en cada respuesta procesada. Los logs registran método, estado, duración e ID. `SWAGGER_ENABLED` y `REDOC_ENABLED` controlan las interfaces de documentación. [Variables de ejemplo](../../../.env.example)

## Evidencia y calidad

| Ejecución | Pruebas | Cobertura combinada |
|---|---:|---:|
| Línea base 0.1.0, revisión `080001`, ejecución SQLite | 49 aprobadas y 1 omitida al faltar la URL PostgreSQL | 98,58 % |
| Línea base 0.1.0, evidencia histórica con PostgreSQL | 50 aprobadas | 98,97 % |
| Módulo 09, revisión `090001`, ejecución completa | 76 aprobadas | 98,78 % |

La línea base pasó isort, Black, Ruff, mypy y Pyright. La ejecución inicial de pytest solo omitió el caso PostgreSQL por configuración y superó el mínimo de cobertura del 95 %. El Módulo 09 pasa los mismos gates y ejecuta pytest con advertencias tratadas como errores.

```bash
poetry run pytest tests/integration -W error
poetry run pytest -m http_socket -W error
poetry run pytest -m 'not postgresql' -W error
```

HTTPX prueba los contratos, validación, autorización y fallos de forma directa mediante ASGI. aiohttp prueba el flujo real de registro, login, creación y eliminación contra Uvicorn en loopback. SQLite usa archivos bajo `tmp_path`. Los tests de PostgreSQL usan un esquema efímero dentro de una base dedicada `*_test`. Los tests de migración verifican upgrade, downgrade, ausencia de drift y preservación de usuarios de 0.1.0. [Comandos de la suite completa](../../../README.md#pruebas-calidad-y-migraciones)
