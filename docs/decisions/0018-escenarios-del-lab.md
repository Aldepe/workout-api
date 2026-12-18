# ADR-0018 — Escenarios del lab de carga

- **Estado:** Aceptada (completada por ADR-0022)
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-lab`

## Contexto

Que una API "tenga" idempotencia, rate limiting y caché es fácil de afirmar y difícil de creer sin verlo. El lab existe para eso: **cada mecanismo de protección se tiene que poder demostrar con un botón y entender con un vistazo**, sin leer código ni logs.

## Decisión

El lab incluye cuatro escenarios, cada uno ligado a una decisión de arquitectura:

| Escenario | Qué hace | Qué se debe ver | Demuestra |
|---|---|---|---|
| **Ráfaga** | Lanza *N* lecturas a la vez contra un límite conocido | Una rejilla de peticiones que se colorean: exactamente *L* en verde (`200`) y el resto en rojo (`429`), con el `Retry-After` | Throttle atómico (ADR-0013) |
| **Doble envío** | Envía *N* `POST` idénticos **con la misma `Idempotency-Key`** en el mismo instante | `201`, `409` o *replay* por petición, y un contador final: **1 entreno en la BD** | Idempotencia (ADR-0002, ADR-0012) |
| **Caché** | Lee estadísticas varias veces, escribe un entreno y vuelve a leer | Gráfica de latencias con la primera lectura `MISS` y las siguientes `HIT`, más rápidas, y tras la escritura, `HIT` directamente gracias al precalentado | Cache-aside + Celery (ADR-0006, ADR-0014) |
| **Reintentos** | Simula una red inestable: el cliente corta peticiones antes de recibir la respuesta y reintenta con backoff exponencial y la misma clave | Línea temporal de intentos con sus esperas crecientes. Al final: **1 entreno**, aunque el servidor recibiera varios intentos | Reintentos seguros gracias a la idempotencia |

Elegimos estos cuatro porque cubren los modos de fallo más comunes de una app móvil de consumo: picos de tráfico, el doble toque, lecturas repetidas de lo mismo y redes que se cortan. Además, cada uno lee las **cabeceras reales** de la API (`Retry-After`, `X-Cache`, `Idempotent-Replayed`). El lab no simula los resultados, los mide.

## Límites conocidos

- **El navegador limita las conexiones simultáneas por host**, unas 6 en HTTP/1.1. Las *N* peticiones salen a la vez desde la app, pero el navegador las encola. Para estos escenarios no cambia el resultado: el throttle y la idempotencia se comportan igual con 6 en paralelo que con 40, y los tests del backend ya cubren la concurrencia real con hilos. No pretende sustituir a k6 o Locust.
- **El escenario de reintentos simula el corte en el cliente** (cancela la espera de la respuesta). No inyecta fallos en el servidor. Así reproduce el caso real que importa: "el servidor lo procesó, pero el móvil nunca recibió la respuesta".
- Para que el bloqueo se vea con pocas peticiones, el lab trabaja contra una API arrancada con **límites bajos** gracias a `THROTTLE_RATE_*` (ADR-0013), sin tocar código.
