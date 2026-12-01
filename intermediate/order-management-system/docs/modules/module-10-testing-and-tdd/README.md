# Módulo 10 — Testing and Test-Driven Development

El laboratorio amplía el OMS de **0.2.0** a **0.3.0** con **US-010**. El propietario puede cancelar una orden pendiente o confirmada y conservar sus artículos, importes e historial. El contrato sigue en **v1**. [Historia y criterios Given/When/Then](USER_STORY.md) · [Evidencia Red–Green–Refactor](TDD_LOG.md)

## Laboratorio

Desde el directorio del OMS, usa Python 3.12, instala con Poetry, aplica Alembic y establece un secreto JWT local antes de iniciar. Registra un usuario, inicia sesión y crea una orden. Usa el ID devuelto y el token en esta petición o ejecuta la colección HTTP en orden.

```bash
poetry install
poetry run alembic upgrade head
poetry run alembic current
poetry run alembic history
poetry run alembic check
export JWT_SECRET_KEY="$(poetry run python -c 'import secrets; print(secrets.token_urlsafe(48))')"
poetry run python -m order_management.api
```

```bash
curl -fsS "http://127.0.0.1:8000/api/v1/orders/$order_id/cancel" \
  -H "Authorization: Bearer $token" \
  -H 'Content-Type: application/json' \
  -d '{"reason":"Customer changed their mind"}'
```

La primera cancelación devuelve 200 con estado `cancelled`, `cancelled_at` UTC, `cancellation_reason` y `cancelled_by_user_id`. Reenvía el motivo con espacios exteriores para comprobar que fecha y motivo se conservan. Cambia el motivo y verifica el 409. Consulta la orden, intenta editarla y verifica que DELETE devuelve 409. Crea otra orden pendiente para probar DELETE con 204. [Instalación, JWT y PostgreSQL](../../../README.md) · [Colección HTTP](../../http/oms-api.http)

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> confirmed
    pending --> cancelled
    confirmed --> cancelled
    confirmed --> processing
    processing --> completed
    cancelled --> [*]
    completed --> [*]
```

`OrderCancelRequest` recorta el motivo y exige 5–500 caracteres. Rechaza NUL y campos adicionales. `OrderService.cancel_order` delimita la transacción. `Order.cancel` registra la transición y verifica reenvíos. El repositorio usa el filtro existente de propietario y bloqueo. En PostgreSQL los escritores compiten por el lock de fila. En SQLite `BEGIN IMMEDIATE` serializa escritores. Un fallo tras flush revierte estado y auditoría. La restricción SQL admite auditoría completa para una orden cancelada y admite campos nulos por compatibilidad histórica. Las órdenes históricas sin auditoría devuelven 409 ante una cancelación. Un downgrade de `100001` conserva estado y datos comerciales y retira los campos de auditoría. [Arquitectura](../../ARCHITECTURE.md) · [ADR 0002](../../adr/0002-cancellation-audit-and-idempotency.md)

## TDD y pruebas

Escribe una expectativa observable y ejecútala antes del cambio. En RED, confirma que el fallo corresponde al comportamiento ausente. En GREEN, agrega la transición mínima y vuelve a ejecutar tanto el caso como sus regresiones. En REFACTOR, mejora responsabilidades y nombres con las pruebas en verde. Los seis ciclos del registro cubren dominio, reenvío, transacciones, migración, API y validación de interoperabilidad.

```mermaid
flowchart LR
    Red["RED · prueba falla por el comportamiento ausente"] --> Green["GREEN · cambio mínimo"]
    Green --> Refactor["REFACTOR · simplificar y volver a ejecutar"]
    Refactor --> Red
