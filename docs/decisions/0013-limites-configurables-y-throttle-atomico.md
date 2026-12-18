# ADR-0013 — Límites configurables por entorno, throttle atómico e IP de cliente fiable

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Corrige y amplía:** ADR-0006

## Contexto

El ADR-0006 eligió el *throttling* nativo de DRF. Al implementarlo y revisar su código fuente aparecieron tres cuestiones:

1. **Valores de los límites.** Cada entorno necesita límites distintos. Producción quiere proteger sin molestar a usuarios legítimos en un pico viral. El lab de carga quiere límites bajos para que el bloqueo sea visible con pocas peticiones.
2. **Atomicidad.** `SimpleRateThrottle` de DRF guarda en caché la **lista de marcas de tiempo** de cada cliente (ventana deslizante) y la actualiza con un `GET` seguido de un `SET`. Esa lectura-modificación-escritura no es atómica: bajo una ráfaga concurrente, *N* peticiones leen el mismo historial y todas pasan. El límite se desborda justo en el escenario que debe proteger (ver troubleshooting #8).
3. **Identidad del cliente anónimo.** Con `NUM_PROXIES = None`, DRF usa la cabecera `X-Forwarded-For` tal cual la envía el cliente. Un atacante puede rotarla en cada petición y saltarse el límite de login, lo que abre la puerta a la fuerza bruta de contraseñas (ver troubleshooting #9).

## Decisión

### 1. Límites configurables por variables de entorno

| Ámbito | Clave de identidad | Por defecto | Variable |
|---|---|---|---|
| Lectura autenticada (`GET`, `HEAD`, `OPTIONS`) | usuario | `120/min` | `THROTTLE_RATE_USER_READ` |
| Escritura autenticada | usuario | `30/min` | `THROTTLE_RATE_USER_WRITE` |
| Anónimo | IP | `20/min` | `THROTTLE_RATE_ANON` |
| Registro y login | IP | `5/min` | `THROTTLE_RATE_AUTH` |

Los valores por defecto sirven para producción. El lab y los tests los sobrescriben sin tocar código, siguiendo el principio de configuración de *12-factor*. Lectura y escritura tienen ámbitos separados porque su coste es distinto: una escritura implica una transacción, la invalidación de caché y una tarea de Celery.

### 2. Throttle atómico de ventana fija sobre Redis

Se sustituye el algoritmo de DRF por un **contador atómico de ventana fija**, conservando la interfaz `BaseThrottle` (las vistas y la configuración no cambian):

```
clave  = throttle:{ámbito}:{identidad}:{floor(now / duración)}
ADD clave 0 EX duración   # SET NX: crea el contador de la ventana si no existe
INCR clave                # atómico en Redis → posición exacta de esta petición
permitir si contador ≤ límite
```

- **Exacto bajo concurrencia.** `INCR` es atómico en Redis, así que con un límite de 30 pasan exactamente 30 peticiones, sin importar cuántas lleguen a la vez ni cuántas réplicas de la API haya.
- **O(1) en memoria y en CPU** por cliente: un entero por ventana, frente a la lista de hasta *N* marcas de tiempo de DRF.
- **Sin dependencias nuevas**: usa la API de caché de Django (`add` + `incr`) sobre el Redis existente.
- `429 Too Many Requests` con `Retry-After` igual a los segundos que faltan para que se abra la siguiente ventana.

**Trade-off asumido:** la ventana fija permite hasta 2× el límite en el **borde** entre dos ventanas (al final de una y al principio de la siguiente). A cambio se gana la exactitud bajo concurrencia, que es el ataque realista. Si hiciera falta suavizar el borde, la evolución es una **ventana deslizante aproximada** (media ponderada de dos contadores) o un *token bucket* en Lua, sin cambiar la interfaz.

### 3. IP de cliente fiable según el entorno

`NUM_PROXIES` se lee de `TRUSTED_PROXY_COUNT`:

- **`0` (por defecto):** se ignora `X-Forwarded-For` y se usa la IP de la conexión TCP (`REMOTE_ADDR`), que no se puede falsificar.
- **`N` en producción tras N proxies de confianza** (por ejemplo, `1` tras un balanceador): se toma la *N-ésima* IP empezando por la derecha de `X-Forwarded-For`, que es la que añadió nuestro propio proxy. Lo que el cliente escriba a la izquierda se descarta.

## Consecuencias

- El ADR-0006 queda corregido en este punto: su trade-off "ventana fija con ráfagas en el borde" era incorrecto para el throttle de DRF y pasa a ser correcto para el throttle propio de este ADR.
- El escenario de ráfaga del lab muestra exactamente *N* respuestas `200` y el resto `429`.
- Desplegar tras un balanceador **exige** fijar `TRUSTED_PROXY_COUNT`. Sin ello, todos los clientes compartirían la IP del balanceador en los límites anónimos.
