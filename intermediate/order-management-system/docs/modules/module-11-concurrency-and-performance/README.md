# Módulo 11 — Concurrency and Performance

El OMS pasa de **0.3.0** a **0.4.0** y conserva el contrato REST **v1** y la revisión Alembic **100001**. El laboratorio practica threading, sincronización, asyncio, semáforos, pools, multiprocesamiento, benchmarking y profiling sobre dos cargas del proyecto.

| Historia | Entrega |
|---|---|
| US-011-A · Disponibilidad de inventario | Consulta de solo lectura de una orden propia, agrupación de SKU, fan-out acotado y respuesta consolidada con fallos parciales. |
| US-011-B · Analítica paralela | Cálculo CPU-bound reproducible sobre snapshots sintéticos y comparación de secuencial, threads y procesos spawn. |

## Laboratorio de inventario

Usa la instalación, migraciones y configuración JWT del OMS. Levanta Smocker local, registra fixtures, y crea una orden con varios SKU usando Swagger o la colección HTTP.

```bash
poetry install
poetry run alembic upgrade head
docker compose -f infrastructure/docker-compose.yml --profile inventory up -d --no-deps smocker
poetry run python scripts/register_inventory_mocks.py
export JWT_SECRET_KEY="$(poetry run python -c 'import secrets; print(secrets.token_urlsafe(48))')"
poetry run python -m order_management.api
```

```bash
curl -fsS "http://127.0.0.1:8000/api/v1/orders/$order_id/inventory" \
  -H "Authorization: Bearer $token"
OMS_ACCESS_TOKEN="$token" poetry run oms inventory check --order-id "$order_id"
```

Usa el UUID devuelto al crear la orden y el token del propietario. Repite con el token de otra cuenta y verifica el 404. Consulta la orden por GET antes y después para comprobar que sus datos permanecen iguales. Una orden cancelada sigue consultable por su dueño. [Inicio, JWT y CRUD](../../../README.md) · [Colección HTTP](../../http/oms-api.http) · [Guía Smocker](SMOCKER.md)

| Estado de ítem | Significado |
|---|---|
| `available` | El proveedor reconoció el SKU y su disponibilidad neta cubre la cantidad acumulada. |
| `insufficient` | La disponibilidad se conoce y es menor que la solicitada. |
| `not_found` | El proveedor no reconoce el SKU. Su disponibilidad permanece nula. |
| `timeout` | Venció un timeout HTTP o el deadline. Su disponibilidad permanece nula. |
| `error` | Respuesta inválida, transporte fallido o estado HTTP técnico. |

`available_quantity` es neto para venta y `reserved_quantity` es informativo. El cálculo compara directamente con el neto. `all_available` requiere al menos un SKU y disponibilidad suficiente para todos. Un lote vacío tiene `verification_complete=true` y `all_available=false`. La disponibilidad es una fotografía temporal y nunca reserva unidades.

El resultado completo o parcial retorna 200. Un conjunto sin resultados útiles tras el deadline retorna 504. Si todos los ítems fallan por causas técnicas sin agotar ese deadline, retorna 503. Una combinación que incluye un 404 del proveedor conserva el resultado por SKU con HTTP 200. La API devuelve 404 para orden ajena o inexistente y 422 cuando el UUID o el lote es inválido. Un token inválido devuelve 401 y una cuenta inactiva 403. El formato de error conserva el Request ID.

## Configuración y código

La aplicación acepta `InventorySettings` explícito para pruebas. Cuando no se inyecta, el entorno `INVENTORY_*` prevalece sobre los defaults. `.env.example` describe las variables y el proceso recibe sus valores exportados. HTTP se admite solo en loopback. Para proveedores externos se usa HTTPS con validación TLS y sin URLs de entrada del cliente.

