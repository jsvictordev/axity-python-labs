# Lab 03.02 — Batch Generators and Context Managers

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Poetry 2.5.1](https://img.shields.io/badge/Poetry-2.5.1-60A5FA)
![112 pruebas aprobadas](https://img.shields.io/badge/pruebas-112%20aprobadas-brightgreen)
![Cobertura combinada 100%](https://img.shields.io/badge/cobertura%20combinada-100.00%25-brightgreen)

## 1. Información general

| Campo | Valor |
|---|---|
| Nivel | Fundamental |
| Módulo | 03 · Functions and Pythonic Programming |
| Laboratorio | 03.02 · Batch Generators and Context Managers |
| Paquete | `lab_03_02_batch_generators_context_managers` |
| Comando | `batch-demo` |
| Entorno verificado | macOS arm64, Python 3.12.16 y Poetry 2.5.1 |

El laboratorio simula órdenes comerciales y calcula estadísticas de forma incremental. El problema surge cuando cargar el conjunto completo en memoria deja de ser práctico. El ejercicio conserva los totales de negocio con un búfer de tamaño configurable y mide el costo de generar, validar y procesar los mismos datos con dos estrategias.

## 2. Objetivos y alcance

- Implementar el protocolo de iteración con una clase y explicar cómo `yield` simplifica la misma tarea.
- Consumir una fuente de una sola pasada en lotes que conservan orden, duplicados y el remanente final.
- Distinguir las comprensiones de lista, diccionario y conjunto de las expresiones generadoras.
- Encadenar fuentes, filtros y transformaciones mediante `yield from` y evaluación perezosa.
- Medir bloques con `with`, `__enter__`, `__exit__` y `contextlib.contextmanager`, incluso ante errores.
- Comparar tiempo, rendimiento y pico de asignaciones rastreadas sin depender de umbrales de velocidad en las pruebas.

La aplicación es síncrona e interactiva. La biblioteca estándar aporta `itertools`, `contextlib`, `dataclasses`, `time.perf_counter()` y `tracemalloc`. Poetry administra el entorno. Pytest, pytest-cov, Black, isort y Ruff se usan durante el desarrollo.

## 3. Iterables, iteradores y generadores

Un iterable ofrece acceso a sus elementos a través de `iter()`. Una lista o un rango pueden producir un iterador nuevo por recorrido. Un iterador mantiene su posición, devuelve su propia instancia con `iter()` y entrega el siguiente valor mediante `next()`. Al agotarse lanza `StopIteration`. Un bucle `for` usa ese protocolo y finaliza al recibir la señal. `BatchIterator` lo implementa con `__iter__` y `__next__`.

```mermaid
flowchart LR
    A["Iterable"] -->|"iter(fuente)"| B["Iterador con estado"]
    B --> C["next(iterador)"]
    C -->|"Hay elementos"| D["Valor o lote"]
    D --> C
    C -->|"Fuente agotada"| E["StopIteration"]
```

Un generador es un iterador que conserva automáticamente el estado de una función suspendida. `yield` entrega un valor y pausa su ejecución. `return` termina el recorrido, con un valor opcional accesible mediante `StopIteration.value` al avanzar explícitamente. `yield from` delega el recorrido a otro iterable y permite conectar fuentes de forma ordenada.

```mermaid
stateDiagram-v2
    [*] --> Creado
    Creado --> Ejecutando: primer next
    Ejecutando --> Suspendido: yield
    Suspendido --> Ejecutando: siguiente next
    Ejecutando --> Agotado: return o fin
    Ejecutando --> Agotado: excepción propagada
    Agotado --> [*]
```

`batch_generator` valida el tamaño al invocarse. La función interna que contiene `yield` obtiene el iterador y empieza a leer en el primer avance. `generate_orders` valida la cantidad en su primer avance. Las expresiones generadoras de filtrado y transformación obtienen el iterador exterior al crearse y ejecutan sus expresiones conforme se consumen los registros. Las excepciones de la fuente se propagan al consumidor.

```python
from itertools import batched, count, islice

from lab_03_02_batch_generators_context_managers.generators import batch_generator

list(batch_generator(range(1, 11), 3))
# [[1, 2, 3], [4, 5, 6], [7, 8, 9], [10]]

list(islice(batch_generator(count(1), 3), 2))
# [[1, 2, 3], [4, 5, 6]]

list(batched(range(1, 6), 2))
# [(1, 2), (3, 4), (5,)]
```

Una alternativa idiomática es extraer cada grupo con `list(islice(iterador, tamaño))` hasta que devuelva una lista vacía. `itertools.batched`, disponible en Python 3.12, produce tuplas e incluye el grupo incompleto. La implementación del laboratorio produce listas y muestra el punto de suspensión con `yield`. [Documentación de itertools](https://docs.python.org/3.12/library/itertools.html)

```mermaid
flowchart TD
    A["Leer hasta b elementos"] --> B{"¿Hay elementos?"}
    B -->|Sí| C["Entregar lista"]
    B -->|No| E["Fin"]
    C --> D{"¿Lote completo?"}
    D -->|Sí, al pedir otro lote| A
    D -->|No, se alcanzó el fin| E
```

## 4. Comprensiones

| Función | Construcción | Evaluación y resultado |
|---|---|---|
| `completed_ids` | Comprensión de lista | Filtra y extrae IDs de órdenes completadas en orden de entrada |
| `quantities_by_id` | Comprensión de diccionario | Construye un índice inmediato. Para un ID repetido prevalece su última cantidad |
| `unique_customers` | Comprensión de conjunto | Elimina duplicados al acumular IDs de clientes |
| `order_amounts` | Expresión generadora | Calcula cada importe cuando se pide el elemento |

Las tres primeras consumen toda la fuente al invocarse. Para aplicar varias consultas independientes sobre una fuente de una sola pasada, crea una fuente nueva por consulta. La CLI reutiliza una lista de seis órdenes como muestra.

## 5. Context managers y temporización

`with` llama a `__enter__`, asigna su valor a la variable de `as` y llama a `__exit__` al salir del bloque. Ante una excepción, `__exit__` recibe su tipo, valor y traceback. `Timer` registra la lectura final y devuelve implícitamente `None`, por lo que el error del bloque continúa propagándose.

```mermaid
sequenceDiagram
    participant App as Código consumidor
    participant Timer
    participant R as Reloj
    App->>Timer: __enter__()
    Timer->>R: lectura inicial
    Timer-->>App: Timing
    App->>App: ejecutar bloque
    App->>Timer: __exit__(tipo, valor, traceback)
    Timer->>R: lectura final
    Timer-->>App: duración en Timing y propagación del error si existe
```

`execution_timer` usa `@contextmanager`. La entrada avanza el generador a su único `yield`. Al salir, el decorador lo reanuda o inyecta en ese punto la excepción del bloque. `finally` registra la duración en ambos casos. [Documentación de contextlib](https://docs.python.org/3.12/library/contextlib.html#contextlib.contextmanager)

```mermaid
flowchart LR
    A["Entrar y leer el reloj"] --> B["yield Timing"]
    B --> C["Ejecutar bloque"]
    C -->|Salida normal| D["Reanudar generador"]
    C -->|Error| E["Inyectar y propagar excepción"]
    D --> F["finally registra la duración"]
    E --> F
```

Ambos usan `perf_counter()`, un reloj de alta resolución adecuado para diferencias de tiempo transcurrido. `Timing` conserva `label`, `started`, `finished` y `elapsed` en segundos. Durante el bloque, `finished` y `elapsed` valen `None`. El reloj configurable permite pruebas sin esperas. Si falla la lectura final mientras se propaga un error del bloque, se añade una nota al error original. [Documentación de time.perf_counter](https://docs.python.org/3.12/library/time.html#time.perf_counter)

Puedes reutilizar una instancia de `Timer` de forma secuencial. Cada entrada reinicia el mismo objeto de medición, así que guarda el valor de `elapsed` si quieres conservar una lectura previa. La instancia rechaza el anidamiento consigo misma. Para anidar mediciones usa instancias separadas. Cada llamada a `execution_timer` crea un context manager de un solo uso.

```python
from lab_03_02_batch_generators_context_managers.context_managers import (
    Timer,
    execution_timer,
)

with Timer("Batch processing") as class_timing:
    sum(range(1000))

with execution_timer("Data processing") as generator_timing:
    sum(range(1000))

print(class_timing.elapsed, generator_timing.elapsed)
```

## 6. Arquitectura y archivos

```mermaid
flowchart TD
    CLI["main · menú"] --> DEMO["iterators · generators · comprehensions"]
    CLI --> CFG["validators · ProcessingConfig"]
    CLI --> BENCH["benchmarks · trazado y comparación"]
    BENCH --> PROC["batch_processor · agregación"]
    CLI --> PROC
    BENCH --> DATA["simulated_data · órdenes"]
    CLI --> DATA
    BENCH --> TIMER["context_managers · medición"]
    PROC --> TIMER
    PROC --> GEN["generators · lotes"]
    PROC --> CFG
    CFG --> ERR["exceptions · errores del laboratorio"]
```

```text
lab-03-02-batch-generators-context-managers/
├── .gitignore
├── README.md
├── poetry.lock
├── poetry.toml
├── pyproject.toml
├── src/
│   └── lab_03_02_batch_generators_context_managers/
│       ├── __init__.py
│       ├── batch_processor.py
│       ├── benchmarks.py
│       ├── comprehensions.py
│       ├── context_managers.py
│       ├── exceptions.py
│       ├── generators.py
│       ├── iterators.py
│       ├── main.py
│       ├── simulated_data.py
│       └── validators.py
└── tests/
    ├── conftest.py
    ├── test_batch_processor.py
    ├── test_benchmarks.py
    ├── test_comprehensions.py
    ├── test_context_managers.py
    ├── test_generators.py
    ├── test_iterators.py
    ├── test_main.py
    ├── test_simulated_data.py
    └── test_validators.py
```

| Archivo | API y responsabilidad |
|---|---|
| `__init__.py` | Identifica el paquete |
| `exceptions.py` | `LabError` es la raíz. `ConfigurationError` representa parámetros inválidos y `InvalidBatchSizeError` especializa el caso de lotes. `ProcessingError` representa fallas de registros o de la comparación |
| `validators.py` | `validate_integer`, `validate_batch_size`, `validate_record_count` y `validate_callable` centralizan restricciones. `ProcessingConfig` valida cantidad, tamaño y estado al construirse |
| `iterators.py` | `BatchIterator` expone el protocolo y conserva el estado de agotamiento |
| `generators.py` | `batch_generator` agrupa. `lazy_filter` y `lazy_map` reciben funciones inyectadas. `chain_sources` concatena con `yield from` |
| `comprehensions.py` | Contiene las cuatro consultas descritas en la sección 4 |
| `context_managers.py` | `Timer` y `execution_timer` registran su medición en `Timing` |
| `simulated_data.py` | `Order` describe el diccionario de entrada. `generate_orders` genera la fuente reproducible |
| `batch_processor.py` | `process_orders` produce `ProcessingSummary`. `calculate_amount` es la transformación monetaria predeterminada |
| `benchmarks.py` | `compare_strategies` devuelve `BenchmarkComparison` si coinciden los resúmenes. Cada `BenchmarkRun` conserva las métricas de una estrategia |
| `main.py` | `main` ejecuta el menú y devuelve el código de salida |
| `pyproject.toml` | Define el proyecto, el comando, las herramientas y el umbral de cobertura |
| `poetry.lock` | Fija las versiones resueltas de las dependencias |
| `poetry.toml` | Sitúa el entorno virtual dentro del laboratorio |
| `.gitignore` | Ignora `coverage.xml` en el laboratorio. Las reglas de la raíz cubren el resto de artefactos |
| `README.md` | Describe el ejercicio, su ejecución y las mediciones |
| `tests/conftest.py` | Proporciona cinco órdenes sintéticas compartidas |
| `tests/test_*.py` | Verifican los componentes homónimos. `test_main.py` cubre el menú y la ejecución como módulo |

## 7. Modelo y flujo de procesamiento

Cada orden contiene los identificadores enteros positivos `id`, `customer_id` y `product_id`, una `quantity` positiva, un `unit_price_cents` entero no negativo y un estado válido. La fuente recorre los estados `pending`, `completed`, `cancelled` y `failed` mediante fórmulas deterministas. Genera IDs sintéticos y mantiene intacto el estado aleatorio global.

La unidad monetaria es el centavo. El importe individual se calcula con `quantity * unit_price_cents` y se suma usando aritmética entera exacta. El precio y los importes admiten cero. Para integrar precios decimales externos conviene convertirlos a centavos y acordar previamente una política de redondeo y moneda.

```mermaid
flowchart TD
    A["Fuente de órdenes"] --> B["Obtener lote y contar registros"]
    B --> C{"¿Orden válida?"}
    C -->|No| I["Contar registro inválido"]
    C -->|Sí| F{"¿Coincide el filtro?"}
    F -->|No| G["Contar registro filtrado"]
    F -->|Sí| T["Contar intento y transformar"]
    T -->|Importe válido| S["Contar éxito y acumular unidades y centavos"]
    T -->|Error declarado o importe inválido| R["Contar falla de procesamiento"]
```

| Campo | Significado |
|---|---|
| `total_records` | Órdenes leídas, incluidas las inválidas y filtradas |
| `total_batches` | Lotes no vacíos de la fuente, incluido el último parcial |
| `invalid_records` | Entradas rechazadas por su estructura o sus campos, antes del filtro |
| `filtered_records` | Órdenes válidas que quedaron fuera del estado elegido |
| `processed_records` | Transformaciones intentadas sobre órdenes válidas que pasan el filtro |
| `successful_records` | Transformaciones que devolvieron un importe válido |
| `failed_records` | Transformaciones que lanzaron `ProcessingError` o `ConfigurationError`, o devolvieron un importe inválido |
| `total_quantity` | Unidades de las órdenes transformadas con éxito |
| `total_amount_cents` | Importe acumulado de las transformaciones exitosas |
| `elapsed_seconds` | Tiempo de lectura, validación y agregación dentro del procesador |

Se cumplen `total_records = invalid_records + filtered_records + processed_records` y `processed_records = successful_records + failed_records`. Una orden cuyo estado comercial es `failed` cuenta como éxito si la transformación devuelve un importe válido. Los errores inesperados del transformador o de la fuente abortan y se propagan, sin devolver un resumen parcial. `ProcessingConfig.record_count` controla la creación de la fuente en la CLI y el benchmark. `process_orders` consume el iterable recibido hasta agotarlo.

## 8. Instalación, CLI y mantenimiento

Desde la raíz del repositorio:

```bash
cd fundamental/module-03-functions/lab-03-02-batch-generators-context-managers
poetry --version
poetry env use /opt/homebrew/bin/python3.12
poetry install
poetry check --lock
poetry run python --version
```

En equipos sin Homebrew en esa ruta, usa `poetry env use python3.12` si el intérprete está en el `PATH`. `poetry env info --path` permite comprobar qué entorno se está usando.

```bash
poetry run batch-demo
poetry run python -m lab_03_02_batch_generators_context_managers.main
```

Las opciones 1 a 5 muestran iteración, generación, comprensiones y los dos temporizadores con muestras pequeñas. La opción 6 procesa órdenes y la 7 compara estrategias. La opción 8 pide cantidad, tamaño de lote y filtro. La 9 muestra la configuración y la 0 cierra la aplicación. El valor predeterminado es 10.000 registros, 100 por lote y todos los estados. La configuración es en memoria y se actualiza al validar los tres valores. El filtro acepta `all`, una entrada vacía o un estado válido, sin distinguir mayúsculas. El fin de entrada devuelve 0 y Ctrl+C devuelve 130.

```bash
printf '8\n12\n5\ncompleted\n6\n0\n' | poetry run batch-demo
```

Este ejemplo configura 12 órdenes en lotes de cinco y selecciona `completed`. El resumen lee 12 registros en 3 lotes, procesa 3, filtra 9 y acumula 8 unidades y 9.796 centavos. La duración varía por ejecución.

```bash
poetry run isort src tests
poetry run black src tests
poetry run isort --check-only src tests
poetry run black --check src tests
poetry run ruff check src tests
poetry run pytest --cov=lab_03_02_batch_generators_context_managers \
  --cov-branch --cov-report=term-missing --cov-report=html --cov-report=xml -W error
```

El único archivo de configuración de pre-commit del repositorio está en Lab 01.02. Se validó su formato y se ejecutó sobre los archivos del Lab 03.02. Sus patrones solo seleccionan archivos de Lab 01.02, por lo que los tres hooks se reportaron como omitidos. Los comandos directos de Black, isort y Ruff validan este laboratorio.

## 9. Pruebas y cobertura

La suite usa parametrización para límites, tipos e iterables, fixtures de órdenes, relojes inyectados, mocks de consola y verificaciones de consumo incremental. Las pruebas de benchmark comprueban equivalencia, cálculos y limpieza de `tracemalloc`, prescindiendo de supuestos sobre qué estrategia es más rápida.

| Componente | Pruebas | Sentencias cubiertas | Ramas cubiertas |
|---|---:|---:|---:|
| Procesador | 12 | 61 / 61 | 12 / 12 |
| Benchmarks | 6 | 44 / 44 | 4 / 4 |
| Comprensiones | 2 | 10 / 10 | 0 / 0 |
| Context managers | 12 | 48 / 48 | 4 / 4 |
| Generadores | 36 | 23 / 23 | 8 / 8 |
| Iteradores | 6 | 22 / 22 | 6 / 6 |
| CLI | 11 | 100 / 100 | 26 / 26 |
| Datos simulados | 3 | 13 / 13 | 2 / 2 |
| Validadores | 24 | 28 / 28 | 6 / 6 |
| Excepciones y paquete | 0 archivos dedicados | 4 / 4 | 0 / 0 |
| **Total** | **112** | **353 / 353** | **68 / 68** |

```mermaid
xychart-beta
    title "Distribución de pruebas por componente"
    x-axis ["Proceso", "Benchmark", "Comprensiones", "Timers", "Generadores", "Iteradores", "CLI", "Datos", "Validación"]
    y-axis "Pruebas" 0 --> 40
    bar [12, 6, 2, 12, 36, 6, 11, 3, 24]
```

```mermaid
xychart-beta
    title "Cobertura combinada por componente"
    x-axis ["Proceso", "Benchmark", "Comprensiones", "Timers", "Generadores", "Iteradores", "CLI", "Datos", "Validación", "Excepciones"]
    y-axis "Porcentaje" 0 --> 100
    bar [100, 100, 100, 100, 100, 100, 100, 100, 100, 100]
```

La ejecución de cobertura registró **112 aprobadas, 0 fallidas y 0 advertencias** en **0,27 s** con `-W error`. La cobertura de sentencias, ramas y combinada fue de **100,00 %**. El umbral combinado es 95 %. Se generaron los informes locales `htmlcov/index.html` y `coverage.xml`.

## 10. Benchmark reproducible

El benchmark crea una fuente nueva para cada estrategia y aplica la misma configuración, validación, transformación y acumulación. Mide desde la creación de la fuente hasta que se obtiene el resumen. Cada estrategia se ejecuta con su propio ciclo de `tracemalloc`, que se cierra mediante `finally`. Si ya existe un trazado, se informa el conflicto para conservar la sesión del llamador. La equivalencia compara los campos funcionales de los resúmenes, que excluyen la duración.

```mermaid
flowchart TD
    C["Misma configuración y datos deterministas"] --> E["Eager materializa toda la fuente"]
    C --> L["Lazy consume por demanda"]
    E --> P1["Procesador por lotes"]
    L --> P2["Procesador por lotes"]
    P1 --> R["Comparar resúmenes funcionales"]
    P2 --> R
```

Resultados de una ejecución por volumen en macOS arm64 con Python 3.12.16. Se usaron lotes de 100 y todos los estados. Las dos estrategias procesaron todos los registros y devolvieron resúmenes equivalentes en las tres mediciones.

| Registros | Eager (s) | Lazy (s) | Pico eager (bytes) | Pico lazy (bytes) | Reducción | Eager (registros/s) | Lazy (registros/s) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.000 | 0,006980 | 0,006631 | 403.591 | 84.600 | 79,04 % | 143.271 | 150.803 |
| 10.000 | 0,071162 | 0,070489 | 4.075.744 | 84.736 | 97,92 % | 140.525 | 141.866 |
| 100.000 | 0,725486 | 0,695788 | 40.782.764 | 84.644 | 99,79 % | 137.839 | 143.722 |

Para repetir la medición, configura el volumen con la opción 8 y ejecuta la opción 7. También se puede llamar directamente a la API:

```python
from lab_03_02_batch_generators_context_managers.benchmarks import compare_strategies
from lab_03_02_batch_generators_context_managers.validators import ProcessingConfig

comparison = compare_strategies(ProcessingConfig(10_000, 100))
print(comparison.memory_reduction_percent)
```

La reducción se calcula como `100 * (pico eager - pico lazy) / pico eager`. Un resultado negativo indica que el pico lazy fue mayor. Una base de cero produce una reducción de cero. El rendimiento divide los registros leídos por el tiempo transcurrido y devuelve cero para duraciones no positivas.

`tracemalloc` mide asignaciones de memoria rastreadas por Python y agrega sobrecarga a la ejecución. El RSS del proceso incluye otras asignaciones. Las cifras dependen del equipo, el volumen, el intérprete y la carga del sistema. La latencia relativa puede variar en ambas direcciones. [Documentación de tracemalloc](https://docs.python.org/3.12/library/tracemalloc.html)

## 11. Complejidad y decisiones técnicas

Con `n` registros, lotes de tamaño `b` y una transformación de costo constante, ambas estrategias tardan `O(n)`. Materializar la lista completa cuesta `O(n)` de memoria adicional. El consumo perezoso conserva hasta un número constante de lotes en tránsito, con espacio `O(min(n, b))` para registros y un número constante de acumuladores. Esta cota supone una fuente y transformaciones que tampoco retienen el historial. Una comprensión de lista, diccionario o conjunto puede crecer hasta `O(n)` según su resultado.

El patrón Iterator separa la lectura del consumidor. La canalización de generadores compone las operaciones sobre la fuente. Context Manager reúne la lectura del reloj y su cierre. La inyección de reloj, filtro y transformación permite probar comportamientos con funciones pequeñas. Las capas de datos, agregación y presentación tienen responsabilidades independientes. Los centavos enteros evitan el redondeo durante la suma.

## 12. Comparación con .NET y Java

| Concepto | Python | .NET / C# | Java |
|---|---|---|---|
| Origen y cursor | `iter()` produce un iterador y puede devolver el mismo objeto para una fuente de una pasada | `IEnumerable<T>.GetEnumerator()` proporciona un `IEnumerator<T>`. `MoveNext()` devuelve un booleano y el elemento se lee en `Current` | `Iterable.iterator()` proporciona un `Iterator`. `hasNext()` consulta disponibilidad y `next()` devuelve el elemento o lanza `NoSuchElementException` |
| Producción diferida | `yield` conserva el estado de ejecución y el generador se agota al consumirlo | `yield return` entrega valores mediante una máquina de estados que implementa las interfaces de enumeración. Un método que devuelve `IEnumerable<T>` puede ofrecer recorridos separados | Los Streams construyen una canalización de operaciones intermedias perezosas, activada por una operación terminal. Un Stream se consume una sola vez |
| Filtro, transformación y lotes | Expresiones generadoras y lotes de listas con `batch_generator` | LINQ sobre `IEnumerable<T>` ofrece operadores diferidos como `Where` y `Select`. `Enumerable.Chunk()` entrega arreglos de hasta el tamaño solicitado | Stream ofrece `filter` y `map`. El laboratorio corresponde a un agrupamiento secuencial que puede componerse sobre `Iterator` |
| Alcance de recursos | `with` invoca la entrada y la salida. El context manager puede inspeccionar o suprimir un error si su contrato así lo establece | `using` invoca `Dispose()` mediante el contrato de `IDisposable`, incluso ante excepciones. `Dispose()` carece de un argumento con la excepción del bloque | `try-with-resources` llama a `AutoCloseable.close()` en orden inverso. Si el bloque y el cierre fallan, el cierre queda registrado como excepción suprimida |
| Duración | Se restan lecturas de `perf_counter()` en segundos | `Stopwatch` administra un cronómetro con operaciones de inicio, parada y consulta del tiempo | Se restan lecturas de `System.nanoTime()` para medir una duración |

Referencias de .NET. [Iteradores y yield](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/statements/yield) · [Enumerable.Chunk](https://learn.microsoft.com/en-us/dotnet/api/system.linq.enumerable.chunk) · [using](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/statements/using) · [Stopwatch](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stopwatch)

Referencias de Java. [Iterator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Iterator.html) · [Streams](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/package-summary.html) · [AutoCloseable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html) · [try-with-resources](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html)

## 13. Limitaciones y uso en producción

- El volumen predeterminado es moderado. La estrategia eager conserva todas las órdenes, así que la memoria disponible limita las corridas grandes, especialmente al probar un millón de registros.
- La comparación ejecuta primero eager y después lazy, en el mismo proceso. Para estudiar ruido, calentamiento o efectos del orden de ejecución conviene repetir y comparar distribuciones.
- El resumen conserva conteos y totales. Si se requiere auditar cada rechazo, envía los errores de forma incremental a un destino con límites y una política de retención.
- En un sistema con E/S conviene cerrar explícitamente los recursos de la fuente, establecer límites y definir políticas de reintento, reanudación y registro de errores.
- Mantén pequeño el tamaño de las muestras que se convierten a listas para mostrar en consola. En fuentes infinitas usa un límite de consumo como `islice`.

## 14. Resolución de problemas

| Síntoma | Comprobación |
|---|---|
| Poetry selecciona otra versión de Python | Ejecuta `poetry env use` con la ruta a Python 3.12 y verifica `poetry run python --version` |
| La instalación falla por red | Comprueba el acceso a PyPI o usa un repositorio de wheels local con las versiones de `poetry.lock` |
| `batch-demo` no se encuentra | Ejecuta `poetry install` desde el directorio del laboratorio y verifica el entorno con `poetry env info` |
| El benchmark informa que `tracemalloc` está activo | Ejecuta la comparación en un proceso sin trazado externo |
| Hay lotes pero se procesaron cero órdenes | Verifica cuántas entradas quedaron en `invalid_records` y `filtered_records` |
| Pre-commit muestra `Skipped` | La configuración existente en Lab 01.02 tiene filtros de ruta propios. Ejecuta los tres controles directos descritos en la sección 8 |

Los archivos regenerables `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.coverage`, `.coverage.*`, `htmlcov/`, `coverage.xml` y `.DS_Store` se excluyen del control de versiones.

## 15. Glosario y referencias

| Término | Significado |
|---|---|
| Evaluación perezosa | Realizar el cálculo cuando el consumidor necesita su valor |
| Lote | Grupo de elementos consecutivos, con un máximo configurable |
| Materialización | Consumir una fuente y guardar sus elementos en una colección |
| Generador | Iterador que reanuda la ejecución después de un `yield` |
| Context manager | Objeto que administra la entrada y salida de un bloque `with` |
| Pico rastreado | Máximo de bytes rastreados simultáneamente durante una medición |

- [Python · Iteradores y generadores](https://docs.python.org/3.12/tutorial/classes.html#iterators)
- [Python · Comprensiones](https://docs.python.org/3.12/tutorial/datastructures.html#list-comprehensions)
- [Python · Expresiones generadoras](https://docs.python.org/3.12/reference/expressions.html#generator-expressions)
- [Python · La sentencia with](https://docs.python.org/3.12/reference/compound_stmts.html#the-with-statement)
- [Poetry · Gestión de entornos](https://python-poetry.org/docs/managing-environments/)
- [Coverage.py · Medición de ramas](https://coverage.readthedocs.io/en/latest/branch.html)

## 16. Conclusiones y siguiente laboratorio

Al limitar el tamaño de los lotes, el consumidor puede calcular los mismos totales sin retener el conjunto completo. Las mediciones del ejercicio muestran cómo crece el pico de la estrategia materializada con el volumen, mientras el pico de la estrategia perezosa se mantuvo cerca de 85 KB con lotes de 100.

El siguiente laboratorio del temario es **Lab 04.01 — Order Dataclass**, centrado en modelar órdenes con una dataclass y definir cálculos y comparaciones sobre el modelo.
