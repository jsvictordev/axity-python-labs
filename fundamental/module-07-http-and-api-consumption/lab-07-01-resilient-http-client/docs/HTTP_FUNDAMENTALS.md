# HTTP, clientes y comportamiento de red

## Peticiones y respuestas

Una petición reúne un método, una ruta, query parameters, encabezados y, cuando corresponde, cuerpo. La base se valida como origen y la aplicación añade solo endpoints permitidos. Los IDs de producto son parámetros de ruta validados. HTTPX codifica los query parameters a partir de un mapa, y `json_data` serializa un cuerpo JSON y asigna su tipo. `Accept` describe el formato que acepta el consumidor. `Content-Type` identifica el formato enviado. El cliente agrega `User-Agent` y `X-Correlation-ID`. `Authorization` puede transportar credenciales con TLS hacia un proveedor de confianza. Los mocks usan datos ficticios y el laboratorio no requiere tokens.

```python
from lab_07_01_resilient_http_client.client import ResilientHttpClient
from lab_07_01_resilient_http_client.config import Settings

with ResilientHttpClient(Settings()) as client:
    response = client.request(
        "GET", "/api/v1/products",
        params={"page": 1, "page_size": 10},
        headers={"Accept": "application/json"},
    )
    print(response.status_code, response.http_version)
```

| Método | Intención habitual | Política del laboratorio |
|---|---|---|
| GET | Leer una representación | Puede reintentarse por condiciones transitorias |
| HEAD | Consultar encabezados | Puede reintentarse |
| POST | Crear o solicitar un procesamiento | Un intento |
| PUT | Crear o reemplazar la representación | Un intento, incluso cuando la operación remota sea idempotente |
| PATCH | Cambiar una parte del recurso | Un intento |
| DELETE | Eliminar un recurso | Un intento |
| OPTIONS | Consultar capacidades | Un intento |

| Estado | Tratamiento |
|---|---|
| 200 | Éxito de transporte. Todavía se valida el contrato |
| 201 | Recurso creado, aceptado por la capa HTTP 2xx |
| 204 | Éxito sin cuerpo. El lector JSON devuelve `None` |
| 206 | Respuesta parcial. La descarga completa la rechaza |
| 3xx | El cliente no sigue la redirección |
| 400, 401, 403, 404, 409, 422 | Error permanente en la política de ejemplo |
| 408, 429, 500, 502, 503, 504 | Transitorio configurable para GET y HEAD |

`raise_for_status()` produce `HTTPStatusError` ante una respuesta no exitosa. Los ejemplos con las otras bibliotecas muestran la operación equivalente. HTTPX tiene `RequestError` para fallos relativos a la petición, `TransportError` para errores de transporte y `TimeoutException` para fases agotadas. El cliente principal inspecciona estado y headers de error antes de leer el cuerpo. Los errores de transporte traducidos conservan la causa mediante `raise ... from`. [API de HTTPX](https://www.python-httpx.org/api/)

## Tiempo, conexiones y TLS

- **Connect** limita la fase de conexión, incluida la negociación que requiere el transporte.
- **Read** limita la espera de datos del servidor. Un flujo que sigue entregando bytes puede durar más que el límite por lectura.
- **Write** acota las operaciones de envío al servidor.
- **Pool** limita la espera hasta conseguir una conexión disponible.
- **Presupuesto síncrono** usa reloj monotónico y recorta cada timeout de fase al tiempo restante. Evita iniciar un intento tardío, aunque una operación bloqueada o una sucesión de fases puede prolongar la ejecución.
- **Deadline asíncrono** usa `asyncio.timeout` alrededor de cada operación lógica, incluidos intentos y esperas. Una escritura local en un hilo se deja terminar antes de liberar su archivo cuando hay cancelación.

Un cliente abierto puede reutilizar conexiones TCP y sesiones TLS. Los límites acotan las conexiones totales, keep-alive y su expiración. HTTP/1.1 transporta solicitudes normalmente en conexiones reutilizadas. HTTP/2 puede multiplexar varios streams y comprimir encabezados. HTTPX habilita la capacidad con el extra `http2` y negocia el protocolo con el servidor. Consultar `response.http_version` muestra el protocolo efectivo. Smocker en loopback respondió **HTTP/1.1** durante la validación. [Timeouts](https://www.python-httpx.org/advanced/timeouts/) · [HTTP/2 en HTTPX](https://www.python-httpx.org/http2/)

HTTPS usa un handshake TLS y valida que un certificado confiable corresponda al hostname. Ante una CA local de desarrollo, configura una confianza explícita en el entorno del cliente. Deshabilitar la verificación elimina una protección de identidad. Smocker se reserva para loopback HTTP sin credenciales.

| Característica | Requests 2.34.2 | Aiohttp 3.14.5 | HTTPX 0.29.0 |
|---|---|---|---|
| API usada | Síncrona | Asíncrona | Ambas |
| Pool | `Session` | `ClientSession` y conector | `Client` y `AsyncClient` |
| Streaming | `iter_content` | `iter_chunked` | `iter_bytes` y `aiter_bytes` |
| Timeouts | Par connect/read del ejemplo | `ClientTimeout` | Connect, read, write y pool |
| Protocolo en esta configuración | HTTP/1.1 | HTTP/1.1 | HTTP/1.1 con Smocker, HTTP/2 opcional con servidor compatible |
| Context managers | Sí | Asíncronos | Ambos |

HTTPX concentra las dos modalidades con una API parecida. Requests conviene para scripts síncronos con su ecosistema. Aiohttp ofrece una API asíncrona específica y conexiones compartidas mediante una sesión. El ejercicio de comparación usa sesiones reutilizadas y operaciones pequeñas, sin otra capa de reintentos. [Requests avanzado](https://requests.readthedocs.io/en/latest/user/advanced/) · [Referencia Aiohttp 3.14](https://docs.aiohttp.org/en/stable/client_reference.html)

## Range e integridad

`Range: bytes=N-` solicita una porción. El servidor puede anunciar `Accept-Ranges`, responder 206 con `Content-Range`, o señalar un rango inválido con 416. `ETag` identifica una representación y `If-Range` permite condicionar la continuación a su identidad. Un 200 significa una representación completa y no se debe anexar a una descarga parcial. Este laboratorio descarga desde cero después de una interrupción. Calcular SHA-256 confirma igualdad con una referencia confiable. Obtener el digest del mismo proveedor no confiable no autentica el contenido.
