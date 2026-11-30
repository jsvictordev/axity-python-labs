# Lab 05.01 — Optional Static Typing and Code Quality

## Información general y objetivos

El ejercicio evoluciona el [Lab 04.02](../README.md) dentro del mismo proyecto Poetry. Su objetivo es expresar los contratos que ya usa el programa, verificar el código y las pruebas con analizadores estáticos y reproducir las verificaciones antes de un commit y en CI. Se mantienen los formatos JSON, los modelos, el menú y la política monetaria del dominio.

La línea base tenía 121 funciones y métodos explícitos, 66 completamente anotados. Los convertidores monetarios ya aceptaban `Decimal`, enteros y cadenas, pero algunas firmas anotadas como `Decimal` solo describían el valor almacenado. Los diccionarios de serialización carecían de tipos de claves y valores, y los validadores previos y muchas pruebas tenían parámetros sin anotar. El chequeo inicial con mypy estricto encontró 87 diagnósticos en 11 archivos. Pyright en modo estándar encontró 16.

## Tipado estático y validación en ejecución

Python utiliza tipado dinámico. Las anotaciones describen supuestos que mypy, Pyright y los editores pueden comprobar antes de ejecutar el programa. Una anotación `int` admite `bool` como subtipo en Python. La validación de cantidades de este proyecto aplica la restricción de negocio en ejecución y rechaza los booleanos. El modo estricto de un analizador regula qué diagnósticos emite. El modo estricto de Pydantic regula la coerción de datos cuando se construye el modelo.

```mermaid
flowchart LR
    A["Código anotado"] --> B["mypy y Pyright"]
    B --> C["Diagnósticos antes de ejecutar"]
    D["JSON o dict externo"] --> E["Pydantic valida en ejecución"]
    E --> F["DTO validado"]
    F --> G["Dominio aplica invariantes"]
    G --> H["Salida"]
```

### Uniones, alias y valores opcionales

`type MoneyInput = Decimal | int | str` da nombre a los tipos admitidos por `decimal_value`, `money`, `rate`, `reprice` y `update_shipping`. La sintaxis anterior equivalente es `Union[Decimal, int, str]`. La conversión y el redondeo permanecen en el dominio. Los importes almacenados conservan `Decimal` y las comprobaciones de booleanos, floats y valores no finitos siguen en ejecución.

Antes, `update_shipping` declaraba `Decimal` aunque validaba otros formatos. Después, declara el alias de entrada y sigue almacenando el resultado de `money(cost)`.

```python
order.update_shipping("10.005")
assert str(order.shipping_cost) == "10.01"
```

`strict: bool | None` distingue activar, desactivar y delegar en la configuración del modelo. Es la forma moderna de `Optional[bool]`. En la CLI, el resultado opcional de `SCHEMAS.get(name)` se comprueba contra `None` antes de invocar `json_schema`.

### Literal y Enum

`SerializationMode` restringe los valores internos a `"python"` y `"json"`. `SchemaMode` distingue `"validation"` de `"serialization"`. Los parámetros públicos booleanos se conservan. `Literal` expresa un conjunto cerrado de valores para el analizador. Una unión como `str | int` describe tipos completos. `OrderStatus` sigue siendo un enum de ejecución que representa estados y permite interpretar una entrada. La moneda usa un `Literal` en Pydantic y el dominio valida el conjunto admitido al construir los objetos.

### TypedDict y diccionarios abiertos

`ValidationIssue` describe las tres claves obligatorias de cada error público, `type`, `loc` y `msg`. El informe proyecta esos valores desde la biblioteca y conserva una tupla de segmentos de ubicación. `_ItemChanges` usa `NotRequired` para expresar que cada modificación parcial puede omitir cantidad o descuento. En un `TypedDict` total las claves son obligatorias por defecto. `Required` permite declarar una excepción en un diccionario parcial. `TypedDict` guía al analizador y la validación del contenido externo sigue siendo responsabilidad de Pydantic.

Antes, `validation_report` devolvía `list[dict]`. Ahora devuelve `list[ValidationIssue]` dentro de la tupla existente. `validate_dict` recibe `Mapping[str, object]` porque solo consulta la entrada y delega su validación. Los resultados abiertos de `model_dump` y JSON Schema usan `dict[str, object]`. Las pruebas comprueban las estructuras anidadas antes de acceder a ellas.

### Protocol, Callable y colecciones

