# Estrategia de pruebas

```mermaid
flowchart TD
    E2E["aiohttp y Uvicorn en loopback"] --> Integration["ASGI, SQLAlchemy, SQLite y PostgreSQL"]
    Integration --> Unit["Dominio y servicios aislados"]
    Properties["Hypothesis"] --> Unit
```

| Nivel | Aislamiento y alcance |
|---|---|
| Unitario | Entidades transitorias, estados parametrizados, dinero y doble del repositorio de órdenes. |
| Integración | HTTPX ASGI, SQLite temporal migrado para la API, SQLite en memoria para regresiones de servicios y PostgreSQL con un esquema único por prueba. |
| E2E | aiohttp en un puerto efímero, SQLite migrado y lifespan de un Uvicorn temporal. Dos cuentas verifican propiedad y otra orden pendiente ejercita DELETE. |
| Propiedades | Entradas generadas para precisión decimal, cantidades, UUID, Unicode, validación, estados y conservación de auditoría e importes. |

El scope `function` aísla sesiones, usuarios y clientes mutables. El scope `module` comparte la ruta inmutable de Alembic. El scope `session` comparte una fecha UTC fija. La fixture factory `order_factory` entrega una función que crea una orden persistida para los datos de esa prueba. El fixture parametrizado de estados ejecuta el mismo escenario para procesamiento y completada. Los fixtures con `yield` cierran clientes, engines y esquemas en sus bloques de limpieza. Cada worker PostgreSQL obtiene su propia Session.

| Doble | Ejemplo |
|---|---|
| Dummy | Sesión autospecced que se pasa al constructor simulado del repositorio. |
| Stub | Reloj parcheado con una fecha UTC fija. |
| Fake | Diccionario local que devuelve una orden por par de identificador y propietario. |
| Spy | Mock registrado en `after_flush` para observar que un reenvío no emite escrituras. |
| Mock | Repositorio `create_autospec(..., spec_set=True)` que verifica el filtro propietario y lock. Un fallo SQL inyectado tras el flush comprueba rollback real. |

`MagicMock` simula el context manager del servicio aislado. `patch` reemplaza símbolos donde el servicio los usa y `patch.object` observa si se invoca la transición. `return_value` y `side_effect` controlan resultados y fallos. Las aserciones de interacciones comprueban propiedades observables del límite de persistencia.

## Selección y reproducción

```bash
poetry run pytest -m unit
poetry run pytest -m integration
poetry run pytest -m property
poetry run pytest -m e2e
poetry run pytest -m postgresql
poetry run pytest -m security
poetry run pytest -m regression
poetry run pytest -m 'not slow and not postgresql'
HYPOTHESIS_PROFILE=ci poetry run pytest -m property -W error
poetry run pytest -m property --hypothesis-seed=1234
```

Para PostgreSQL configura `OMS_TEST_DATABASE_URL` con una base dedicada `*_test`. Las categorías se superponen. Hypothesis ejecuta ejemplos dentro de cada prueba recolectada. El perfil `dev` permite hasta 100 ejemplos generados por propiedad y conserva su base local. El perfil `ci` permite hasta 200 y deriva la semilla de la prueba. Reproduce un fallo con el ejemplo reducido que imprime Hypothesis o con el decorador de reproducción que indique la herramienta. Agrega el caso reducido como `@example` cuando represente una regresión.

La cobertura de sentencias indica qué instrucciones se ejecutaron. La de ramas indica qué destinos se ejercitaron. La combinada suma ambos numeradores y denominadores. Un porcentaje alto puede coexistir con aserciones incompletas o interacciones que no se modelaron. El umbral combinado sigue en 95 %.
