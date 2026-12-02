# Arquitectura vigente del OMS

El sistema mantiene usuarios y su historial de ventas. La CLI y la API web reutilizan los servicios concretos. La CLI crea su motor al ejecutar comandos y la API administra el suyo durante el lifespan. La persistencia y la política de negocio se mantienen en capas separadas.

## Arquitectura por capas

```mermaid
flowchart LR
    HTTP["Cliente HTTP"] --> MW["Request ID, logging y CORS"]
    MW --> API["FastAPI v1 y Pydantic"]
    API --> Auth["AuthService y JWT"]
    Auth --> S
    API --> S
    CLI["CLI y JSON"] --> S["UserService y OrderService"]
    CLI --> C["Reportes SQLAlchemy Core"]
    S --> T["Frontera de transacción"]
    T --> R["Repositorios ORM"]
    R --> M["Base declarativa y mapeos"]
    C --> E["Engine y conexiones"]
    M --> E
    E --> PG["PostgreSQL con psycopg"]
    E --> SQ["SQLite con pysqlite"]
    A["Alembic y metadata"] --> E
```

| Componente | Responsabilidad |
|---|---|
| `api/` | Factory ASGI, routers, dependencias, errores y middleware HTTP |
| `api_settings.py` | Configuración Pydantic de la API y validación del secreto |
| `schemas/` | Contratos públicos Pydantic y serialización desde objetos ORM |
| `auth_service.py`, `security/` | Registro, verificación Argon2id y emisión y validación JWT |
| `config.py` | Validar URL, dialecto, logging y parámetros de pool sin conectar |
| `database.py` | Metadata, UTC, Engine, PRAGMA y context managers de sesión |
| `models.py` | Modelos ORM, relaciones, restricciones y propiedades derivadas |
| `validation.py` | Email, textos, paginación, snapshots y precisión |
| `repositories.py` | Persistencia ORM, filtros y carga de relaciones |
| `services.py` | Reglas, locks, límites transaccionales y conflictos esperados |
| `queries.py` | Reportes Core mediante conexiones y expresiones con parámetros |
| `seed.py` | Cargar datos ficticios en una transacción |
| `main.py`, `__main__.py` | Validar argumentos, leer JSON, presentar resultados y cerrar engine |
| `alembic/` | Alinear la base de desarrollo con la revisión declarada |
| `tests/` | Verificar contratos, persistencia, migraciones y coste de relaciones |

## Diagrama relacional

```mermaid
erDiagram
    USERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : owns
    USERS {
        uuid id PK
        string email UK
        string password_hash
        string first_name
        string last_name
        boolean is_active
        datetime created_at
        datetime updated_at
    }
    ORDERS {
        uuid id PK
        uuid user_id FK
        string order_number UK
        string status
        datetime cancelled_at
        string cancellation_reason
        uuid cancelled_by_user_id
        string currency
        datetime created_at
        datetime updated_at
    }
    ORDER_ITEMS {
        uuid id PK
        uuid order_id FK
        string product_id
        string product_name
        int quantity
        decimal unit_price
        datetime created_at
    }
```

El esquema relacional permite una orden con cero líneas desde Core. El servicio exige al menos una al crear y al editar. Las líneas conservan su propia descripción y precio, con moneda heredada de la orden. `CHECK` protege estado, moneda, cantidad y rango de precio. El identificador y el timestamp se generan en SQLAlchemy al insertar filas. La eliminación directa de orden usa `ON DELETE CASCADE`. Quitar una línea en el ORM usa `delete-orphan`. El historial de usuarios está protegido por `ON DELETE RESTRICT` y por la verificación del servicio.

## Creación y commit

```mermaid
sequenceDiagram
    participant CLI
    participant S as OrderService
    participant R as Repositories
    participant DB
    CLI->>S: create(user_id, items)
    S->>R: obtener y bloquear usuario
    R->>DB: consultar usuario
    S->>S: validar usuario activo, moneda y snapshots
    S->>R: add Order con items
    S->>DB: flush de orden y artículos
    DB-->>S: UUID y resultados
    S->>DB: commit al cerrar contexto
    S-->>CLI: orden con artículos
```

