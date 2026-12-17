# ADR-0002 — Idempotencia: `Idempotency-Key` con lock en Redis y restricción única en PostgreSQL

- **Estado:** Aceptada
- **Fecha:** 2026-12-17
- **Decisor:** Álvaro Delgado

## Contexto

Los clientes móviles reintentan. Un doble toque, una red inestable o un timeout del cliente cuando el servidor ya había procesado la petición pueden hacer que el mismo `POST /workouts` llegue dos o más veces, a veces **en paralelo**. Sin protección, el resultado son entrenos duplicados, que contaminan el progreso del usuario y las métricas de producto que se calculan sobre esos datos.

Hay que resolver dos escenarios distintos:

1. **Peticiones simultáneas.** Dos peticiones idénticas llegan con milisegundos de diferencia y ninguna ha terminado todavía.
2. **Reintentos posteriores.** La primera petición terminó, pero el cliente no recibió la respuesta y vuelve a enviarla.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Redis + restricción en BD** | Cubre los dos escenarios y devuelve la misma respuesta al reintento. La BD actúa como red de seguridad. | Más código y dos capas que mantener coherentes. |
| Solo restricción `UNIQUE` en BD | Simple. La BD es la fuente de verdad. | El duplicado llega hasta la BD y recibe un error en lugar de la respuesta original. Más carga en picos. |
| Solo Redis | Rápido, no toca la BD. | Si la clave expira o Redis se reinicia, se pierde la garantía. |

## Decisión

Se implementa **defensa en profundidad** con la cabecera `Idempotency-Key`, el patrón que usan APIs como la de Stripe:

1. **Lock atómico en Redis** (`SET key NX EX`). La primera petición adquiere el lock. Una petición concurrente con la misma clave recibe `409 Conflict`, porque la operación sigue en curso.
2. **Respuesta cacheada.** Al terminar, se guardan en Redis el estado y el cuerpo de la respuesta, con un TTL de 24 h. Un reintento recibe **exactamente la misma respuesta**, sin volver a ejecutar la operación.
3. **Restricción `UNIQUE` en PostgreSQL** sobre `(user_id, idempotency_key)`. Es la última garantía si Redis falla o expulsa la clave. La BD sigue siendo la fuente de verdad.
4. **Validación de la huella.** Si se reutiliza una clave con un cuerpo distinto, se responde `422`, porque es un error del cliente y no un reintento.

Redis y PostgreSQL ya forman parte del stack (ver ADR-0001), así que la solución no añade infraestructura nueva.

## Consecuencias

- Los clientes deben generar un UUID por intención de operación, no por petición HTTP, y reutilizarlo en los reintentos.
- Los reintentos con backoff, tanto en cliente como en las tareas de Celery, son seguros por diseño: *at-least-once delivery* con efecto *exactly-once*.
- El escenario de dos peticiones idénticas a la vez se demuestra visualmente en el lab de pruebas de carga.
