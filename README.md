# Axity Python Labs

Repositorio destinado al desarrollo y entrega de los laboratorios prácticos del **curso de Python de Axity**.

## Objetivo

Fortalecer los conocimientos en Python mediante proyectos independientes, aplicando buenas prácticas de desarrollo, pruebas automatizadas, patrones de diseño y arquitectura de software.

## Organización

El curso está dividido en tres niveles: Fundamental, Intermediate y Advanced.

Cada módulo puede contener uno o varios laboratorios. Cada laboratorio se desarrollará como un proyecto Python independiente, con sus propias dependencias, código fuente, pruebas y documentación.

### Fundamental Level

| Módulo | Laboratorio | Proyecto |
|---|---|---|
| 01. Entorno y herramientas | Crear proyecto con Poetry, entorno virtual e instalar Black/isort/Ruff | `lab-01-01-poetry-environment` |
| 01 | Configurar pre-commit y corregir infracciones PEP 8 | `lab-01-02-precommit-pep8` |
| 02. Fundamentos del lenguaje | Lectura y filtrado de datos JSON | `lab-02-01-json-processing` |
| 02 | Agregación de datos y manejo de errores de archivo/formato | `lab-02-02-json-error-handling` |
| 03. Funciones y programación Pythonic | Decorador de reintentos con backoff | `lab-03-01-retry-decorator` |
| 03 | Generador por lotes y context manager de temporización | `lab-03-02-batch-timer` |
| [04. Objetos y modelos de datos](fundamental/module-04-objects-and-data-models/README.md) | Dataclass Order con cálculos y comparaciones | [`lab-04-01-order-dataclasses`](fundamental/module-04-objects-and-data-models/lab-04-01-order-dataclasses/README.md) |
| 04 | Modelos Pydantic OrderIn/OrderOut y conversión a entidad | [`lab-04-02-order-pydantic-models`](fundamental/module-04-objects-and-data-models/lab-04-02-order-pydantic-models/README.md) |
| 05. Tipado estático y calidad | Tipado estático y controles de calidad sobre el Lab 04.02 | [Lab 05.01](fundamental/module-04-objects-and-data-models/lab-04-02-order-pydantic-models/docs/MODULE_05_STATIC_TYPING_AND_QUALITY.md) |
| 05 | Configuración de pre-commit | `lab-05-02-precommit` |
| 06. Librería estándar y E/S | Ingesta CSV, métricas, exportación JSON y logging estructurado | [`lab-06-01-csv-ingestion-and-reporting`](fundamental/module-06-standard-library-and-io/lab-06-01-csv-ingestion-and-reporting/README.md) |
| 06 | Logging con distintos niveles | `lab-06-02-logging` |
| 07. HTTP y consumo de APIs | HTTPX resiliente, streaming y simulación con Smocker | [`lab-07-01-resilient-http-client`](fundamental/module-07-http-and-api-consumption/lab-07-01-resilient-http-client/README.md) |
| 07 | Descarga por streaming a disco | `lab-07-02-http-streaming` |

### Intermediate Level

Los módulos 08 a 15 evolucionan un único [Order Management System](intermediate/order-management-system/README.md). Consulta el [índice de Intermediate](intermediate/README.md) para el temario y los ejercicios complementarios.

| Módulo | Incremento previsto del OMS | Versión |
|---|---|---|
| 08. Acceso a datos y ORM | [CRUD, SQLAlchemy, Alembic y pruebas SQLite/PostgreSQL](intermediate/order-management-system/docs/modules/module-08-data-access-and-orm/README.md) | 0.1.0 |
| 09. APIs web con FastAPI | [API, autenticación JWT y pruebas HTTP](intermediate/order-management-system/docs/modules/module-09-fastapi/README.md) | 0.2.0 |
| 10. Pruebas y TDD | [Cancelación, TDD y Hypothesis](intermediate/order-management-system/docs/modules/module-10-testing-and-tdd/README.md) | 0.3.0 |
| 11. Concurrencia y rendimiento | [Inventario concurrente y analítica](intermediate/order-management-system/docs/modules/module-11-concurrency-and-performance/README.md) | 0.4.0 |
| 12. Principios SOLID | Refactorización de contratos y dependencias | 0.5.0 |
| 13. Patrones de diseño | Patrones aplicados al OMS | 0.6.0 |
| 14. Ciencia de datos | Análisis de datos de órdenes | 0.7.0 |
| 15. Arquitectura Hexagonal | Puertos y adaptadores | 1.0.0 |