```mermaid
flowchart LR
    U["Mutar el agregado"] --> F["Flush envía cambios"]
    F --> C["Commit confirma la unidad"]
    C --> L["Devolver valores que ya están cargados"]
```

PostgreSQL bloquea el usuario al crear una orden y bloquea una orden individual para editar o avanzar. SQLite toma una transacción de escritura con `BEGIN IMMEDIATE` para serializar escritores de ese archivo. Las lecturas ordinarias no toman esos locks. En ambos casos los repositorios participan en la sesión recibida y el contexto de servicio decide commit o rollback.

## Rollback y ciclo de sesión

```mermaid
sequenceDiagram
    participant S as Servicio o prueba
    participant DB
    S->>DB: BEGIN
    S->>DB: INSERT de orden y primer artículo
    DB-->>S: flush exitoso
    S->>DB: INSERT de artículo inválido
    DB-->>S: IntegrityError
    S->>DB: ROLLBACK del contexto
    S->>DB: nueva sesión para verificar
    DB-->>S: ninguna orden o línea parcial
```

```mermaid
flowchart TD
    E["Engine con pool"] --> F["sessionmaker"]
    F --> S["Una Session por operación"]
    S --> I["Identity map y cambios ORM"]
    I --> W{"¿Escritura?"}
    W -->|Sí| T["Flush y commit o rollback"]
    W -->|No| D["Cerrar sesión de lectura"]
    T --> D
    D --> P["Liberar conexión al pool"]
```

El `Engine` administra el dialecto y el pool. `Connection` representa acceso SQL contextual y se usa en Core. `Session` rastrea identidad, cambios y persistencia ORM. El identity map devuelve la misma unidad de objeto por clave dentro de la sesión. Autoflush puede emitir cambios antes de una consulta. El flush transmite cambios y conserva la posibilidad de rollback. Commit termina la transacción. El refresh explícito de usuario reconsulta el registro. La sesión usa `expire_on_commit=False` para entregar valores cargados. Tras el cierre, una instancia detached necesita nueva sesión para cargar relaciones que hayan quedado pendientes. `OrderRepository` carga usuario con `joinedload` y líneas con `selectinload`.

## Persistencia, seguridad y evolución

SQLite activa foreign keys en cada conexión. Sus tests usan una conexión in-memory conservada por `StaticPool` por prueba y sesiones independientes. PostgreSQL usa el pool con pre-ping. `UTCDateTime` valida fechas conscientes de zona, almacena UTC y reconstruye UTC al leer. SQLite guarda la forma naive normalizada. PostgreSQL usa la representación de instante de timestamptz. Las operaciones de dinero mantienen una moneda por orden y los reportes agrupan por moneda.

Alembic conserva la revisión `080001` del esquema inicial. La revisión `090001` añade el hash nullable y preserva usuarios de la CLI y del seed. La metadata alimenta `alembic check` y el esquema de desarrollo se crea con migraciones. `create_all` se reserva para fixtures SQLite. Los mensajes operativos omiten parámetros y datos sensibles. Las URLs de desarrollo se configuran mediante entorno. La infraestructura publica Postgres solo en loopback.

La capa de servicios abre la transacción y propaga errores de negocio. Los errores SQL esperados se traducen con excepción encadenada y mensaje general. Los errores inesperados se propagan. La aplicación no comparte una sesión entre threads. SQLite in-memory y sus fixtures se usan de forma secuencial. PostgreSQL se comprueba por separado para restricciones, precisión, fechas y transacciones.

## Estrategia de pruebas

```mermaid
flowchart LR
    A["pytest"] --> B["SQLite en memoria: servicios y Core"]
    A --> C["SQLite temporal: Alembic y CLI"]
    A --> D["PostgreSQL: base dedicada *_test"]
    D --> E["Esquema generado por fixture"]
    E --> F["Upgrade, persistencia, rollback y downgrade"]
    B --> G["Coverage de ramas y sentencias"]
    C --> G
    F --> G
```

