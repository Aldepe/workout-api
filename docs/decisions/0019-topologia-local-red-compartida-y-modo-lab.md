# ADR-0019 — Topología local: red Docker compartida y modo lab por fichero de override

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-api`, `workout-web`, `workout-lab`

## Contexto

Los tres proyectos viven en repositorios separados y cada uno tiene su propio `docker compose`. Hay que resolver dos cosas:

1. **Cómo encuentra el nginx de cada cliente a la API** (ADR-0017) sin acoplar los repositorios entre sí.
2. **Cómo arranca la API con los límites bajos del lab** (ADR-0018) sin tocar código ni dejar configuración olvidada.

## Opciones consideradas

**Conectividad entre repositorios**

| Opción | A favor | En contra |
|---|---|---|
| **Red Docker compartida (`workout-net`)** | DNS interno (`api:8000`). La API no necesita estar expuesta al host. Repos independientes. | Hay que levantar primero la API, que es la que crea la red. |
| `host.docker.internal:8000` | Cero configuración de redes. | Obliga a exponer la API al host, justo lo que el ADR-0017 desaconseja. Se comporta distinto en Linux. |
| Un compose que incluye los demás | Un solo comando. | Acopla repos por rutas relativas y se rompe si se clonan en otra estructura de carpetas. |

**Límites del lab**

| Opción | A favor | En contra |
|---|---|---|
| **`docker-compose.lab.yml` como override** | Configuración versionada y explícita por entorno. | Un comando algo más largo. |
| Editar `.env` a mano | Ningún fichero nuevo. | No queda versionado y es fácil olvidarse de restaurarlo. |
| Endpoint para cambiar límites en caliente | Cómodo desde el lab. | Superficie de ataque nueva para una necesidad de demo. |

## Decisión

**Red compartida.** El compose de `workout-api` crea la red `workout-net` y conecta a ella el servicio `api`. Los clientes la declaran `external: true` y su nginx apunta a `http://api:8000`. Es exactamente la forma que tiene un despliegue real: los servicios se encuentran por nombre dentro de una red privada, y nadie depende de en qué carpeta clonaste cada repo.

**Modo lab por override.** `docker-compose.lab.yml` solo sobrescribe lo que cambia en ese entorno:

```bash
docker compose -f docker-compose.yml -f docker-compose.lab.yml up -d
```

- `THROTTLE_RATE_*` bajos, para que el bloqueo se vea con pocas peticiones.
- `TRUSTED_PROXY_COUNT=1`, porque en este modo la API vive detrás del nginx del cliente (ADR-0017).

Así la diferencia entre "modo normal" y "modo lab" queda escrita, revisada y versionada en un único fichero, no en la memoria de quien lo arranca. Es el mismo principio 12-factor del resto del proyecto: el código es idéntico en todos los entornos y lo único que varía es la configuración.

## Consecuencias

- Orden de arranque: primero `workout-api` (crea la red), después cualquiera de los clientes. Los README lo indican.
- En modo lab, la API confía en un proxy, así que **no debería exponerse directamente fuera de la máquina**. El puerto 8000 se mantiene publicado en local solo por comodidad de desarrollo (ver ADR-0017).
