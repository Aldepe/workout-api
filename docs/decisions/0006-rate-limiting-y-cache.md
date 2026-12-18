# ADR-0006 — Rate limiting con DRF throttling y caché cache-aside con invalidación explícita

- **Estado:** Aceptada. La parte de rate limiting queda corregida por el [ADR-0013](0013-limites-configurables-y-throttle-atomico.md).
- **Fecha:** 2026-12-17
- **Decisor:** Álvaro Delgado

## Contexto

Una app de consumo sufre picos virales, clientes con bugs que hacen peticiones en bucle y abusos deliberados. La API debe:

1. **Protegerse** de un volumen excesivo de peticiones por usuario y por IP.
2. **Responder rápido** a las lecturas frecuentes, como el listado de entrenos o las estadísticas, sin castigar a PostgreSQL.
3. **No servir nunca datos obsoletos**: un usuario que registra un entreno debe verlo al instante.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **DRF throttling + cache-aside** | Stack del equipo. Poco código propio. Los datos nunca quedan obsoletos. | La ventana fija permite pequeñas ráfagas en el borde. |
| Token bucket propio (Lua) + claves versionadas | Limitación suave y precisa. Invalidación O(1). | Código propio que mantener y testear. Reinventa lo que DRF ya ofrece. |
| `limit_req` de Nginx + caché por TTL | Protege antes de llegar a Django. | Sin límites por usuario. Sirve datos obsoletos hasta que expiran. |

## Decisión

**Rate limiting** con el *throttling* nativo de DRF, respaldado por Redis para que el contador se comparta entre réplicas:

- Límites **por usuario autenticado** y **por IP anónima**.
- **Ámbitos distintos para lectura y escritura**: las escrituras son más caras y tienen un límite más estricto.
- Al superar el límite se responde `429 Too Many Requests` con la cabecera `Retry-After`, para que el cliente reintente con backoff (ADR-0002).

**Caché** con el patrón *cache-aside* en Redis, con claves por usuario:

- En la lectura se consulta la caché. Si no está el dato, se consulta la BD y se guarda con un TTL de seguridad.
- En la escritura (crear, editar o borrar un entreno) se **invalidan explícitamente** las claves de ese usuario, de modo que la siguiente lectura siempre refleja el estado real.

## Justificación

- **Delegar en el framework lo que ya resuelve bien.** El throttling de DRF está probado en producción y forma parte del stack del equipo (ADR-0001). Cada línea de infraestructura propia es una responsabilidad más que mantener, testear y explicar.
- **Invalidación simple y correcta.** Invalidar al escribir garantiza la coherencia sin depender de TTLs cortos. El TTL queda solo como red de seguridad.
- **Trade-off asumido.** La ventana fija del throttling de DRF admite ráfagas en el borde de la ventana. Si las métricas mostraran abuso real de este patrón, el siguiente paso sería un *token bucket* atómico en Redis, sustituible sin cambiar el contrato de la API.

  > **Fe de erratas (2026-12-18).** Revisando el código fuente durante la implementación se vio que esta afirmación es incorrecta. El throttle de DRF usa una ventana deslizante con una lectura-modificación-escritura no atómica, que se desborda bajo concurrencia. El [ADR-0013](0013-limites-configurables-y-throttle-atomico.md) lo sustituye por un contador atómico. El texto original se conserva como registro.

## Consecuencias

- La latencia con el dato en caché frente a sin él, y el bloqueo con `429` ante ráfagas, se demuestran visualmente en el lab de pruebas de carga.
- Redis pasa a ser una pieza crítica para la caché, el throttling, la idempotencia y el broker de Celery. Si Redis cae, la caché se degrada a consultar la BD, y la integridad de los datos sigue garantizada por las restricciones de PostgreSQL (ADR-0002).