`Clock` y `IDFactory` describen dependencias reales del mapper por su firma `__call__`. El agregado utiliza `Clock` para sus fechas. Una función, el método de un iterador y una instancia invocable compatible pueden sustituirse sin herencia explícita. `Callable[[], datetime]` y `Callable[[], str]` también eran válidos. Los protocolos nombran los contratos y permiten enseñar sustitución estructural. Una prueba adicional inyecta dos objetos invocables; las pruebas previas cubren funciones y un reloj secuencial.

`Iterable` expresa capacidad de recorrido, `Sequence` añade longitud e indexación, `Mapping` expresa acceso por claves y `list` especifica una secuencia mutable concreta. Un callback de las pruebas monetarias se expresa con `Callable[[MoneyInput], Decimal]`. El iterador de líneas conserva `Iterator[OrderItem]` y el snapshot público sigue siendo una tupla.

### Type narrowing, Any y cast

Las fronteras de validación previa reciben `object` y `isinstance` reduce el tipo cuando se normaliza una cadena o se detecta un float. `match` distingue las opciones del menú. La comparación de órdenes comprueba que el otro objeto es una orden del mismo tipo antes de leer su ID. Estas comprobaciones operan también cuando la entrada se origina en código dinámico.

Las dos anotaciones explícitas de `Any` corresponden a los argumentos de opciones que `dump_model` y `dump_json` reenvían a Pydantic. El reenvío conserva opciones heterogéneas de la biblioteca, incluido contexto, filtros y callbacks, sin congelar su API. Los resultados se exponen como `object` para que el consumidor compruebe su forma. Las pruebas también analizan JSON mediante la API dinámica de la biblioteca estándar.

`cast` cambia la vista estática de un valor y deja el objeto intacto en ejecución. Los casts de moneda se apoyan en la normalización previa del dominio y en la validación de los DTO de salida. En pruebas se usan para inyectar valores deliberadamente inválidos en APIs tipadas o expresar la estructura conocida del fixture JSON versionado. Los datos externos de producción pasan por el modelo Pydantic.

## Analizadores y herramientas de calidad

