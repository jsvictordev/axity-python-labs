# Lab 03.01 — Retry Decorator with Exponential Backoff

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Poetry](https://img.shields.io/badge/Poetry-Dependency%20Management-blue)
![Tests](https://img.shields.io/badge/Tests-116%20Passed-brightgreen)
![Coverage](https://img.shields.io/badge/Coverage-99.61%25-brightgreen)
![Level](https://img.shields.io/badge/Level-Fundamental-orange)
![Module](https://img.shields.io/badge/Module-03-purple)

## 1. Información general

| Propiedad | Descripción |
|---|---|
| Programa | Axity Python Learning Labs |
| Nivel | Fundamental |
| Módulo | 03 — Functions |
| Laboratorio | 03.01 |
| Nombre | Retry Decorator with Exponential Backoff |
| Lenguaje | Python |
| Versión utilizada | Python 3.12.16 |
| Gestión de dependencias | Poetry |
| Framework de pruebas | Pytest |
| Pruebas exitosas | 116 |
| Cobertura de sentencias | 100% |
| Cobertura de ramas | 98.33% |
| Cobertura global combinada | 99.61% |
| Tipo de aplicación | Command Line Interface (CLI) |

---

## 2. Descripción del laboratorio

Este laboratorio tiene como objetivo comprender y aplicar los conceptos avanzados de funciones en Python mediante la implementación de un decorador reutilizable de reintentos con una estrategia de espera exponencial, conocida como **Exponential Backoff**.

La solución permite ejecutar funciones susceptibles a errores temporales, reintentando automáticamente su ejecución bajo una política configurable, sin modificar la implementación original de las funciones decoradas.

Se desarrolla una aplicación de consola que permite simular diferentes comportamientos de servicios externos, modificar dinámicamente la política de reintentos, visualizar los tiempos de espera y analizar las estadísticas de ejecución.

La implementación utiliza exclusivamente la biblioteca estándar de Python para la lógica de producción.

Las dependencias externas se utilizan únicamente para desarrollo, pruebas automatizadas, formato, análisis estático y cobertura de código.

---

## 3. Objetivos de aprendizaje

### 3.1. Objetivo general

Comprender el funcionamiento de las funciones avanzadas, closures y decoradores parametrizables en Python mediante la implementación de un mecanismo de resiliencia reutilizable.

### 3.2. Objetivos específicos

- Comprender las funciones como objetos de primera clase.
- Implementar funciones de orden superior.
- Utilizar argumentos posicionales y nombrados.
- Comprender `*args` y `**kwargs`.
- Aplicar argumentos keyword-only.
- Utilizar funciones lambda.
- Comprender el alcance de las variables.
- Implementar closures.
- Utilizar la palabra reservada `nonlocal`.
- Implementar decoradores básicos.
- Implementar decoradores parametrizables.
- Preservar los metadatos de funciones mediante `functools.wraps`.
- Diseñar excepciones personalizadas.
- Implementar estrategias de Exponential Backoff.
- Diferenciar errores transitorios de errores permanentes.
- Aplicar mecanismos de resiliencia.
- Utilizar funciones como dependencias inyectables.
- Implementar pruebas unitarias y de integración.
- Aplicar técnicas de mocking.
- Medir cobertura de sentencias y ramas.
- Aplicar herramientas de calidad de código.

---

## 4. Problemática

En aplicaciones empresariales es frecuente interactuar con sistemas externos que pueden presentar fallos temporales.

Algunos ejemplos son:

- Servicios REST.
- Microservicios.
- Bases de datos.
- Sistemas de almacenamiento.
- Servicios de mensajería.
- APIs de terceros.
- Servicios en la nube.
- Sistemas distribuidos.
- Procesos de integración.

Estos sistemas pueden experimentar problemas como:

- Interrupciones temporales de red.
- Timeouts.
- Saturación de recursos.
- Indisponibilidad temporal.
- Problemas de conectividad.
- Reinicios de servicios.
- Errores temporales de infraestructura.

Una implementación tradicional podría resolver estos problemas mediante bloques repetitivos de manejo de excepciones.

```python
import time

for attempt in range(3):
    try:
        result = external_service()
        break

    except ConnectionError:
        if attempt == 2:
            raise

        time.sleep(1)
```

Sin embargo, repetir esta lógica en múltiples componentes genera problemas de mantenimiento.

- Duplicación de código.
- Acoplamiento entre lógica de negocio y resiliencia.
- Dificultad para modificar políticas.
- Inconsistencia en el tratamiento de errores.
- Complejidad en las pruebas.
- Mayor probabilidad de errores de implementación.

El laboratorio propone encapsular este comportamiento mediante un decorador reutilizable.

```python
@retry(
    max_attempts=3,
    initial_delay=1,
    backoff_factor=2,
)
def external_service():
    return "Success"
```

De esta manera, la función mantiene su responsabilidad original y la política de resiliencia se administra de manera independiente.

---

## 5. Alcance

### Incluido

- Decorador de reintentos síncrono.
- Configuración dinámica de intentos.
- Exponential Backoff.
- Límite máximo de espera.
- Excepciones configurables.
- Validación temprana de parámetros.
- Propagación de excepciones originales.
- Simulación de servicios externos.
- Simulación de errores transitorios.
- Simulación de errores permanentes.
- Inyección de funciones de espera.
- Aplicación interactiva de consola.
- Estadísticas de ejecución.
- Pruebas automatizadas.
- Cobertura de código.

### Fuera del alcance

- Programación asíncrona.
- Ejecución concurrente.
- Circuit Breaker.
- Bulkhead.
- Distributed Rate Limiting.
- Jitter.
- Timeout global de ejecución.
- Persistencia de configuraciones.
- Integraciones HTTP reales.
- Integraciones con bases de datos.
- Plataformas de observabilidad.
- Métricas distribuidas.

Estos elementos podrán incorporarse en futuros módulos del programa de aprendizaje.

---

## 6. Tecnologías utilizadas

| Tecnología | Responsabilidad |
|---|---|
| Python 3.12 | Lenguaje de programación |
| Poetry | Gestión del proyecto y dependencias |
| Pytest | Pruebas automatizadas |
| pytest-cov | Medición de cobertura |
| Coverage.py | Cobertura de sentencias y ramas |
| Black | Formato automático |
| isort | Organización de imports |
| Ruff | Análisis estático |
| Git | Control de versiones |
| GitHub | Repositorio remoto |
| Mermaid | Diagramas técnicos |

### 6.1. Biblioteca estándar de Python

| Módulo | Utilización |
|---|---|
| `math` | Validación de valores numéricos finitos |
| `time` | Esperas y medición de tiempos |
| `functools` | Preservación de metadatos |
| `pprint` | Presentación de resultados |
| `sys` | Administración del punto de entrada |
| `inspect` | Introspección de funciones |
| `unittest.mock` | Simulación de dependencias |
| `runpy` | Ejecución programática de módulos |

---

## 7. Fundamentos teóricos

### 7.1. Funciones como objetos de primera clase

En Python, las funciones son objetos que pueden almacenarse en variables, enviarse como argumentos y retornarse desde otras funciones.

```python
def greet(name):
    return f"Hello, {name}"


operation = greet

print(operation("Python"))
```

Resultado:

```text
Hello, Python
```

Esto permite implementar comportamientos dinámicos y reutilizables.

### 7.2. Funciones de orden superior

Una función de orden superior recibe funciones como argumentos o retorna funciones.

```python
def execute(operation, value):
    return operation(value)


def double(value):
    return value * 2


print(execute(double, 10))
```

Resultado:

```text
20
```

El decorador `retry` utiliza este concepto para recibir una función y retornar una nueva función con comportamiento adicional.

### 7.3. Argumentos posicionales

```python
def calculate(quantity, price):
    return quantity * price


calculate(2, 100)
```

Los argumentos se asignan de acuerdo con su posición.

### 7.4. Argumentos nombrados

```python
calculate(
    quantity=2,
    price=100,
)
```

Los argumentos se asignan mediante el nombre de sus parámetros.

### 7.5. Argumentos variables con `*args`

Permite recibir una cantidad variable de argumentos posicionales.

```python
def calculate_total(*args):
    return sum(args)


calculate_total(10, 20, 30)
```

Internamente, `args` es una tupla.

### 7.6. Argumentos variables con `**kwargs`

Permite recibir una cantidad variable de argumentos nombrados.

```python
def show_configuration(**kwargs):
    return kwargs


show_configuration(
    timeout=30,
    retries=3,
)
```

Internamente, `kwargs` es un diccionario.

El decorador utiliza ambos mecanismos para aceptar funciones con diferentes firmas.

```python
def wrapper(*args, **kwargs):
    return function(*args, **kwargs)
```

### 7.7. Keyword-only arguments

El símbolo `*` permite definir parámetros que deben enviarse explícitamente mediante su nombre.

```python
def configure(*, timeout=30, retries=3):
    return timeout, retries
```

Uso correcto:

```python
configure(
    timeout=60,
    retries=5,
)
```

Este mecanismo mejora la legibilidad de configuraciones con múltiples parámetros.

### 7.8. Funciones lambda

Las funciones lambda permiten definir funciones anónimas de una sola expresión.

```python
multiply = lambda value: value * 2

print(multiply(10))
```

También son útiles para ordenar colecciones.

```python
orders = [
    {"id": 1, "amount": 300},
    {"id": 2, "amount": 100},
]

result = sorted(
    orders,
    key=lambda order: order["amount"],
)
```

En las pruebas automatizadas se utilizan funciones lambda para simular entradas de consola.

### 7.9. Scope y regla LEGB

Python utiliza la regla LEGB para resolver nombres de variables.

| Nivel | Significado |
|---|---|
| L | Local |
| E | Enclosing |
| G | Global |
| B | Built-in |

El intérprete busca una variable comenzando por el alcance local y continúa hacia los siguientes niveles hasta encontrarla.

```mermaid
flowchart TD
    A[Resolve variable] --> B[Local]
    B --> C[Enclosing]
    C --> D[Global]
    D --> E[Built-in]
    E --> F[NameError if not found]
```

### 7.10. Closures

Un closure es una función que conserva acceso a variables de su contexto exterior, incluso después de que la función exterior haya terminado.

```python
def create_multiplier(factor):

    def multiply(value):
        return value * factor

    return multiply


double = create_multiplier(2)
triple = create_multiplier(3)

print(double(10))
print(triple(10))
```

Resultado:

```text
20
30
```

Cada función conserva su propia configuración.

En este laboratorio los closures se utilizan para:

- Conservar la política de reintentos.
- Conservar la función original.
- Registrar tiempos de espera.
- Mantener el contador de llamadas del servicio simulado.
- Administrar configuraciones independientes.

### 7.11. Palabra reservada `nonlocal`

Permite modificar una variable perteneciente a una función exterior.

```python
def create_counter():
    counter = 0

    def increment():
        nonlocal counter

        counter += 1

        return counter

    return increment
```

Sin `nonlocal`, la reasignación de `counter` dentro de `increment()` se interpretaría como una variable local.

### 7.12. Decoradores

Un decorador permite extender el comportamiento de una función sin modificar directamente su implementación.

```python
from functools import wraps


def log_execution(function):

    @wraps(function)
    def wrapper(*args, **kwargs):
        print("Executing function")

        return function(*args, **kwargs)

    return wrapper
```

Aplicación:

```python
@log_execution
def greet():
    return "Hello"
```

La sintaxis anterior es equivalente a:

```python
greet = log_execution(greet)
```

### 7.13. Decoradores parametrizables

Un decorador parametrizable incorpora una función adicional que recibe la configuración.

```python
def retry(*, max_attempts=3):

    def decorator(function):

        def wrapper(*args, **kwargs):
            return function(*args, **kwargs)

        return wrapper

    return decorator
```

La estructura contiene tres niveles.

```mermaid
flowchart TD
    A["retry(max_attempts=3)"] --> B[Decorator factory]
    B --> C["decorator(function)"]
    C --> D["wrapper(*args, **kwargs)"]
    D --> E[Original function]
```

| Nivel | Responsabilidad |
|---|---|
| Factory | Recibir y validar configuración |
| Decorator | Recibir la función original |
| Wrapper | Ejecutar el comportamiento adicional |

### 7.14. Preservación de metadatos

El decorador utiliza `functools.wraps` para conservar los metadatos relevantes de la función original.

```python
@wraps(function)
def wrapper(*args, **kwargs):
    return function(*args, **kwargs)
```

Entre los atributos preservados o facilitados se encuentran:

- `__name__`
- `__doc__`
- `__module__`
- `__qualname__`
- `__annotations__`
- `__wrapped__`

El atributo `__wrapped__` permite acceder a la función original.

También facilita que herramientas como `inspect.signature()` recuperen su firma.

---

## 8. Patrón de resiliencia Retry

Retry es un patrón de resiliencia que permite repetir una operación cuando ocurre un error potencialmente recuperable.

Su propósito es tolerar fallos temporales sin trasladar inmediatamente el error al consumidor.

```mermaid
flowchart TD
    A[Execute operation] --> B{Successful?}
    B -->|Yes| C[Return result]
    B -->|No| D{Retryable error?}
    D -->|No| E[Propagate exception]
    D -->|Yes| F{Attempts remaining?}
    F -->|No| E
    F -->|Yes| G[Wait]
    G --> A
```

### 8.1. Errores transitorios

Son errores que podrían desaparecer en una ejecución posterior.

Ejemplos:

- Timeout temporal.
- Pérdida momentánea de conectividad.
- Indisponibilidad temporal de un servicio.
- Saturación de recursos.
- Fallos recuperables de infraestructura.

### 8.2. Errores permanentes

Son errores que no deberían reintentarse automáticamente bajo las mismas condiciones.

Ejemplos:

- Datos inválidos.
- Solicitudes mal formadas.
- Credenciales incorrectas que requieren corrección.
- Operaciones no permitidas.
- Errores de validación de negocio.

### 8.3. Intentos frente a reintentos

El parámetro `max_attempts` representa el número total de ejecuciones permitidas, incluyendo la primera.

| Max attempts | Máximo de reintentos |
|---:|---:|
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 4 |

Por lo tanto:

```text
Maximum retries = Maximum attempts - 1
```

El decorador no realiza una espera después del último intento fallido.

---

## 9. Exponential Backoff

Exponential Backoff es una estrategia que incrementa progresivamente el tiempo de espera entre intentos.

Su objetivo es reducir la presión sobre sistemas que presentan errores temporales.

### 9.1. Fórmula

```text
delay = min(
    max_delay,
    initial_delay * backoff_factor ** (attempt - 1)
)
```

Donde:

| Parámetro | Descripción |
|---|---|
| `attempt` | Número del intento fallido |
| `initial_delay` | Tiempo de espera inicial |
| `backoff_factor` | Factor de crecimiento |
| `max_delay` | Límite máximo de espera |

### 9.2. Ejemplo de crecimiento exponencial

Configuración:

```text
initial_delay = 1
backoff_factor = 2
max_delay = 10
```

| Intento fallido | Espera calculada | Espera aplicada |
|---:|---:|---:|
| 1 | 1 segundo | 1 segundo |
| 2 | 2 segundos | 2 segundos |
| 3 | 4 segundos | 4 segundos |
| 4 | 8 segundos | 8 segundos |
| 5 | 16 segundos | 10 segundos |
| 6 | 32 segundos | 10 segundos |

```mermaid
xychart-beta
    title "Exponential Backoff"
    x-axis "Failed attempt" [1, 2, 3, 4, 5, 6]
    y-axis "Seconds" 0 --> 10
    bar [1, 2, 4, 8, 10, 10]
```

### 9.3. Comparación de estrategias

| Estrategia | Ejemplo de intervalos | Característica |
|---|---|---|
| Immediate Retry | 0, 0, 0, 0 | Sin espera |
| Fixed Delay | 2, 2, 2, 2 | Intervalo constante |
| Linear Backoff | 1, 2, 3, 4 | Crecimiento lineal |
| Exponential Backoff | 1, 2, 4, 8 | Crecimiento exponencial |
| Exponential Backoff with Jitter | Intervalos variables | Introduce aleatoriedad |

El laboratorio implementa Exponential Backoff con un límite máximo de espera.

### 9.4. Jitter

Jitter introduce aleatoriedad en los intervalos de espera.

En sistemas distribuidos puede ayudar a evitar que múltiples clientes reintenten simultáneamente después de una interrupción.

Este comportamiento no se implementa en el laboratorio, con el objetivo de mantener los cálculos deterministas y facilitar el aprendizaje y las pruebas.

---

## 10. Arquitectura de la solución

La aplicación utiliza una arquitectura modular con separación de responsabilidades.

```mermaid
flowchart TD
    U[User] --> CLI[CLI - main.py]

    CLI --> SD[Simulated Service]
    CLI --> RD[Retry Decorator]
    CLI --> BO[Backoff Calculator]

    RD --> SD
    RD --> BO
    RD --> EX[Custom Exceptions]

    SD --> EX
    BO --> EX

    RD --> SF[Injected Sleep Function]
```

### 10.1. Componentes

| Componente | Responsabilidad |
|---|---|
| CLI | Interacción con el usuario |
| Retry Decorator | Coordinación de reintentos |
| Backoff Calculator | Cálculo y validación de esperas |
| Simulated Service | Simulación de servicios externos |
| Custom Exceptions | Clasificación de errores |
| Sleep Function | Administración de tiempos de espera |
| Tests | Verificación del comportamiento |

### 10.2. Principios arquitectónicos

La solución busca aplicar:

- Separation of Concerns.
- Single Responsibility Principle.
- Dependency Injection.
- Reusability.
- Encapsulation.
- Fail-fast validation.
- Testability.
- Low coupling.

No se implementa una arquitectura empresarial completa, ya que el alcance principal del laboratorio es el aprendizaje de funciones y decoradores.

---

## 11. Estructura del proyecto

```text
lab-03-01-retry-decorator/
├── src/
│   └── lab_03_01_retry_decorator/
│       ├── __init__.py
│       ├── backoff.py
│       ├── decorators.py
│       ├── exceptions.py
│       ├── main.py
│       └── simulated_service.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_backoff.py
│   ├── test_decorators.py
│   ├── test_main.py
│   └── test_simulated_service.py
├── poetry.lock
├── poetry.toml
├── pyproject.toml
└── README.md
```

### 11.1. Archivos generados localmente

```text
.venv/
.pytest_cache/
.ruff_cache/
__pycache__/
.coverage
htmlcov/
coverage.xml
```

Estos archivos corresponden al entorno virtual, cachés y reportes generados durante el desarrollo.

No deben incluirse en el control de versiones.

---

## 12. Descripción de los archivos

### 12.1. `__init__.py`

Identifica el directorio como un paquete de Python.

Permite organizar e importar los componentes mediante el nombre del paquete.

```python
from lab_03_01_retry_decorator.decorators import retry
```

### 12.2. `exceptions.py`

Centraliza las excepciones personalizadas del laboratorio.

Define una jerarquía que permite diferenciar errores de configuración y errores del servicio simulado.

### 12.3. `backoff.py`

Contiene la lógica matemática y las validaciones relacionadas con Exponential Backoff.

Sus responsabilidades son:

- Validar valores numéricos.
- Rechazar valores no finitos.
- Validar parámetros de configuración.
- Calcular intervalos de espera.
- Aplicar el límite máximo.
- Gestionar desbordamientos numéricos.

### 12.4. `decorators.py`

Contiene la implementación principal del patrón Retry.

Sus responsabilidades son:

- Validar la política de reintentos.
- Recibir funciones como argumentos.
- Crear funciones decoradas.
- Ejecutar la función original.
- Capturar excepciones configuradas.
- Calcular tiempos de espera.
- Invocar la función de espera.
- Propagar errores no recuperables.
- Preservar metadatos.

### 12.5. `simulated_service.py`

Implementa una fábrica de funciones que simulan diferentes comportamientos de un servicio externo.

Utiliza closures para conservar un contador independiente de ejecuciones.

### 12.6. `main.py`

Implementa la aplicación interactiva de consola.

Administra:

- Menú principal.
- Configuración de reintentos.
- Selección de escenarios.
- Validación de entradas.
- Presentación de resultados.
- Estadísticas de ejecución.
- Esperas reales y simuladas.
- Finalización controlada.

### 12.7. `conftest.py`

Contiene fixtures compartidos entre las pruebas automatizadas.

Facilita la creación de configuraciones independientes y funciones de espera simuladas.

### 12.8. `test_backoff.py`

Verifica la lógica matemática, límites y validaciones del módulo de backoff.

### 12.9. `test_decorators.py`

Verifica el comportamiento funcional del decorador, incluyendo reintentos, excepciones, argumentos y metadatos.

### 12.10. `test_simulated_service.py`

Verifica los escenarios simulados y el aislamiento del estado de los closures.

### 12.11. `test_main.py`

Verifica el comportamiento de la aplicación de consola, incluyendo entradas, salidas, configuración y punto de entrada.

### 12.12. `pyproject.toml`

Centraliza la configuración del proyecto.

Incluye:

- Metadatos.
- Requerimientos de Python.
- Dependencias de desarrollo.
- Entry points.
- Configuración de pytest.
- Configuración de cobertura.

### 12.13. `poetry.lock`

Registra las versiones resueltas de las dependencias.

Permite reproducir el entorno de desarrollo de manera consistente.

### 12.14. `poetry.toml`

Contiene la configuración local de Poetry, incluyendo la utilización de un entorno virtual dentro del proyecto.

---

## 13. Jerarquía de excepciones

```mermaid
classDiagram
    Exception <|-- RetryError
    RetryError <|-- InvalidRetryConfigurationError

    Exception <|-- ServiceError
    ServiceError <|-- TransientServiceError
    ServiceError <|-- PermanentServiceError
```

| Excepción | Responsabilidad |
|---|---|
| `RetryError` | Excepción base del mecanismo de reintentos |
| `InvalidRetryConfigurationError` | Configuración inválida |
| `ServiceError` | Excepción base del servicio simulado |
| `TransientServiceError` | Error potencialmente recuperable |
| `PermanentServiceError` | Error no recuperable |

### 13.1. Beneficios

La jerarquía permite capturar errores específicos.

```python
except TransientServiceError:
    ...
```

También permite capturar una familia completa de excepciones.

```python
except ServiceError:
    ...
```

Esto evita depender exclusivamente de excepciones genéricas y facilita la clasificación de errores.

---

## 14. Módulo de Backoff

Archivo:

```text
src/lab_03_01_retry_decorator/backoff.py
```

### 14.1. `validate_number()`

Firma:

```python
validate_number(value, name, *, minimum=0)
```

Valida que un valor:

- Sea de tipo `int` o `float`.
- No sea booleano.
- Sea finito cuando se trata de un número flotante.
- Sea mayor o igual al mínimo establecido.

Ejemplo:

```python
validate_number(
    2,
    "backoff_factor",
    minimum=1,
)
```

En caso de error genera:

```python
InvalidRetryConfigurationError
```

### 14.2. Validación de booleanos

En Python, `bool` es una subclase de `int`.

```python
isinstance(True, int)
```

Resultado:

```text
True
```

Por esta razón se utiliza una validación estricta de tipos para impedir que valores booleanos sean aceptados como parámetros numéricos.

### 14.3. `validate_backoff_configuration()`

Firma:

```python
validate_backoff_configuration(
    initial_delay,
    backoff_factor,
    max_delay,
)
```

Valida las restricciones:

```text
initial_delay >= 0
backoff_factor >= 1
max_delay >= 0
max_delay >= initial_delay
```

### 14.4. `calculate_delay()`

Firma:

```python
calculate_delay(
    attempt,
    *,
    initial_delay=1.0,
    backoff_factor=2.0,
    max_delay=60.0,
)
```

Calcula el intervalo de espera después de un intento fallido.

Ejemplo:

```python
delay = calculate_delay(
    3,
    initial_delay=1,
    backoff_factor=2,
    max_delay=10,
)

print(delay)
```

Resultado:

```text
4
```

### 14.5. Casos especiales

| Configuración | Comportamiento |
|---|---|
| `initial_delay = 0` | No existe espera |
| `backoff_factor = 1` | Espera constante |
| `initial_delay = max_delay` | Espera constante limitada |
| Resultado superior a `max_delay` | Se aplica el límite máximo |
| Desbordamiento de punto flotante | Se retorna `max_delay` |
| Intento inválido | Se genera una excepción |

---

## 15. Módulo de decoradores

Archivo:

```text
src/lab_03_01_retry_decorator/decorators.py
```

### 15.1. `validate_retry_configuration()`

Valida la configuración antes de construir el decorador.

Firma:

```python
validate_retry_configuration(
    max_attempts,
    initial_delay,
    backoff_factor,
    max_delay,
    exceptions,
    sleep_function,
)
```

Las validaciones incluyen:

- Número de intentos entero positivo.
- Parámetros válidos de backoff.
- Tupla de excepciones no vacía.
- Clases de excepciones derivadas de `Exception`.
- Función de espera invocable.

### 15.2. Fail-fast validation

La configuración se valida al construir el decorador y no hasta que ocurre el primer error.

```python
@retry(max_attempts=0)
def execute():
    return "Success"
```

Esta configuración genera inmediatamente una excepción.

El comportamiento evita iniciar operaciones con políticas inválidas.

### 15.3. `retry()`

Firma:

```python
retry(
    *,
    max_attempts=3,
    initial_delay=1.0,
    backoff_factor=2.0,
    max_delay=60.0,
    exceptions=(ConnectionError, TimeoutError),
    sleep_function=time.sleep,
)
```

| Parámetro | Tipo esperado | Valor predeterminado |
|---|---|---|
| `max_attempts` | `int` | `3` |
| `initial_delay` | `int` o `float` | `1.0` |
| `backoff_factor` | `int` o `float` | `2.0` |
| `max_delay` | `int` o `float` | `60.0` |
| `exceptions` | `tuple` | ConnectionError, TimeoutError |
| `sleep_function` | Callable | `time.sleep` |

### 15.4. Flujo interno

```mermaid
flowchart TD
    A[Receive retry configuration] --> B[Validate configuration]
    B --> C[Create decorator]
    C --> D[Receive original function]
    D --> E[Create wrapper]
    E --> F[Execute original function]
    F --> G{Successful?}
    G -->|Yes| H[Return original result]
    G -->|No| I{Configured exception?}
    I -->|No| J[Propagate exception]
    I -->|Yes| K{Last attempt?}
    K -->|Yes| J
    K -->|No| L[Calculate delay]
    L --> M[Invoke sleep function]
    M --> F
```

### 15.5. Captura dinámica de excepciones

Python permite utilizar una tupla de excepciones dentro de un bloque `except`.

```python
except exceptions:
    ...
```

Esto permite configurar qué errores deben generar reintentos.

### 15.6. Propagación de la excepción original

El decorador utiliza:

```python
raise
```

En lugar de crear una excepción nueva.

Esto permite propagar la excepción activa conservando su identidad y contexto original.

### 15.7. Validación mediante `issubclass()`

```python
issubclass(
    ConnectionError,
    Exception,
)
```

Permite verificar que una clase pertenece a una jerarquía determinada.

### 15.8. Validación mediante `callable()`

```python
callable(time.sleep)
```

Permite comprobar si un objeto puede invocarse como función.

---

## 16. Inyección de dependencias

El decorador permite reemplazar la función responsable de realizar las esperas.

Por defecto utiliza:

```python
sleep_function=time.sleep
```

Durante las pruebas puede utilizarse:

```python
delays = []

sleep_function = delays.append
```

Aplicación:

```python
@retry(
    max_attempts=3,
    sleep_function=delays.append,
)
def execute():
    ...
```

Esto permite ejecutar pruebas sin realizar esperas reales.

```mermaid
flowchart TD
    A[Retry Decorator] --> B[Sleep Function]
    B --> C[Production mode]
    B --> D[Testing mode]
    C --> E[time.sleep]
    D --> F[list.append or Mock]
```

### Beneficios

- Reducción del acoplamiento.
- Pruebas más rápidas.
- Comportamiento determinista.
- Sustitución de dependencias.
- Registro de interacciones.
- Mayor facilidad de mantenimiento.

---

## 17. Servicio simulado

Archivo:

```text
src/lab_03_01_retry_decorator/simulated_service.py
```

### 17.1. `create_simulated_service()`

Firma:

```python
create_simulated_service(
    *,
    scenario="success",
    failures_before_success=2,
)
```

Retorna una función que simula la consulta de un recurso externo.

### 17.2. Escenarios disponibles

| Escenario | Comportamiento |
|---|---|
| `success` | Retorna un resultado inmediatamente |
| `transient` | Falla temporalmente y posteriormente se recupera |
| `permanent` | Genera un error permanente |
| `unavailable` | Genera errores transitorios indefinidamente |

### 17.3. `fetch_data()`

Es la función interna retornada por la fábrica.

```python
def fetch_data(resource_id):
    ...
```

Conserva el contador de intentos mediante un closure.

```python
nonlocal attempts

attempts += 1
```

### 17.4. Estado independiente

```python
service_a = create_simulated_service()
service_b = create_simulated_service()

service_a(1001)
service_a(1002)

service_b(1003)
```

```mermaid
flowchart TD
    A[Service factory] --> B[Service A]
    A --> C[Service B]
    B --> D[Independent counter: 2]
    C --> E[Independent counter: 1]
```

Cada servicio mantiene su propio contador.

El contador del servicio es acumulativo durante la vida de esa instancia. El contador de reintentos del decorador, en cambio, se reinicia en cada invocación.

### 17.5. Resultado del servicio

```python
{
    "resource_id": 1001,
    "status": "success",
    "attempts": 3,
    "data": {
        "message": "Resource retrieved successfully."
    },
}
```

---

## 18. Aplicación de consola

Archivo:

```text
src/lab_03_01_retry_decorator/main.py
```

La aplicación permite ejecutar los diferentes escenarios sin modificar el código fuente.

### 18.1. Configuración predeterminada

```python
DEFAULT_CONFIGURATION = {
    "max_attempts": 4,
    "initial_delay": 1.0,
    "backoff_factor": 2.0,
    "max_delay": 10.0,
    "real_waiting": False,
}
```

La configuración de la aplicación de consola es independiente de los valores predeterminados del decorador reutilizable.

### 18.2. Menú principal

```text
=====================================
         AXITY PYTHON LABS
       Retry Decorator System
=====================================

Current configuration:
  Max attempts: 4
  Initial delay: 1.0 seconds
  Backoff factor: 2.0
  Maximum delay: 10.0 seconds
  Real waiting: Disabled

1. Successful service
2. Transient failure
3. Permanent failure
4. Unavailable service
5. Configure retry policy
6. Show backoff schedule
7. Toggle real waiting
0. Exit

Select an option:
```

### 18.3. Funciones principales

| Función | Responsabilidad |
|---|---|
| `show_menu()` | Presentar el menú y configuración |
| `create_sleep_function()` | Construir una función de espera |
| `configure_retry()` | Capturar y validar configuración |
| `show_backoff_schedule()` | Mostrar intervalos de espera |
| `execute_scenario()` | Ejecutar un escenario |
| `run_menu()` | Administrar el ciclo interactivo |
| `main()` | Punto de entrada de la aplicación |

### 18.4. `show_menu()`

Recibe la configuración actual y presenta las opciones disponibles.

No modifica el estado de la aplicación.

### 18.5. `create_sleep_function()`

Construye una función que registra los intervalos de espera.

Dependiendo de la configuración puede ejecutar una espera real mediante `time.sleep()`.

Utiliza un closure para conservar:

- La lista de intervalos.
- El modo de espera seleccionado.

### 18.6. `configure_retry()`

Captura los nuevos parámetros de configuración.

Construye un diccionario candidato y lo valida antes de reemplazar la configuración actual.

```mermaid
flowchart TD
    A[Current configuration] --> B[Read user input]
    B --> C[Build candidate configuration]
    C --> D[Validate configuration]
    D --> E{Valid?}
    E -->|Yes| F[Return new configuration]
    E -->|No| G[Keep previous configuration]
```

### 18.7. `show_backoff_schedule()`

Calcula y presenta los intervalos de espera correspondientes a la política actual.

No ejecuta el servicio ni realiza esperas.

### 18.8. `execute_scenario()`

Integra los componentes del laboratorio.

Su flujo consiste en:

1. Crear una colección para registrar esperas.
2. Construir la función de espera.
3. Crear el servicio simulado.
4. Aplicar el decorador.
5. Iniciar la medición de tiempo.
6. Ejecutar el servicio.
7. Presentar el resultado o error.
8. Mostrar estadísticas.

### 18.9. `run_menu()`

Administra el ciclo principal mediante `while` y `match-case`.

```mermaid
flowchart TD
    A[Start] --> B[Copy default configuration]
    B --> C[Display menu]
    C --> D[Read option]
    D --> E{Selected option}
    E -->|1-4| F[Execute scenario]
    E -->|5| G[Configure retry]
    E -->|6| H[Show schedule]
    E -->|7| I[Toggle waiting mode]
    E -->|Invalid| J[Display error]
    E -->|0| K[Exit]
    F --> C
    G --> C
    H --> C
    I --> C
    J --> C
```

### 18.10. `main()`

Es el punto de entrada de la aplicación.

Gestiona las interrupciones:

- `KeyboardInterrupt`.
- `EOFError`.

Retorna un código de salida `0` tanto para la salida normal como para las interrupciones controladas contempladas en esta demostración.

### 18.11. Entry point

```python
if __name__ == "__main__":
    sys.exit(main())
```

Permite ejecutar el módulo directamente como programa.

---

## 19. Flujo de ejecución de un reintento

El siguiente diagrama representa un servicio que falla dos veces antes de recuperarse.

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Retry
    participant Service
    participant Backoff
    participant Sleep

    User->>CLI: Select transient scenario
    CLI->>Retry: Execute decorated service

    Retry->>Service: Attempt 1
    Service-->>Retry: TransientServiceError

    Retry->>Backoff: Calculate delay
    Backoff-->>Retry: 1 second
    Retry->>Sleep: Wait or simulate

    Retry->>Service: Attempt 2
    Service-->>Retry: 