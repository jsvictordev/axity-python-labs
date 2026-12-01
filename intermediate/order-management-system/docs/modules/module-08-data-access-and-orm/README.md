# Módulo 08 — Data Access and ORM

## Descripción y línea base

El módulo introduce persistencia relacional para un sistema que necesita conservar datos de usuarios, órdenes e ítems y registrar una venta completa o revertirla. El directorio Intermediate estaba disponible y el proyecto OMS se inicia en **0.1.0**. Su objetivo es aprender modelado relacional, SQLAlchemy 2 Core y ORM, consultas, migraciones y fronteras de transacción en Python.

El laboratorio implementa PostgreSQL y SQLite, tres entidades, repositorios, servicios, seed, CLI y pruebas. El temario también introduce sqlite3 directo, drivers SQL Server y MongoDB. Esos ejercicios prácticos quedan programados después del Módulo 15. [Proyecto y ejecución](../../../README.md) · [Roadmap](../../ROADMAP.md)

## Fundamentos relacionales y motores

Una PK identifica cada fila. Una FK protege la referencia entre tablas. Las restricciones únicas protegen identidad comercial como email y número de orden. Los checks aplican límites a una fila y los índices dan al motor opciones para localizar y ordenar resultados. Los índices compuestos de órdenes cubren el filtro por usuario o estado y el orden temporal del listado, con ID para desempatar.

El modelo usa SQLite, por medio de `sqlite3` y el dialecto pysqlite, tanto en archivos simples como en pruebas in-memory. PostgreSQL es un servidor relacional con concurrencia y tipos nativos, accedido por psycopg 3. SQL Server también es relacional y ofrece T-SQL. Python puede usar `pyodbc` con un driver ODBC compatible, o un driver alternativo según el entorno. Cada dialecto difiere en SQL, tipos, locking y configuración.