```

Un test combina preparar, actuar y verificar. En `test_retry_preserves_original_audit`, prepara una orden pendiente, cancélala con un reloj fijo y repite al día siguiente. Verifica que el timestamp original se conserva. Usa `pytest.raises` para expresar un conflicto esperado. Un test de regresión captura un comportamiento que debe sobrevivir a cambios posteriores. Los tests unitarios aíslan el dominio, los de integración verifican fronteras con SQL y HTTP, y el E2E reproduce un flujo desde la red. [Fixtures y pytest](https://docs.pytest.org/en/stable/explanation/fixtures.html)

Las fixtures preparan y limpian recursos. La parametrización aplica las mismas aserciones a múltiples estados o datos. Los markers seleccionan categorías. Los builders crean snapshots de órdenes de prueba. Los dobles permiten ajustar un reloj, simular una consulta o verificar una interacción. Para probar SQL, usa el motor real y una sesión nueva al comprobar rollback. [Estrategia, fixtures y ejemplos de dobles](TEST_STRATEGY.md) · [unittest.mock](https://docs.python.org/3/library/unittest.mock.html)

Las estrategias de Hypothesis generan entradas que cumplen los límites del motor o violan un límite concreto. Una propiedad es una regla que debe mantenerse para cada ejemplo. Por ejemplo, si se incrementa la cantidad con el mismo precio no negativo, el subtotal se mantiene o aumenta. El shrinking reduce un fallo hacia un ejemplo más simple. Los ejemplos explícitos fijan regresiones como precio cero, Unicode, motivo de 500 caracteres y NUL. [Hypothesis](https://hypothesis.readthedocs.io/en/latest/)

```mermaid
flowchart LR
    Strategy["Strategy genera Decimal y cantidades"] --> Property["Propiedad valida subtotal"]
    Property -->|Fallo| Shrink["Shrinking conserva el fallo con una entrada más simple"]
    Shrink --> Example["Regresión explícita con @example"]
