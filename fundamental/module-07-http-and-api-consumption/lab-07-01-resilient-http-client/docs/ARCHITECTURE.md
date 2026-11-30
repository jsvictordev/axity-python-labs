# Arquitectura y políticas del cliente HTTP

```mermaid
flowchart LR
    A["CLI y YAML validado"] --> B["Servicios de productos e inventario"]
    A --> C["Descargas sync y async"]
    B --> D["HTTPX reutilizable"]
    C --> D
    D --> E["Status, timeouts y reintentos"]
    E --> F["Origen configurado o Smocker"]
    F --> G["Validación JSON"]
    F --> H["Temporal, longitud y SHA-256"]
    H --> I["Publicación por link o replace"]
    D --> J["Eventos y contadores"]
```

| Archivo | Responsabilidad |
|---|---|
| `config.py` | Configuración tipada y segura con Pydantic y YAML |
| `client.py` | Resolver endpoints, construir clientes HTTPX, ejecutar operaciones y registrar métricas |
| `resilience.py`, `errors.py` | Estado del reintento, clasificación y excepciones seguras |
| `services.py` | Dataclasses de producto, inventario y páginas, validación y workers |
| `download.py` | Streaming, límite, integridad, progreso, temporales y cancelación |
| `comparison.py` | Comparaciones con Requests y Aiohttp |
| `observability.py` | JSON operativo y logging rotatorio |
| `smocker.py` | Administración local protegida y registro de fixtures YAML |
| `main.py`, `__main__.py` | Comandos, presentación y códigos de salida |
| `scripts/` | Administración y benchmark con servidor loopback |
| `tests/` | Contratos, reintentos, streaming, CLI e integración |

## Reintentos

Solo el cliente orquesta los intentos. Los servicios y los descargadores entregan una operación a esa capa, y el transporte predeterminado no agrega otro ciclo de reintentos. Un máximo de cuatro intentos equivale a una ejecución inicial y hasta tres reintentos. La respuesta fallida se cierra antes de esperar.

`delay = min(initial_delay × factor ** (retry - 1), max_delay)` se implementa con un acumulador limitado. Se usa Full Jitter opcional, entre cero y el delay calculado. Reduce la sincronización de clientes que intentan reconectar al mismo tiempo. Un `Retry-After` válido, en segundos o en fecha HTTP, se toma como mínimo, incluso si supera el cap del backoff. Cuando excede el presupuesto, la operación termina sin esperar. Los valores inválidos se ignoran y una fecha pasada equivale a cero. Las pruebas inyectan reloj, espera y fuente de aleatoriedad.

Se reintentan fallos de conexión o lectura, timeout de conexión/lectura, `RemoteProtocolError`, truncamiento detectable y los estados aprobados. Un certificado inválido, los errores de escritura, la espera de pool, los errores HTTP permanentes y los errores de validación no disparan replay. Las escrituras no se reintentan automáticamente, porque un timeout no prueba que el servidor haya descartado la operación. El presupuesto se mide con reloj monotónico y los contadores distinguen operaciones lógicas, intentos efectuados y reintentos programados.

## Servicios y concurrencia

Los contratos usan `Decimal` desde cadenas para el precio, enteros que excluyen booleanos y fechas de inventario con zona, normalizadas a UTC. Se valida un JSON compatible con su media type. La página debe devolver su número y tamaño solicitados. El generador valida el límite y el total anunciado antes de seguir, detecta cambios de total y detiene la lectura al completar la última página. Numera localmente los endpoints. Al consumir el generador se conserva una página a la vez, aunque el CLI reúne el resultado de `--all-pages` para mostrar una única matriz.

El cliente asíncrono utiliza una sesión, `TaskGroup`, iteración compartida y semáforo para limitar el número de workers. Se conserva el orden original y cada error esperado se devuelve en su posición. Errores inesperados y cancelación salen del grupo. Es concurrencia de E/S sobre un event loop.

## Descargas

```mermaid
flowchart TD
    A["Validar destino bajo directorio elegido"] --> B["GET con Accept-Encoding identity"]
    B --> C["Validar status, codificación y longitud declarada"]
    C --> D["Escribir chunks y actualizar SHA-256"]
    D --> E["Verificar longitud real y checksum"]
    E --> F["Cerrar y publicar"]
    D -->|Interrupción recuperable| G["Eliminar temporal y reintentar desde cero"]
    C -->|Rechazo| H["Sin archivo final"]
    E -->|Fallo de integridad| H
```

El directorio de salida proviene de configuración de confianza. Solo se permiten nombres simples ASCII con extensiones CSV, JSON, BIN o TXT. El nombre sugerido por el servidor queda fuera de la decisión. Se rechazan enlaces simbólicos y destinos existentes sin permiso de reemplazo. La publicación usa `os.link` para creación exclusiva o `os.replace` con `--overwrite`, siempre desde un temporal vecino. El sistema de archivos debe soportar el enlace duro y la comprobación previa de rutas presupone que otros procesos no cambian la estructura de directorios de forma maliciosa.

El cliente pide `identity` y rechaza otras codificaciones. Así, el tamaño declarado y los bytes escritos son comparables cuando el header está presente. El límite se comprueba además por bytes reales. Un archivo vacío es admisible si coincide con la longitud y digest esperados. Con longitud desconocida el usuario ve bytes, velocidad y tiempo, con porcentaje y ETA disponibles solo cuando se pueden calcular. Las actualizaciones se limitan por reloj y se informa el estado final. El hash se actualiza por chunk. Las peticiones JSON pequeñas de los servicios se leen completas.

La versión asíncrona conserva los bytes en lotes pequeños y envía cada escritura a `asyncio.to_thread`. Ante cancelación, espera a que termine una escritura en curso antes de cerrar y limpiar. Las descargas reintentadas crean un temporal distinto. El archivo final se publica después de validar y cerrar la respuesta. El resultado contiene destino, bytes, checksum, duración, intentos, tipo de contenido y versión HTTP.

## Tipado y observabilidad

Se usan alias `Literal` de métodos, un protocolo de espera, un protocolo de escritura binaria y un `TypedDict` para campos de evento. Las colecciones públicas distinguen Mapping, Sequence, Iterator y Awaitable. Black, isort, Ruff, mypy estricto y Pyright se aplican a código, pruebas y scripts.

La sesión reutiliza el identificador de correlación en sus peticiones, eventos y resumen. Los contadores incluyen operaciones lógicas, intentos, reintentos programados, respuestas HTTP no exitosas, fallos de transporte, timeouts, bytes publicados y protocolos efectivamente observados. La duración acumulada corresponde a operaciones, por lo que en concurrencia puede superar el tiempo de pared de la sesión.
