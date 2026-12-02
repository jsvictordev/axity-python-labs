# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.4.0] — 2026-12-01

### Added

- Consulta de inventario por orden propia con agrupación de SKU, semáforo por instancia ASGI y resultados parciales.
- Cliente HTTPX reutilizable en cada estrategia, timeouts por fase, deadline global asíncrono y reintentos acotados.
- Perfil Smocker con fixtures de disponibilidad, errores y latencia.
- Analítica CPU-bound en centavos con threads y procesos spawn, benchmarks, timeit y profiling.
- Pruebas de concurrencia, cancelación, Smocker, red local y equivalencia analítica.

### Changed

- HTTPX es dependencia de producción. CI incorpora Smocker y permite mediciones opcionales en ejecución manual.
- OpenAPI y la colección HTTP incluyen el endpoint de inventario. La revisión Alembic permanece en `100001`.

### Security

- La lectura de inventario exige propiedad de la orden y el proveedor se configura en el servidor. HTTP se admite en loopback y el proveedor remoto requiere HTTPS.
- Las respuestas externas se validan y tienen un límite de cuerpo. El fan-out, los pools y los workers se mantienen acotados.

## [0.3.0] — 2026-12-01

### Added

- US-010 permite cancelar órdenes propias pendientes o confirmadas con auditoría UTC e idempotencia por motivo normalizado.
- Revisión Alembic `100001` con columnas de auditoría y restricción de consistencia.
- Hypothesis, perfiles dev y CI, fixtures, parametrización, markers y pruebas con `unittest.mock`.
- Regresiones de rollback, cancelaciones concurrentes en PostgreSQL y recorrido aiohttp.

### Changed

- `OrderResponse` incluye campos de auditoría nullable. El contrato HTTP sigue bajo `/api/v1`.
- CI ejecuta el perfil determinista de Hypothesis y publica cobertura JSON además de HTML, XML y JUnit.

### Fixed

- El contrato de cancelación rechaza caracteres NUL antes de llegar a persistencia.

### Security

- La cancelación requiere un usuario activo y bloquea la fila filtrada por propietario. Las órdenes ajenas se devuelven como 404.

## [0.2.0] — 2026-12-01

### Added

- API FastAPI v1 para registro, login, perfil y CRUD de órdenes y artículos con paginación y filtro de estado.
- Contratos Pydantic v2, Swagger UI, ReDoc, OpenAPI, health checks, errores estructurados, CORS y correlación por Request ID.
- Pruebas HTTPX y aiohttp sobre SQLite temporal, integración HTTP con PostgreSQL y validación en CI.

### Security

- Argon2id para contraseñas y PyJWT para tokens de acceso con audiencia, emisor y expiración.
- Restricción de órdenes por propietario autenticado en cada lectura y escritura.
- Revisión Alembic `090001` para el hash nullable de usuarios. Los registros existentes conservan sus datos.

## [0.1.0] — 2026-11-30

### Added

- Modelo SQLAlchemy de usuarios, órdenes y artículos con UUID, importes Decimal y timestamps UTC.
- Repositorios, servicios transaccionales, reglas de edición, reportes Core, CLI y seed idempotente.
- Configuración SQLite y PostgreSQL, Compose dedicado y revisión Alembic inicial.
- Suite con rollback después de flush, round-trip de migraciones, conteo de consultas y cobertura.
- Hooks acotados al OMS, workflow de CI y documentación académica.

### Security

- Credenciales de ejemplo locales, publicación de PostgreSQL en loopback y parámetros SQL ocultos.
- Separación de la base de pruebas PostgreSQL y limpieza del esquema efímero creado por el fixture.
