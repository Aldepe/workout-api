# ADR-0017 — nginx como proxy inverso: los clientes y la API comparten origen

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-api`, `workout-web`, `workout-lab`

## Contexto

Si una app servida en `http://localhost:8080` llama a una API en `http://localhost:8000`, el navegador lo trata como **otro origen** y aplica CORS. Nuestras peticiones llevan cabeceras propias (`Authorization`, `Idempotency-Key`), así que cada una va precedida de una petición `OPTIONS` de *preflight*. En una app normal eso es un pequeño coste. En un lab de carga es un problema serio, porque **duplica las peticiones y contamina las métricas** que queremos enseñar.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **nginx como proxy del mismo origen** | Sin CORS ni *preflight*. Es la topología habitual de producción. | La dirección de la API vive en la configuración de nginx. |
| `django-cors-headers` | Simple. Cada cliente apunta a la API que quiera. | Un *preflight* por petición: duplica tráfico en el lab y distorsiona las latencias. |
| Ambos | Flexible en todos los contextos. | Dos mecanismos que configurar y mantener. |

## Decisión

El nginx de cada cliente hace dos cosas: **sirve la app** y **reenvía `/api/` a la API**. Para el navegador todo sale del mismo origen, así que no hay CORS y no hay *preflight*: cada clic del lab es exactamente una petición a la API.

```
navegador ──► nginx (:8080) ──┬─► /         estáticos de Flutter
                              └─► /api/     proxy_pass → workout-api
```

Además, es como se despliega esto en la vida real, detrás de un balanceador o un *ingress*. Trabajar así desde el principio evita sorpresas el día del despliegue.

## La consecuencia importante: la IP del cliente

Con nginx delante, la API ve **todas** las peticiones con la IP de nginx. Si no hacemos nada, los límites por IP de registro y login (ADR-0013) tratarían a todos los usuarios como uno solo y se bloquearían entre ellos. Por eso:

- nginx añade la IP real: `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`
- la API, en este despliegue, arranca con `TRUSTED_PROXY_COUNT=1` y toma solo el salto que añadió nginx, descartando cualquier cosa que el cliente haya escrito antes.

Para que esto sea seguro, **la API no debe ser accesible directamente desde fuera** cuando confía en un proxy. Si lo fuera, un atacante podría hablar con ella sin pasar por nginx y falsificar `X-Forwarded-For`. En local publicamos el puerto 8000 por comodidad. En un despliegue real, la API solo escucha en la red interna.

## Consecuencias

- La dirección de la API llega a nginx por variable de entorno (`API_UPSTREAM`), así que la misma imagen sirve en cualquier entorno.
- Las cabeceras propias de la API (`Retry-After`, `X-Cache`, `Idempotent-Replayed`) atraviesan el proxy sin tocarse, y el lab las lee directamente.
