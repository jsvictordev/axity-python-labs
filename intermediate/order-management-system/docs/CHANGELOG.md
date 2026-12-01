# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
