# ADR-0014 — Celery para precalentar la caché de estadísticas tras cada escritura

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado

## Contexto

Las estadísticas semanales y los récords son las lecturas más caras de la API: agregaciones con `TruncWeek` y `DISTINCT ON` (ADR-0010). Con la caché *cache-aside* y la invalidación al escribir (ADR-0006), **la primera lectura tras cada escritura siempre falla en caché** y paga la agregación completa. Además, es la lectura más probable: el usuario acaba de registrar un entreno y abre su resumen.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Precalentar la caché** | La lectura posterior a una escritura sale de caché. Combina caché, colas y reintentos en un caso real. | Ventana breve en la que la caché aún no está lista. |
| Detectar récords y emitir un evento | Valor de producto (analítica). | Sin un consumidor real, el evento acaba en un log. |
| Ambas | Cubre rendimiento y producto. | Más superficie para una prueba acotada. |

## Decisión

Cada escritura de un entreno (crear, editar o borrar) sigue este flujo:

1. Dentro de la transacción **no se toca la caché**.
2. En `transaction.on_commit`, **se invalidan** las claves afectadas del usuario y **se encola** `warm_user_stats(user_id)`.
3. El worker recalcula las estadísticas semanales por defecto y los récords, y los escribe en Redis ya serializados (ADR-0011).

Configuración de la tarea:

- `autoretry_for` sobre errores transitorios de infraestructura (`OperationalError` de BD y errores de conexión con Redis), con **backoff exponencial y jitter** (`retry_backoff`, `retry_jitter`) y un máximo de 5 reintentos. El jitter evita que miles de tareas reintenten a la vez tras una caída (*thundering herd*).
- `acks_late` y `reject_on_worker_lost`, ya definidos en ADR-0001: si el worker muere a mitad de la tarea, el broker la vuelve a entregar.
- **La tarea es idempotente por naturaleza**: recalcula el estado a partir de la BD y sobrescribe la clave. Ejecutarla dos veces, entrega *at-least-once*, da el mismo resultado.

Justificación técnica:

- **Invalidar en `on_commit`, nunca antes.** Si se invalidara dentro de la transacción, una lectura concurrente podría repoblar la caché con datos previos al commit y dejarlos fijados hasta el siguiente cambio.
- **El coste de agregar sale del camino de la petición.** La latencia de escritura no aumenta y la lectura siguiente cuesta un `GET` en Redis.
- **Degradación segura.** Si la tarea falla definitivamente o el worker está caído, la caché simplemente queda vacía y la siguiente lectura calcula el dato (*cache-aside*). La corrección nunca depende de Celery, solo la latencia.
- **Escala horizontalmente.** Para aumentar la capacidad de precálculo basta con añadir workers, sin cambiar código.

## Consecuencias

- Existe una ventana de milisegundos entre la invalidación y el fin de la tarea. Una lectura en esa ventana calcula el dato y lo cachea, con el mismo resultado.
- Solo se precalienta la vista por defecto (`weeks=8`) y los récords. El progreso por ejercicio se cachea bajo demanda y se invalida solo para los ejercicios afectados por la escritura.
