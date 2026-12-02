# ADR 0003 — Consulta de inventario con concurrencia acotada

Estado aceptado.

## Contexto

US-011-A consulta múltiples SKU de una orden autenticada. La base usa SQLAlchemy síncrono. La latencia de un SKU puede ser independiente de la de otros y el proveedor tiene capacidad finita.

## Decisión

Materializar un snapshot de la orden propia dentro de un thread, cerrar la Session y usar HTTPX asíncrono para el fan-out. La configuración y el semáforo se mantienen por instancia ASGI y cada lote tiene su propio deadline. El pool HTTP, el máximo de SKU y el semáforo tienen responsabilidades separadas. Los resultados conservan los éxitos, distinguen faltantes reales y no modifican la orden. Un fallo técnico total se informa como 503 o 504 de acuerdo con el presupuesto.

Un cliente síncrono con threads reutiliza la política de errores para comparación. Mantener la llamada secuencial en la ruta produciría esperas acumulativas. Persistencia asíncrona ampliaría el alcance sin resolver el límite del proveedor. Un rate limiter distribuido requeriría coordinación adicional.

## Consecuencias

El límite se aplica por instancia. El throughput agregado de un despliegue multiproceso depende de la cantidad de instancias. Se prueban cancelación, backoff que libera el permiso y dos lotes que comparten el semáforo. No se almacena inventario local ni se agrega una migración.