| Grupo de variables | Efecto |
|---|---|
| `INVENTORY_PROVIDER_BASE_URL` | URL base administrada por el servidor. |
| `INVENTORY_*_TIMEOUT_SECONDS` | Conexión, lectura, escritura, pool y deadline total del lote. |
| `INVENTORY_MAX_CONCURRENCY`, `INVENTORY_MAX_CONNECTIONS`, `INVENTORY_MAX_KEEPALIVE_CONNECTIONS` | Capacidad por instancia ASGI y del pool HTTP. |
| `INVENTORY_MAX_PRODUCTS_PER_REQUEST`, `INVENTORY_MAX_RETRY_ATTEMPTS` | Número de SKU distintos e intentos totales por SKU. |
| `ANALYTICS_MAX_WORKERS` | Límite de workers configurado para la CLI. El código también limita por CPU lógica. |
| `OMS_API_BASE_URL`, `OMS_ACCESS_TOKEN` | API del OMS y token utilizado por `oms inventory check`. |

`inventory.models` contiene el contrato Pydantic, las unidades de entrada inmutables y la agrupación por SKU. `inventory.clients` administra transporte, validación y errores externos. `inventory.fetch` implementa backoff, métricas y estrategias secuencial, threads y asyncio. `InventoryService` proyecta el snapshot de SQLAlchemy y traduce los resultados globales. El lifespan conserva un cliente HTTPX y un semáforo por instancia. `analytics.py` calcula escenarios con unidades enteras y `performance*.py` conecta medición, proveedor local, perfiles y CLI. [Arquitectura actual](../../ARCHITECTURE.md) · [ADR 0003](../../adr/0003-bounded-inventory-fanout.md)

## Prácticas y verificación

```bash
poetry run oms concurrency demo --workers 4
poetry run oms concurrency fetch --strategy sequential --products 10
poetry run oms concurrency fetch --strategy threads --products 10 --workers 5
poetry run oms concurrency fetch --strategy async --products 10 --concurrency 5
poetry run oms benchmark io --products 25 --concurrency 5 --repetitions 3
poetry run oms benchmark cpu --size medium --workers 2 --batch-size 400 --repetitions 3
poetry run oms benchmark micro
poetry run oms profile analytics --size medium --sort cumulative
poetry run pytest -m concurrency -W error
poetry run pytest -m multiprocessing -W error
poetry run pytest -m performance -W error
HYPOTHESIS_PROFILE=ci poetry run pytest -m property -W error
```

La demostración threading compara el contador protegido por Lock con el total esperado. La comparación CPU mide si el costo de serializar rangos y arrancar procesos se amortiza. Hypothesis verifica conservación de cantidades, invariancia al reordenar y equivalencia al cambiar granularidad. Las pruebas E2E reproducen registro, login, orden con varios SKU, resultado parcial, autorización y consulta posterior. El mock HTTP se complementa con un timeout de socket real y Smocker.

La suite completa usa PostgreSQL de pruebas, Smocker local, chequeos de tipos, pytest con warnings como errores y un gate de **95 %** combinado. El workflow acumula cobertura terminal, HTML, XML y JSON, JUnit y artifacts de rendimiento cuando se solicitan. [Concurrencia, GIL y backpressure](CONCURRENCY.md) · [Resultados y metodología](BENCHMARKS.md) · [Profiling reproducible](PROFILING.md)

## Equivalencias con .NET y Java

| Concepto | Python | .NET | Java |
|---|---|---|---|
| Resultado concurrente | Future o Task | Task | Future o CompletableFuture |
| Espera asíncrona | asyncio y await | async y await | CompletableFuture o threads virtuales según el modelo |
| Límite compartido | asyncio.Semaphore | SemaphoreSlim | Semaphore |
| Cliente HTTP | HTTPX | HttpClient | HttpClient |
| Trabajo en pool | concurrent.futures | Task Parallel Library | ExecutorService |
| Microbenchmark | timeit | BenchmarkDotNet | JMH |
| Perfil | cProfile y pstats | dotnet-trace o profiler | JFR o profiler |

Son correspondencias de responsabilidad. El GIL de CPython y los modelos de scheduling, cancelación y memoria difieren.

## Límites y siguiente módulo

Un 503 con todos los SKU fallidos puede indicar que el proveedor o sus fixtures no están disponibles. Verifica host, puerto y el Request ID. Un 504 puede incluir espera del semáforo además de la red. El presupuesto total aplica al lote de red y comienza después de leer la orden.

