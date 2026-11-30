# Lab 04.02 — Order Validation and Serialization with Pydantic

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Poetry 2.5.1](https://img.shields.io/badge/Poetry-2.5.1-60A5FA)
![Pydantic 2.14.4](https://img.shields.io/badge/Pydantic-2.14.4-e92063)
![112 pruebas](https://img.shields.io/badge/pruebas-112%20aprobadas-brightgreen)
![Cobertura 100,00 %](https://img.shields.io/badge/cobertura-100.00%25-brightgreen)

## 1. Información general

| Campo | Valor |
|---|---|
| Nivel y módulo | Fundamental · 04 · Objects and Data Models |
| Paquete | `lab_04_02_order_pydantic_models` |
| Comando | `order-validation-demo` |
| Entorno verificado | macOS arm64, Python 3.12.16, Poetry 2.5.1, Pydantic 2.14.4 y email-validator 2.4.0 |

Una solicitud externa puede contener números con formatos inesperados, campos internos o líneas con monedas distintas. El laboratorio usa Pydantic v2 para validar esa frontera, convierte el resultado en una orden del dominio y publica una representación JSON del cálculo. La CLI practica lectura y escritura local, errores estructurados y generación de esquemas. Se trabaja con contratos de archivo y objetos Python, sin servidor ni persistencia de órdenes.

## 2. Objetivos y fundamentos

- Definir DTO de entrada y salida con `BaseModel`, `Field` y `ConfigDict`.
- Comparar restricciones declarativas, validadores de campo previos y validación cruzada posterior.
- Entender los efectos de coerción, modo estricto, alias y validación anidada.
- Usar mappers para generar identidad, aplicar reglas de dominio y preservar importes.
- Serializar valores Python y JSON, generar esquemas de entrada y salida y manejar errores estructurados.

Un DTO describe datos en una frontera. La entidad conserva identidad, estado, transiciones y cálculos. El mapper adapta los dos modelos sin trasladar las fórmulas monetarias a Pydantic. El dominio se incluye en el propio proyecto con las mismas implementaciones del Lab 04.01, salvo rutas de importación. Esto permite clonar, instalar y estudiar cada ejercicio de forma independiente. Los cambios futuros a reglas compartidas deben verificarse en ambas copias.

## 3. Arquitectura y flujo de entrada

```mermaid
flowchart LR
    A["Archivo JSON o dict"] --> B["serialization · validación"]
    B --> C["OrderIn y modelos anidados"]
    C --> D["mappers · entrada"]
    D --> E["domain.Order"]
    E --> F["mappers · salida"]
    F --> G["OrderOut"]
    G --> H["serialization · dict, JSON o archivo"]
    I["main · CLI"] --> B
    I --> H
```

```mermaid
sequenceDiagram
    participant User as Consumidor
    participant S as serialization
    participant P as OrderIn
    User->>S: load_order(path)
    S->>S: leer UTF-8
    S->>P: model_validate_json(content)
    P-->>S: DTO o ValidationError
    S-->>User: resultado de validación
```

| Contrato | Campos y reglas |
|---|---|
| `CustomerIn` | ID y nombre obligatorios con límites de longitud y espacios exteriores eliminados. `EmailStr` usa email-validator |
| `CustomerOut` | Conserva los campos de cliente y habilita `from_attributes=True` como demostración |
| `OrderItemIn` | ID de producto, SKU y nombre obligatorios. Cantidad entera positiva, importe no negativo y finito, descuento inclusivo entre 0 y 1 y moneda permitida |
| `OrderIn` | Cliente anidado, tupla con al menos una línea, moneda común, tasa predeterminada 0,16 y envío predeterminado 0,00 |
| `OrderItemOut` | Snapshot y valores de subtotal, descuento y total de línea calculados por el dominio |
| `OrderOut` | ID, cliente, líneas, estado, moneda, cantidades, importes, fechas con zona horaria y `display_total` como formato de presentación |

En `ConfigDict`, `extra="forbid"` reporta un campo desconocido. `ignore` lo descarta y `allow` lo conserva. El contrato usa `forbid` para detectar errores de escritura y bloquear valores exclusivos de salida como `id`, `status`, fechas y totales en una solicitud de creación. `frozen=True` bloquea la reasignación ordinaria de campos. Las líneas se guardan como tupla para mantener la colección estable.

```mermaid
flowchart TD
    A["Entrada Python o JSON"] --> B["Validadores before"]
    B --> C["Field: tipos y restricciones"]
    C --> D{"¿Campos y modelos anidados válidos?"}
    D -->|Sí| E["Model validator after: moneda común"]
    D -->|No| F["ValidationError con ubicación"]
    E -->|Coincide| G["OrderIn"]
    E -->|Difiere| F
```

`field_validator` con `mode="before"` normaliza la moneda, rechaza floats monetarios y excluye booleanos de cantidad antes de que puedan convertirse. Las declaraciones `Field` aplican límites y tipos. `model_validator(mode="after")` recibe el modelo ya construido y compara todas las monedas. Un error de campo puede impedir que se ejecute esa última fase. El JSON inválido de ejemplo combina errores de ambas capas. Las pruebas provocan el error cruzado con campos individualmente válidos. [Validadores de Pydantic](https://docs.pydantic.dev/latest/concepts/validators/)

La solicitud requiere líneas. El dominio permite borradores vacíos para construirlos antes de enviarlos. El mapper inserta las líneas mediante `Order.add_item`. Si un producto se repite con los mismos términos, el dominio combina cantidades. Con términos distintos rechaza la operación. El DTO de entrada permanece intacto.

## 4. Mappers, cálculos y fechas

```mermaid
sequenceDiagram
    participant D as OrderIn
    participant M as order_in_to_entity
    participant G as Factory y reloj
    participant O as Order
    D->>M: cliente, moneda, importes y líneas
    M->>G: generar ID e inyectar reloj
    M->>O: crear DRAFT
    loop Por cada línea
        M->>O: add_item(snapshot)
    end
    O-->>M: agregado
```

`order_in_to_entity` usa `new_order_id` para generar un UUID con prefijo `ORD-`. Se puede proporcionar una factory y un reloj deterministas. El reloj se invoca al crear y al aplicar mutaciones. Las fechas se normalizan a UTC, quedan disponibles en `created_at` y `updated_at` y se serializan con información de zona. `customer_in_to_entity` y `order_item_in_to_entity` convierten los modelos anidados explícitamente.

```mermaid
sequenceDiagram
    participant M as order_to_out
    participant O as Order
    participant L as OrderItem
    participant R as OrderOut
    M->>O: consultar estado, líneas y totales
    loop Por cada línea
        M->>L: leer valores e importes derivados
    end
    M->>R: construir representación
    R-->>M: DTO con display_total
```

`order_item_to_out` y `order_to_out` proyectan los cálculos del dominio. `computed_field` expone `display_total` mediante una propiedad que formatea el total y su moneda. `customer_from_attributes` muestra el acceso por atributos en un ejemplo separado para mantener el mapper principal explícito.

| Resultado del archivo `valid_order.json` | MXN |
|---|---:|
| Subtotal | 250,00 |
| Descuento por línea acumulado | 20,00 |
| Neto | 230,00 |
| Impuesto del 16 % sobre el neto | 36,80 |
| Envío | 30,00 |
| **Total** | **296,80** |

El dominio aplica `ROUND_HALF_UP` en precio, envío, descuento de cada línea e impuesto. La base gravable excluye el envío. El redondeo y las transiciones siguen la política simplificada del [Lab 04.01](../lab-04-01-order-dataclasses/README.md).

## 5. Strict mode, coerción y alias

| Ejercicio | Comportamiento verificado |
|---|---|
| `FlexibleQuantity.model_validate({"quantity": "2"})` | Convierte la cadena a 2 |
| `StrictQuantity.model_validate({"quantity": "2"})` | Reporta `int_type` |
| `FlexibleQuantity.model_validate(..., strict=True)` | Desactiva la coerción de esa llamada |
| Orden en modo normal | Los importes fraccionarios del JSON se escriben como cadenas. La cantidad se escribe como entero |
| Orden con `strict=True` global | En 2.14.4, los campos monetarios con validación previa de esta orden rechazan la cadena incluso usando `model_validate_json` |
| `TypeAdapter(Decimal)` y `TypeAdapter(datetime)` en modo estricto | Validan sus cadenas directamente desde JSON y rechazan los objetos `str` equivalentes en el modo Python |

`ConfigDict(strict=True)` establece la política del modelo, `Field(strict=True)` la del campo y `strict=True` la de la llamada. Este contrato deja el modo global flexible para aceptar los decimales del wire y fija la cantidad explícitamente. Un validador previo rechaza el booleano incluso si el llamador pide coerción con `strict=False`. La forma de consumir JSON importa porque el lenguaje JSON carece de tipos nativos para fechas y `Decimal`. [Strict mode de Pydantic](https://docs.pydantic.dev/latest/concepts/strict_mode/)

El contrato de orden usa `snake_case`. `AliasExample` mantiene un contrato separado en camelCase para comparar `alias="productId"` con `validation_alias="unitPrice"` y `serialization_alias="unitPrice"`. Habilita nombres y alias en la entrada. `model_dump(by_alias=True)` utiliza las claves del contrato de demostración. [Alias en Pydantic](https://docs.pydantic.dev/latest/concepts/alias/)

## 6. Serialización, esquemas y errores

```mermaid
flowchart LR
    O["OrderOut"] --> P["model_dump: Decimal, enum y datetime"]
    O --> D["model_dump(mode=json): tipos JSON"]
    O --> J["model_dump_json: texto"]
    J --> F["export_json: archivo UTF-8 nuevo"]
```

`validate_dict` llama a `model_validate` y `validate_json` llama a `model_validate_json`. `dump_model` puede devolver tipos Python o un diccionario compatible con JSON. En modo JSON, los importes se escriben como cadenas para preservar su valor y escala, los enums usan su valor y las fechas usan ISO 8601. Puedes pasar `include`, `exclude`, `exclude_none` y `by_alias` a los wrappers. `dump_json` indenta el resultado y `export_json` abre con modo exclusivo para preservar un archivo existente. [Serialización en Pydantic](https://docs.pydantic.dev/latest/concepts/serialization/)

`json_schema` usa `model_json_schema` para mostrar `CustomerIn`, `OrderItemIn`, `OrderIn` y `OrderOut`. En entrada aparecen campos requeridos, restricciones como `minItems` y `exclusiveMinimum`, definiciones anidadas en `$defs` y referencias. El esquema de serialización de `OrderOut` incluye `display_total` como campo de solo lectura. FastAPI puede incorporar esquemas de modelos a OpenAPI, que también describe rutas, operaciones y respuestas HTTP. En el laboratorio los esquemas se generan bajo demanda en consola. [JSON Schema en Pydantic](https://docs.pydantic.dev/latest/concepts/json_schema/) · [Especificación OpenAPI](https://spec.openapis.org/oas/latest.html)

```mermaid
flowchart TD
    A["Leer archivo y validar"] --> B{"Resultado"}
    B -->|UTF-8 o acceso fallido| F["File error"]
    B -->|JSON mal formado| J["ValidationError: json_invalid"]
    B -->|Campos inválidos| V["ValidationError: loc, type, msg"]
    B -->|DTO válido| D["Mapear y aplicar reglas de dominio"]
    D -->|Regla rechazada| E["DomainError"]
    D -->|Éxito| O["OrderOut"]
```

Pydantic proporciona `error.errors()`, `error.error_count()` y `error.json()`. Cada error tiene ubicación, código y mensaje. Algunos añaden contexto, como el límite de un rango. La CLI usa `validation_report` para omitir valores de entrada y contexto sin procesar. La validación de formato JSON usa `json_invalid`. Los errores de dominio y archivo se muestran con mensajes propios. Las operaciones reutilizables propagan `FileNotFoundError`, `PermissionError` y errores de codificación o validación, para que el llamador pueda decidir cómo responder.

```python
from pathlib import Path

from lab_04_02_order_pydantic_models.mappers import order_in_to_entity, order_to_out
from lab_04_02_order_pydantic_models.serialization import dump_json, load_order

request = load_order(Path("data/valid_order.json"))
result = order_to_out(order_in_to_entity(request))
print(result.display_total)  # 296.80 MXN
print(dump_json(result, include={"id", "status", "total"}))
```

## 7. Estructura y API

```text
lab-04-02-order-pydantic-models/
├── .gitignore
├── README.md
├── poetry.lock
├── poetry.toml
├── pyproject.toml
├── docs/MODULE_05_STATIC_TYPING_AND_QUALITY.md
├── data/
│   ├── invalid_order.json
│   ├── order_with_multiple_items.json
│   └── valid_order.json
├── src/lab_04_02_order_pydantic_models/
│   ├── __init__.py
│   ├── examples.py
│   ├── exceptions.py
│   ├── main.py
│   ├── mappers.py
│   ├── serialization.py
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── customer.py
│   │   ├── enums.py
│   │   ├── exceptions.py
│   │   ├── money.py
│   │   ├── order.py
│   │   ├── order_item.py
│   │   ├── product.py
│   │   ├── protocols.py
│   │   └── validators.py
│   └── schemas/
│       ├── __init__.py
│       ├── customer.py
│       ├── order_in.py
│       ├── order_item.py
│       └── order_out.py
└── tests/
    ├── conftest.py
    ├── test_contracts.py
    ├── test_domain.py
    ├── test_main.py
    └── test_serialization.py
```

| Archivo | Responsabilidad |
|---|---|
| `__init__.py` de cada paquete | Identifica el paquete y su propósito |
| `domain/customer.py`, `product.py`, `order_item.py` | Cliente, catálogo y snapshot con cálculos unitarios |
| `domain/order.py`, `enums.py` | Agregado y estados con transiciones |
| `domain/money.py`, `validators.py`, `exceptions.py` | Reglas de Decimal, validadores básicos y errores del dominio |
| `schemas/customer.py`, `order_item.py` | Contratos anidados y restricciones reutilizables de importes, tasas y monedas |
| `schemas/order_in.py`, `order_out.py` | Entrada de creación y representación de salida |
| `mappers.py` | Factory de ID y conversiones explícitas descritas en la sección 4 |
| `serialization.py` | Validación de diccionarios y JSON, archivos, esquemas y reporte estructurado |
| `examples.py` | `FlexibleQuantity`, `StrictQuantity`, `AliasExample`, `DataQuantity`, `strict_example` y `customer_from_attributes` |
| `exceptions.py`, `main.py` | Error de ruta de exportación y menú con validación de entradas |
| `data/valid_order.json` | Orden de referencia de dos líneas |
| `data/invalid_order.json` | Correo, cantidad, precio, descuento, moneda y campo desconocido |
| `data/order_with_multiple_items.json` | Orden de tres líneas y descuentos diferentes |
| `tests/conftest.py` | Fixtures de dominio, contrato y respuesta |
| `test_contracts.py`, `test_domain.py` | Validación, alias, strict mode, mappers, esquemas y reglas del dominio |
| `test_main.py`, `test_serialization.py` | Menú, puntos de entrada, archivos y serialización |
| `pyproject.toml`, `poetry.toml`, `poetry.lock` | Empaquetado, comando, entorno local y dependencias |
| `.gitignore`, `README.md` | Exclusión local de cobertura XML y guía del ejercicio |

## 8. Instalación y CLI

```bash
cd fundamental/module-04-objects-and-data-models/lab-04-02-order-pydantic-models
poetry env use /opt/homebrew/bin/python3.12
poetry install
poetry check --lock
poetry run order-validation-demo
poetry run python -m lab_04_02_order_pydantic_models.main
```

Usa `poetry env use python3.12` si Homebrew está en otra ruta y el intérprete está en el `PATH`. La opción 1 carga el ejemplo, la 2 o la 12 muestran sus errores representativos y la 3 permite leer otro archivo. Las opciones 4 a 8 convierten, muestran y exportan, conservando el ID de la entidad mientras siga cargada la misma orden. La 9 acepta `customer`, `item`, `input` y `output`. La 10 ilustra tipos estrictos, la 11 alias y la 13 compara las tres familias. Usa 0 para salir.

```bash
printf '1\n5\n10\n0\n' | poetry run order-validation-demo
```

```text
Select an option: Valid order: 2 items
Select an option: OrderOut: 296.80 MXN
Select an option: Flexible quantity: 2. Strict error: int_type
Select an option: Goodbye.
```

La CLI se ejecuta desde el checkout con sus archivos `data/`. Para exportar, proporciona una ruta nueva dentro del laboratorio. Si falla la importación, la orden válida previa sigue disponible. Usa cadenas para fracciones y cantidades enteras en JSON. Si el comando falta, vuelve a ejecutar `poetry install` y comprueba `poetry env info --path`. EOF devuelve 0 y Ctrl+C devuelve 130.

## 9. Calidad y resultados de pruebas

```bash
poetry run isort --check-only src tests
poetry run black --check src tests
poetry run ruff check src tests
poetry run pytest --cov=lab_04_02_order_pydantic_models --cov-branch \
  --cov-report=term-missing --cov-report=html --cov-report=xml -W error
```

Usa `poetry run isort src tests` y `poetry run black src tests` para aplicar formato. Los hooks existentes de pre-commit solo seleccionan archivos del Lab 01.02, por lo que los controles directos validan este proyecto.

Las pruebas parametrizan entradas y verifican códigos y ubicaciones de los errores. Usan fixtures, relojes deterministas, mocks y directorios temporales. En la línea base del Módulo 04 se registraron **111 pruebas aprobadas, 0 fallidas y 0 advertencias**, con **555/555 sentencias y 86/86 ramas**, para **100,00 % combinado**. El umbral obligatorio del informe es 95 %. Se obtuvieron las salidas locales en `htmlcov/` y `coverage.xml`.

```mermaid
pie showData
    title Distribución de pruebas por archivo
    "test_contracts.py" : 44
    "test_domain.py" : 52
    "test_main.py" : 8
    "test_serialization.py" : 7
```

```mermaid
xychart-beta
    title "Cobertura combinada por componente"
    x-axis ["Dominio", "Esquemas", "Mappers", "Serialización", "Ejemplos", "CLI"]
    y-axis "Porcentaje" 0 --> 100
    bar [100, 100, 100, 100, 100, 100]
```

## 10. Comparación con .NET y Java

| Responsabilidad | Python en el laboratorio | .NET | Java |
|---|---|---|---|
| Validación | `BaseModel` integra análisis y restricciones declarativas | Data Annotations expresa atributos como `[Range(1, int.MaxValue)]`. FluentValidation ofrece reglas como `RuleFor(x => x.Quantity).GreaterThan(0)` | Jakarta Bean Validation define anotaciones como `@Positive`. Hibernate Validator implementa esa especificación |
| JSON | Pydantic produce dict o JSON según el modo | System.Text.Json usa atributos como `JsonPropertyName` y converters | Jackson puede usar `@JsonProperty` y módulos para tipos específicos |
| DTO y mapper | Funciones explícitas con una entidad independiente | AutoMapper usa configuración de proyecciones entre tipos | MapStruct genera mappers a partir de interfaces anotadas durante la compilación |
| Contratos | Pydantic genera JSON Schema para modelos | Los esquemas de modelos pueden alimentar una descripción OpenAPI de ASP.NET | Herramientas de API pueden combinar modelos con operaciones descritas mediante OpenAPI |

Las alternativas dividen validación, mapeo y serialización de maneras diferentes. Las anotaciones por sí solas requieren un motor que ejecute la validación. JSON Schema describe los datos. OpenAPI añade el contrato de la interfaz HTTP. [Data Annotations](https://learn.microsoft.com/en-us/dotnet/api/system.componentmodel.dataannotations) · [System.Text.Json](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/overview) · [FluentValidation](https://docs.fluentvalidation.net/) · [Jakarta Validation](https://jakarta.ee/specifications/bean-validation/) · [Hibernate Validator](https://hibernate.org/validator/) · [Jackson](https://github.com/FasterXML/jackson) · [AutoMapper](https://docs.automapper.org/) · [MapStruct](https://mapstruct.org/documentation/stable/reference/html/)

## 11. Decisiones, límites y continuidad

Las validaciones de transporte sirven para dar retroalimentación temprana, mientras las reglas de negocio se conservan en los objetos del dominio. Los mappers usan un recorrido lineal de las líneas. La lectura y serialización construyen las representaciones completas en memoria y tienen un costo lineal en su tamaño. El ejemplo supone archivos pequeños y montos comerciales moderados. En un servicio define límites de tamaño, errores de cliente estables, esquemas versionados y una política de log sin entradas sensibles. En escenarios de alto volumen mide el costo de validar, proyectar y serializar con datos representativos.

| Término | Significado |
|---|---|
| DTO | Objeto con los datos de un contrato de entrada o salida |
| Mapper | Función que adapta campos entre dos representaciones |
| Coerción | Conversión de una entrada a un tipo objetivo |
| Alias | Nombre de contrato asociado a un campo interno |
| JSON Schema | Descripción formal de la estructura y restricciones de datos JSON |
| Campo calculado | Propiedad incluida en la representación serializada |

Separar los contratos del agregado permite ofrecer errores claros en la entrada y preservar reglas y precisión en el cálculo. El siguiente paso académico es el **Módulo 05 — Optional Static Typing and Code Quality**. [Índice del módulo](../README.md)

## Módulo 05 — Static Typing and Code Quality

El Lab 05.01 se implementa en este mismo proyecto. El refactoring anota producción y pruebas y aplica uniones monetarias, literales para modos, diccionarios tipados y protocolos para el reloj y la generación de identificadores. El cálculo de referencia sigue dando **296,80 MXN** y la CLI conserva sus opciones y contratos JSON.

Las verificaciones locales del workflow aprobaron con **112 pruebas y 100 % de cobertura**, sin errores de mypy, Pyright ni Ruff. El workflow remoto queda pendiente de su primera ejecución en GitHub.

```bash
poetry run isort --check-only src tests
poetry run black --check src tests
poetry run ruff check src tests
poetry run mypy src tests
poetry run pyright
```

La configuración raíz agrega cuatro hooks para este laboratorio. El detalle del alcance, la instalación, las excepciones y la comparación con la línea base están en [Lab 05.01 · Tipado estático y calidad](docs/MODULE_05_STATIC_TYPING_AND_QUALITY.md).
