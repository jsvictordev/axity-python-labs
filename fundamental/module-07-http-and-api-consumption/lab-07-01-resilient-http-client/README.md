# Lab 07.01 — Resilient HTTP Client and Streaming Downloads

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![HTTPX 0.29](https://img.shields.io/badge/HTTPX-0.29.0-4355a5)
![Smocker 0.19](https://img.shields.io/badge/Smocker-0.19.0-2496ed)

Laboratorio Fundamental del módulo **HTTP and API Consumption**. Un proveedor comercial ficticio publica productos, inventario y archivos. El cliente debe distinguir una respuesta temporalmente indisponible de un contrato inválido y evitar que un archivo truncado se publique como completo.

El proyecto usa clientes HTTPX síncrono y asíncrono con conexión reutilizable, reintentos centralizados, validación de JSON y streaming. Requests y Aiohttp muestran las mismas operaciones básicas. Smocker sirve los contratos y los escenarios de resiliencia, y un servidor efímero de loopback sirve cuerpos grandes, sin longitud declarada o truncados.

## Preparación

Desde este directorio, con Python 3.12, Poetry y Docker Compose:

```bash
poetry env use python3.12
poetry install
poetry check --lock
docker compose -f infrastructure/docker-compose.yml up -d
poetry run python scripts/register_mocks.py
```

El entorno verificado fue macOS ARM64 con Python 3.12.16, Poetry 2.5.1, HTTPX 0.29.0, Requests 2.34.2, Aiohttp 3.14.5 y PyYAML 6.0.4. Pydantic 2.14.4 valida exclusivamente la configuración. Los modelos de dominio usan dataclasses y validación explícita. [Guía de Smocker](docs/SMOCKER.md)

## Ejecución

```bash
poetry run http-client --help
poetry run python -m lab_07_01_resilient_http_client show-config
poetry run http-client products get PROD-001
poetry run http-client products list --all-pages --page-size 2
poetry run http-client inventory get PROD-001
poetry run http-client download --path /api/v1/downloads/catalog.csv \
  --output catalog.csv --chunk-size 65536 --progress
poetry run http-client async-download --path /api/v1/downloads/report.json \
  --output report.json
poetry run http-client async-demo --concurrency 5 PROD-001 PROD-002 UNKNOWN
poetry run http-client async-demo --sequential PROD-001 PROD-002
poetry run http-client compare
```

Para verificar un archivo con una referencia conocida, agrega `--sha256 DIGEST` con 64 dígitos hexadecimales. El catálogo servido por los mocks tiene 60 bytes y SHA-256 `7667aeba7e14b671267a251132670ccb6f798c36eca3819def341a474c7ef74f`, comprobado con los tres clientes. La CLI usa `downloads/` como directorio de salida. El nombre es un nombre de archivo simple y `--overwrite` habilita el reemplazo. Cambia el directorio con `--output-directory` antes del subcomando.

```bash
poetry run http-client demo retry
poetry run http-client demo rate-limit
poetry run http-client --read-timeout 0.05 --max-attempts 2 demo timeout
poetry run http-client demo server-error
poetry run http-client demo invalid-json
```

Los dos primeros escenarios consumen mocks de uso limitado. Reinstala los fixtures para repetir las secuencias iniciales. `demo timeout` usa la respuesta lenta de un segundo. Con el timeout de lectura predeterminado, la respuesta lenta puede completar normalmente.

| Código | Significado |
|---:|---|
| 0 | Operación completada. Una demo asíncrona puede incluir errores individuales en su JSON |
| 1 | Error inesperado de ejecución |
| 2 | Argumentos no reconocidos o incompletos |
| 3 | Configuración o endpoint inválido |
| 4 | Fallo de transporte |
| 5 | Timeout sin reintento o deadline asíncrono |
| 6 | Estado HTTP no exitoso |
| 7 | Intentos o presupuesto de reintentos agotados |
| 8 | Descarga inválida, tamaño excedido o error de E/S |
| 9 | Integridad no verificada |
| 10 | Respuesta incompatible con el contrato |
| 130 | Interrupción de teclado |

## Configuración y seguridad

La precedencia es CLI, variables de entorno, `config/application.yaml` y defaults. Con `--config PATH` se elige otro YAML y con `show-config` se puede revisar el resultado. Si se ejecuta fuera del directorio del proyecto, proporciona el YAML explícitamente o usa los defaults. El directorio de salida relativo se interpreta desde el directorio de trabajo. Las variables admitidas tienen prefijo `HTTP_CLIENT_` y sufijos `BASE_URL`, `ADMIN_URL`, `LOG_LEVEL`, `CONNECT_TIMEOUT`, `READ_TIMEOUT`, `MAX_ATTEMPTS` y `OUTPUT_DIRECTORY`.

La validación TLS está activa por defecto y Smocker HTTP solo se publica en loopback. Se rechazan URLs de origen con credenciales y endpoints que puedan cambiar la autoridad. Las redirecciones se tratan como error y se omite la configuración de proxies del entorno. Usa únicamente orígenes de confianza. Esta validación sintáctica no garantiza protección contra SSRF o DNS rebinding si se permite elegir un host externo. [HTTP, TLS y timeouts](docs/HTTP_FUNDAMENTALS.md)

Los logs JSON se escriben en stderr y, con `--log-file logs/client.log`, también en un archivo rotatorio. Incluyen el identificador enviado en `X-Correlation-ID`, los intentos y los contadores de transporte de la sesión. Los mensajes operativos omiten URLs completas, queries, headers de autenticación y cuerpos. stdout queda disponible para los resultados JSON.

## Pruebas y rendimiento

```bash
poetry run isort --check-only src scripts tests
poetry run black --check src scripts tests
poetry run ruff check src scripts tests
poetry run mypy src scripts tests
poetry run pyright src scripts tests
poetry run pytest -W error
RUN_SMOCKER=1 RUN_LOCAL_HTTP=1 poetry run pytest \
  --cov=lab_07_01_resilient_http_client --cov-branch \
  --cov-report=term-missing --cov-report=xml --cov-report=html \
  --junitxml=junit.xml -W error
```

La suite completa ejecutó **105 pruebas**, todas aprobadas y sin advertencias, con **96,46 % de cobertura combinada** frente al mínimo de 95 %. La suite sin red obtuvo 103 aprobadas y dos omitidas.

La primera suite omite dos casos de red por diseño. La suite completa requiere el Smocker dedicado con mocks registrados y permiso para abrir un puerto efímero local. Incluye pruebas con RESPX, MockTransport, sockets locales reales, streaming cancelado y fixtures Smocker. [Arquitectura y decisiones](docs/ARCHITECTURE.md)

```bash
poetry run python scripts/benchmark_streaming.py --mib 10 --chunks 8192 65536 262144
```

Medición real de 10 MiB en macOS ARM64. Las cuatro descargas escribieron **10.485.760 bytes** con el mismo SHA-256 `462a12a876c0364e4f1f3d12ed33dcae125f1198010ff78d8f4c3f4de0412d49`.

| Estrategia | Chunk | Memoria actual Python (bytes) | Pico Python (bytes) | Tiempo (s) |
|---|---:|---:|---:|---:|
| Respuesta completa | — | 10.514.403 | 21.025.300 | 0,0223 |
| Streaming | 8 KiB | 14.801 | 513.739 | 0,0288 |
| Streaming | 64 KiB | 13.465 | 594.767 | 0,0204 |
| Streaming | 256 KiB | 13.513 | 955.215 | 0,0157 |

`tracemalloc` mide asignaciones Python y puede incluir actividad del servidor local en el mismo proceso. El RSS y las asignaciones nativas requieren otras herramientas. Los tiempos son observaciones de una corrida con loopback y disco local. La elección de chunk depende de memoria, frecuencia de escrituras y comportamiento de red.