MongoDB organiza documentos BSON en colecciones. Desnormalizar un documento puede favorecer lecturas de un agregado, mientras las relaciones entre tablas del OMS usan restricciones y joins. El driver síncrono habitual es PyMongo. La documentación oficial de Motor indica su deprecación desde mayo de 2026 y correcciones críticas hasta mayo de 2027. La alternativa asíncrona mantenida es `pymongo.AsyncMongoClient`. El OMS conserva su implementación relacional. [SQLite](https://www.sqlite.org/datatype3.html) · [PostgreSQL](https://www.postgresql.org/docs/17/) · [Psycopg](https://www.psycopg.org/psycopg3/docs/) · [ODBC para SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/microsoft-odbc-driver-for-sql-server) · [Motor](https://motor.readthedocs.io/en/stable/) · [Migración a PyMongo Async](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/reference/migration/)

## Core, ORM y SQL directo

Core construye expresiones SQL mediante objetos de tablas y columnas, y ejecuta con `Connection`. Las pruebas demuestran `insert`, `update`, `delete` y `select` sobre tablas, con parámetros enlazados. Los reportes aplican joins, agrupación, `count`, `sum` y orden determinista. El conteo de órdenes por usuario incluye cero con un outer join. Los ingresos, unidades vendidas y ranking de productos solo consideran órdenes completadas. Los importes se agrupan por código de moneda.

El ORM añade clases mapeadas, navegación y seguimiento de cambios. `DeclarativeBase` comparte metadata. `Mapped[T]` describe el tipo del atributo y `mapped_column` configura persistencia. `relationship` y `back_populates` asocian las navegaciones de usuario/órdenes y orden/ítems. Los modelos retienen snapshots de producto sin tabla de catálogo. SQL directo permite usar sintaxis específica, como el PRAGMA de SQLite. Cualquier dato que se use en SQL debe enlazarse por parámetros en lugar de interpolarse.

```python
from sqlalchemy import select
from order_management.database import make_engine, sessions
from order_management.config import load_settings
from order_management.models import Order
from order_management.queries import totals_by_currency

engine = make_engine(load_settings())
try:
    with engine.connect() as connection:
        print(totals_by_currency(connection))
    with sessions(engine)() as session:
        statement = select(Order).order_by(Order.order_number)
        entities = session.scalars(statement).all()
        print([order.order_number for order in entities])
finally:
    engine.dispose()
```

`Result` itera filas `Row`, adecuadas para consultas de varias columnas. `ScalarResult` devuelve un único elemento por fila, como entidades de `select(Order)`. Las escrituras normales pasan por `UserService` y `OrderService` para mantener invariantes y hacer commit una sola vez. [SQLAlchemy Unified Tutorial](https://docs.sqlalchemy.org/en/20/tutorial/)

## Arquitectura, modelo y archivos

```mermaid
flowchart LR
    CLI["CLI"] --> Services["Servicios"]
    Services --> Repos["Repositorios"]
    Repos --> ORM["SQLAlchemy ORM"]
    CLI --> Core["SQLAlchemy Core"]
    Core --> Engine["Engine"]
    ORM --> Engine
    Engine --> SQLite
    Engine --> PostgreSQL
```

```mermaid
erDiagram
    USERS ||--o{ ORDERS : user_id
    ORDERS ||--o{ ORDER_ITEMS : order_id
    USERS {
        uuid id PK
        string email UK
        boolean is_active
    }
    ORDERS {
        uuid id PK
        uuid user_id FK
        string order_number UK
        string status
        string currency
    }
    ORDER_ITEMS {
        uuid id PK
        uuid order_id FK
        string product_id
        int quantity
        decimal unit_price
    }
```

El diagrama completo con nombres, fechas y relaciones está en [ARCHITECTURE](../../ARCHITECTURE.md). El proyecto usa módulos planos por responsabilidad para mantener visible la capa inicial. `models.py` contiene User, Order, OrderItem y OrderStatus. `database.py` expone Base, `UTCDateTime`, `make_engine`, `sessions`, `read_session` y `write_transaction`. `repositories.py` mantiene consultas ORM concretas. `services.py` delimita CRUD y reglas. `queries.py` transforma resultados Core en dataclasses de reporte. `validation.py` construye snapshots desde `ItemInput`. `config.py` valida variables de entorno y `exceptions.py` define errores de capa. `main.py` y `__main__.py` ejecutan la CLI, y `seed.py` junto con `scripts/seed_data.py` cargan ejemplos. `alembic/` conserva el entorno, la plantilla y la revisión inicial.

## Negocio, fechas y dinero

- Al registrar usuarios se recorta el email, se normaliza a minúsculas y se aplica unicidad en la base. Un usuario con órdenes conserva su historial y puede desactivarse o reactivarse.
- Una orden nace pendiente con al menos un artículo y un usuario activo. En pendiente se pueden agregar, editar o quitar líneas, manteniendo al menos una. Solo una pendiente admite eliminación.
- Los estados avanzan de pendiente a confirmada, en procesamiento y completada. El enum reconoce cancelada pero el caso de uso de cancelación se reserva para TDD.
- Cada precio válido es un `Decimal` finito y no negativo dentro de `NUMERIC(12,2)`. Se redondea el precio de entrada con `ROUND_HALF_UP` y se multiplica por la cantidad. El total suma subtotales de una moneda única.
- PostgreSQL calcula NUMERIC con aritmética decimal. SQLite usa afinidad NUMERIC y puede efectuar operaciones intermedias en punto flotante. Las cifras de la suite coinciden en ambos motores para los datos probados. Usa PostgreSQL para verificar precisión de agregaciones grandes.
- El ORM utiliza timestamps con zona horaria. `UTCDateTime` normaliza instantes a UTC al escribir y al leer. La representación de SQLite se interpreta como UTC al volver a adjuntar la zona. PostgreSQL representa el instante mediante timestamptz.

## Relaciones, carga y medición

Lazy loading obtiene una relación al acceder por primera vez, mientras eager loading la prepara durante la consulta del repositorio. `joinedload` carga el usuario en la consulta principal. `selectinload` obtiene líneas en una segunda consulta que selecciona las órdenes de la página. El experimento carga tres órdenes con una línea cada una y cuenta sentencias SELECT mediante eventos de Engine.

| Estrategia medida | SELECT |
|---|---:|
| Lazy de líneas | 4 |
| Repositorio con usuario y líneas anticipados | 2 |

El patrón N+1 hace una consulta inicial y una adicional por cada relación que se recorre. La prueba también accede al usuario desde los objetos devueltos por el repositorio tras el cierre de sesión. En PostgreSQL se bloquea la fila de orden al editar. En SQLite se serializan escritores mediante `BEGIN IMMEDIATE`.

## Sesión, ACID y migraciones

El Engine administra conexiones y pool. PostgreSQL aplica pool pre-ping y límites configurables. La Session controla identidad y cambios ORM durante una operación. Sus transacciones agrupan escrituras. ACID describe atomicidad, consistencia, aislamiento y durabilidad. La política del motor define qué ve una transacción concurrente. PostgreSQL normalmente usa Read Committed y admite niveles más fuertes. SQLite coordina acceso mediante locks y su modo de journal; compartir una conexión in-memory para pruebas no reproduce la concurrencia de PostgreSQL.

`flush` lleva los cambios a la base dentro de la transacción. `commit` confirma la unidad completa. `rollback` descarta incluso las escrituras de un flush exitoso. El escenario probado inserta orden y primer artículo, luego viola una restricción con el segundo. Una sesión nueva ve cero órdenes y cero líneas parciales.

Alembic registra la revisión **080001**. La revisión autogenerada se revisó para emplear tipos SQL portables y un default booleano común. Se comprobaron PK, FK, restricciones, índices y ausencia de drift. Se ejecutó upgrade → downgrade → upgrade en SQLite temporal y en un esquema desechable de una base PostgreSQL de pruebas. [Alembic](https://alembic.sqlalchemy.org/en/latest/)

## Ejecución, calidad y resultados

Desde el directorio del OMS:

```bash
poetry install
poetry run alembic upgrade head
poetry run alembic current
poetry run alembic history
poetry run alembic check
poetry run oms seed
poetry run oms reports totals-by-currency
poetry run pytest -m 'not postgresql' -W error
```

El [README general](../../../README.md) incluye variables, Postgres Compose, CLI completa y comandos de cobertura para la base de prueba. La ejecución seleccionada de SQLite aprobó **49 pruebas**. La completa aprobó **50**, con cero fallos, omitidas o advertencias. La cobertura fue **98,97 % combinada**, con **651 de 656 sentencias** y **115 de 118 ramas**. Las ramas pendientes corresponden a variantes de `None` del tipo UTC y la propagación de errores de integridad de usuario ajenos a unicidad. Quedó también sin ejecutar la conversión del error de redondeo bajo un contexto Decimal externo. Black, isort, Ruff, mypy y Pyright se verificaron localmente.

Si Alembic no encuentra tablas, revisa el directorio y el valor de `DATABASE_URL`. Una prueba PostgreSQL se omite cuando la URL no está configurada en local y falla si `REQUIRE_POSTGRESQL=1`. La URL debe identificar una base distinta y acabar en `_test`. Usa fixtures en vez de datos reales y reserva downgrade para bases desechables.

## Comparaciones con .NET y Java

| Python | .NET | Java |
|---|---|---|
| SQLAlchemy ORM y `DeclarativeBase` | EF Core y entidades configuradas | Hibernate y entidades JPA |
| `Session` | `DbContext` | `EntityManager` |
| Engine y pool | Proveedor y conexiones ADO.NET | `DataSource` |
| `relationship` | Propiedades de navegación | Relaciones JPA |
| `select` ORM | LINQ | JPQL o Criteria API |
| Alembic | EF Core Migrations | Flyway o Liquibase |
| SQLAlchemy Core | ADO.NET o Dapper | JDBC o jOOQ |
| pytest | xUnit | JUnit |
| `Decimal`, `UUID` | `decimal`, `Guid` | `BigDecimal`, `UUID` |

Son correspondencias de responsabilidades. La semántica de seguimiento, carga y transacciones depende de cada herramienta. Por ejemplo, el filtro de SQLAlchemy `select(Order).where(Order.status == OrderStatus.PENDING)` se parece a `db.Orders.Where(o => o.Status == OrderStatus.Pending)` en LINQ o a una consulta JPQL `select o from Order o where o.status = :status`. La conversión exacta de dinero requiere elegir escala y redondeo en los tres lenguajes.

## Glosario y preparación del siguiente módulo

| Término | Significado |
|---|---|
| Dialecto | Adaptación de SQLAlchemy al motor y su driver |
| Fixture | Recurso de prueba con ciclo de vida controlado |
| Snapshot | Datos históricos usados para reproducir términos comerciales |
| N+1 | Una consulta inicial seguida de una por relación o entidad |
| Drift | Diferencia entre el esquema desplegado y el esperado por metadata |
| Idempotencia del seed | Volver a ejecutarlo conserva identificadores y filas ya presentes |

La persistencia, los contratos de negocio y la suite son la base de la futura capa HTTP. El Módulo 09 incorporará autenticación y las credenciales con una migración propia. El [ADR de selección](../../adr/0001-select-sqlalchemy.md), el [changelog](../../CHANGELOG.md) y el [roadmap](../../ROADMAP.md) registran decisiones y pendientes, incluidos los ejercicios aislados.