### Advanced Level

| Módulo | Laboratorio | Proyecto |
|---|---|---|
| 16. Arquitectura Limpia | Reestructuración de Orders con UoW y Presenter | `lab-16-01-clean-architecture` |
| 16 | Evento OrderCreated manejado en aplicación | `lab-16-02-domain-events` |
| 17. Empaquetado y CI/CD | Generación de wheel y Dockerfile multistage | `lab-17-01-packaging-docker` |
| 17 | Workflow CI y publicación en registry | `lab-17-02-ci-pipeline` |
| 18. CLI y automatización | CLI con Typer para gestionar Orders y entry point | `lab-18-01-orders-cli` |
| 19. Seguridad y mantenimiento | Pydantic Settings y auditoría de dependencias | `lab-19-01-dependency-security` |
| 19 | Docker sin root y permisos mínimos | `lab-19-02-docker-hardening` |
| 20. Interoperabilidad (opcional) | Protobuf, servidor y cliente gRPC | `lab-20-01-grpc` |
| 20 | Publicación de OrderCreated con RabbitMQ/Redis | `lab-20-02-messaging` |

## Estructura del repositorio

```text
axity-python-labs/
├── README.md
├── .gitignore
│
├── fundamental/
│   ├── module-01-environment/
│   │   ├── lab-01-01-poetry-environment/
│   │   └── lab-01-02-precommit-pep8/
│   ├── module-02-language-basics/
│   │   ├── lab-02-01-json-processing/
│   └── ...
│
├── intermediate/
│   ├── README.md
│   └── order-management-system/
│
└── advanced/
    ├── module-16-clean-architecture/
    │   ├── lab-16-01-clean-architecture/
    └── ...
```

## Estructura de cada laboratorio

Cada proyecto tendrá su propia configuración. Los módulos Intermediate 08–15 comparten la del OMS:

```text
lab-xx-xx-name/
├── README.md
├── pyproject.toml
├── poetry.lock
├── src/
└── tests/
```

Los archivos de configuración adicionales dependerán de los requisitos de cada laboratorio.

## Tecnologías y herramientas

- **Python:** 3.12
- **Gestión de dependencias:** Poetry
- **Calidad:** Black, isort, Ruff, mypy y pre-commit
- **Testing:** pytest, unittest.mock y Hypothesis
- **APIs:** FastAPI, HTTPX y Pydantic
- **Persistencia:** SQLite, PostgreSQL, SQLAlchemy y Alembic
- **Arquitectura:** SOLID, patrones de diseño, arquitectura hexagonal y limpia
- **DevOps:** Docker, GitHub Actions y Azure
- **Ciencia de datos:** Pandas, NumPy y scikit-learn

## Ejecución

En Fundamental, cada laboratorio se ejecuta de manera independiente. En Intermediate, ejecuta los comandos desde el proyecto OMS.

```bash
cd fundamental/module-01-environment/lab-01-01-poetry-environment
poetry install
poetry run python --version
```

## Buenas prácticas

- Utilizar Python 3.12.
- Mantener dependencias independientes por laboratorio.
- Versionar `pyproject.toml` y `poetry.lock`.
- Excluir `.venv`, cachés y archivos temporales de Git.
- Aplicar PEP 8 y PEP 20.
- Documentar cada laboratorio.
- Incorporar pruebas automatizadas cuando corresponda.

## Proyecto integrador

El proyecto final se desarrollará en un repositorio independiente:

[axity-python-integrator](https://github.com/jsvictordev/axity-python-integrator)

## Autor

**Víctor José**

Capacitación Python | Axity