`pyproject.toml` centraliza los ajustes. mypy analiza `src` y `tests` en modo estricto, resuelve el layout `src` y carga `pydantic.mypy`. El plugin oficial verifica argumentos tipados y campos extra al construir modelos, y advierte sobre alias requeridos dinámicos. Pyright verifica las mismas rutas en modo estándar. Utiliza su propia inferencia y el soporte de anotaciones y transformaciones declarativas, sin el plugin de mypy. El modo estándar sirve de segunda comprobación local y se puede usar desde el editor. [Plugin mypy de Pydantic](https://docs.pydantic.dev/latest/integrations/mypy/) · [Configuración de Pyright](https://microsoft.github.io/pyright/#/configuration)

PEP 8 aporta convenciones de legibilidad y estilo. PEP 20 favorece soluciones explícitas y sencillas. Aquí se conservan mappers directos y se anotan las fronteras con contratos que reflejan el uso existente. Ruff detecta errores y problemas de estilo, Black aplica formato reproducible e isort organiza los imports con perfil compatible con Black. Ruff usa las familias E, F, W, UP, B, SIM, C4 y RUF. El orden de imports tiene un solo responsable, isort. [PEP 8](https://peps.python.org/pep-0008/) · [PEP 20](https://peps.python.org/pep-0020/) · [Ruff](https://docs.astral.sh/ruff/) · [Black](https://black.readthedocs.io/en/stable/) · [isort](https://pycqa.github.io/isort/)

| Excepción localizada | Motivo |
|---|---|
| `assignment` en `Order.__hash__` | `None` representa una entidad no hashable en ejecución. El tipo heredado modela una función |
| `prop-decorator` en `OrderOut.display_total` | `computed_field` envuelve una propiedad y forma parte del contrato de serialización |
| `arg-type` en la demostración `DataQuantity("2")` | El menú muestra que una dataclass estándar conserva el valor recibido pese a la anotación |
| `misc` y `operator` en pruebas de dominio | Se verifica el rechazo de una mutación de una línea congelada y de un operador no implementado |
| `reportAttributeAccessIssue` en la prueba de estado congelado | Pyright detecta la asignación deliberada que se prueba en ejecución |

Ruff aprueba sin exclusiones añadidas. No se introdujeron exclusiones de cobertura ni excepciones por módulos enteros de análisis estático.

```mermaid
flowchart LR
    A["poetry install"] --> B["isort"]
    B --> C["Black"]
    C --> D["Ruff"]
    D --> E["mypy estricto"]
    E --> F["pytest y cobertura"]
    A --> G["Pyright estándar, revisión complementaria"]
```

Desde el directorio del Lab 04.02:

```bash
poetry env use python3.12
poetry install
poetry check --lock
poetry run isort --check-only src tests
poetry run black --check src tests
poetry run ruff check src tests
poetry run mypy src tests
poetry run pyright
poetry run pytest --cov=lab_04_02_order_pydantic_models --cov-branch \
  --cov-report=term-missing --cov-report=html --cov-report=xml \
  --junitxml=junit.xml -W error
```

Para aplicar formato, ejecuta isort y Black sin sus opciones de comprobación. Si falta una herramienta, reinstala el grupo de desarrollo desde el lockfile. Comprueba qué Python seleccionó Poetry con `poetry env info`. Pyright puede utilizar Node disponible en el entorno. Si falla el arranque, revisa la disponibilidad de Node y los permisos de su caché. Los tiempos observados con la caché local fueron 0,60 s para mypy y 2,01 s para Pyright, incluyendo la invocación desde Poetry. Son observaciones de una corrida y dependen del equipo y de la caché.

## Pre-commit en el monorepositorio

La configuración raíz reproduce los tres hooks acotados al Lab 01.02 y agrega cuatro hooks para el Lab 04.02. Los nuevos se activan mediante cambios en `src/`, `tests/`, `pyproject.toml`, `poetry.toml` o `poetry.lock` del laboratorio. Cada hook invoca `poetry -C` y comprueba el proyecto completo. Son verificaciones de solo lectura sobre el código. La suite y sus informes se ejecutan en CI.

```mermaid
flowchart LR
    A["Git commit"] --> B["Pre-commit en la raíz"]
    B --> C{"¿Cambio relevante en Lab 04.02?"}
    C -->|Sí| D["Poetry del laboratorio"]
    D --> E["isort, Black, Ruff y mypy"]
    E -->|Fallo| F["Commit bloqueado"]
    E -->|Éxito| G["Git continúa"]
    C -->|No| H["Omitir hooks de Lab 04.02"]
```

Desde la raíz del repositorio, tras instalar las dependencias del laboratorio:

```bash
lab=fundamental/module-04-objects-and-data-models/lab-04-02-order-pydantic-models
"$lab/.venv/bin/pre-commit" validate-config
"$lab/.venv/bin/pre-commit" install
"$lab/.venv/bin/pre-commit" run --files "$lab/pyproject.toml"
```

La llamada directa al ejecutable conserva el directorio raíz. El ejecutable también puede provenir de un `pre-commit` disponible en el `PATH`. Si aparece `Skipped`, comprueba los filtros y las rutas seleccionadas. Se confirmó el alcance con el README raíz y el bloqueo de mypy introduciendo y retirando una asignación inválida temporal.

## Integración continua

El [workflow del laboratorio](../../../../.github/workflows/lab-04-02-quality.yml) se activa por `push`, `pull_request` y manualmente. Los eventos automáticos filtran cambios del laboratorio, del workflow y de la configuración raíz de pre-commit. Usa Ubuntu 24.04, Python 3.12.16, Poetry 2.5.1, lectura de contenido como permiso y versiones concretas de las acciones. Ejecuta los comandos con el laboratorio como directorio de trabajo, desde el lockfile. Se eligió una instalación limpia sin caché de entornos de otros proyectos. Pyright quedó como comprobación complementaria local y mypy es obligatorio.

```mermaid
flowchart LR
    A["Push, pull request o despacho manual"] --> B["Checkout y Python"]
    B --> C["Poetry y lockfile"]
    C --> D["isort, Black, Ruff y mypy"]
    D --> E["pytest con cobertura mínima de 95 %"]
    E --> F["Artifacts XML, HTML y JUnit"]
```

Los fallos de los gates provocan fallo del job. La publicación usa rutas relativas al workspace y busca los informes disponibles en una ejecución que no haya sido cancelada. Se comprobó la estructura YAML, los filtros, los permisos y las rutas y se ejecutaron localmente los comandos de verificación del job con las versiones previstas. `actionlint` no estaba disponible. La corrida remota queda pendiente hasta que los cambios se suban a GitHub. [Sintaxis de GitHub Actions](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) · [Builds de Python](https://github.com/actions/python-versions)

## Estrategia de pruebas y resultados

Las 111 pruebas existentes se conservaron. Se agregaron tipos a fixtures, helpers y casos parametrizados. La prueba adicional valida sustitución estructural de las dependencias con objetos invocables. Pytest verifica el comportamiento real y los analizadores comprueban contratos del código. La regresión comparó la salida de la CLI base y final al validar un ejemplo válido y uno inválido, convertir la orden, serializar y generar ambos esquemas. Solo se normalizaron el ID y las marcas de tiempo generadas. El resultado monetario se mantuvo en 250,00 de subtotal, 20,00 de descuento, 230,00 de neto, 36,80 de impuesto, 30,00 de envío y **296,80 MXN** de total.

| Indicador | Antes | Después |
|---|---:|---:|
| Ejecutadas y aprobadas | 111 de 111 | 112 de 112 |
| Fallos | 0 | 0 |
| Advertencias con `-W error` | 0 | 0 |
| Tiempo de pytest | 0,31 s | 0,43 s |
| Sentencias | 555/555 | 574/574 |
| Ramas | 86/86 | 86/86 |
| Cobertura combinada | 100 % | 100 % |
| Errores mypy estricto | 87 | 0 |
| Errores Pyright estándar | 16 | 0 |
| Ruff | 0 diagnósticos con la configuración anterior | 0 con las familias explícitas |
| Black | Aprobado | Aprobado |
| isort | Aprobado | Aprobado |
| Funciones y métodos completamente anotados | 66/121 | 126/126 |
| Pre-commit | Sin hooks para 04.02 | Cuatro hooks aprobados e instalados |
| CI local | No medido | Gates aprobados y artefactos generados |
| GitHub Actions remoto | No medido | Pendiente |

Entorno medido con Python 3.12.16, Poetry 2.5.1, Pydantic 2.14.4, mypy 2.4.1, Pyright 1.1.414, Ruff 0.17.6, Black 26.10.1, isort 9.0.2, Pytest 9.2.0 y pre-commit 4.7.0. El recuento de anotaciones usa definiciones explícitas y excluye `self` y `cls` de los parámetros que requieren anotación. No quedan ramas pendientes.

## Comparación con .NET y Java

| Concepto | Python | C# | Java |
|---|---|---|---|
| Comprobación de tipos | Opcional mediante mypy o Pyright | Compilador C# y analizadores Roslyn | `javac` y analizadores separados |
| Ausencia de valor | `str \| None` y comprobación en ejecución | Referencias anulables como `string?` con diagnósticos de flujo | `Optional<String>` encapsula presencia o ausencia |
| Contratos de objetos | `Protocol` acepta formas compatibles | Una clase declara que implementa una interfaz, como `IClock` | Una clase declara `implements` para una interfaz nominal |
| Diccionario tipado | `TypedDict` conserva la representación dict | Un DTO nominal declara propiedades | Un DTO nominal puede ser un record |
| Valores finitos | `Literal` describe valores concretos | Un enum y la validación de frontera pueden acotar los valores | Un enum o validadores pueden acotar los valores |
| Linting | Ruff | Roslyn analyzers y StyleCop | Checkstyle o PMD |
| Formato e imports | Black e isort | `dotnet format` aplica formato según la configuración | `google-java-format` aplica formato en Java |
| Gates de repositorio | Hooks de Git y GitHub Actions | Las mismas herramientas pueden ejecutar compilación y análisis | Las mismas herramientas pueden ejecutar compilación y análisis |
| DTO y validación | Pydantic analiza datos y aplica restricciones | Bibliotecas de serialización y validación se ejecutan por separado del compilador | Jakarta Validation complementa los tipos declarados |

En C#, `interface IClock { DateTimeOffset Now(); }` se implementa nominalmente. En Java, `interface Clock { java.time.Instant now(); }` también requiere una implementación declarada. Un reloj Python satisface `Clock` si su firma `__call__` es compatible. [Referencias anulables de C#](https://learn.microsoft.com/en-us/dotnet/csharp/nullable-references) · [Interfaces en Java](https://dev.java/learn/interfaces/)

## Glosario, referencias y conclusión

| Término | Uso |
|---|---|
| Tipado estructural | Compatibilidad basada en las operaciones de un valor |
| Narrowing | Refinamiento del tipo tras una comprobación |
| Linter | Reporta defectos potenciales y convenciones |
| Formatter | Aplica un formato uniforme al código |
| Type checker | Verifica que los usos respeten los contratos de tipos |
| Gate | Verificación cuya falla detiene un proceso |
| CI | Ejecución automatizada de verificaciones sobre cambios |

Mantén los argumentos que vienen del exterior detrás de validadores de ejecución, documenta supresiones por diagnóstico y revisa los cambios de esquema junto con las pruebas. En el dominio, una anotación complementa reglas como la precisión y las transiciones. En el repositorio, hooks acotados y gates reproducibles acortan el tiempo entre un cambio y su diagnóstico. [Typing en Python 3.12](https://docs.python.org/3.12/library/typing.html) · [mypy](https://mypy.readthedocs.io/en/stable/) · [pre-commit](https://pre-commit.com/) · [Poetry](https://python-poetry.org/docs/)
