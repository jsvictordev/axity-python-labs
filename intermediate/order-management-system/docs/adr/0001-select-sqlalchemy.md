# ADR 0001 — SQLAlchemy 2 y motores relacionales para el OMS

- Estado — Aceptada
- Fecha — 2026-11-30

## Contexto

El sistema necesita integridad referencial, operaciones atómicas, un esquema que evolucione por versión y consultas agrupadas. Los módulos posteriores usarán la misma aplicación. La ejecución básica debe reproducirse en Python 3.12, incluso sin Docker.

## Alternativas

sqlite3 directo expone SQL y transacciones con una dependencia mínima, pero exige construir mapeo y portabilidad manuales. Un ORM basado solo en otro framework ampliaría el alcance antes del módulo de API. PostgreSQL como única plataforma mejora la fidelidad de producción a costa de exigir un servidor para todas las pruebas. SQLite como única plataforma limita la validación de precisión, locking y tipos de PostgreSQL.

## Decisión

Usar SQLAlchemy 2 con tipado nativo, ORM para escritura transaccional y Core para reportes. Usar PostgreSQL con psycopg 3 como motor de desarrollo e integración y SQLite in-memory para la suite rápida. Alembic administra la evolución del esquema. La CLI usa servicios y repositorios concretos, con la sesión controlada desde la capa de aplicación.

## Consecuencias

Se pueden verificar restricciones y DDL en ambos dialectos. El sistema mantiene una suite rápida y otra que comprueba particularidades de PostgreSQL. SQLite requiere activar foreign keys y normalizar timestamps. Sus resultados numéricos y su concurrencia se interpretan según el dialecto. Los módulos 12 y 15 podrán introducir contratos e interfaces cuando existan necesidades de sustitución verificables.