La suite cuenta SQL para comparar lazy loading con carga anticipada en la misma prueba. La estrategia evita pruebas dependientes de tiempo. El workflow usa un Postgres efímero y exige el marker asociado. La API verifica el JWT y la cuenta activa antes de resolver las operaciones protegidas. Las consultas y escrituras HTTP de órdenes se filtran por propietario. Los servicios conservan el commit y rollback por operación. HTTPX verifica contratos ASGI, y aiohttp recorre el flujo con Uvicorn y un puerto efímero de loopback. [ADR 0001](adr/0001-select-sqlalchemy.md) · [Roadmap](ROADMAP.md)


## Cancelación de órdenes

`POST /api/v1/orders/{order_id}/cancel` recibe un motivo y pasa el usuario activo a `OrderService.cancel_order`. El repositorio reutiliza `get_by_id` con el filtro de propietario y el bloqueo de escritura. `Order.cancel` valida estado y motivo, registra auditoría y conserva artículos e importes. El mismo motivo recortado retorna el resultado original. Otro motivo, un estado posterior o una cancelación histórica sin auditoría devuelven 409.

```mermaid
flowchart LR
    HTTP["JWT y motivo"] --> API["Router de órdenes v1"]
    API --> S["OrderService.cancel_order"]
    S --> T["Transacción y consulta por propietario con bloqueo"]
    T --> Domain["Order.cancel"]
    Domain --> DB["Commit de estado y auditoría"]
    T -->|Excepción| Rollback["Rollback"]
```

La revisión `100001` conserva las filas y agrega `ck_orders_cancellation_audit`. El actor coincide con el propietario cubierto por la FK existente. La auditoría puede estar ausente en órdenes históricas. Un downgrade conserva el estado y elimina la auditoría. La suite verifica escrituras simultáneas de cancelación y el cruce entre cancelación y reemplazo en PostgreSQL. SQLite serializa escritores con `BEGIN IMMEDIATE`. Las pruebas de servicios, ASGI, Hypothesis y aiohttp complementan las verificaciones de los dos motores. [ADR 0002](adr/0002-cancellation-audit-and-idempotency.md) · [Estrategia de pruebas](modules/module-10-testing-and-tdd/TEST_STRATEGY.md)


## Disponibilidad externa y analítica

```mermaid
flowchart LR
    HTTP["JWT y UUID de orden"] --> Router["Router de inventario"]
    Router --> Service["InventoryService"]
    Service --> Read["OrderService.get con ownership en un thread"]
    Read --> Snapshot["Cerrar Session. Snapshot de SKU y cantidades"]
    Snapshot --> Fetch["Agrupar y consultar con TaskGroup"]
    Fetch --> Client["AsyncClient y semáforo en lifespan"]
    Client --> Provider["Proveedor configurado o Smocker"]
    Provider --> DTO["Disponibilidad consolidada"]
    CLI["CLI"] --> Analytics["Snapshots de órdenes sintéticas"]
    Analytics --> Workers["Secuencial, threads o procesos spawn"]
    Workers --> Artifact["JSON o perfil local"]
```

El proveedor recibe identificadores normalizados. Los DTO de inventario son independientes de los modelos SQLAlchemy. Los resultados distinguen falta de stock, producto no reconocido y error técnico. El pool HTTP y el semáforo se comparten por instancia. El presupuesto abarca cola, intentos y backoff. La conexión SQL se cierra antes de esperar un permiso de red.

Las mediciones de CPU tienen su propio flujo por CLI y transfieren dataclasses serializables. Los pools de procesos viven solo durante cada medición. Los reportes y perfiles quedan como artifacts locales. El esquema comercial permanece en la revisión `100001`. [Decisión de concurrencia](adr/0003-bounded-inventory-fanout.md) · [Laboratorio](docs/modules/module-11-concurrency-and-performance/README.md)
