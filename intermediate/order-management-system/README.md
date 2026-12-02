# Order Management System — v0.4.0

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Pruebas](https://img.shields.io/badge/pruebas-152%20aprobadas-brightgreen)
![Cobertura combinada](https://img.shields.io/badge/cobertura-98.63%25-brightgreen)

El OMS administra usuarios y órdenes comerciales con una API REST autenticada, servicios Python y una CLI local. Conserva el historial de líneas, calcula totales monetarios y aplica las reglas de edición dentro de transacciones verificables.

- Usuarios con email normalizado y único, edición, activación, desactivación y eliminación condicionada al historial.
- Órdenes con líneas históricas, estados, listado paginado, actualización de artículos pendientes y eliminación controlada.
- Cancelación de órdenes propias pendientes o confirmadas con auditoría UTC, conservación de artículos e importes y reenvío idempotente.
- Verificación externa de inventario con agrupación de SKU, concurrencia acotada y resultados parciales.
- Analítica sobre órdenes sintéticas, benchmarks y profiling local.
- Reportes Core por usuario, estado, moneda y producto.
- PostgreSQL con conexión psycopg, SQLite persistente e in-memory para pruebas, y migraciones Alembic en ambos motores.

## Instalación

Python 3.12, Poetry y, para PostgreSQL local, Docker Compose. Entorno verificado con Python 3.12.16, Poetry 2.5.1, SQLAlchemy 2.1.9, Alembic 1.20.1, psycopg 3.3.9 y PostgreSQL 17.6 ARM64.

```bash
cd intermediate/order-management-system
poetry env use python3.12
poetry install
poetry check --lock
```

En macOS Apple Silicon también se puede indicar `/opt/homebrew/bin/python3.12`. La configuración de Poetry crea `.venv` en el proyecto.

### SQLite local

El valor por defecto de `DATABASE_URL` es `sqlite+pysqlite:///./order_management.db`, relativo al directorio de trabajo. Inicializa el esquema mediante Alembic y ejecuta el seed por separado.

```bash
poetry run alembic upgrade head
poetry run alembic current
poetry run alembic history
poetry run alembic check
poetry run oms seed
poetry run oms orders list
```

Una URL `sqlite+pysqlite:///:memory:` identifica una base que vive dentro de un proceso y su engine. Úsala para pruebas rápidas que crean el esquema dentro del mismo proceso.

### PostgreSQL local

La imagen oficial está fijada por versión y digest. Compose crea una red y un volumen propios del proyecto. El host publica solo en 127.0.0.1. Usa `POSTGRES_PORT` para elegir otro puerto y actualiza la URL en consecuencia.

```bash
docker compose -f infrastructure/docker-compose.yml up -d --wait
docker compose -f infrastructure/docker-compose.yml ps
export DATABASE_URL='postgresql+psycopg://oms_user:oms_local_password@127.0.0.1:15432/order_management'
poetry run alembic upgrade head
poetry run alembic current
poetry run alembic check
poetry run python scripts/seed_data.py
poetry run oms reports orders-by-status
docker compose -f infrastructure/docker-compose.yml stop
```

Los valores de [.env.example](.env.example) son ficticios. La aplicación lee variables del proceso y no carga archivos dotenv automáticamente. Si usas Compose con un env-file, exporta las variables requeridas también al proceso del OMS. `DB_ECHO` admite `true` o `false`, con parámetros SQL ocultos. Los límites `DB_POOL_SIZE` y `DB_MAX_OVERFLOW` se aplican a PostgreSQL. `LOG_LEVEL` admite DEBUG, INFO, WARNING y ERROR. Para alternar entre motores, ajusta o elimina `DATABASE_URL` antes de ejecutar Alembic o la CLI.

## API REST

Desde el directorio del OMS, usa la misma `DATABASE_URL` para la migración y el servidor.

```bash
poetry run alembic upgrade head
export JWT_SECRET_KEY="$(poetry run python -c 'import secrets; print(secrets.token_urlsafe(48))')"
poetry run python -m order_management.api
```

La API escucha en `127.0.0.1:8000` por defecto. Swagger UI está en `/docs`, ReDoc en `/redoc` y el esquema en `/openapi.json`. Para probarla, registra una cuenta en `POST /api/v1/auth/register` y usa **Authorize** en Swagger con el email como `username`. El login devuelve un token de acceso que se envía como `Authorization: Bearer <token>`.

El arranque requiere `JWT_SECRET_KEY`. Configura `APP_HOST`, `APP_PORT` y `LOG_LEVEL` para el servidor, y `CORS_ALLOWED_ORIGINS` como una lista JSON de orígenes explícitos. La revisión `090001` conserva usuarios preexistentes con hash nulo. Usa el registro HTTP con un email disponible para crear una cuenta con contraseña.

| Grupo | Rutas |
|---|---|
| Salud | GET `/health`, `/health/live`, `/health/ready` |
| Acceso | POST `/api/v1/auth/register` y `/api/v1/auth/login` |
| Perfil | GET y PATCH `/api/v1/users/me` |
| Órdenes | GET y POST `/api/v1/orders`. GET, PUT y DELETE en `/api/v1/orders/{order_id}`. |
| Artículos | POST en `/api/v1/orders/{order_id}/items`. PATCH y DELETE en `/api/v1/orders/{order_id}/items/{item_id}`. |
| Cancelación | POST `/api/v1/orders/{order_id}/cancel` |
| Inventario | GET `/api/v1/orders/{order_id}/inventory` |

Con una orden propia y un token de acceso, envía un motivo de 5 a 500 caracteres después de recortar espacios exteriores.

```bash
curl -fsS "http://127.0.0.1:8000/api/v1/orders/$order_id/cancel" \
  -H "Authorization: Bearer $token" \
  -H 'Content-Type: application/json' \
  -d '{"reason":"Customer no longer requires the order"}'
```

La respuesta 200 conserva los artículos e importes y devuelve `cancelled_at`, `cancellation_reason` y `cancelled_by_user_id`. Reenviar el mismo motivo normalizado devuelve la auditoría original. Un motivo diferente o una orden fuera de los estados permitidos devuelven 409. La cancelación conserva el historial y bloquea las mutaciones posteriores. El DELETE de órdenes pendientes sigue disponible.

[Laboratorio de cancelación](docs/modules/module-10-testing-and-tdd/README.md) · [Colección HTTP](docs/http/oms-api.http) · [Ejemplos de autenticación y CRUD](docs/modules/module-09-fastapi/README.md)

## Inventario y rendimiento

Desde el directorio del OMS, inicia el perfil de inventario y registra los fixtures.

```bash
docker compose -f infrastructure/docker-compose.yml --profile inventory up -d --no-deps smocker
poetry run python scripts/register_inventory_mocks.py

curl -fsS "http://127.0.0.1:8000/api/v1/orders/$order_id/inventory" \
  -H "Authorization: Bearer $token"
OMS_ACCESS_TOKEN="$token" poetry run oms inventory check --order-id "$order_id"
```

La consulta agrupa SKU repetidos y compara la cantidad acumulada con la disponibilidad neta. Los fallos parciales devuelven 200 con `verification_complete=false`. Si todos los ítems tienen fallos técnicos se devuelve 503, o 504 cuando el deadline dejó el lote sin resultados útiles. El endpoint conserva el estado, los importes y los artículos de la orden. Variables de entorno como `INVENTORY_PROVIDER_BASE_URL`, `INVENTORY_MAX_CONCURRENCY` y `INVENTORY_TOTAL_TIMEOUT_SECONDS` tienen precedencia sobre los defaults de la API. Para las pruebas se puede inyectar una configuración explícita.

```bash
poetry run oms concurrency demo
poetry run oms concurrency fetch --strategy async --products 10 --concurrency 5
poetry run oms benchmark io --products 25 --concurrency 5 --repetitions 3
poetry run oms benchmark cpu --size medium --workers 2 --repetitions 3
poetry run oms benchmark micro
poetry run oms profile analytics --size medium --sort cumulative
poetry run pytest -m concurrency -W error
poetry run pytest -m multiprocessing -W error
```

Para los benchmarks I/O, HTTPX contacta un servidor loopback efímero con latencia controlada. Para CPU, el mismo conjunto sintético se evalúa en tres estrategias. Los resultados quedan en `artifacts/performance/`. GitHub Actions corre las verificaciones pequeñas y permite activar mediciones adicionales desde `workflow_dispatch`.

[Guía Smocker](docs/modules/module-11-concurrency-and-performance/SMOCKER.md) · [Mediciones](docs/modules/module-11-concurrency-and-performance/BENCHMARKS.md) · [Profiling](docs/modules/module-11-concurrency-and-performance/PROFILING.md)

## CLI

```bash
poetry run oms --help
poetry run oms users create --email demo@example.com --first-name Demo --last-name User
poetry run oms users list --active --limit 10
poetry run oms users get USER_ID
poetry run oms orders create --user-id USER_ID --items-file data/items.json
poetry run oms orders list --status pending
poetry run oms orders get ORDER_ID
poetry run oms orders advance ORDER_ID confirmed
poetry run oms reports top-products
poetry run python -m order_management reports totals-by-currency
```

Sustituye los marcadores por los UUID devueltos en stdout. El [JSON de ejemplo](data/items.json) genera una orden de tres unidades por **250,00 MXN**. `users` también admite `update`, `activate`, `deactivate` y `delete`. `orders` admite `delete` para pendientes y `list --user-id UUID`. Los servicios Python también ofrecen edición de artículos. Los reportes de ventas cuentan órdenes completadas y separan sus monedas.

| Salida | Significado |
|---:|---|
| 0 | Operación completada |
| 2 | Argumentos, configuración o datos de negocio rechazados |
| 3 | Entidad no encontrada |
| 4 | Fallo de persistencia |
| 130 | Interrupción |

El seed añade dos usuarios y tres órdenes ficticias con importes y estados diferentes. Una segunda ejecución sobre los mismos datos devuelve cero inserciones. Usa los números de orden `OMS-DEMO-001` a `003` y omite los ya existentes. Las consultas operativas y mensajes de error quedan separados de la salida JSON. Los logs omiten credenciales, direcciones de email y parámetros SQL.

## Modelo y estructura

`users` tiene uno a muchos con `orders`. Cada orden tiene uno a muchos con `order_items`. La FK de órdenes restringe el borrado de usuario. La FK de artículos elimina huérfanos al borrar la orden. Los precios usan `NUMERIC(12,2)` y se validan con Decimal y ROUND_HALF_UP. Los importes de orden son derivados. [Diagrama ER, arquitectura y sesiones](docs/ARCHITECTURE.md)

```text
order-management-system/
├── src/order_management/
│   ├── config.py, database.py, models.py, validation.py
│   ├── repositories.py, services.py, queries.py, seed.py
│   ├── exceptions.py, main.py, __main__.py, __init__.py
│   ├── api_settings.py, auth_service.py
│   ├── api/, schemas/, security/, inventory/
│   └── analytics.py, performance.py, performance_cli.py, performance_provider.py
├── alembic/                  # revisiones 080001, 090001 y 100001
├── infrastructure/           # Compose de PostgreSQL
├── scripts/                  # seed de demostración
├── data/                     # argumentos JSON ficticios
├── tests/                    # CLI, servicios, migraciones y HTTP
├── docs/                     # arquitectura, evidencia y roadmap
└── alembic.ini, pyproject.toml, poetry.lock, poetry.toml
```

## Pruebas, calidad y migraciones

```bash
poetry run pytest -m 'not postgresql and not smocker' -W error
poetry run pytest -m e2e -W error
poetry run pytest -m unit -W error
HYPOTHESIS_PROFILE=ci poetry run pytest -m property -W error
poetry run isort --check-only src tests scripts alembic
poetry run black --check src tests scripts alembic
poetry run ruff check src tests scripts alembic
poetry run mypy src tests scripts alembic
poetry run pyright src tests scripts alembic
```

Para probar PostgreSQL crea una base separada cuyo nombre termine en `_test`. El fixture genera un esquema exclusivo y elimina al final solo ese esquema de prueba.

```bash
docker compose -f infrastructure/docker-compose.yml up -d --wait
docker compose -f infrastructure/docker-compose.yml exec -T postgres \
  createdb -U oms_user order_management_test
export OMS_TEST_DATABASE_URL='postgresql+psycopg://oms_user:oms_local_password@127.0.0.1:15432/order_management_test'
export OMS_TEST_SMOCKER_URL=http://127.0.0.1:18090
REQUIRE_POSTGRESQL=1 REQUIRE_SMOCKER=1 poetry run pytest --cov=order_management --cov-branch \
  --cov-report=term-missing --cov-report=html --cov-report=xml --cov-report=json \
  --junitxml=junit.xml -W error
```

La suite completa registró **152 aprobadas** y **98,63 %** de cobertura combinada frente al umbral de 95 %. Las fixtures aíslan bases y clientes y cierran sus recursos. Hypothesis genera entradas de dominio con perfiles dev y CI. Alembic verificó upgrade, downgrade y ausencia de drift en SQLite y PostgreSQL. El downgrade de `100001` retira la auditoría y conserva órdenes y artículos. Ejecuta downgrade en una base desechable. [Fixtures, markers y selección de pruebas](docs/modules/module-10-testing-and-tdd/TEST_STRATEGY.md)

Los hooks de pre-commit en la raíz ejecutan isort, Black, Ruff y mypy dentro del proyecto cuando cambian archivos relevantes del OMS. Desde la raíz puedes validar con `intermediate/order-management-system/.venv/bin/pre-commit run --files intermediate/order-management-system/pyproject.toml`. El [workflow acumulativo](../../.github/workflows/intermediate-oms-ci.yml) ejecuta HTTP con SQLite y PostgreSQL, exige las pruebas PostgreSQL y Smocker y publica cobertura HTML, XML, JSON y resultados JUnit. Sus comandos se validaron localmente.

## Límites y resolución de problemas

- Si la CLI informa un error de persistencia en una base recién creada, confirma `DATABASE_URL` y aplica `alembic upgrade head`.
- Si PostgreSQL no conecta, comprueba la salud del contenedor, el puerto y el nombre de la base. Las pruebas exigen una URL de test distinta de la de desarrollo.
- SQLite usa afinidad numérica y no replica la precisión de PostgreSQL en agregaciones grandes. PostgreSQL es la referencia de exactitud de persistencia.
- Las órdenes son de una sola moneda y no aplican impuestos, descuentos ni pagos.

[Módulo 11 · README académico](docs/modules/module-11-concurrency-and-performance/README.md) · [Módulo 10 · README académico](docs/modules/module-10-testing-and-tdd/README.md) · [Módulo 09 · README académico](docs/modules/module-09-fastapi/README.md) · [Módulo 08 · README académico](docs/modules/module-08-data-access-and-orm/README.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](docs/CHANGELOG.md) · [ADR de persistencia](docs/adr/0001-select-sqlalchemy.md)
