# Lab 04.01 — Order Domain Model with Dataclasses

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Poetry 2.5.1](https://img.shields.io/badge/Poetry-2.5.1-60A5FA)
![attrs 26.1.0](https://img.shields.io/badge/attrs-26.1.0-4b8bbe)
![63 pruebas](https://img.shields.io/badge/pruebas-63%20aprobadas-brightgreen)
![Cobertura 100,00 %](https://img.shields.io/badge/cobertura-100.00%25-brightgreen)

## 1. Información general

| Campo | Valor |
|---|---|
| Nivel y módulo | Fundamental · 04 · Objects and Data Models |
| Paquete | `lab_04_01_order_dataclasses` |
| Comando | `order-demo` |
| Entorno verificado | macOS arm64, Python 3.12.16, Poetry 2.5.1 y attrs 26.1.0 |

El catálogo cambia y el historial de una orden debe preservar el precio, nombre, SKU y moneda que se utilizaron al adquirir el producto. El laboratorio modela esa separación con snapshots inmutables y protege el ciclo de vida de la orden. Incluye una CLI en memoria, un ejemplo de herencia y una comparación práctica entre clases tradicionales, dataclasses y attrs. El ejercicio deja pagos, persistencia y fiscalidad real fuera de su alcance.

## 2. Objetivos y fundamentos

- Modelar entidades con identidad, objetos de valor con igualdad estructural y un agregado que coordina mutaciones.
- Practicar constructores, atributos de instancia y de clase, propiedades, métodos de instancia, clase y estáticos.
- Aplicar composición y comparar con herencia, sobrescritura y polimorfismo.
- Implementar dunders con una semántica coherente y separar igualdad por ID del ordenamiento por clave.
- Probar cálculos, dinero exacto, redondeo y transiciones con fixtures y relojes inyectados.

`RegularLabel.__init__` asigna un atributo de instancia. `StandardDelivery.BASE_COST` es un atributo de clase compartido. `Order.update_quantity` usa el estado de una instancia. `OrderItem.from_product` es un método de clase que crea la línea usando `cls`. `Order.allowed_transitions` es estático y consulta la política para cualquier estado sin requerir una instancia. Una propiedad permite calcular `order.total` al leerlo.

Una dataclass genera el constructor y la representación y puede generar igualdad, ordenamiento y hashing según su configuración. Las anotaciones guían el código generado. La validación en este laboratorio proviene de `__post_init__`, de utilidades explícitas y de los métodos del agregado. `slots=True` reduce la necesidad de un diccionario por instancia y limita los atributos dinámicos de las clases que lo usan. La asignación bloqueada por `frozen=True` es superficial. Un objeto mutable contenido puede seguir cambiando. [Documentación de dataclasses](https://docs.python.org/3.12/library/dataclasses.html)

| Opción | Uso en el laboratorio |
|---|---|
| `field(default_factory=dict)` | Crea un diccionario de líneas independiente por orden |
| `field(init=False)` | Deriva el estado inicial y las fechas dentro del agregado |
| `field(repr=False)` | Omite almacenamiento interno, reloj y correo en sus representaciones respectivas |
| `field(compare=False)` | Excluye el contacto de la identidad del cliente y la etiqueta de la clave de `OrderRank` |
| `slots=True` | Limita atributos dinámicos de `Customer`, `Product`, `OrderItem` y ejemplos pequeños |
| `frozen=True` | Protege asignación directa en clientes, snapshots y órdenes |
| `asdict()` y `replace()` | Muestran una conversión recursiva y una nueva instancia. Para actualizar una línea se usa `replace` y se valida de nuevo |
| `order=True` | Genera comparaciones coherentes en `OrderRank` a partir de total y fecha |

## 3. Arquitectura, entidades y composición

```mermaid
flowchart LR
    CLI["main"] --> Sample["simulated_data"]
    CLI --> Examples["examples"]
    CLI --> Models["models"]
    Sample --> Models
    Examples --> Models
    Models --> Rules["validators · money · enums · exceptions"]
```

```mermaid
classDiagram
    Order --> Customer : cliente
    Order "1" *-- "0..*" OrderItem : líneas
    OrderItem ..> Product : snapshot
    Order --> OrderStatus : estado
```

El cliente tiene identidad, mientras la línea tiene valor estructural. `Order` posee las líneas y administra su incorporación. Un producto es una entrada mutable del catálogo. `OrderItem.from_product` verifica que esté activo y captura sus términos. Un cambio posterior de precio solo influye en nuevas capturas. La colección privada está indexada por ID de producto y `items` expone una tupla de snapshots inmutables.

```mermaid
sequenceDiagram
    participant App
    participant Order
    participant Product
    participant Line as OrderItem
    App->>Order: add_product(product, quantity)
    Order->>Product: consultar atributos vigentes
    Order->>Line: from_product()
    Line-->>Order: snapshot validado
    Order->>Order: agregar o combinar cantidades
    App->>Product: reprice()
    App->>Order: get_item()
    Order-->>App: snapshot con precio histórico
```

### Herencia, sobrescritura y polimorfismo

```mermaid
classDiagram
    StandardDelivery <|-- ExpressDelivery
    class StandardDelivery {
        +BASE_COST
        +quote()
    }
    class ExpressDelivery {
        -_surcharge
        +quote()
    }
```

`ExpressDelivery` especializa la cotización estándar y usa `super().quote()` para obtener la base. La CLI invoca la misma operación sobre los dos tipos. La jerarquía es útil porque una entrega exprés puede emplearse como una política de cotización. La orden y sus líneas se relacionan por pertenencia. Las jerarquías profundas dificultan seguir la resolución de métodos y las dependencias entre sobrescrituras.

## 4. Reglas de negocio y dinero

| Objeto | Validaciones y comportamiento |
|---|---|
| `Customer` | ID y nombre obligatorios, espacios exteriores eliminados, validación básica de correo y dominio en minúsculas |
| `Product` | ID, SKU y nombre obligatorios, precio no negativo, moneda `MXN`, `USD` o `EUR`, y disponibilidad booleana |
| `OrderItem` | Cantidad entera positiva, precio y tasa finitos, descuento de 0 a 1, snapshot inmutable |
| `Order` | ID y cliente válidos, moneda común, dinero no negativo, fecha inicial UTC y edición reservada a borradores |

`add_item` combina cantidades para un ID existente cuando coinciden SKU, nombre, precio normalizado, moneda y descuento. Si los términos difieren rechaza la operación. `get_item`, `remove_item`, `update_quantity` y `apply_discount` consultan por ID. `update_shipping` cambia el envío en borradores. `is_empty`, `can_modify`, `item_count` y `total_quantity` consultan el estado.

`DomainError` identifica entradas de dominio inválidas. `InvalidMoneyError` se usa para importes y tasas. `InvalidOrderError` abarca configuración o cambios incompatibles. Sus subclases representan una transición inválida, una modificación fuera de borrador o una línea ausente. Una operación rechazada conserva las líneas, el estado, el envío y la fecha anterior. El reloj acepta fechas conscientes de zona horaria y las normaliza a UTC. Un reloj que retrocede se rechaza antes de aplicar el cambio.

Los importes se convierten desde `Decimal`, enteros o cadenas decimales. Se rechazan booleanos, floats y valores no finitos. Usa `Decimal("0.10")` para introducir una fracción exacta. La política aplica `ROUND_HALF_UP` a dos decimales en cada precio unitario, envío, descuento por línea e impuesto de la orden. Las tasas se conservan sin redondear. El envío queda fuera de la base gravable.

```mermaid
flowchart TD
    P["Precio unitario en centavos decimales"] --> S["Subtotal de línea = cantidad × precio"]
    S --> D["Descuento por línea redondeado"]
    S --> ST["Suma de subtotales"]
    D --> DT["Suma de descuentos"]
    ST --> N["Neto = subtotal menos descuentos"]
    DT --> N
    N --> T["Impuesto = neto × tasa, redondeado"]
    N --> F["Total = neto + impuesto + envío"]
    T --> F
    E["Envío"] --> F
```

| Concepto | Ejemplo verificado (MXN) |
|---|---:|
| Subtotal de 2 × 100,00 y 1 × 50,00 | 250,00 |
| Descuento del 10 % en la primera línea | 20,00 |
| Neto | 230,00 |
| Impuesto del 16 % sobre el neto | 36,80 |
| Envío | 30,00 |
| **Total** | **296,80** |

### Máquina de estados

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: exige líneas
    DRAFT --> CANCELLED
    PENDING --> CONFIRMED
    PENDING --> CANCELLED
    CONFIRMED --> PAID
    CONFIRMED --> CANCELLED
    PAID --> SHIPPED
    SHIPPED --> DELIVERED
    DELIVERED --> [*]
    CANCELLED --> [*]
```

```mermaid
flowchart LR
    A["Crear borrador en UTC"] --> B["Agregar o editar líneas"]
    B --> C["Enviar a revisión"]
    C --> D["Confirmar y registrar pago simulado"]
    D --> E["Enviar y entregar"]
    B --> F["Cancelar si el estado lo permite"]
    C --> F
```

Desde `PENDING` las líneas y el envío quedan bloqueados. Los estados `DELIVERED` y `CANCELLED` son terminales. `transition_to` actualiza la fecha con cada transición exitosa. La política de estados e impuestos es deliberadamente educativa.

## 5. Identidad, igualdad y ordenamiento

`is` compara identidad de objeto. `==` compara el ID en `Customer` y `Order`, y compara campos comerciales en una línea. El hash del cliente usa su identificador inmutable. `Order` deshabilita hashing y orden natural. Dos instancias con el mismo ID pueden tener totales diferentes, por lo que ordenar por el total como parte del contrato de comparación de la entidad podría contradecir su igualdad.

`Order.__eq__` devuelve `NotImplemented` para tipos distintos. `OrderRank` ofrece `<` y `==` coherentes según total y fecha. Su etiqueta queda fuera de ambas comparaciones. `sort_orders` admite `total`, `created_at`, `total_quantity` e `id`. `Order` implementa manualmente `__str__`, `__eq__`, `__len__`, `__iter__` y `__contains__`. La dataclass genera `__init__` y `__repr__`. `len(order)` cuenta líneas, la iteración usa un snapshot y `product_id in order` consulta el índice.

```python
from lab_04_01_order_dataclasses.examples.dataclass_comparison import sort_orders
from lab_04_01_order_dataclasses.simulated_data import sample_order

order = sample_order()
same_id = sample_order()
assert order == same_id and order is not same_id
assert len(order) == 2 and "PROD-001" in order
orders = sort_orders([sample_order("ORD-002", day=2), order], "created_at")
```

### Ejemplo de attrs

`Price` usa `@attrs.frozen` y un converter monetario. `CatalogEntry` usa `@attrs.define`, un converter para limpiar SKU, validadores de tipo y longitud, y una factory de etiquetas por instancia. La opción 13 usa `attrs.asdict` para una representación Python y `attrs.evolve` para crear otra entrada con un precio distinto. `asdict` conserva valores como `Decimal`. [attrs by example](https://www.attrs.org/en/stable/examples.html)

## 6. Estructura y API

```text
lab-04-01-order-dataclasses/
├── .gitignore
├── README.md
├── poetry.lock
├── poetry.toml
├── pyproject.toml
├── src/lab_04_01_order_dataclasses/
│   ├── __init__.py
│   ├── enums.py
│   ├── exceptions.py
│   ├── main.py
│   ├── money.py
│   ├── simulated_data.py
│   ├── validators.py
│   ├── examples/
│   │   ├── __init__.py
│   │   ├── attrs_models.py
│   │   ├── dataclass_comparison.py
│   │   └── inheritance.py
│   └── models/
│       ├── __init__.py
│       ├── customer.py
│       ├── order.py
│       ├── order_item.py
│       └── product.py
└── tests/
    ├── conftest.py
    ├── test_domain.py
    ├── test_examples.py
    └── test_main.py
```

| Archivo | Responsabilidad |
|---|---|
| `__init__.py` de cada paquete | Identifica el paquete y su propósito |
| `enums.py`, `exceptions.py` | Estados y errores descritos en la sección 4 |
| `validators.py` | `text`, `positive_integer`, `currency_code`, `email_address`, `utc_now` y `aware_datetime` protegen valores básicos |
| `money.py` | `decimal_value` convierte, `money` redondea a centavos y `rate` comprueba la fracción |
| `models/customer.py`, `product.py` | Identidad de cliente y catálogo con `reprice` y `deactivate` |
| `models/order_item.py`, `order.py` | Snapshot, cálculos derivados y operaciones del agregado |
| `examples/attrs_models.py` | `Price` y `CatalogEntry` |
| `examples/dataclass_comparison.py` | `RegularLabel`, `DataLabel`, `OrderRank` y `sort_orders` |
| `examples/inheritance.py` | Políticas de cotización estándar y exprés |
| `simulated_data.py` | `catalog` crea productos por llamada. `sample_order` crea la orden de referencia con fecha reproducible |
| `main.py` | `main` ejecuta la CLI y `show_calculations` presenta las propiedades del modelo |
| `conftest.py`, `test_domain.py`, `test_examples.py`, `test_main.py` | Fixture y verificación de invariantes, ejemplos y menú |
| `pyproject.toml`, `poetry.toml`, `poetry.lock` | Empaquetado, comando, herramientas, entorno local y versiones resueltas |
| `.gitignore`, `README.md` | Exclusión local de cobertura XML y guía del laboratorio |

## 7. Instalación, CLI y verificación

```bash
cd fundamental/module-04-objects-and-data-models/lab-04-01-order-dataclasses
poetry env use /opt/homebrew/bin/python3.12
poetry install
poetry check --lock
poetry run order-demo
poetry run python -m lab_04_01_order_dataclasses.main
```

Si el intérprete está en otra ruta, usa `poetry env use python3.12` o especifica su ruta completa. Para reproducir el resultado monetario elige 7 y luego 0. Las opciones 3 a 6 editan líneas, la 8 cambia el estado, la 14 actualiza el envío y las opciones 9 a 13 muestran ejemplos de objetos. La CLI procesa errores de entrada, EOF y Ctrl+C. El código de salida de Ctrl+C es 130.

```text
Select an option: Subtotal: 250.00
Discount: 20.00
Net subtotal: 230.00
Tax: 36.80
Shipping: 30.00
Total: 296.80
```

```bash
poetry run isort --check-only src tests
poetry run black --check src tests
poetry run ruff check src tests
poetry run pytest --cov=lab_04_01_order_dataclasses --cov-branch \
  --cov-report=term-missing --cov-report=html --cov-report=xml -W error
```

Para aplicar formato usa `poetry run isort src tests` y `poetry run black src tests`. Si el comando CLI no está disponible, ejecuta `poetry install` y verifica `poetry env info --path`. Los hooks existentes de pre-commit se limitan por ruta al Lab 01.02. Los tres controles directos cubren este laboratorio.

## 8. Estrategia y resultados de pruebas

Las pruebas usan parametrización para entradas inválidas, fixtures deterministas, un reloj inyectado para trazabilidad y mocks de consola. La suite ejecutó **63 pruebas, 63 aprobadas, 0 fallidas y 0 advertencias**. Coverage reportó **438/438 sentencias y 86/86 ramas**, para **100,00 % combinado** frente al mínimo de 95 %. Los informes locales se generan en `htmlcov/` y `coverage.xml`.

```mermaid
pie showData
    title Distribución de pruebas por archivo
    "test_domain.py" : 52
    "test_examples.py" : 7
    "test_main.py" : 4
```

```mermaid
xychart-beta
    title "Cobertura combinada por componente"
    x-axis ["Modelo y reglas", "Ejemplos", "Datos simulados", "CLI"]
    y-axis "Porcentaje" 0 --> 100
    bar [100, 100, 100, 100]
```

## 9. Comparación con C# y Java

| Tema | Python | .NET/C# | Java |
|---|---|---|---|
| Objetos | Clase y atributos, con `@property` para acceso calculado | Clases con constructores y propiedades `get` y `set` | Clases con constructores y métodos get/set convencionales |
| Datos | `dataclass` configurable, o attrs con converters y validadores | `record` ofrece igualdad por valor y puede declarar miembros mutables | Los componentes del `record` son finales, aunque sus referencias pueden apuntar a mutables. Lombok genera código durante compilación |
| Identidad y orden | `__eq__`, `__hash__`, `__lt__` o claves para `sorted` | `Equals`, `GetHashCode`, `IComparable<T>` e `IComparer<T>` | `equals`, `hashCode`, `Comparable<T>` y `Comparator<T>` |
| Dinero | `Decimal("0.10")`, escala elegida y contexto aritmético | `0.10m` usa `System.Decimal` con precisión finita | `new BigDecimal("0.10")` permite ajustar la escala. `equals` considera la escala y `compareTo` compara el valor numérico |
| Estados y relaciones | `StrEnum`, herencia y composición | `enum` de representación integral, clases e interfaces | `enum` con constantes de tipo clase. Las instancias pueden exponer campos y métodos |

Por ejemplo, `public record CustomerId(string Value);` en C# y `record CustomerId(String value) {}` en Java modelan un ID por valor. La entidad `Customer` del ejercicio conserva la igualdad por ID al excluir sus demás campos. [C# records](https://learn.microsoft.com/en-us/dotnet/csharp/fundamentals/types/records) · [Java records](https://docs.oracle.com/en/java/javase/21/language/records.html) · [Lombok @Value](https://projectlombok.org/features/Value)

## 10. Decisiones, límites y continuidad

El agregado protege sus invariantes a través de métodos. Las líneas inmutables funcionan como objetos de valor, el reloj se inyecta como función y la política de cotización ilustra polimorfismo. Las búsquedas por ID suelen ser `O(1)`. Exponer una tupla o calcular totales recorre las líneas en `O(n)`. El ordenamiento por total recalcula una clave por orden antes de ordenar.

Para un servicio real define límites explícitos de cantidades, importes y precisión, así como una política de impuestos y moneda por jurisdicción. Este ejercicio usa la precisión del contexto decimal activo y supone montos comerciales moderados. El correo de dominio usa una comprobación sintáctica básica. La CLI conserva una sola orden y usa datos ficticios. Persiste snapshots con su propio esquema y prueba cambios monetarios con ejemplos de redondeo y tasas límite.

| Término | Significado |
|---|---|
| Entidad | Objeto identificado a lo largo de su ciclo de vida |
| Objeto de valor | Componente cuya igualdad depende de sus valores |
| Agregado | Entidad que controla cambios de objetos relacionados |
| Snapshot | Copia de términos comerciales para preservar el historial |
| Dunder | Método especial con dos guiones bajos a cada lado |

[Modelo de datos de Python](https://docs.python.org/3.12/reference/datamodel.html) · [decimal](https://docs.python.org/3.12/library/decimal.html) · [Enum](https://docs.python.org/3.12/library/enum.html) · [Poetry](https://python-poetry.org/docs/managing-environments/)

El modelo preserva el historial de precios, las transiciones permitidas y el cálculo de una orden en un solo lugar. El [Lab 04.02](../lab-04-02-order-pydantic-models/README.md) usa el mismo dominio para validar entradas y publicar salidas JSON.
