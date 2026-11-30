# Módulo 04 — Objects and Data Models

El módulo modela una orden comercial en dos pasos. Primero construye un agregado con dataclasses, snapshots de productos y reglas de negocio. Después incorpora contratos de entrada y salida con Pydantic y mappers que preservan el comportamiento de ese agregado.

## Temario y objetivos

- Clases, constructores, métodos, propiedades y encapsulamiento.
- Herencia, composición, polimorfismo y métodos especiales.
- Dataclasses, attrs, inmutabilidad, identidad y comparación.
- Importes con Decimal y transiciones de estado.
- Pydantic v2, validación anidada, coerción, JSON y JSON Schema.
- Separación de la entidad de dominio y los contratos de transporte.

## Ruta de aprendizaje

1. Aplica excepciones y lectura de JSON del Módulo 02 y reutiliza los conceptos de iteración e inyección de funciones del Módulo 03.
2. En el Lab 04.01, prueba la orden, explica cuándo el agregado permite cambios y compara el comportamiento de clases, dataclasses y attrs.
3. En el Lab 04.02, carga un JSON, valida sus campos, aplica el mapper y consulta el mismo cálculo como DTO de salida.
4. Compara las responsabilidades. Usa los errores de entrada para explicar el contrato y las excepciones de dominio para explicar qué operaciones protege la entidad.

| Laboratorio | Actividad | Pruebas aprobadas | Cobertura combinada |
|---|---|---:|---:|
| [04.01 · Order Domain Model with Dataclasses](lab-04-01-order-dataclasses/README.md) | Agregado, líneas inmutables, estados, herencia y attrs | 63 | 100,00 % |
| [04.02 · Order Validation and Serialization with Pydantic](lab-04-02-order-pydantic-models/README.md) | Modelos de entrada y salida, mappers, JSON y esquemas | 111 | 100,00 % |

Ambas suites se ejecutaron con Python 3.12.16, Poetry 2.5.1 y advertencias tratadas como errores. Cada proyecto posee su propio lockfile, entorno virtual y cobertura mínima combinada de 95 %. Ambos produjeron 296,80 MXN para la orden de referencia.

## Cómo elegir el modelo

| Característica | Clase tradicional | Dataclass | attrs | Pydantic |
|---|---|---|---|---|
| Generación de constructor | Manual para campos propios | Sí, configurable | Sí, configurable | Sí, a partir de campos del modelo |
| Validación automática | Manual | Manual, por ejemplo en `__post_init__` | Validadores declarados de forma explícita | Sí, según tipos y restricciones |
| Inmutabilidad configurable | Implementación propia | `frozen=True`, superficial | `attrs.frozen`, superficial | `ConfigDict(frozen=True)`, superficial |
| Conversión de tipos | Manual | Manual | Converters configurables | Coerción configurable por tipo y modo |
| Serialización | Manual o adaptador | `dataclasses.asdict` a estructuras Python | `attrs.asdict` a estructuras Python | Dict Python, dict compatible con JSON y JSON |
| JSON Schema | Herramienta o implementación adicional | Herramienta o implementación adicional | Herramienta o implementación adicional | Generación integrada |
| Dependencia externa | Ninguna para el mecanismo | Ninguna | attrs | Pydantic |
| Uso en dominio | Adecuado para control explícito | Adecuado para entidades y valores | Adecuado si requiere converters y validadores | Posible, según el acoplamiento que acepte el dominio |
| Uso en contratos externos | Requiere adaptación | Requiere validación y serialización explícitas | Suele combinarse con una capa de transporte | Adecuado para validar y generar esquemas |

Una anotación en una dataclass estándar no valida el tipo en tiempo de ejecución. Usa una clase tradicional cuando el comportamiento de construcción sea lo central, una dataclass para reducir código repetido en objetos del dominio, attrs cuando los conversores y validadores configurados aporten claridad y Pydantic para contratos que deban analizar datos y publicarlos como JSON. [dataclasses](https://docs.python.org/3.12/library/dataclasses.html) · [attrs](https://www.attrs.org/en/stable/why.html) · [Pydantic](https://docs.pydantic.dev/latest/concepts/models/)

La entidad preserva las reglas incluso cuando cambia el formato externo. El DTO valida y documenta la frontera. El siguiente módulo, **05 — Optional Static Typing and Code Quality**, desarrolla type hints, unions, literales, TypedDict, Protocol, mypy, Pyright, Ruff, Black, isort, pre-commit e integración continua.
