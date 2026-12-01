# Roadmap del OMS

Las versiones posteriores se desarrollarán sobre el mismo proyecto, lockfile, suite y historial Alembic.

| Módulo | Versión | Depende de | Entrega prevista | Estado |
|---|---|---|---|---|
| 08 · Data Access and ORM | 0.1.0 | Python y datos de Fundamental | ORM, Core, dos motores, migraciones y pruebas | Validado localmente |
| 09 · FastAPI and Authentication | 0.2.0 | Servicios y migraciones de 08 | API, contratos y autenticación | Validado localmente |
| 10 · Testing and TDD | 0.3.0 | Modelos y API | US-010, TDD e Hypothesis | Validado localmente |
| 11 · Concurrency and Performance | 0.4.0 | Casos de uso y suite | Medición y consultas concurrentes a un proveedor HTTP simulado de productos | Siguiente |
| 12 · SOLID Principles | 0.5.0 | Casos y cuellos de botella conocidos | Contratos y responsabilidades refactorizadas | Pendiente |
| 13 · Design Patterns | 0.6.0 | Contratos estabilizados | Patrones aplicados a necesidades concretas | Pendiente |
| 14 · Data Science | 0.7.0 | Datos y casos comerciales | Limpieza, agregación y análisis | Pendiente |
| 15 · Hexagonal Architecture | 1.0.0 | Casos y contratos probados | Puertos, adaptadores y pruebas de contrato | Pendiente |

Cada versión debe conservar las regresiones, documentar cambios, publicar migraciones necesarias y verificar los quality gates. La evidencia de cada etapa queda en su README académico.

## Ejercicios complementarios después del Módulo 15

- sqlite3 directo y comparación con SQLAlchemy.
- Uso directo de un driver PostgreSQL y comparación con un driver SQL Server.
- Conexión a SQL Server mediante pyodbc y un driver ODBC compatible.
- Acceso documental a MongoDB con PyMongo, comparación histórica con Motor y su alternativa PyMongo Async.
- Comparación relacional frente a documental a partir del mismo caso comercial.