```

## Evidencia local

Entorno medido con Python 3.12.16, Poetry 2.5.1, pytest 9.2.0, pytest-cov 7.1.0, Hypothesis 6.170.27, FastAPI 0.165.0, SQLAlchemy 2.1.9 y Alembic 1.20.1.

| Indicador | Línea base 0.2.0 · `090001` | Módulo 10 · `100001` |
|---|---:|---:|
| Recolectadas y aprobadas | 76 | 107 |
| Fallidas, omitidas y advertencias | 0, 0, 0 | 0, 0, 0 |
| Sentencias | 99,21 % · 1135/1144 | 99,41 % · 1174/1181 |
| Ramas | 95,78 % · 159/166 | 97,19 % · 173/178 |
| Combinada | 98,78 % | 99,12 % |
| Duración con cobertura | 6,51 s | 9,07 s |

La línea base usó PostgreSQL dedicado y el E2E en loopback. Pasaron sus gates de formato, lint y tipos. La ejecución final bajo condiciones comparables aprobó toda la suite. Otra ejecución final con el perfil CI, en orden inverso y sin instrumentación de cobertura, aprobó 107 pruebas en 6,18 s. La validación final tras extraer la fixture factory aprobó 107 pruebas en 13,30 s con el perfil CI y 99,12 % de cobertura combinada. Las fixtures cerraron sesiones, sockets y esquemas temporales. Estas corridas no detectaron intermitencias.

| Marker | Pruebas recolectadas y aprobadas |
|---|---:|
| unit | 36 |
| integration | 51 |
| e2e | 1 |
| property | 8 |
| postgresql | 6 |
| security | 20 |
| regression | 86 |

Los markers se superponen. Ocho propiedades se recolectan como ocho tests aunque cada una ejecuta múltiples ejemplos. Las ramas y líneas restantes se concentran en el punto de entrada ejecutado como script, propagación ASGI cuando ya se inició la respuesta, validación directa de longitud de registro, integridad de usuario ajena a email duplicado, reemplazo de orden sin artículos desde Python y un error de contexto Decimal. La diferencia entre sentencias, ramas y combinada se mide con coverage.py. [Cobertura de ramas](https://coverage.readthedocs.io/en/latest/branch.html)

Pasaron Black, isort, Ruff, mypy, Pyright, Poetry lock y los hooks del OMS. La suite generó `coverage.xml`, `coverage.json`, `htmlcov/` y `junit.xml`, que el workflow acumula como artifacts. Se verificó `alembic upgrade head`, `current`, `history` y `check` en SQLite temporal, y el ida y vuelta en SQLite y PostgreSQL aislados. El workflow remoto queda pendiente de ejecución. [Comandos de validación](../../../README.md#pruebas-calidad-y-migraciones)

## Equivalencias con .NET y Java

| Python | .NET | Java |
|---|---|---|
| pytest | xUnit o NUnit | JUnit 5 |
| Fixture | xUnit Fixtures | BeforeEach o Extension |
| Parametrización | Theory e InlineData | ParameterizedTest |
| Marker | Trait o Category | Tag |
| unittest.mock y Mock | Moq o NSubstitute | Mockito |
| return_value y side_effect | Returns, Throws o Callback | thenReturn, thenThrow o thenAnswer |
| assert_called_once_with | Verify | verify |
| Hypothesis | FsCheck | jqwik |
| pytest.raises | Assert.Throws | assertThrows |
| pytest-cov y coverage.py | Coverlet | JaCoCo |
| Cliente ASGI | WebApplicationFactory | MockMvc |
| Preparar, actuar, verificar | Arrange, Act, Assert | Arrange, Act, Assert |

Las equivalencias son conceptuales. Un rechazo de transición se expresa con `with pytest.raises(InvalidOrderStateError): ...`, `Assert.Throws<InvalidOrderStateException>(() => order.Cancel(reason))` en xUnit y `assertThrows(InvalidOrderStateException.class, () -> order.cancel(reason))` en JUnit. Cada herramienta puede verificar el tipo devuelto y el resultado posterior.

## Archivos y resolución de problemas

Los cambios de producción viven en `models.py`, `services.py`, `schemas/contracts.py`, `api/v1/orders.py` y la revisión `100001`. `tests/property` agrega invariantes y `tests/unit`, `tests/integration`, `tests/e2e` y `tests/test_migrations.py` ampliaron la suite. La configuración de perfiles está en `tests/conftest.py` y los markers en `pyproject.toml`. [Changelog](../../CHANGELOG.md) · [Roadmap](../../ROADMAP.md)

- Si una orden propia devuelve 404, verifica el ID y la cuenta asociada al token.
- Si la escritura falla después de actualizar el proyecto, confirma que servidor y Alembic usan la misma `DATABASE_URL` y que la revisión actual es `100001`.
- Si PostgreSQL se omite, establece `OMS_TEST_DATABASE_URL` para una base dedicada. `REQUIRE_POSTGRESQL=1` hace obligatorio el entorno.
- Evita sleeps como aserción, fechas de pared en pruebas de auditoría, mocks del propio comportamiento bajo prueba y fixtures mutables compartidos. La prueba E2E espera el inicio del servidor con timeout.
- **Idempotencia** significa conservar el efecto original ante el mismo reenvío. **Rollback** revierte una transacción fallida. **Flaky test** cambia de resultado sin un cambio correspondiente en el comportamiento. **Invariante** es una condición que se mantiene para todas las entradas válidas.

La cancelación preserva los datos comerciales. Pagos, inventarios y notificaciones quedan fuera de esta entrega. El Módulo 11 parte de la suite acumulativa para estudiar operaciones concurrentes y rendimiento. [Roadmap](../../ROADMAP.md)

## Inventario de entrega

Git registra 24 archivos modificados y 10 archivos nuevos, incluidos los que aún aparecen como no rastreados. Fuera del OMS, los dos README de índice enlazan el laboratorio y el workflow acumulativo ejecuta la suite y publica reportes.

| Grupo | Archivos nuevos |
|---|---|
| Migración | `alembic/versions/100001_add_order_cancellation.py` |
| Pruebas | `tests/unit/test_cancellation.py`, `tests/integration/test_cancellation_service.py`, `tests/property/test_order_properties.py` |
| Documentación | `README.md`, `USER_STORY.md`, `TDD_LOG.md` y `TEST_STRATEGY.md` en este directorio, el ADR 0002 y `docs/http/oms-api.http` |

Los modificados incluyen modelos, servicio, API, esquemas, configuración y lock, fixtures y pruebas acumulativas, documentación vigente, índices y CI. El umbral de cobertura permanece en 95 %. No se detectaron bloqueos técnicos en la línea base. El workflow remoto aún requiere una ejecución de GitHub Actions.

```bash
git commit -m "feat(module-10): implement order cancellation using TDD and property-based testing"
git tag -a intermediate-v0.3.0 -m "Module 10 - Testing and TDD completed"
```

Los comandos de Git son sugerencias para la entrega.
