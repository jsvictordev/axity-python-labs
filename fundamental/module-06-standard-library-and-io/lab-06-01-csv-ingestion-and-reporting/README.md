# Lab 06.01 — Sales Data Ingestion and Reporting

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![75 pruebas](https://img.shields.io/badge/pruebas-75%20aprobadas-brightgreen)
![Cobertura combinada](https://img.shields.io/badge/cobertura%20combinada-100.00%25-brightgreen)

Laboratorio Fundamental del módulo **Standard Library and I/O**. El pipeline toma archivos CSV ficticios de ventas, valida líneas, identifica duplicados, acumula métricas y publica reportes JSON. Un identificador por ejecución permite asociar los reportes con los eventos operativos.

## Instalación y ejecución

Entorno verificado con Python 3.12.16 y Poetry 2.5.1. PyYAML 6.0.4 es la única dependencia directa de producción porque Python incluye JSON y CSV en su biblioteca estándar, mientras que el análisis YAML requiere una biblioteca adicional. El proyecto usa las zonas IANA del sistema mediante `zoneinfo`.

```bash
cd fundamental/module-06-standard-library-and-io/lab-06-01-csv-ingestion-and-reporting
poetry env use python3.12
poetry install
poetry check --lock
poetry run sales-report
```

En macOS Apple Silicon también puedes usar `poetry env use /opt/homebrew/bin/python3.12`. El ejemplo predeterminado lee `data/input/sales_valid.csv`, escribe los dos archivos de reporte en `output/` y registra eventos en stderr y en `logs/application.log`.

```bash
poetry run python -m lab_06_01_csv_ingestion_and_reporting --overwrite
poetry run python scripts/run_pipeline.py --overwrite
```

El lanzador ejecuta el mismo CLI en un proceso hijo, en un directorio conocido, mediante el intérprete activo. Captura stdout y stderr, devuelve el código del hijo y aplica un timeout de 60 segundos. Usa 124 para un timeout del lanzador.

Si ejecutas el CLI desde otro directorio, proporciona `--root /ruta/al/laboratorio`. Todas las rutas relativas de configuración y de argumentos se interpretan desde esa raíz. `--root` también permite trabajar en un directorio de datos independiente. Sin argumento, el directorio de trabajo se considera la raíz elegida.

## Resultado de referencia

| Indicador | Resultado |
|---|---:|
| Registros totales / aceptados | 3 / 3 |
| Rechazados / duplicados | 0 / 0 |
| Órdenes / productos / sucursales únicos | 3 / 3 / 2 |
| Unidades | 6 |
| Bruto | 850,00 MXN |
| Descuentos | 50,00 MXN |
| Neto | **800,00 MXN** |
| Promedio por orden | **266,67 MXN** |

Los importes se calculan a partir de los CSV y se publican como cadenas decimales. El [reporte de referencia](data/expected/expected_report.json) contiene el resultado completo con reloj, duración e ID inyectados para reproducir el snapshot.

## Configuración y contratos

El orden de precedencia es **CLI → entorno → archivo de aplicación → archivo de logging para sus valores predeterminados → defaults del código**. Los YAML de `config/` se detectan dentro de la raíz. `--config` y `--logging-config` permiten elegir explícitamente archivos YAML o JSON. Variables de entorno admitidas: `SALES_REPORT_INPUT_DIR`, `SALES_REPORT_OUTPUT_DIR` y `SALES_REPORT_LOG_LEVEL`. Las opciones de CLI `--mode`, `--duplicate-policy` y `--[no-]overwrite` permiten ajustar la política sin editar archivos.

| Ejemplo | Cobertura del escenario |
|---|---|
| `sales_valid.csv` | Tres ventas del escenario de referencia |
| `sales_invalid.csv` | Cantidad negativa y moneda no admitida |
| `sales_duplicates.csv` | ID repetido con datos idénticos y con cantidad distinta |
| `sales_multiple_timezones.csv` | Orígenes UTC, Nueva York y Madrid con tres monedas |
| `sales_empty.csv` | Archivo de cero bytes, clasificado como error de encabezado |

Para procesar varios CSV, cambia `input.pattern` a `"*.csv"` en una copia de la configuración. Usa `input.recursive: true` para incluir subdirectorios. Puedes elegir una configuración explícita, por ejemplo `sales-report --config config/multiple.yaml --output-dir output/batch`, cuando hayas guardado esa copia.

La salida en stdout contiene estado, identificador y número de registros. El código **0** indica éxito o resultado parcial, el **1** indica fallo, el **2** argumentos inválidos y el **130** interrupción. Los rechazos detallan archivo, número de registro lógico, línea física final, identificador con formato seguro cuando existe y un error estructurado. El reporte principal separa los errores de archivo de las filas rechazadas.

## Calidad y pruebas

```bash
poetry run isort --check-only src tests scripts
poetry run black --check src tests scripts
poetry run ruff check src tests scripts
poetry run mypy src tests scripts
poetry run pyright src tests scripts
poetry run pytest --cov=lab_06_01_csv_ingestion_and_reporting --cov-branch \
  --cov-report=term-missing --cov-report=xml --cov-report=html \
  --junitxml=junit.xml -W error
```

La suite ejecutó **75 pruebas**, con cero fallos y cero advertencias y **100 % de cobertura combinada** frente al mínimo de 95 %. Incluye lectura multilínea y BOM, transiciones DST, configuración segura, políticas de duplicados, exactitud monetaria, publicación y limpieza, rotación y CLI con un proceso hijo real. Black, isort, Ruff, mypy estricto y Pyright aprobaron.

Si un reporte existe, indica otro directorio con `--output-dir` o confirma su reemplazo mediante `--overwrite`. Si falta una zona IANA, instala la base de zonas horarias del sistema para tu plataforma. El [documento de arquitectura](docs/ARCHITECTURE.md) explica los contratos CSV, las decisiones de seguridad de archivos, los niveles de logging y los límites del pipeline.
