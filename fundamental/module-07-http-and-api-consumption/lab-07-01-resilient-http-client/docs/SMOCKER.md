# Smocker local

Compose usa la imagen oficial `ghcr.io/smocker-dev/smocker:0.19.0` fijada también por digest de índice. El manifiesto verificado ofrece linux/arm64 y linux/amd64, y la ejecución de este laboratorio se hizo en Docker Desktop ARM64 nativo. Los puertos publicados se limitan a 127.0.0.1. [Release 0.19.0](https://github.com/smocker-dev/smocker/releases/tag/0.19.0) · [Puertos y guía](https://smocker.dev/docs/guide/getting-started)

| Puerto del contenedor | Host predeterminado | Variable Compose | Uso |
|---:|---:|---|---|
| 8080 | 18080 | `SMOCKER_SERVICE_PORT` | Solicitudes simuladas |
| 8081 | 18081 | `SMOCKER_ADMIN_PORT` | Administración local |

Al cambiar puertos, ajusta `HTTP_CLIENT_BASE_URL` y `HTTP_CLIENT_ADMIN_URL` o el YAML. Usa una instancia dedicada para el laboratorio. Desde el proyecto:

```bash
docker compose -f infrastructure/docker-compose.yml up -d
poetry run python scripts/register_mocks.py
poetry run python scripts/register_mocks.py mocks
poetry run python scripts/register_mocks.py history
```

`GET /mocks` verifica disponibilidad y estado. `POST /mocks` carga los siete archivos como un documento YAML en la sesión `axity-lab-07-01`. Al registrar se rechaza una instancia que ya tiene mocks activos. `GET /history` devuelve el historial de la sesión. `GET /sessions` comprueba el marcador de identidad y la ausencia de sesiones ajenas con datos antes de ejecutar `POST /reset`. La administración requiere loopback, timeout y redirecciones deshabilitadas. Un error de transporte o validación devuelve código distinto de cero. [API administrativa](https://smocker.dev/docs/technical-documentation/api)

```bash
poetry run python scripts/reset_mocks.py
poetry run python scripts/register_mocks.py
```

| Fixture | Endpoints y comportamiento |
|---|---|
| `products.yaml` | Salud, listado por defecto y productos `PROD-001` a `PROD-003`, más 404 en `UNKNOWN` |
| `inventory.yaml` | Inventario `PROD-001`, con timestamp que incluye offset |
| `pagination.yaml` | Páginas numeradas con tamaños de ejemplo 1, 2, 3, 5, 10 y 20 |
| `errors.yaml` | 401, 403, 500, 503 y JSON mal formado |
| `timeouts.yaml` | Una respuesta que Smocker demora un segundo |
| `retries.yaml` | 503→503→200 y 429 con `Retry-After: 1`→200 |
| `downloads.yaml` | `catalog.csv` y `report.json` |

Smocker prioriza al último mock registrado. Cada ruta secuencial registra primero su recuperación y después el error con `context.times`. Se verificaron ambas secuencias y las consultas con parámetros de página. El servidor local de pruebas complementa Smocker para cuerpos grandes, cierres prematuros y respuestas sin `Content-Length`. MockTransport y RESPX prueban determinísticamente clasificación, budgets, jitter y rechazo de redirecciones. [Definición de mocks](https://smocker.dev/docs/technical-documentation/mock-definition)

Para apagar el contenedor dedicado al terminar, ejecuta `docker compose -f infrastructure/docker-compose.yml stop` desde el laboratorio.
