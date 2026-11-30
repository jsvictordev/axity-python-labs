# Lab 02.01 — JSON Processing and Exception Handling

![Python](https://img.shields.io/badge/Python-3.12.16-3776AB?logo=python&logoColor=white)
![Poetry](https://img.shields.io/badge/Poetry-Dependency%20Management-60A5FA?logo=poetry&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-46%20passed-brightgreen)
![Coverage](https://img.shields.io/badge/Coverage-84%25-green)
![Black](https://img.shields.io/badge/Code%20Style-Black-black)
![Ruff](https://img.shields.io/badge/Linter-Ruff-D7FF64)
![Level](https://img.shields.io/badge/Level-Fundamental-blue)

## 1. Información general

| Propiedad | Descripción |
|---|---|
| Programa | Axity Python Training |
| Nivel | Fundamental |
| Módulo | 02 — Language Basics |
| Laboratorio | 02.01 — JSON Processing |
| Lenguaje | Python |
| Versión | 3.12.16 |
| Gestor de dependencias | Poetry |
| Tipo de aplicación | Command Line Interface (CLI) |
| Framework de pruebas | pytest |
| Pruebas automatizadas | 46 |
| Cobertura de código | 84 % |

## 2. Descripción

Este laboratorio tiene como propósito aplicar los fundamentos del lenguaje Python mediante el desarrollo de una aplicación de consola orientada al procesamiento de órdenes de compra almacenadas en archivos JSON.

La aplicación permite leer archivos, validar estructuras de datos, aplicar reglas de negocio, filtrar colecciones, agrupar información, calcular estadísticas y presentar resultados mediante un menú interactivo.

Se implementa una estrategia de manejo de excepciones que permite identificar errores relacionados con archivos inexistentes, formatos JSON incorrectos, problemas de lectura y datos de negocio inválidos.

El proyecto utiliza exclusivamente la biblioteca estándar de Python para su lógica de ejecución, manteniendo las dependencias externas dentro del grupo de herramientas de desarrollo.

## 3. Objetivos de aprendizaje

### 3.1. Objetivo general

Desarrollar una aplicación funcional que permita comprender y aplicar los fundamentos del lenguaje Python mediante el procesamiento estructurado de información.

### 3.2. Objetivos específicos

- Comprender la sintaxis e indentación de Python.
- Identificar el comportamiento del tipado dinámico.
- Comprender el alcance de variables.
- Manipular listas, diccionarios, conjuntos y tuplas.
- Aplicar estructuras de control condicionales.
- Implementar ciclos `for` y `while`.
- Utilizar structural pattern matching mediante `match-case`.
- Implementar funciones reutilizables.
- Procesar archivos JSON.
- Validar información mediante expresiones regulares.
- Implementar excepciones personalizadas.
- Aplicar estrategias de gestión de errores.
- Utilizar list, set y dictionary comprehensions.
- Filtrar, agrupar y agregar colecciones.
- Implementar pruebas automatizadas.
- Medir la cobertura de código.
- Aplicar buenas prácticas de desarrollo y calidad.

## 4. Alcance funcional

La aplicación proporciona las siguientes funcionalidades:

| ID | Funcionalidad |
|---|---|
| RF-01 | Lectura de archivos JSON |
| RF-02 | Validación de la estructura del documento |
| RF-03 | Validación de campos obligatorios |
| RF-04 | Validación de tipos de datos |
| RF-05 | Validación del formato de correo electrónico |
| RF-06 | Detección de identificadores duplicados |
| RF-07 | Listado de órdenes |
| RF-08 | Filtrado de órdenes por estado |
| RF-09 | Cálculo del importe individual de una orden |
| RF-10 | Cálculo de ventas completadas |
| RF-11 | Agrupación de ventas por cliente |
| RF-12 | Identificación de clientes únicos |
| RF-13 | Conteo de órdenes por estado |
| RF-14 | Generación de estadísticas generales |
| RF-15 | Menú interactivo de consola |
| RF-16 | Recepción de rutas mediante argumentos de consola |
| RF-17 | Gestión de excepciones |
| RF-18 | Gestión de códigos de salida |

## 5. Stack tecnológico

### 5.1. Tecnologías principales

| Tecnología | Responsabilidad |
|---|---|
| Python 3.12 | Lenguaje de programación |
| Poetry | Gestión de dependencias, empaquetado y entornos virtuales |
| JSON | Formato de intercambio de información |
| CLI | Interfaz de interacción con el usuario |

### 5.2. Biblioteca estándar de Python

| Módulo | Responsabilidad |
|---|---|
| `json` | Deserialización de documentos JSON |
| `pathlib` | Manipulación de rutas y archivos |
| `re` | Validación mediante expresiones regulares |
| `math` | Validación de valores numéricos finitos |
| `sys` | Argumentos de consola, salida de errores y códigos de salida |

### 5.3. Herramientas de desarrollo

| Herramienta | Versión utilizada | Responsabilidad |
|---|---|---|
| Black | 26.10.1 | Formateo automático de código |
| isort | 9.0.2 | Organización de importaciones |
| Ruff | 0.17.6 | Análisis estático y linting |
| pytest | 9.2.0 | Ejecución de pruebas automatizadas |
| pytest-cov | 7.1.0 | Medición de cobertura de código |

Las dependencias de desarrollo se administran mediante Poetry y se encuentran registradas en `pyproject.toml` y `poetry.lock`.

## 6. Estructura del proyecto

```text
lab-02-01-json-processing/
├── data/
│   ├── orders.json
│   ├── invalid.json
│   └── invalid_structure.json
│
├── src/
│   └── lab_02_01_json_processing/
│       ├── __init__.py
│       ├── exceptions.py
│       ├── json_reader.py
│       ├── validators.py
│       ├── order_processor.py
│       └── main.py
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_json_reader.py
│   ├── test_validators.py
│   ├── test_order_processor.py
│   └── test_main.py
│
├── .venv/
├── pyproject.toml
├── poetry.toml
├── poetry.lock
└── README.md
```

Los archivos `invalid.json` e `invalid_structure.json` corresponden a ejemplos utilizados durante las pruebas manuales de manejo de errores. Son opcionales para la ejecución normal de la aplicación.

El directorio `.venv/` corresponde al entorno virtual local y no debe incluirse en el control de versiones.

## 7. Arquitectura de la aplicación

El proyecto utiliza una estructura modular basada en la separación de responsabilidades.

Cada módulo tiene una responsabilidad específica, evitando concentrar toda la lógica de la aplicación en un único archivo.

```mermaid
flowchart TD
    A[Usuario CLI] --> B[main.py]
    B --> C[json_reader.py]
    C --> D[(orders.json)]
    B --> E[validators.py]
    B --> F[order_processor.py]
    F --> E
    C --> G[exceptions.py]
    E --> G
    F --> G
    B --> G
    B --> H[Resultados en consola]
```

### 7.1. Componentes

| Componente | Responsabilidad |
|---|---|
| Presentation | Interacción con el usuario y presentación de resultados |
| JSON Reader | Lectura y deserialización de archivos |
| Validation | Validación estructural y reglas de negocio |
| Order Processor | Filtrado, agrupación y agregación |
| Exceptions | Definición de errores específicos |
| Data | Información de entrada |
| Tests | Verificación automatizada del comportamiento |

### 7.2. Principios aplicados

- Separación de responsabilidades.
- Modularidad.
- Reutilización de funciones.
- Centralización de excepciones.
- Validación temprana de información.
- Reducción del acoplamiento.
- Facilidad de mantenimiento.
- Facilidad de pruebas.
- Manejo explícito de errores.

La estructura no pretende implementar una arquitectura limpia o hexagonal completa. Su objetivo es introducir buenas prácticas de organización de código sin agregar complejidad innecesaria durante el nivel fundamental.

## 8. Descripción de archivos y componentes

### 8.1. `src/lab_02_01_json_processing/__init__.py`

Identifica el directorio como un paquete regular de Python.

Permite importar sus módulos mediante rutas de paquete:

```python
from lab_02_01_json_processing.json_reader import read_json
```

Actualmente no contiene lógica de negocio.

### 8.2. `exceptions.py`

Centraliza las excepciones personalizadas de la aplicación.

Su propósito es evitar que los componentes superiores dependan directamente de excepciones de bajo nivel relacionadas con el sistema de archivos o la deserialización de JSON.

#### Jerarquía de excepciones

```mermaid
classDiagram
    Exception <|-- OrderProcessingError
    OrderProcessingError <|-- OrderFileNotFoundError
    OrderProcessingError <|-- InvalidJsonError
    OrderProcessingError <|-- OrderFileReadError
    OrderProcessingError <|-- InvalidOrderError
```

| Excepción | Responsabilidad |
|---|---|
| `OrderProcessingError` | Excepción base del procesamiento de órdenes |
| `OrderFileNotFoundError` | Archivo de órdenes inexistente |
| `InvalidJsonError` | JSON mal formado, codificación inválida o estructura raíz incorrecta |
| `OrderFileReadError` | Problemas de acceso o lectura del archivo |
| `InvalidOrderError` | Información de órdenes inválida |

La jerarquía permite capturar errores específicos o utilizar una excepción general para todos los errores conocidos de la aplicación.

```python
try:
    orders = read_json(file_path)
except OrderProcessingError as error:
    print(error)
```

### 8.3. `json_reader.py`

Responsable de acceder al sistema de archivos y deserializar documentos JSON.

#### Funciones

| Función | Descripción |
|---|---|
| `read_json(file_path)` | Lee un archivo JSON y devuelve una lista de órdenes |

#### Responsabilidades

- Construir rutas mediante `pathlib.Path`.
- Abrir archivos utilizando codificación UTF-8.
- Deserializar información mediante `json.load()`.
- Garantizar el cierre del archivo.
- Validar que el elemento raíz sea una lista.
- Transformar excepciones técnicas en excepciones de la aplicación.

#### Flujo de procesamiento

```mermaid
flowchart TD
    A[Recibir ruta] --> B[Abrir archivo]
    B --> C[Deserializar JSON]
    C --> D{La raiz es una lista}
    D -->|Si| E[Retornar datos]
    D -->|No| F[InvalidJsonError]
    B -->|Archivo inexistente| G[OrderFileNotFoundError]
    B -->|Error de lectura| H[OrderFileReadError]
    C -->|Formato o codificacion invalida| F
```

Este componente no valida las reglas de negocio de cada orden. Esa responsabilidad pertenece al módulo `validators.py`.

### 8.4. `validators.py`

Responsable de verificar la integridad estructural y semántica de las órdenes.

#### Constantes

| Constante | Descripción |
|---|---|
| `VALID_STATUSES` | Tupla con los estados permitidos |
| `REQUIRED_FIELDS` | Tupla con los campos obligatorios |
| `EMAIL_PATTERN` | Expresión regular para validar correos electrónicos |

#### Funciones

| Función | Entrada | Resultado |
|---|---|---|
| `is_valid_email()` | Correo electrónico | Booleano |
| `validate_order()` | Diccionario de una orden | Orden validada |
| `validate_orders()` | Lista de órdenes | Lista validada |

#### Responsabilidades

- Validar que cada orden sea un diccionario.
- Verificar la existencia de campos obligatorios.
- Validar identificadores.
- Validar nombres de clientes.
- Validar correos electrónicos.
- Validar nombres de productos.
- Validar cantidades.
- Validar precios positivos y finitos.
- Validar estados permitidos.
- Detectar identificadores duplicados.
- Informar la posición de una orden inválida.

Se utiliza una estrategia de validación *fail-fast*, deteniendo el procesamiento cuando se identifica el primer error.

### 8.5. `order_processor.py`

Contiene las operaciones relacionadas con el procesamiento y análisis de órdenes.

Este módulo trabaja con colecciones previamente validadas.

No realiza operaciones de entrada o salida de archivos ni solicita información al usuario.

#### Funciones

| Función | Descripción |
|---|---|
| `filter_by_status()` | Filtra órdenes por estado |
| `calculate_order_total()` | Calcula el importe individual |
| `calculate_total_sales()` | Calcula el total de ventas completadas |
| `group_sales_by_customer()` | Agrupa ventas completadas por cliente |
| `get_unique_customers()` | Obtiene nombres de clientes únicos |
| `count_orders_by_status()` | Contabiliza órdenes por estado |
| `generate_summary()` | Genera un resumen estadístico |

#### Fórmula de importe individual

```text
Order Total = Quantity × Unit Price
```

#### Fórmula de ventas completadas

```text
Total Sales = Sum of completed order totals
```

#### Fórmula de importe promedio

```text
Average Order = Total Amount / Number of Orders
```

Cuando no existen órdenes, los indicadores numéricos retornan cero para evitar errores como divisiones entre cero.

### 8.6. `main.py`

Representa el punto de entrada de la aplicación y contiene la lógica de presentación.

#### Funciones

| Función | Responsabilidad |
|---|---|
| `show_menu()` | Mostrar las opciones disponibles |
| `display_orders()` | Presentar una colección de órdenes |
| `display_summary()` | Mostrar estadísticas generales |
| `run_menu()` | Gestionar el ciclo interactivo |
| `main()` | Coordinar la ejecución de la aplicación |

#### Responsabilidades

- Obtener argumentos de consola.
- Resolver la ruta del archivo JSON.
- Invocar el lector de archivos.
- Invocar las validaciones.
- Presentar el menú interactivo.
- Procesar las opciones seleccionadas.
- Mostrar resultados.
- Gestionar errores conocidos.
- Gestionar interrupciones de ejecución.
- Retornar códigos de salida.

El módulo utiliza `match-case` para seleccionar operaciones y un ciclo `while` para mantener activa la aplicación.

### 8.7. `data/orders.json`

Contiene el conjunto de datos utilizado por la aplicación.

Representa una colección de órdenes de compra simuladas.

### 8.8. `data/invalid.json`

Archivo de prueba manual que contiene una estructura JSON intencionalmente incorrecta.

Permite verificar el manejo de errores de deserialización.

### 8.9. `data/invalid_structure.json`

Archivo de prueba manual que contiene JSON sintácticamente válido, pero cuya estructura raíz no corresponde a una lista.

Permite diferenciar entre errores de sintaxis y errores de estructura.

### 8.10. `pyproject.toml`

Archivo principal de configuración del proyecto.

Contiene:

- Metadatos del paquete.
- Requisitos de versión de Python.
- Dependencias de desarrollo.
- Configuración de empaquetado.
- Registro del comando de consola.
- Configuración adicional de herramientas, cuando corresponda.

El comando de consola se registra mediante:

```toml
[project.scripts]
orders = "lab_02_01_json_processing.main:main"
```

### 8.11. `poetry.lock`

Registra las versiones resueltas de las dependencias directas y transitivas.

Permite reproducir el entorno de desarrollo utilizando las mismas versiones de dependencias.

Debe mantenerse bajo control de versiones.

### 8.12. `poetry.toml`

Contiene la configuración local de Poetry.

En este laboratorio se utiliza para mantener el entorno virtual dentro del directorio del proyecto.

```toml
[virtualenvs]
in-project = true
```

### 8.13. `tests/`

Contiene las pruebas automatizadas de los componentes de la aplicación.

Las pruebas se encuentran separadas por responsabilidad y utilizan fixtures para preparar información reutilizable.

## 9. Modelo de datos

Cada orden se representa mediante un diccionario de Python obtenido de la deserialización de un objeto JSON.

### 9.1. Ejemplo de una orden

```json
{
    "id": 1001,
    "customer": "Juan Perez",
    "email": "juan@example.com",
    "product": "Laptop",
    "quantity": 2,
    "unit_price": 15000,
    "status": "completed"
}
```

### 9.2. Diccionario de datos

| Campo | Tipo Python | Obligatorio | Descripción |
|---|---|---|---|
| `id` | `int` | Sí | Identificador único |
| `customer` | `str` | Sí | Nombre del cliente |
| `email` | `str` | Sí | Correo electrónico |
| `product` | `str` | Sí | Nombre del producto |
| `quantity` | `int` | Sí | Cantidad adquirida |
| `unit_price` | `int` o `float` | Sí | Precio unitario |
| `status` | `str` | Sí | Estado de la orden |

### 9.3. Estados permitidos

| Estado | Descripción |
|---|---|
| `completed` | Orden completada |
| `pending` | Orden pendiente |
| `cancelled` | Orden cancelada |

### 9.4. Dataset de ejemplo

| ID | Cliente | Producto | Cantidad | Precio unitario | Estado | Importe |
|---|---|---|---:|---:|---|---:|
| 1001 | Juan Perez | Laptop | 2 | $15,000 | completed | $30,000 |
| 1002 | Maria Lopez | Monitor | 3 | $4,500 | pending | $13,500 |
| 1003 | Juan Perez | Keyboard | 2 | $1,200 | completed | $2,400 |
| 1004 | Carlos Garcia | Mouse | 5 | $500 | cancelled | $2,500 |
| 1005 | Maria Lopez | Headphones | 2 | $1,800 | completed | $3,600 |

## 10. Reglas de negocio

| ID | Regla |
|---|---|
| RN-01 | El elemento raíz del JSON debe ser una lista |
| RN-02 | Cada orden debe representarse mediante un diccionario |
| RN-03 | Todos los campos obligatorios deben estar presentes |
| RN-04 | El identificador debe ser un entero positivo |
| RN-05 | No se permiten identificadores duplicados |
| RN-06 | El nombre del cliente no puede estar vacío |
| RN-07 | El correo debe cumplir el formato básico definido |
| RN-08 | El nombre del producto no puede estar vacío |
| RN-09 | La cantidad debe ser un entero positivo |
| RN-10 | El precio debe ser numérico, positivo y finito |
| RN-11 | El estado debe pertenecer a los estados permitidos |
| RN-12 | Los booleanos no se aceptan como cantidades, identificadores o precios |
| RN-13 | Únicamente las órdenes completadas se consideran ventas |
| RN-14 | Las estadísticas generales incluyen todos los estados |
| RN-15 | Las ventas por cliente consideran únicamente órdenes completadas |
| RN-16 | Una colección vacía debe procesarse sin generar errores |
| RN-17 | Una orden inválida detiene la validación de la colección |

## 11. Flujo de ejecución

```mermaid
sequenceDiagram
    actor User
    participant Main
    participant Reader as JSON Reader
    participant Validator
    participant Processor
    participant File as orders.json

    User->>Main: Iniciar aplicacion
    Main->>Reader: read_json(file_path)
    Reader->>File: Leer archivo
    File-->>Reader: Contenido JSON
    Reader-->>Main: Lista de ordenes
    Main->>Validator: validate_orders(orders)
    Validator-->>Main: Ordenes validadas

    loop Menu interactivo
        Main-->>User: Mostrar opciones
        User->>Main: Seleccionar operacion
        Main->>Processor: Procesar ordenes
        Processor-->>Main: Resultado
        Main-->>User: Mostrar resultado
    end

    User->>Main: Seleccionar salida
    Main-->>User: Finalizar aplicacion
```

### 11.1. Procesamiento normal

1. Se inicia la aplicación.
2. Se obtiene la ruta del archivo.
3. Se deserializa el documento JSON.
4. Se valida la estructura del documento.
5. Se validan las órdenes.
6. Se presenta el menú.
7. El usuario selecciona una operación.
8. Se procesa la información.
9. Se presentan los resultados.
10. El ciclo continúa hasta seleccionar la opción de salida.

### 11.2. Procesamiento con errores

Cuando ocurre una excepción conocida durante la carga o validación:

1. Se identifica el error.
2. Se genera o propaga una excepción personalizada.
3. La excepción es capturada por el componente principal.
4. Se muestra un mensaje descriptivo.
5. La aplicación termina con un código de salida distinto de cero.

Los errores conocidos durante una operación del menú pueden ser gestionados sin finalizar toda la aplicación.

## 12. Fundamentos de Python aplicados

### 12.1. Sintaxis e indentación

Python utiliza la indentación para delimitar bloques de código.

A diferencia de Java y C#, no requiere llaves para definir el cuerpo de funciones, clases o estructuras de control.

```python
if order["status"] == "completed":
    print("Order completed")
```

El proyecto utiliza una indentación de cuatro espacios siguiendo las convenciones de PEP 8.

### 12.2. Tipado dinámico

Python determina el tipo de una variable durante la ejecución.

```python
customer = "Juan Perez"
quantity = 2
unit_price = 15000
```

No es obligatorio declarar explícitamente el tipo de cada variable.

Sin embargo, el tipado dinámico hace necesario validar los datos recibidos desde fuentes externas.

### 12.3. Tipos básicos

| Tipo | Descripción | Ejemplo |
|---|---|---|
| `int` | Número entero | `1001` |
| `float` | Número de punto flotante | `15000.50` |
| `str` | Cadena de caracteres | `"Laptop"` |
| `bool` | Valor lógico | `True` |
| `NoneType` | Ausencia de valor | `None` |

### 12.4. Listas

Una lista es una colección ordenada y mutable.

En este laboratorio representa la colección de órdenes.

```python
orders = [
    {"id": 1001},
    {"id": 1002},
]
```

Operaciones utilizadas:

```python
orders.append(new_order)
len(orders)
orders[0]
```

### 12.5. Diccionarios

Un diccionario almacena pares de clave y valor.

```python
order = {
    "id": 1001,
    "customer": "Juan Perez",
}
```

Acceso directo:

```python
order["customer"]
```

Acceso seguro con valor predeterminado:

```python
order.get("customer", "Unknown")
```

El acceso directo genera `KeyError` cuando la clave no existe, mientras que `get()` permite retornar un valor predeterminado.

### 12.6. Conjuntos

Un conjunto almacena elementos únicos.

Se utiliza para identificar clientes, detectar identificadores duplicados y validar campos obligatorios.

```python
seen_ids = set()

seen_ids.add(1001)
seen_ids.add(1001)

print(len(seen_ids))
```

Resultado:

```text
1
```

También permite realizar operaciones matemáticas entre conjuntos:

```python
missing_fields = set(REQUIRED_FIELDS) - set(order)
```

### 12.7. Tuplas

Una tupla es una colección ordenada e inmutable.

```python
VALID_STATUSES = (
    "completed",
    "pending",
    "cancelled",
)
```

Se utiliza para representar valores que no deberían modificarse durante la ejecución.

### 12.8. Comparación de colecciones

| Característica | list | dict | set | tuple |
|---|---|---|---|---|
| Mutable | Sí | Sí | Sí | No |
| Orden garantizado | Sí | Inserción | No | Sí |
| Duplicados | Sí | Claves únicas | No | Sí |
| Acceso | Índice | Clave | Pertenencia | Índice |
| Uso principal | Colecciones | Entidades | Unicidad | Valores fijos |

### 12.9. Operadores

| Categoría | Operadores utilizados |
|---|---|
| Aritméticos | `+`, `-`, `*`, `/` |
| Comparación | `==`, `<=`, `>` |
| Lógicos | `and`, `or`, `not` |
| Pertenencia | `in`, `not in` |
| Identidad | `is`, `is not` |

Ejemplo:

```python
if type(order["quantity"]) is not int or order["quantity"] <= 0:
    raise InvalidOrderError("Invalid quantity.")
```

### 12.10. Validación de booleanos

En Python, `bool` es una subclase de `int`.

```python
isinstance(True, int)
# True
```

Por este motivo, se utiliza una comprobación estricta del tipo para los campos que deben contener números enteros:

```python
type(value) is int
```

Esto evita aceptar valores booleanos como identificadores o cantidades.

### 12.11. Control de flujo condicional

Las instrucciones `if`, `elif` y `else` permiten ejecutar bloques de código según condiciones.

```python
if status == "completed":
    print("Completed order")
elif status == "pending":
    print("Pending order")
else:
    print("Other status")
```

En el laboratorio se utilizan principalmente para validar información y gestionar condiciones especiales.

### 12.12. Ciclo `for`

Permite recorrer los elementos de una colección.

```python
for order in orders:
    print(order["id"])
```

También se utiliza `enumerate()` para obtener simultáneamente el índice y el elemento:

```python
for index, order in enumerate(orders, start=1):
    print(index, order)
```

### 12.13. Ciclo `while`

Se utiliza para mantener activo el menú interactivo.

```python
while True:
    option = input("Select an option: ")

    if option == "0":
        break
```

### 12.14. Instrucciones de control

| Instrucción | Comportamiento |
|---|---|
| `break` | Finaliza el ciclo actual |
| `continue` | Continúa con la siguiente iteración |
| `return` | Finaliza una función y puede devolver un resultado |
| `pass` | Representa una operación vacía |

### 12.15. Structural pattern matching

Python incorpora `match-case` desde la versión 3.10.

```python
match option:
    case "1":
        display_orders(orders)

    case "6":
        display_summary(orders)

    case "0":
        break

    case _:
        print("Invalid option")
```

El patrón `_` representa un caso comodín.

Aunque puede utilizarse de forma similar a un `switch`, structural pattern matching también permite evaluar estructuras como diccionarios, secuencias y objetos.

### 12.16. Alcance de variables

Python utiliza la regla LEGB para resolver nombres.

| Alcance | Descripción |
|---|---|
| Local | Variables de la función actual |
| Enclosing | Variables de funciones exteriores |
| Global | Variables del módulo |
| Built-in | Funciones y nombres incorporados |

Ejemplo:

```python
VALID_STATUSES = ("completed", "pending", "cancelled")


def validate_status(status):
    is_valid = status in VALID_STATUSES
    return is_valid
```

`VALID_STATUSES` pertenece al alcance global del módulo, mientras que `status` e `is_valid` pertenecen al alcance local de la función.

### 12.17. Funciones

Las funciones permiten encapsular operaciones reutilizables.

```python
def calculate_order_total(order):
    return order["quantity"] * order["unit_price"]
```

Se utilizan para reducir duplicación, separar responsabilidades y facilitar las pruebas automatizadas.

### 12.18. List comprehensions

Permiten construir listas de manera declarativa.

```python
completed_orders = [
    order
    for order in orders
    if order["status"] == "completed"
]
```

Equivalen a recorrer una colección, evaluar una condición y agregar los elementos que cumplen dicha condición.

### 12.19. Set comprehensions

Permiten construir conjuntos eliminando duplicados.

```python
customers = {
    order["customer"]
    for order in orders
}
```

### 12.20. Dictionary comprehensions

Permiten construir diccionarios dinámicamente.

```python
orders_by_status = {
    status: len(filter_by_status(orders, status))
    for status in VALID_STATUSES
}
```

### 12.21. Generator expressions

Permiten generar elementos bajo demanda.

```python
total = sum(
    calculate_order_total(order)
    for order in orders
)
```

A diferencia de una list comprehension, no requieren almacenar todos los valores intermedios en una lista adicional.

### 12.22. Desempaquetado de diccionarios

El operador `**` permite incorporar los elementos de un diccionario dentro de otro.

```python
new_order = {
    **valid_order,
    "id": 1002,
    "status": "pending",
}
```

Esta técnica se utiliza principalmente en los fixtures de pruebas.

### 12.23. Funciones incorporadas

| Función | Responsabilidad |
|---|---|
| `len()` | Contar elementos |
| `sum()` | Sumar valores |
| `min()` | Obtener el menor valor |
| `max()` | Obtener el mayor valor |
| `sorted()` | Ordenar elementos |
| `enumerate()` | Obtener índice y elemento |
| `isinstance()` | Validar tipos compatibles |
| `type()` | Obtener el tipo concreto |
| `all()` | Verificar que todas las condiciones sean verdaderas |
| `set()` | Construir conjuntos |
| `print()` | Mostrar información |
| `input()` | Obtener información del usuario |

### 12.24. Expresiones condicionales

Permiten asignar un valor según una condición.

```python
average = sum(totals) / len(totals) if totals else 0
```

En este caso se evita una división entre cero cuando no existen órdenes.

### 12.25. F-strings

Permiten interpolar variables dentro de cadenas.

```python
total = 36000

print(f"Total: ${total:,.2f}")
```

Resultado:

```text
Total: $36,000.00
```

### 12.26. Context managers

La instrucción `with` permite gestionar recursos de manera segura.

```python
with path.open("r", encoding="utf-8") as file:
    data = json.load(file)
```

El archivo se cierra automáticamente al finalizar el bloque, incluso cuando ocurre una excepción.

## 13. Expresiones regulares

La validación de correos electrónicos se realiza mediante el módulo `re`.

### 13.1. Patrón utilizado

```python
EMAIL_PATTERN = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
```

### 13.2. Descripción del patrón

| Expresión | Significado |
|---|---|
| `^` | Inicio de la cadena |
| `[a-zA-Z0-9._%+-]+` | Caracteres permitidos antes del arroba |
| `@` | Separador obligatorio |
| `[a-zA-Z0-9.-]+` | Caracteres del dominio |
| `\.` | Punto literal |
| `[a-zA-Z]{2,}` | Terminación de al menos dos letras |
| `$` | Final de la cadena |

### 13.3. Validación

```python
def is_valid_email(email):
    return (
        isinstance(email, str)
        and re.fullmatch(EMAIL_PATTERN, email) is not None
    )
```

### 13.4. Ejemplos

| Correo electrónico | Resultado |
|---|---|
| `juan@example.com` | Válido |
| `user.name@gmail.com` | Válido |
| `user+test@example.com.mx` | Válido |
| `invalid-email` | Inválido |
| `user@domain` | Inválido |
| `user@@example.com` | Inválido |
| Cadena vacía | Inválido |

Esta expresión regular realiza una validación básica de formato. No garantiza que el dominio o la dirección de correo electrónico existan ni implementa todas las reglas de los estándares de correo electrónico.

## 14. Gestión de errores y excepciones

### 14.1. Estructuras de manejo de excepciones

| Instrucción | Responsabilidad |
|---|---|
| `try` | Ejecutar código que puede generar errores |
| `except` | Capturar excepciones |
| `else` | Ejecutar código cuando no ocurre una excepción en el bloque `try` |
| `finally` | Ejecutar operaciones de limpieza |
| `raise` | Lanzar una excepción |

La aplicación utiliza principalmente `try`, `except` y `raise`. La liberación de archivos se realiza mediante context managers, sin necesidad de un bloque `finally` explícito.

### 14.2. Transformación de excepciones

```python
except FileNotFoundError as error:
    raise OrderFileNotFoundError(
        f"File not found: {path}"
    ) from error
```

La expresión `from error` conserva la excepción original como causa de la nueva excepción.

Esta técnica se conoce como *exception chaining* y facilita el diagnóstico de problemas.

### 14.3. Escenarios gestionados

| Escenario | Excepción resultante |
|---|---|
| Archivo inexistente | `OrderFileNotFoundError` |
| JSON mal formado | `InvalidJsonError` |
| Codificación inválida | `InvalidJsonError` |
| Estructura raíz incorrecta | `InvalidJsonError` |
| Error de acceso al archivo | `OrderFileReadError` |
| Campo obligatorio inexistente | `InvalidOrderError` |
| Correo inválido | `InvalidOrderError` |
| Cantidad inválida | `InvalidOrderError` |
| Precio inválido | `InvalidOrderError` |
| Estado inválido | `InvalidOrderError` |
| Identificador duplicado | `InvalidOrderError` |

### 14.4. Códigos de salida

| Código | Descripción |
|---|---|
| `0` | Ejecución exitosa o interrupción gestionada |
| `1` | Error conocido durante la ejecución |

Los códigos de salida permiten integrar la aplicación con scripts de automatización y procesos CI/CD.

### 14.5. Punto de entrada

```python
if __name__ == "__main__":
    sys.exit(main())
```

Esta condición permite ejecutar la aplicación como módulo y evita iniciar automáticamente el menú cuando `main.py` se importa desde otro componente.

## 15. Equivalencias con C# y Java

| Concepto | Python | C# | Java |
|---|---|---|---|
| Lista | `list` | `List<T>` | `ArrayList<T>` |
| Diccionario | `dict` | `Dictionary<K,V>` | `HashMap<K,V>` |
| Conjunto | `set` | `HashSet<T>` | `HashSet<T>` |
| Tupla | `tuple` | `ValueTuple` | Sin equivalente directo general |
| Función | `def` | Método | Método |
| Ausencia de valor | `None` | `null` | `null` |
| Control de flujo | `match-case` | `switch` | `switch` |
| Excepciones | `try-except` | `try-catch` | `try-catch` |
| Lanzar excepción | `raise` | `throw` | `throw` |
| Gestión de recursos | `with` | `using` | try-with-resources |
| Filtrado | Comprehension | LINQ | Streams |
| Pruebas | pytest | xUnit | JUnit |
| Dependencias | Poetry | NuGet | Maven / Gradle |

Las equivalencias son conceptuales. Cada lenguaje presenta diferencias en su sistema de tipos, ejecución y características particulares.

## 16. Instalación y configuración

### 16.1. Requisitos previos

- Git.
- Python 3.12.
- Poetry.
- Terminal compatible con los comandos utilizados.

### 16.2. Obtener el repositorio

```bash
git clone git@github.com:jsvictordev/axity-python-labs.git

cd axity-python-labs/fundamental/module-02-language-basics/lab-02-01-json-processing
```

### 16.3. Configurar el entorno virtual

```bash
poetry config virtualenvs.in-project true --local
```

Seleccionar Python 3.12:

```bash
poetry env use python3.12
```

En macOS con Apple Silicon y Python instalado mediante Homebrew también puede utilizarse:

```bash
poetry env use /opt/homebrew/bin/python3.12
```

### 16.4. Instalar dependencias

```bash
poetry install
```

### 16.5. Verificar el entorno

```bash
poetry env info
```

```bash
poetry run python --version
```

```bash
poetry show --only dev
```

### 16.6. Activación opcional del entorno virtual

```bash
source "$(poetry env info --path)/bin/activate"
```

No es obligatorio activar manualmente el entorno cuando se utiliza `poetry run`.

## 17. Ejecución de la aplicación

### 17.1. Ejecutar mediante el módulo Python

```bash
poetry run python -m lab_02_01_json_processing.main
```

### 17.2. Ejecutar mediante el entry point

```bash
poetry run orders
```

### 17.3. Ejecutar con un archivo específico

```bash
poetry run orders data/orders.json
```

También es posible proporcionar una ruta absoluta a un archivo compatible.

### 17.4. Menú principal

```text
====================================
       AXITY PYTHON LABS
       Order Processing System
====================================
1. List all orders
2. Filter orders by status
3. Calculate total sales
4. Group sales by customer
5. Show unique customers
6. Generate order summary
0. Exit
====================================
Select an option:
```

## 18. Ejemplos de ejecución

### 18.1. Listar órdenes

Seleccionar la opción `1`.

```text
ID: 1001 | Customer: Juan Perez | Product: Laptop | Status: completed | Total: $30,000.00
ID: 1002 | Customer: Maria Lopez | Product: Monitor | Status: pending | Total: $13,500.00
ID: 1003 | Customer: Juan Perez | Product: Keyboard | Status: completed | Total: $2,400.00
ID: 1004 | Customer: Carlos Garcia | Product: Mouse | Status: cancelled | Total: $2,500.00
ID: 1005 | Customer: Maria Lopez | Product: Headphones | Status: completed | Total: $3,600.00
```

### 18.2. Filtrar órdenes

Seleccionar la opción `2` e introducir un estado.

```text
Available statuses: completed, pending, cancelled
Enter status: completed
```

Resultado: órdenes con identificadores 1001, 1003 y 1005.

### 18.3. Calcular ventas completadas

Seleccionar la opción `3`.

```text
Total completed sales: $36,000.00
```

### 18.4. Agrupar ventas por cliente

Seleccionar la opción `4`.

```text
=== SALES BY CUSTOMER ===
Juan Perez: $32,400.00
Maria Lopez: $3,600.00
```

### 18.5. Mostrar clientes únicos

Seleccionar la opción `5`.

```text
=== UNIQUE CUSTOMERS ===
1. Carlos Garcia
2. Juan Perez
3. Maria Lopez
```

### 18.6. Generar resumen

Seleccionar la opción `6`.

```text
=== ORDER SUMMARY ===
Total orders: 5
Unique customers: 3
Total amount: $52,000.00
Completed sales: $36,000.00
Average order: $10,400.00
Minimum order: $2,400.00
Maximum order: $30,000.00

Orders by status:
  completed: 3
  pending: 1
  cancelled: 1
```

### 18.7. Salir de la aplicación

Seleccionar la opción `0`.

```text
Goodbye!
```

## 19. Resultados del procesamiento

### 19.1. Indicadores generales

| Indicador | Resultado |
|---|---:|
| Total de órdenes | 5 |
| Clientes únicos | 3 |
| Importe de todas las órdenes | $52,000.00 |
| Ventas completadas | $36,000.00 |
| Importe promedio | $10,400.00 |
| Importe mínimo | $2,400.00 |
| Importe máximo | $30,000.00 |

### 19.2. Distribución por estado

| Estado | Órdenes | Porcentaje | Importe |
|---|---:|---:|---:|
| completed | 3 | 60 % | $36,000.00 |
| pending | 1 | 20 % | $13,500.00 |
| cancelled | 1 | 20 % | $2,500.00 |
| **Total** | **5** | **100 %** | **$52,000.00** |

### 19.3. Ventas por cliente

| Cliente | Ventas completadas | Participación |
|---|---:|---:|
| Juan Perez | $32,400.00 | 90 % |
| Maria Lopez | $3,600.00 | 10 % |
| **Total** | **$36,000.00** | **100 %** |

Los importes corresponden a datos simulados expresados en pesos mexicanos.

## 20. Pruebas manuales de errores

### 20.1. Archivo inexistente

```bash
poetry run orders data/not_found.json
```

Resultado esperado:

```text
Application error: File not found: data/not_found.json
```

### 20.2. JSON mal formado

```bash
poetry run orders data/invalid.json
```

Resultado esperado:

```text
Application error: Invalid JSON at line 2, column 1
```

La posición exacta depende del contenido del archivo.

### 20.3. Estructura JSON incorrecta

```bash
poetry run orders data/invalid_structure.json
```

Resultado esperado:

```text
Application error: The JSON root must be a list of orders.
```

### 20.4. Verificación del código de salida

Inmediatamente después de ejecutar un escenario de error:

```bash
echo $?
```

Resultado esperado:

```text
1
```

## 21. Estrategia de pruebas automatizadas

El proyecto utiliza pytest para verificar el comportamiento de los componentes de manera independiente.

Las pruebas cubren escenarios exitosos, errores esperados, casos límite y comportamiento de la interfaz de consola.

### 21.1. Patrón AAA

Las pruebas utilizan el patrón Arrange, Act, Assert.

| Fase | Responsabilidad |
|---|---|
| Arrange | Preparar los datos |
| Act | Ejecutar la operación |
| Assert | Verificar el resultado |

Ejemplo:

```python
def test_calculate_order_total(valid_order):
    # Arrange
    expected_total = 30000

    # Act
    result = calculate_order_total(valid_order)

    # Assert
    assert result == expected_total
```

### 21.2. Fixtures

Los fixtures permiten preparar información reutilizable.

Se encuentran definidos en `tests/conftest.py`.

| Fixture | Responsabilidad |
|---|---|
| `valid_order` | Proporcionar una orden válida |
| `sample_orders` | Proporcionar una colección de cinco órdenes |

Pytest ejecuta los fixtures cuando son solicitados por una prueba.

Por defecto, su alcance es por función, lo que favorece el aislamiento.

### 21.3. Fixtures incorporados

| Fixture | Responsabilidad |
|---|---|
| `tmp_path` | Proporcionar directorios temporales |
| `capsys` | Capturar stdout y stderr |
| `monkeypatch` | Modificar temporalmente funciones y atributos |

### 21.4. Parametrización

La parametrización permite ejecutar una misma prueba con diferentes valores.

```python
@pytest.mark.parametrize(
    "email,expected",
    [
        ("juan@example.com", True),
        ("invalid-email", False),
        ("", False),
    ],
)
def test_email_validation(email, expected):
    assert is_valid_email(email) is expected
```

Cada conjunto de parámetros se ejecuta como un caso de prueba independiente.

### 21.5. Validación de excepciones

```python
with pytest.raises(InvalidOrderError):
    validate_order(order)
```

La prueba verifica que la operación produzca la excepción esperada.

## 22. Documentación de los archivos de pruebas

### 22.1. `tests/conftest.py`

Centraliza los fixtures compartidos por las pruebas.

Evita duplicar información de preparación y permite mantener conjuntos de datos independientes de los archivos JSON utilizados por la aplicación.

### 22.2. `tests/test_json_reader.py`

Contiene siete pruebas relacionadas con la lectura de archivos.

| Caso | Escenario |
|---|---|
| `test_read_valid_json` | Lectura correcta de JSON |
| `test_read_empty_list` | Lectura de una lista vacía |
| `test_file_not_found` | Archivo inexistente |
| `test_invalid_json` | JSON mal formado |
| `test_invalid_json_structure` | Estructura raíz incorrecta |
| `test_invalid_file_encoding` | Codificación inválida |
| `test_read_directory_as_file` | Intento de leer un directorio |

### 22.3. `tests/test_validators.py`

Contiene 21 casos de prueba relacionados con las reglas de validación.

| Función de prueba | Casos |
|---|---:|
| `test_email_validation` | 8 |
| `test_validate_valid_order` | 1 |
| `test_validate_invalid_order` | 9 |
| `test_missing_required_field` | 1 |
| `test_validate_orders` | 1 |
| `test_duplicate_order_id` | 1 |
| **Total** | **21** |

Se verifican correos válidos e inválidos, cantidades negativas, booleanos, estados desconocidos, campos faltantes e identificadores duplicados.

### 22.4. `tests/test_order_processor.py`

Contiene 12 casos de prueba relacionados con el procesamiento de órdenes.

| Función de prueba | Casos |
|---|---:|
| `test_filter_by_status` | 3 |
| `test_filter_invalid_status` | 1 |
| `test_calculate_order_total` | 1 |
| `test_calculate_total_sales` | 1 |
| `test_group_sales_by_customer` | 1 |
| `test_get_unique_customers` | 1 |
| `test_count_orders_by_status` | 1 |
| `test_generate_summary` | 1 |
| `test_generate_empty_summary` | 1 |
| `test_calculate_empty_sales` | 1 |
| **Total** | **12** |

### 22.5. `tests/test_main.py`

Contiene seis pruebas relacionadas con la presentación y ejecución de la aplicación.

| Caso | Escenario |
|---|---|
| `test_display_orders` | Presentación de órdenes |
| `test_display_empty_orders` | Presentación de una colección vacía |
| `test_display_summary` | Presentación de estadísticas |
| `test_menu_exit` | Salida del menú |
| `test_menu_invalid_option` | Gestión de opciones incorrectas |
| `test_main_missing_file` | Gestión de archivos inexistentes |

## 23. Ejecución de pruebas

### 23.1. Ejecutar todas las pruebas

```bash
poetry run pytest
```

### 23.2. Ejecutar con información detallada

```bash
poetry run pytest -v
```

### 23.3. Ejecutar pruebas específicas

```bash
poetry run pytest tests/test_json_reader.py -v
```

```bash
poetry run pytest tests/test_validators.py -v
```

```bash
poetry run pytest tests/test_order_processor.py -v
```

```bash
poetry run pytest tests/test_main.py -v
```

### 23.4. Comandos adicionales

| Comando | Descripción |
|---|---|
| `poetry run pytest -q` | Resultado resumido |
| `poetry run pytest -x` | Detenerse en el primer error |
| `poetry run pytest --lf` | Ejecutar las últimas pruebas fallidas |
| `poetry run pytest -k email` | Filtrar pruebas por nombre |
| `poetry run pytest --collect-only` | Mostrar las pruebas detectadas |

## 24. Resultados de pruebas automatizadas

La suite fue ejecutada satisfactoriamente el 25 de noviembre de 2026 en un entorno macOS con Python 3.12.16.

### 24.1. Resultados por componente

| Componente | Pruebas | Exitosas | Fallidas |
|---|---:|---:|---:|
| JSON Reader | 7 | 7 | 0 |
| Validators | 21 | 21 | 0 |
| Order Processor | 12 | 12 | 0 |
| Main / CLI | 6 | 6 | 0 |
| **Total** | **46** | **46** | **0** |

### 24.2. Resultado de ejecución

```text
platform darwin -- Python 3.12.16, pytest-9.2.0
plugins: platformdirs-4.14.8, cov-7.1.0

collected 46 items

tests/test_json_reader.py .......                 [ 15%]
tests/test_main.py ......                         [ 28%]
tests/test_order_processor.py ............        [ 54%]
tests/test_validators.py .....................    [100%]

================ 46 passed in 0.10s ================
```

### 24.3. Indicadores de calidad

| Indicador | Resultado |
|---|---:|
| Total de pruebas | 46 |
| Pruebas exitosas | 46 |
| Pruebas fallidas | 0 |
| Tasa de éxito | 100 % |
| Tiempo de ejecución registrado | 0.10 segundos |

El tiempo de ejecución puede variar según el equipo y las condiciones del entorno.

## 25. Cobertura de código

La cobertura se mide mediante pytest-cov.

### 25.1. Ejecutar reporte de cobertura

```bash
poetry run pytest \
  --cov=lab_02_01_json_processing \
  --cov-report=term-missing
```

### 25.2. Resultados obtenidos

```text
Name                     Stmts   Miss  Cover
--------------------------------------------
__init__.py                  0      0   100%
exceptions.py                5      0   100%
json_reader.py              19      0   100%
main.py                     94     29    69%
order_processor.py          25      0   100%
validators.py               46      2    96%
--------------------------------------------
TOTAL                      189     31    84%
```

### 25.3. Cobertura por componente

| Componente | Sentencias | No cubiertas | Cobertura |
|---|---:|---:|---:|
| `__init__.py` | 0 | 0 | 100 % |
| `exceptions.py` | 5 | 0 | 100 % |
| `json_reader.py` | 19 | 0 | 100 % |
| `main.py` | 94 | 29 | 69 % |
| `order_processor.py` | 25 | 0 | 100 % |
| `validators.py` | 46 | 2 | 96 % |
| **Total** | **189** | **31** | **84 %** |

### 25.4. Análisis de cobertura

Los componentes responsables de la lectura de archivos y procesamiento de órdenes alcanzaron una cobertura de sentencias del 100 %.

El módulo de validación alcanzó una cobertura del 96 %, quedando dos sentencias pendientes de ejecución mediante pruebas.

El componente principal alcanzó una cobertura del 69 %, debido principalmente a opciones del menú y rutas de ejecución que todavía no cuentan con pruebas automatizadas específicas.

### 25.5. Áreas de mejora

- Automatizar todas las opciones del menú.
- Probar estados incorrectos introducidos por el usuario.
- Probar la ejecución exitosa de `main()`.
- Probar interrupciones mediante `KeyboardInterrupt`.
- Probar el manejo de `EOFError`.
- Probar entradas que no sean diccionarios.
- Probar colecciones que no sean listas.
- Incorporar pruebas de valores numéricos no finitos.
- Incorporar cobertura de ramas.

La cobertura obtenida representa cobertura de sentencias, no cobertura completa de todas las condiciones, ramas o combinaciones posibles.

Un porcentaje de cobertura elevado no garantiza por sí mismo la ausencia de defectos.

### 25.6. Generar reporte HTML

```bash
poetry run pytest \
  --cov=lab_02_01_json_processing \
  --cov-report=html
```

En macOS:

```bash
open htmlcov/index.html
```

### 25.7. Generar cobertura de ramas

```bash
poetry run pytest \
  --cov=lab_02_01_json_processing \
  --cov-branch \
  --cov-report=term-missing
```

La cobertura de ramas constituye una medición adicional y no debe confundirse con el 84 % registrado en el reporte original.

## 26. Calidad de código

El proyecto utiliza herramientas de formateo y análisis estático para mantener un estilo consistente.

### 26.1. PEP 8

PEP 8 proporciona convenciones de estilo para código Python.

Entre las convenciones aplicadas se encuentran:

- Indentación de cuatro espacios.
- Nombres de funciones en `snake_case`.
- Nombres de clases en `PascalCase`.
- Constantes en `UPPER_CASE`.
- Separación de responsabilidades.
- Organización de importaciones.
- Espaciado consistente.
- Uso de docstrings.

### 26.2. isort

Organiza las importaciones de los módulos.

```bash
poetry run isort src tests
```

Verificación sin modificar archivos:

```bash
poetry run isort --check-only src tests
```

### 26.3. Black

Aplica un formato consistente al código fuente.

```bash
poetry run black src tests
```

Verificación sin modificar archivos:

```bash
poetry run black --check src tests
```

### 26.4. Ruff

Realiza análisis estático y detecta infracciones de las reglas configuradas.

```bash
poetry run ruff check src tests
```

Corrección automática de problemas compatibles:

```bash
poetry run ruff check --fix src tests
```

### 26.5. Validación integral

```bash
poetry run isort --check-only src tests

poetry run black --check src tests

poetry run ruff check src tests

poetry run pytest \
  --cov=lab_02_01_json_processing \
  --cov-report=term-missing
```

## 27. Gestión de archivos y control de versiones

Los archivos generados durante la ejecución, las pruebas y la administración del entorno virtual no deben almacenarse en Git.

Exclusiones recomendadas:

```gitignore
.venv/
__pycache__/
*.py[cod]

.pytest_cache/
.ruff_cache/
.mypy_cache/

.coverage
.coverage.*
htmlcov/

.DS_Store
```

Los siguientes elementos deben mantenerse bajo control de versiones:

- Código fuente.
- Pruebas automatizadas.
- Datos de ejemplo.
- `pyproject.toml`.
- `poetry.lock`.
- `poetry.toml`, cuando contiene configuración compartida del proyecto.
- Documentación.

## 28. Decisiones técnicas

| ID | Decisión | Justificación |
|---|---|---|
| DT-01 | Utilizar Python 3.12 | Mantener compatibilidad con los objetivos del curso |
| DT-02 | Utilizar Poetry | Gestionar dependencias y entornos reproducibles |
| DT-03 | Proyecto independiente | Evitar conflictos entre laboratorios |
| DT-04 | Biblioteca estándar | Practicar fundamentos sin frameworks adicionales |
| DT-05 | Arquitectura modular | Separar responsabilidades |
| DT-06 | Excepciones personalizadas | Centralizar y clasificar errores |
| DT-07 | Validación fail-fast | Evitar procesar colecciones inválidas |
| DT-08 | Validación estricta de tipos | Evitar aceptar datos incompatibles |
| DT-09 | Utilizar conjuntos | Detectar duplicados y obtener elementos únicos |
| DT-10 | Utilizar comprehensions | Aplicar construcciones idiomáticas de Python |
| DT-11 | Utilizar match-case | Practicar structural pattern matching |
| DT-12 | Utilizar pytest | Facilitar pruebas independientes |
| DT-13 | Utilizar fixtures | Reutilizar datos de pruebas |
| DT-14 | Utilizar archivos temporales | Evitar modificar datos reales durante las pruebas |
| DT-15 | Registrar un entry point | Simplificar la ejecución desde consola |
| DT-16 | Agrupar por nombre del cliente | Simplificar el modelo educativo |
| DT-17 | Utilizar int y float | Mantener el enfoque en tipos básicos |
| DT-18 | Posponer el tipado estático | Abordarlo en el módulo correspondiente |

## 29. Limitaciones conocidas

Este proyecto fue diseñado con fines educativos y no representa un sistema financiero listo para producción.

Sus principales limitaciones son:

- No utiliza una base de datos.
- Los datos se cargan completamente en memoria.
- No implementa autenticación ni autorización.
- No realiza modificaciones persistentes de órdenes.
- No implementa procesamiento concurrente.
- No incorpora un sistema de logging estructurado.
- No utiliza modelos de dominio mediante dataclasses o Pydantic.
- No incorpora anotaciones de tipos estáticos.
- No utiliza `Decimal` para cálculos monetarios.
- Agrupa clientes por nombre, lo que puede generar colisiones entre personas con nombres iguales.
- La validación de correo electrónico es básica.
- La validación fail-fast reporta únicamente el primer error detectado.
- La ruta predeterminada del archivo está orientada a la estructura local del repositorio.
- La cobertura automatizada del menú todavía es parcial.
- La validación de precios finitos no garantiza que todas las operaciones aritméticas con valores extremos produzcan resultados finitos.

## 30. Mejoras futuras

El laboratorio puede evolucionar conforme se aborden los siguientes módulos del programa.

| Mejora | Tecnología o concepto |
|---|---|
| Modelado de entidades | dataclasses |
| Validación avanzada | Pydantic |
| Tipado estático | Type hints y mypy |
| Procesamiento de grandes archivos | Generadores |
| Gestión avanzada de recursos | Context managers personalizados |
| Registro de eventos | logging |
| Precisión monetaria | Decimal |
| Configuración externa | pydantic-settings |
| Persistencia | SQLAlchemy |
| Migraciones | Alembic |
| Exposición de servicios | FastAPI |
| Pruebas de propiedades | Hypothesis |
| Automatización | CI/CD |
| Empaquetado | Wheel y Docker |
| Cobertura avanzada | Branch coverage |
| Identificación de clientes | Identificadores únicos de cliente |

## 31. Cumplimiento de los objetivos del módulo

| Objetivo | Implementación |
|---|---|
| Sintaxis e indentación | Código modular con convenciones PEP 8 |
| Variables y alcance | Constantes globales y variables locales |
| Tipos básicos | Validación de cadenas, enteros, flotantes y booleanos |
| Listas | Colección de órdenes |
| Diccionarios | Representación y agrupación de órdenes |
| Conjuntos | Clientes únicos e identificadores duplicados |
| Tuplas | Estados y campos obligatorios |
| Control condicional | Validaciones y gestión de condiciones |
| Ciclos for | Recorrido y procesamiento de colecciones |
| Ciclos while | Menú interactivo |
| Pattern matching | Selección de operaciones mediante match-case |
| Expresiones regulares | Validación de correo electrónico |
| Manejo de excepciones | try-except y excepciones personalizadas |
| Gestión de errores | Transformación, propagación y presentación |
| Lectura JSON | json.load y pathlib |
| Filtrado de datos | Filtrado por estado |
| Agregación de datos | Ventas, estadísticas y agrupaciones |
| Pruebas automatizadas | 46 pruebas exitosas |
| Cobertura de código | 84 % de cobertura de sentencias |

## 32. Referencias

- Python Documentation: https://docs.python.org/3.12/
- Python Tutorial: https://docs.python.org/3.12/tutorial/
- Python Data Structures: https://docs.python.org/3.12/tutorial/datastructures.html
- Python Errors and Exceptions: https://docs.python.org/3.12/tutorial/errors.html
- JSON: https://docs.python.org/3.12/library/json.html
- Pathlib: https://docs.python.org/3.12/library/pathlib.html
- Regular Expressions: https://docs.python.org/3.12/library/re.html
- PEP 8: https://peps.python.org/pep-0008/
- PEP 634 — Structural Pattern Matching: https://peps.python.org/pep-0634/
- Poetry: https://python-poetry.org/docs/
- pytest: https://docs.pytest.org/
- pytest-cov: https://pytest-cov.readthedocs.io/
- Black: https://black.readthedocs.io/
- isort: https://pycqa.github.io/isort/
- Ruff: https://docs.astral.sh/ruff/

## 33. Conclusiones

Este laboratorio permitió aplicar los fundamentos del lenguaje Python mediante la implementación de una aplicación funcional de procesamiento de órdenes.

Se utilizaron estructuras de datos nativas, funciones, expresiones regulares, mecanismos de control de flujo, procesamiento de archivos y excepciones personalizadas.

La separación de responsabilidades permitió construir componentes independientes, reutilizables y fáciles de probar.

Como resultado de la ejecución automatizada se obtuvieron:

- 46 pruebas exitosas.
- Cero pruebas fallidas.
- 100 % de tasa de éxito.
- 84 % de cobertura de sentencias.
- 100 % de cobertura en los módulos de lectura y procesamiento de órdenes.

Los resultados constituyen una base para continuar con los siguientes módulos del programa, donde se profundizará en funciones avanzadas, decoradores, generadores, programación orientada a objetos, tipado estático y arquitecturas de software.

## 34. Autor

**Víctor José**

Software Engineer

Axity Python Training Program

GitHub: https://github.com/jsvictordev

Repositorio: https://github.com/jsvictordev/axity-python-labs

---

**Axity Python Labs — Fundamental Level**

Module 02 — Language Basics

Lab 02.01 — JSON Processing and Exception Handling