El **throughput** mide trabajo completado por tiempo. La **latencia** mide el tiempo de una operación. **Fan-out** distribuye las consultas de un lote. **IPC** comunica procesos y **granularidad** describe cuánto trabajo contiene cada tarea. El Módulo 12 aplicará SOLID a estas responsabilidades y contratos. [Roadmap](../../ROADMAP.md)

## Informe de verificación

Entorno local Darwin ARM64, ocho CPU lógicas, Python 3.12.16, Poetry 2.5.1, HTTPX 0.29.0, FastAPI 0.165.0, SQLAlchemy 2.1.9 y Smocker 0.19.0 nativo. La línea base se tomó antes de las modificaciones con PostgreSQL de pruebas, pytest y cobertura de ramas. Terminó en 9,21 s y aprobó los quality gates.

| Indicador | Línea base 0.3.0 | Módulo 11, 0.4.0 |
|---|---:|---:|
| Pruebas recolectadas y aprobadas | 107 | 152 |
| Fallidas, omitidas y advertencias | 0, 0, 0 | 0, 0, 0 |
| Cobertura de sentencias | 99,41 % | 99,15 % |
| Cobertura de ramas | 97,19 % | 95,45 % |
| Cobertura combinada | 99,12 % | 98,63 % |
| Duración con cobertura | 9,21 s | 14,52 s |

| Marker | Pruebas aprobadas |
|---|---:|
| Unitarias | 72 |
| Integración | 60 |
| E2E | 1 |
| Propiedades | 10 |
| Concurrencia | 6 |
| Multiprocessing | 2 |
| Smocker | 1 |
| PostgreSQL | 6 |
| Regresión | 87 |
| Performance smoke | 3 |

Las categorías se superponen. El perfil CI de Hypothesis se ejecutó junto a PostgreSQL y Smocker obligatorios. Entre las ramas aún sin recorrer están fallos de arranque del executor, excepciones de la CLI al contactar la API y el caso extremo de que el tiempo restante de un worker llegue a cero antes del intento. El gate combinado es 95 %.

Black, isort, Ruff, mypy, Pyright, Poetry lock y los hooks del OMS aprobaron. Alembic confirmó `100001 (head)` y no detectó drift. Se generaron cobertura HTML, XML y JSON, JUnit y los reportes locales de rendimiento. Se verificó que Smocker aceptó 11 fixtures para 10 escenarios y que el historial de PROD-009 registró retrasos configurados de 30 y 90 ms. El contenedor dedicado se detuvo después de verificar. La ejecución de GitHub Actions queda pendiente.

## Inventario de cambios

Git muestra 22 archivos modificados y 22 nuevos. Fuera del OMS, los README de índice enlazan el módulo y el workflow acumulativo ejecuta la integración Smocker y publica artifacts.

| Área | Archivos nuevos o ampliados |
|---|---|
| Inventario | Paquete `inventory/`, configuración API y endpoint, lifespan y errores. |
| Analítica | `analytics.py`, `performance.py`, `performance_cli.py` y `performance_provider.py`. |
| Simulación | Perfil Compose, `infrastructure/smocker/inventory.yaml` y script de registro. |
| Pruebas | Nuevos casos unitarios, de propiedades, proveedor y rendimiento. Se amplían ASGI y E2E. |
| Documentación | Este laboratorio, concurrencia, mediciones, profiling, Smocker, ADR 0003, colección HTTP y documentos vigentes. |

El benchmark I/O usa un servidor loopback controlado para reproducir el mismo retraso y cualquier cantidad de SKU. Smocker se verifica aparte contra sockets reales. Los procesos spawn se comprobaron localmente en macOS ARM64. Los datos de rendimiento dependen de la máquina, el scheduling y la granularidad.

```bash
git commit -m "feat(module-11): implement concurrent inventory fetching and performance benchmarks"
git tag -a intermediate-v0.4.0 -m "Module 11 - Concurrency and Performance completed"
```

Los comandos de Git son sugerencias para la entrega.
