# Arquitectura y contratos del pipeline de ventas

## Flujo y módulos

```mermaid
flowchart LR
    A["YAML o JSON, entorno y CLI"] --> B["Configuración validada"]
    B --> C["Descubrimiento de CSV bajo la raíz"]
    C --> D["DictReader y generador"]
    D --> E["Validación, Decimal y UTC"]
    E --> F["Deduplicación por sale_id"]
    F --> G["Acumulación de métricas"]
    E --> R["Rechazos"]
    G --> H["Reporte JSON"]
    R --> H
    D --> L["Eventos correlacionados"]
    H --> L
```

El laboratorio usa módulos planos para mantener visibles las fronteras de un ETL pequeño:

| Componente | Responsabilidad |
|---|---|
| `contracts.py` | Estados, códigos de error, políticas, entidades, reloj estructural y sumas de registros |
| `paths.py` | Límites de la raíz, descubrimiento determinista y validación de los destinos |
| `config.py` | Dataclasses, lectura segura y precedencia común para YAML y JSON |
| `csv_reader.py` | Encabezado, filas lógicas y línea física final |
| `validation.py` | Normalizar campos, validar números y convertir fechas |
| `metrics.py` | Totales, dimensiones y rankings por moneda |
| `pipeline.py` | Coordinar archivos, acumular resultados y producir el reporte |
| `json_exporter.py` | Codificación explícita, archivos temporales y publicación |
| `observability.py` | Configurar handlers, filtrar eventos, formatear y medir duración |
| `main.py`, `__main__.py` | CLI y ejecución como módulo |
| `automation.py`, `scripts/run_pipeline.py` | Ejecución automatizada y acotada del CLI |
| `tests/` | Pruebas parametrizadas de componentes, archivos y proceso hijo |

## CSV, rutas y recursos

