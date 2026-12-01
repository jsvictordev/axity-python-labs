# US-010 · Cancelar orden

Como usuario autenticado, quiero cancelar una orden cuyo procesamiento todavía no comenzó para conservar su historial y detener su ciclo de vida.

| Escenario | Dado | Cuando | Entonces |
|---|---|---|---|
| 1 | Una orden propia pendiente | Envío un motivo válido | Obtengo 200, estado cancelado y auditoría UTC. Se conservan artículos e importes. |
| 2 | Una orden propia confirmada | La cancelo | Obtengo 200 y el mismo resultado que para una pendiente. |
| 3 | Una orden en procesamiento | Intento cancelarla | Obtengo 409 y el estado se conserva. |
| 4 | Una orden completada | Intento cancelarla | Obtengo 409 y el historial se conserva. |
| 5 | Un UUID que no corresponde a una orden | Intento cancelarla | Obtengo 404. |
| 6 | Una orden de otro usuario | Intento cancelarla | Obtengo 404 y se conserva la orden del propietario. |
| 7 | Un motivo ausente o fuera de 5–500 caracteres tras recortar | Envío la solicitud | Obtengo 422. El dominio también rechaza el valor. |
| 8 | Una orden cancelada con auditoría | Repito el motivo normalizado | Obtengo 200 con fecha, actor y motivo originales. |
| 9 | Una orden cancelada con auditoría | Envío un motivo diferente | Obtengo 409 y se conserva el original. |
| 10 | Un fallo SQL tras el flush | Intento cancelar | La transacción revierte los campos y el estado. La API traduce errores de persistencia a 503. |
| 11 | Una orden histórica cancelada sin auditoría | Solicito cancelarla de nuevo | Obtengo 409 y sus campos históricos siguen nulos. |
| 12 | Una orden cancelada | Intento editarla, cambiar su estado o borrarla | La operación se rechaza por estado. |

El usuario activo se resuelve desde el JWT. Un token ausente, alterado o expirado devuelve 401. Una cuenta inactiva devuelve 403. La fecha y el actor se registran en el servidor.
