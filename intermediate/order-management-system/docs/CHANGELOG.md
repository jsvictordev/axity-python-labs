# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
