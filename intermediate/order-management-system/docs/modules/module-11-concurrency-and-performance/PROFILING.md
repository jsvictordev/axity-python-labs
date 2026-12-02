# Profiling de analítica

El benchmark mide la duración de la operación completa con `perf_counter`. El profiling instrumenta llamadas para explicar dónde se distribuye ese tiempo y añade overhead.

```bash
poetry run oms profile analytics --size medium --sort cumulative
poetry run oms profile analytics --size medium --sort time
poetry run oms profile analytics --size medium --sort calls
poetry run python -m pstats artifacts/performance/analytics.prof
```

En el intérprete de pstats ejecuta `sort cumulative` y `stats 20`. `ncalls` muestra las llamadas, `tottime` el tiempo exclusivo y `cumtime` el acumulado con subllamadas. `percall` divide el tiempo de la columna asociada por el número de llamadas correspondiente. Un alto acumulado puede explicar un orquestador que delega casi todo el trabajo.

`profile analytics` instrumenta el flujo secuencial, incluido el cálculo por lotes y la reducción final. Perfilar el proceso principal no registra automáticamente los procesos hijos o los threads. Para estudiar un worker se instrumenta explícitamente su entrada, se guarda un archivo por worker y se combinan estadísticas con `pstats.Stats.add` cuando tiene sentido. Tiempo acumulado, tiempo de CPU y wall-clock responden preguntas distintas. Esta entrega conserva un perfil reproducible y no aplica optimizaciones basadas en una sola medición.

## Observación local

El perfil de 12 000 escenarios registró **12 387 llamadas en 0,207 s**. `calculate_batch` concentró **0,206 s exclusivos** y **0,207 s acumulados** en 30 llamadas. `analyze` también mostró **0,207 s acumulados**, con tiempo exclusivo redondeado a cero, al delegar en el cálculo. Esa diferencia identifica dónde se empleó el tiempo instrumentado sin confundir las dos funciones.
