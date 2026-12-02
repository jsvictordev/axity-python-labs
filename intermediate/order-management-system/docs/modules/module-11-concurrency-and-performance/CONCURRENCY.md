# Concurrencia aplicada al OMS

La **concurrencia** deja progresar varias tareas en un intervalo. El **paralelismo** ejecuta trabajo simultáneo en varios núcleos. Una consulta HTTP pasa parte del tiempo esperando I/O. Una simulación de ingresos emplea CPU en operaciones Python. La elección depende de la carga, el costo de coordinación, el aislamiento y las mediciones.

| Problema | Estrategia | Motivo |
|---|---|---|
| Pocas operaciones rápidas | Secuencial | Orden directo y poco overhead |
| Cliente HTTP bloqueante existente | ThreadPoolExecutor | Las esperas de I/O se solapan |
| Muchas consultas HTTP asíncronas | asyncio | Las coroutines ceden el control al esperar I/O |
| Cálculos intensivos en Python puro | ProcessPoolExecutor | Cada proceso ejecuta con su propio intérprete y memoria |
| Cálculos pequeños | Medir primero la versión secuencial | Arranque, IPC y serialización pueden dominar |

## Threads, GIL y coordinación

En CPython 3.12 el GIL limita la ejecución simultánea de bytecode Python dentro de un intérprete. Los threads pueden avanzar durante esperas de I/O. Extensiones nativas pueden liberar el GIL. El GIL tampoco protege invariantes de negocio que requieren varias operaciones. Una carrera ocurre cuando el resultado depende del orden no garantizado de accesos concurrentes. `Lock` protege una sección crítica y `Barrier` sincroniza el inicio de varios threads. Ejecuta `oms concurrency demo --workers 4` para contrastar el total esperado con el contador protegido.

`threading.Thread` deja administrar inicio y join. `ThreadPoolExecutor` administra un conjunto acotado de workers y ofrece `Future` para consultar resultados o errores. El fetcher comparte un cliente HTTPX reutilizable entre threads y conserva orden con `executor.map`. El acumulador de métricas comparte contadores bajo un lock breve y nunca mantiene ese lock durante la red. Un pool limita workers activos. Una `queue.Queue(maxsize=N)` puede además bloquear a un productor cuando el backlog se llena. El lote de este caso ya tiene un límite de entrada y por eso prescinde de la cola.

## Event loop, tareas y backpressure

Una coroutine se construye llamando a una función `async def`. Se ejecuta al esperarla con `await` o programarla como `Task`. El event loop alterna tareas cuando estas esperan I/O. `gather` espera un conjunto de awaitables. `TaskGroup` mantiene su ciclo de vida dentro de un bloque y cancela tareas hermanas ante fallos inesperados.

```mermaid
flowchart LR
    Input["Snapshot inmutable"] --> Unique["Agrupar SKU y aplicar límite"]
    Unique --> Tasks["TaskGroup acotado por lote"]
    Tasks --> Semaphore["Semaphore compartido por instancia ASGI"]
    Semaphore --> Pool["AsyncClient y pool HTTP"]
    Pool --> Outcomes["Resultados en orden de entrada"]
    Tasks --> Deadline["Deadline y cancelación de tareas pendientes"]
    Deadline --> Outcomes
```

El límite de SKU controla el número de tareas de un lote. El semáforo controla intentos activos entre lotes de una instancia ASGI. El pool controla conexiones abiertas y keepalive. Un rate limiter contaría solicitudes por unidad de tiempo, mientras backpressure limita cuánto trabajo se admite o espera. Desplegar varios procesos Uvicorn multiplica el límite por proceso. Para entradas grandes conviene un productor y una cola acotada con workers, o paginar los lotes.

Cada intento usa timeouts de conexión, lectura, escritura y adquisición de conexión. El presupuesto global asíncrono cubre espera del semáforo, red y backoff. Cuando vence, `TaskGroup` finaliza tareas pendientes y el lote conserva resultados completados. La cancelación externa se propaga y los context managers liberan permiso y respuesta. Los GET transitorios se reintentan con backoff y `Retry-After` si cabe en el presupuesto. El permiso se libera durante el backoff. [Coroutines y tareas en Python 3.12](https://docs.python.org/3.12/library/asyncio-task.html) · [Timeouts HTTPX](https://www.python-httpx.org/advanced/timeouts/)

## SQLAlchemy

El endpoint delega la consulta síncrona a `asyncio.to_thread`. El servicio abre, usa y cierra su Session en ese hilo. La carga anticipada de artículos permite proyectar identificadores y cantidades a una tupla de DTOs inmutables antes del fan-out. Los engines administran pools. Con `AsyncSession` el equivalente sería una sesión por tarea, con la misma separación entre transacción y red externa. El acceso lazy de una entidad detached puede fallar. Un query bloqueante dentro del event loop retrasa las demás tareas.

## Procesos, serialización y granularidad

Cada proceso tiene PID, PPID y memoria propia. IPC transporta solicitudes y resultados entre procesos. `spawn` importa un intérprete nuevo y exige workers y entradas serializables. `fork` parte del estado del padre y heredar locks desde una aplicación multithread puede ser problemático. `forkserver` delega fork a un proceso servidor en plataformas compatibles. El benchmark usa `get_context("spawn")` sin cambiar el método global. El punto de entrada ejecutable conserva su guard cuando inicia procesos y las funciones de worker viven a nivel de módulo.

Cada tarea recibe una cohorte inmutable y un rango de escenarios. El resultado parcial contiene conteo, suma, mínimo, máximo y margen. La reducción preserva equivalencia al cambiar estrategia o granularidad. Un rango mayor amortiza la serialización y reduce mensajes, pero puede dar menos trabajo a algunos workers. La ley de Amdahl acota la aceleración según la fracción serial del flujo. Arranque, consolidación y serialización se incluyen en la medición fría y pueden dominar cargas pequeñas. [Multiprocessing en Python 3.12](https://docs.python.org/3.12/library/multiprocessing.html)

Evita compartir Session, operar sobre globals mutables sin sincronización, crear un cliente por SKU, lanzar tareas sin límite, capturar `BaseException` para convertir cancelación en éxito o abrir pools de procesos desde rutas públicas.
