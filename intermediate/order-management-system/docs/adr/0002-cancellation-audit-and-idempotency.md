# ADR 0002 — Auditoría e idempotencia de cancelación

Estado aceptado.

## Contexto

US-010 requiere una sola transición que preserve artículos e importes y que resista reenvíos y escrituras concurrentes. El enum ya admite órdenes históricas canceladas sin auditoría.

## Alternativas

Eliminar la orden pierde historial. Una entidad de eventos separada permite múltiples eventos, pero agrega persistencia y coordinación para una transición única. Una actualización condicional es viable, aunque las mutaciones de órdenes ya comparten una frontera transaccional con bloqueo.

## Decisión

Registrar la transición en la fila de la orden con motivo normalizado, fecha UTC y UUID del propietario. Usar el lock de fila existente de PostgreSQL y el `BEGIN IMMEDIATE` existente de SQLite. El primer escritor fija la auditoría. Una repetición con el mismo motivo retorna la representación persistida. Otro motivo causa conflicto.

La restricción SQL permite una auditoría completamente ausente para conservar filas históricas o una auditoría completa para el estado cancelado, con actor igual al propietario. La FK existente de propietario protege esa referencia. Las cancelaciones históricas sin motivo devuelven 409 ante un reenvío.

## Consecuencias

La migración `100001` agrega las columnas sin copiar la tabla de órdenes ni perder artículos. El downgrade elimina la auditoría y conserva el estado y los datos comerciales. Un propietario puede consultar una orden cancelada y todos los caminos de edición, avance y borrado aplican sus reglas de estado.
