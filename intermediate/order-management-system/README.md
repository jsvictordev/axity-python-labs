# Order Management System — v0.1.0

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Pruebas](https://img.shields.io/badge/pruebas-50%20aprobadas-brightgreen)
![Cobertura combinada](https://img.shields.io/badge/cobertura-98.97%25-brightgreen)

El OMS administra usuarios y órdenes comerciales. Su primera etapa conserva el historial de las líneas, aplica reglas de edición y calcula totales monetarios con transacciones verificables. El Módulo 08 expone servicios Python y una CLI local. Los siguientes módulos ampliarán este mismo proyecto.

- Usuarios con email normalizado y único, edición, activación, desactivación y eliminación condicionada al historial.
- Órdenes con líneas históricas, estados, listado paginado, actualización de artículos pendientes y eliminación controlada.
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
│   └── exceptions.py, main.py, __main__.py, __init__.py
├── alembic/                  # entorno y revisión 080001
├── infrastructure/           # Compose de PostgreSQL
├── scripts/                  # seed de demostración
├── data/                     # argumentos JSON ficticios
├── tests/                    # SQLite, PostgreSQL, CLI y validadores
├── docs/                     # arquitectura, evidencia y roadmap
└── alembic.ini, pyproject.toml, poetry.lock, poetry.toml
```

## Pruebas, calidad y migraciones

```bash
poetry run pytest -m 'not postgresql' -W error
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
REQUIRE_POSTGRESQL=1 poetry run pytest --cov=order_management --cov-branch \
  --cov-report=term-missing --cov-report=html --cov-report=xml \
  --junitxml=junit.xml -W error
```

La suite completa registró **50 aprobadas, cero fallos, cero omitidas y cero advertencias**, con **98,97 %** de cobertura combinada frente al umbral de 95 %. La suite seleccionada de SQLite aprobó 49 pruebas. La revisión inicial `080001` pasó el ciclo upgrade → downgrade → upgrade y `alembic check` en ambos motores. Ejecuta downgrade únicamente en una base desechable.

Los hooks de pre-commit en la raíz ejecutan isort, Black, Ruff y mypy dentro del proyecto cuando cambian archivos relevantes del OMS. Desde la raíz puedes validar con `intermediate/order-management-system/.venv/bin/pre-commit run --files intermediate/order-management-system/pyproject.toml`. El [workflow acumulativo](../../.github/workflows/intermediate-oms-ci.yml) ejecuta SQLite y PostgreSQL obligatorio, los gates de calidad y publica HTML, XML y JUnit. Sus comandos se validaron localmente. La primera ejecución remota queda pendiente.

## Límites y resolución de problemas

- Si la CLI informa un error de persistencia en una base recién creada, confirma `DATABASE_URL` y aplica `alembic upgrade head`.
- Si PostgreSQL no conecta, comprueba la salud del contenedor, el puerto y el nombre de la base. Las pruebas exigen una URL de test distinta de la de desarrollo.
- SQLite usa afinidad numérica y no replica la precisión de PostgreSQL en agregaciones grandes. PostgreSQL es la referencia de exactitud de persistencia.
- Las órdenes son de una sola moneda y no aplican impuestos, descuentos, pagos ni cancelación en esta versión. Las credenciales de usuario quedan para la migración del Módulo 09.

[Módulo 08 · README académico](docs/modules/module-08-data-access-and-orm/README.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](docs/CHANGELOG.md) · [ADR de persistencia](docs/adr/0001-select-sqlalchemy.md)
