# Proveedor de inventario con Smocker

El perfil opcional `inventory` añade Smocker oficial **0.19.0**, fijado por digest de índice. Se verificó el contenedor `linux/arm64` nativo en Docker Desktop. La imagen también dispone de amd64. Si un entorno necesita emular, configura `platform: linux/amd64` en un override local y reporta ese costo al medir.

| Uso | Puerto del contenedor | Host en loopback | Variable |
|---|---:|---:|---|
| Proveedor simulado | 8080 | 18090 | `SMOCKER_SERVICE_PORT` |
| API administrativa | 8081 | 18091 | `SMOCKER_ADMIN_PORT` |

Compose publica exclusivamente en loopback y mantiene el servicio de PostgreSQL separado. El script verifica readiness con `GET /mocks`, espera de forma acotada y registra el YAML con `POST /mocks`. Si ya hay fixtures, la operación se rechaza para preservar el estado de la instancia. [Definición oficial de mocks](https://smocker.dev/docs/technical-documentation/mock-definition) · [API administrativa](https://smocker.dev/docs/technical-documentation/api)

```bash
docker compose -f infrastructure/docker-compose.yml --profile inventory up -d --no-deps smocker
poetry run python scripts/register_inventory_mocks.py
curl -fsS http://127.0.0.1:18091/mocks
curl -fsS http://127.0.0.1:18090/api/v1/inventory/PROD-001
curl -fsS http://127.0.0.1:18091/history
OMS_TEST_SMOCKER_URL=http://127.0.0.1:18090 REQUIRE_SMOCKER=1 poetry run pytest -m smocker -W error
```

| Producto | Comportamiento |
|---|---|
| PROD-001 | 150 unidades netas, con 20 reservadas informativas |
| PROD-002 | 2 unidades |
| PROD-003 | Cero unidades |
| PROD-004 | Éxito con retraso de 200 ms |
| PROD-005 | HTTP 404 del proveedor |
| PROD-006 | HTTP 503 |
| PROD-007 | JSON inválido |
| PROD-008 | Éxito demorado 6 s, fuera del timeout de lectura predeterminado |
| PROD-009 | Éxito con 30 ms en el primer acceso y 90 ms en accesos posteriores |
| PROD-010 | HTTP 429 con `Retry-After: 1` |

Los SKU 001 a 004 y 009 permiten comparar latencias controladas dentro de un lote. Para medir con respuestas homogéneas y cualquier tamaño, el benchmark usa el proveedor HTTP loopback efímero. La prueba de Smocker comprueba el contrato contra sockets reales, incluyendo el timeout de 008.

Para reiniciar los escenarios del OMS recrea solo su contenedor y registra de nuevo. Al terminar puedes detener el servicio dedicado.

```bash
docker compose -f infrastructure/docker-compose.yml --profile inventory up -d --no-deps --force-recreate smocker
poetry run python scripts/register_inventory_mocks.py
docker compose -f infrastructure/docker-compose.yml --profile inventory stop smocker
```

Si el puerto ya está ocupado, elige otro con las variables de Compose y actualiza `INVENTORY_PROVIDER_BASE_URL` y la URL de pruebas. Si usas un puerto administrativo distinto, el script acepta `--port`. El historial sirve para confirmar qué fixture respondió. Los 404 de Smocker no equivalen a órdenes no encontradas en el OMS.
