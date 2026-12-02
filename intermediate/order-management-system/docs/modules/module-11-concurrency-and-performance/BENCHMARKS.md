# Mediciones reproducibles

Mediciones locales del 1 de diciembre de 2026 en Darwin ARM64, CPython 3.12.16 y ocho CPU lógicas. Se midió con `time.perf_counter` y se ejecutaron tres repeticiones por estrategia. Los JSON locales registran tiempos individuales, mediana, desviación estándar poblacional, capacidad efectiva, errores y equivalencia. Speedup es mediana secuencial dividida entre mediana de la estrategia. Eficiencia divide speedup entre workers. Throughput divide unidades completadas entre duración. La reducción de tiempo compara la mediana con la base secuencial.

## I/O con HTTP local

Se usó un servidor loopback efímero con HTTP/1.1 y 20 ms de retraso por respuesta. Cada estrategia usó los mismos SKU, timeouts, respuestas, límites de conexiones y un solo intento. Cada una ejecutó un warm-up. Los clientes HTTP se reutilizaron entre repeticiones. La estrategia threads incluye la creación del pool en cada lote. El percentil 95 usa el rango más cercano, `ceil(0.95 × n)`, sobre duraciones de intentos medidos. Una muestra pequeña tiene poca resolución para estimar colas de latencia.

```bash
poetry run oms benchmark io --products 10 --concurrency 1 --repetitions 3
poetry run oms benchmark io --products 25 --concurrency 5 --repetitions 3
poetry run oms benchmark io --products 50 --concurrency 10 --repetitions 3
```

| Productos | Estrategia | Límite | Pico | Mediana s | Desv. s | Productos/s | Speedup | P95 intento ms | Errores |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | sequential | 1 | 1 | 0.2714 | 0.0027 | 36.9 | 1.000 | 31.5 | 0 |
| 10 | threads | 1 | 1 | 0.2746 | 0.0057 | 36.4 | 0.988 | 32.1 | 0 |
| 10 | async | 1 | 1 | 0.2957 | 0.0028 | 33.8 | 0.918 | 34.2 | 0 |
| 25 | sequential | 1 | 1 | 0.6879 | 0.0192 | 36.3 | 1.000 | 32.1 | 0 |
| 25 | threads | 5 | 5 | 0.1705 | 0.0191 | 146.6 | 4.035 | 47.0 | 0 |
| 25 | async | 5 | 5 | 0.1688 | 0.0060 | 148.1 | 4.075 | 36.7 | 0 |
| 50 | sequential | 1 | 1 | 1.3772 | 0.0371 | 36.3 | 1.000 | 32.4 | 0 |
| 50 | threads | 10 | 10 | 0.1662 | 0.0016 | 300.8 | 8.285 | 37.4 | 0 |
| 50 | async | 10 | 10 | 0.1723 | 0.0057 | 290.2 | 7.994 | 39.3 | 0 |

Las firmas de resultados coincidieron en todas las estrategias de cada lote. Con un solo permiso no se solaparon solicitudes. Con cinco y diez permisos se observó el pico configurado. Las mediciones no aíslan el efecto del número de SKU frente al límite, porque ambos variaron entre escenarios. Cada fila agrega tres repeticiones y los archivos JSON conservan las muestras.

## CPU sobre escenarios de órdenes

La carga consta de 64 snapshots sintéticos con una moneda. Los escenarios varían demanda, precio, descuento y costo en puntos base. Los cálculos usan centavos enteros. El warm-up ejecuta el cálculo común y las repeticiones rotan el orden de estrategias. Las mediciones incluyen la creación y el cierre de pools, la serialización, el cálculo y la reducción. No se aisló un tiempo de arranque para los workers porque el executor los inicia de forma diferida.

```bash
poetry run oms benchmark cpu --size small --workers 2 --batch-size 400 --repetitions 3
poetry run oms benchmark cpu --size medium --workers 2 --batch-size 400 --repetitions 3
poetry run oms benchmark cpu --size large --workers 2 --batch-size 400 --repetitions 3
poetry run oms benchmark cpu --size medium --workers 1 --batch-size 1600 --repetitions 3
```

| Escenarios | Escenarios por tarea | Estrategia | Workers | Mediana s | Desv. s | Escenarios/s | Speedup | Equivalente |
|---:|---:|---|---:|---:|---:|---:|---:|---|
| 800 | 400 | sequential | 1 | 0.0149 | 0.0004 | 53710 | 1.000 | sí |
| 800 | 400 | threads | 2 | 0.0154 | 0.0002 | 52095 | 0.970 | sí |
| 800 | 400 | processes | 2 | 0.4057 | 0.0317 | 1972 | 0.037 | sí |
| 12000 | 400 | sequential | 1 | 0.2242 | 0.0039 | 53528 | 1.000 | sí |
| 12000 | 400 | threads | 2 | 0.2214 | 0.0030 | 54210 | 1.013 | sí |
| 12000 | 400 | processes | 2 | 0.4968 | 0.0113 | 24152 | 0.451 | sí |
| 48000 | 400 | sequential | 1 | 0.8850 | 0.0071 | 54237 | 1.000 | sí |
| 48000 | 400 | threads | 2 | 0.8782 | 0.0212 | 54656 | 1.008 | sí |
| 48000 | 400 | processes | 2 | 0.8165 | 0.0162 | 58788 | 1.084 | sí |
| 12000 | 1600 | sequential | 1 | 0.2245 | 0.0043 | 53449 | 1.000 | sí |
| 12000 | 1600 | threads | 1 | 0.2238 | 0.0014 | 53626 | 1.003 | sí |
| 12000 | 1600 | processes | 1 | 0.2950 | 0.0053 | 40680 | 0.761 | sí |

Todos los cálculos coincidieron en conteo de escenarios, ingresos, margen y extremos, con cero errores observados. La corrida de 48 000 escenarios fue ligeramente más rápida con dos procesos. En cargas pequeñas y medianas el proceso secuencial ganó a los procesos spawn. Los resultados de threads quedaron cerca de la versión secuencial. Son consistentes con el GIL en este cálculo Python, aunque el tiempo local también depende de scheduling y del estado del host.

Variar workers y granularidad en la corrida adicional cambia dos factores a la vez. El menor tiempo de procesos observado en esa variante no identifica por separado el efecto de cada factor. El test de equivalencia además compara una tarea por escenario contra lotes de siete y un solo lote. Ninguna medición permite predecir latencia o throughput en producción.

## Microbenchmark

```bash
poetry run oms benchmark micro
```

La preparación de 100 líneas ocurre fuera de la medición. `timeit.timeit` ejecutó un warm-up de 500 agrupaciones. `Timer.repeat` midió cinco repeticiones de 500, con garbage collection deshabilitado en el bloque medido.
 El mejor tiempo fue **18.779 ms** y la mediana fue **19.064 ms** por repetición. Se obtuvieron diez SKU y la suma de cantidades esperada. Los tiempos de profiling se registran por separado. [Profiling](PROFILING.md)