El formato usa el dialecto Excel de `csv` con delimitador configurable, comillas dobles, UTF-8-SIG por defecto y `newline=""`. `DictReader` interpreta comas y saltos de línea entre comillas. Las pruebas producen sus propios casos con `csv.writer` y `csv.DictWriter` y revisan encabezados con `csv.reader`. Los encabezados se cotejan por nombre exacto. Las columnas adicionales requieren `allow_extra_columns: true` y se ignoran al transformar. Cada fila debe conservar el ancho del encabezado. Un archivo de cero bytes es un error de encabezado. Un archivo con encabezado válido y sin filas produce una advertencia. Un fallo del parser o del sistema de archivos se reporta como error de archivo. [CSV en Python](https://docs.python.org/3.12/library/csv.html)

`read()` trae contenido de una vez, `readline()` lee una línea física y `readlines()` materializa sus líneas. Aquí el contexto `with` mantiene abierto el archivo durante la iteración lógica de `DictReader`, y el consumidor cierra el generador al abortar. Se acumulan resultados por fila. La memoria crece con los IDs deduplicados, las órdenes y los grupos únicos y los rechazos producidos. Las métricas no necesitan una lista de todas las filas CSV.

`Path.glob` y `Path.rglob` seleccionan entradas y se ordenan por ruta resuelta. Un enlace de entrada se admite si su destino resuelto queda dentro de la raíz y conserva una extensión CSV. Los enlaces simbólicos en el destino final se rechazan. Los logs también rechazan archivos con enlaces duros para prevenir escritura sobre el contenido de otra ruta. Los reportes comprueban si sus destinos coinciden con un CSV o configuración de entrada. Los permisos reales se verifican al abrir, enlazar o reemplazar. `Path.name` y `Path.suffix` validan los nombres de salida. `Path("data/input/sales_valid.csv").stem` obtiene `sales_valid`. Los directorios se crean bajo demanda. Estas comprobaciones de rutas presuponen una raíz de confianza y tienen límites ante cambios concurrentes de enlaces o directorios. [pathlib](https://docs.python.org/3.12/library/pathlib.html)

## Contrato de venta

| Columna | Regla y significado |
|---|---|
| `sale_id` | Identificador global de una línea de venta y clave de deduplicación |
| `order_id` | Orden comercial, compartida por varias ventas si corresponde |
| `sale_date` | Fecha y hora ISO 8601 de la venta, con offset opcional |
| `timezone` | Zona IANA que interpreta o valida la hora local |
| `store_id` / `store_name` | Identidad y nombre de sucursal |
| `product_id` / `product_name` | Identidad y nombre de producto |
| `category` | Categoría comercial no vacía |
| `quantity` | Entero positivo de hasta nueve dígitos |
| `unit_price` | Importe decimal finito no negativo, con valor de entrada menor a un billón |
| `discount_rate` | Fracción decimal finita entre 0 y 1 inclusive |
| `currency` | Código de tres letras en la lista de configuración, normalizado a mayúsculas |
| `payment_method` | `CASH`, `CARD`, `TRANSFER` u `OTHER`, normalizado a mayúsculas |

Los IDs se recortan y aceptan letras ASCII en mayúscula y dígitos, con guiones o guiones bajos interiores como separadores, hasta 80 caracteres. `Sale` es una dataclass inmutable con slots. `ROUND_HALF_UP` se aplica a dos decimales al precio unitario y al descuento por línea. El bruto multiplica unidades por el precio normalizado y el neto resta el descuento. Los promedios también se redondean a centavos. Se admiten unidades y montos comerciales acotados para trabajar con el contexto de `Decimal` estándar.

## UTC, hora local y DST

Para una fecha naive, asignar `ZoneInfo` con `replace(tzinfo=...)` interpreta una hora de pared. `astimezone(UTC)` convierte el instante. El validador prueba `fold=0` y `fold=1`, convierte ida y vuelta y conserva solo las interpretaciones que recuperan la hora original. Si había offset explícito, exige que coincida con la zona declarada. Una hora ambigua requiere un offset que la resuelva. Una hora inexistente se rechaza.

Por ejemplo, `2026-11-01T01:30:00-04:00` de Nueva York equivale a `05:30 UTC` y con `-05:00` a `06:30 UTC`. La agrupación convierte cada instante a la zona de reporte antes de obtener `datetime.date()`. Así, `2026-01-15T00:30:00Z` pertenece al 14 de enero al reportar en Ciudad de México. Puede obtenerse el intervalo de un día con `datetime.combine(day, time.min, tzinfo=zone)` y el inicio del día siguiente con `day + timedelta(days=1)` antes de convertir ambos límites a UTC. La duración del pipeline y de cada archivo se mide con `perf_counter()`, independientemente de las marcas de reloj. [zoneinfo](https://docs.python.org/3.12/library/zoneinfo.html) · [datetime](https://docs.python.org/3.12/library/datetime.html)

## Categorías, métricas y rankings

Los archivos se procesan en orden lexicográfico de ruta y las filas en orden de lectura. `keep_first` conserva la primera fila válida por ID incluso en modo estricto. Un duplicado idéntico y un conflicto comparten el contador de duplicados, con códigos de evento diferentes. Con `error`, un duplicado eleva el resultado a parcial en modo tolerante si hubo una venta aceptada y aborta en modo estricto. Una fila inválida no reserva un ID. El total siempre es la suma de aceptadas, rechazadas y duplicadas. Solo entran en el total los registros que el parser entregó.

El modo tolerante continúa con filas válidas y publica un reporte parcial si aparecen errores recuperables y hay aceptadas. Si no consigue aceptar registros ante errores, produce estado `FAILED` y publica su diagnóstico. El modo estricto detiene la corrida al primer fallo de registro, archivo o duplicado con política `error` y conserva cualquier salida anterior. Un archivo con solo encabezado puede completar con éxito y cero ventas.

`Counter`, `defaultdict` y sets mantienen cantidades, dimensiones y órdenes únicas. Las dimensiones son sucursal, producto, categoría, pago, día, mes y año. Cada grupo y total monetario se desglosa por moneda. El valor promedio por orden divide el neto por las órdenes únicas dentro de esa moneda y grupo. Los otros promedios dividen por registros y unidades. Mínimo y máximo son por línea neta. Los rankings están limitados por `ranking_limit`, primero por valor descendente y luego por clave ascendente. Los rankings por dinero están separados por moneda. Los rankings de pago se miden por registros y los de categoría por unidades.

## YAML, JSON y publicación

`yaml.safe_load` analiza la configuración. Una inspección de nodos del cargador seguro rechaza claves duplicadas y no textuales. JSON usa `json.load` y un hook de pares para detectar duplicados. Ambos pasan por la misma validación de secciones y tipos. Se rechazan mapeos vacíos de contenido, claves desconocidas, formatos ilegibles y opciones inválidas. El objeto vacío explícito `{}` selecciona los valores predeterminados. Las opciones de logging son escalares validados. La aplicación construye la configuración de `dictConfig` desde código y el archivo YAML no puede elegir clases o fábricas arbitrarias. [PyYAML](https://pyyaml.org/wiki/PyYAMLDocumentation) · [logging.config](https://docs.python.org/3.12/library/logging.config.html)

`load` y `dump` trabajan con archivos abiertos. `loads` y `dumps` trabajan con cadenas, como muestran los tests y el formatter de eventos. Las pruebas usan `yaml.safe_dump` para producir una configuración equivalente. El codificador explícito usa `asdict` para dataclasses y convierte Decimal finito a texto, fechas a ISO, enums a sus valores y rutas a cadenas. La salida usa UTF-8, Unicode visible, claves deterministas y `allow_nan=False`.

```mermaid
flowchart LR
    A["Validar los destinos"] --> B["Serializar los dos JSON en temporales vecinos"]
    B --> C{"¿Overwrite habilitado?"}
    C -->|No| D["os.link falla si el destino ya existe"]
    C -->|Sí| E["os.replace publica el archivo"]
    D --> F["Limpiar temporales"]
    E --> F
```

Cada archivo aparece completo. Los dos archivos se preparan antes de publicar y cada publicación es atómica individualmente. Si falla la segunda publicación, puede quedar publicada la primera. El enlace duro requiere un sistema de archivos compatible. El cierre del temporal precede a su publicación. Este mecanismo no añade confirmación persistente con `fsync` ni una transacción de múltiples archivos.

## Observabilidad y automatización

El logger `sales_report` se configura al entrar a la CLI, usa handlers de consola y archivo rotatorio opcionales y evita duplicar mensajes por propagación. Los handlers filtran la jerarquía del logger y aceptan `console_level` y `file_level`, con `inherit` para usar el nivel global. El nivel global actúa como umbral para todos. `LoggerAdapter` aporta identificador y campos por evento. El formatter JSON produce una línea por evento con campos permitidos, hora UTC y excepción cuando el registro la incluye. Las filas crudas quedan fuera de los rechazos y las trazas operativas.

| Nivel | Evento representativo |
|---|---|
| DEBUG | Inicio de lectura de un CSV |
| INFO | Inicio, fin por archivo y publicación |
| WARNING | Fila rechazada en modo tolerante, duplicado recuperable o archivo con solo encabezados |
| ERROR | Archivo ilegible, duplicado tratado como error o fallo de publicación |
| CRITICAL | Fallo esperado que impide inicializar la aplicación |

El log de ejemplo rota al llegar a 1 MiB y guarda hasta tres copias. La CLI también muestra sus resultados en stdout. Los mensajes de logging usan stderr o el archivo configurado. `subprocess.run` lanza el módulo con una lista de argumentos, usa el intérprete activo, captura ambas salidas y aplica un timeout. [Logging](https://docs.python.org/3.12/library/logging.html) · [subprocess](https://docs.python.org/3.12/library/subprocess.html)

El control estático usa mypy estricto y Pyright estándar. La excepción localizada `arg-type` en `dataclasses.replace` corresponde a los kwargs construidos tras verificar las claves y los tipos de cada sección YAML o JSON. Las reglas comunes de isort, Black y Ruff corresponden al estándar del módulo anterior y se ejecutan sobre este proyecto independiente.
