# workout-api

API de entrenamientos deportivos construida con **Django + DRF**, **PostgreSQL**, **Redis** y **Celery**.

El objetivo no es la complejidad funcional (usuarios, entrenos y ejercicios), sino que el backend se comporte bien en condiciones reales de producción:

- **Idempotencia.** Dos peticiones idénticas, ya sea un doble toque o un reintento, nunca crean dos registros.
- **Rate limiting.** Protección ante ráfagas y abusos, con límites por usuario y por IP.
- **Caché.** Lecturas rápidas sin servir nunca datos obsoletos.
- **Reintentos seguros.** Las tareas en segundo plano usan backoff exponencial y entrega *at-least-once* con efecto *exactly-once*.

## Ecosistema

| Repositorio | Descripción |
|---|---|
| **workout-api** (este) | Backend y API REST |
| [workout-web](https://github.com/Aldepe/workout-web) | Frontend en Flutter Web para usar la API |
| [workout-lab](https://github.com/Aldepe/workout-lab) | Lab visual de pruebas de carga: ráfagas, peticiones duplicadas y caché |

## Decisiones de arquitectura

Cada decisión de diseño está documentada con su contexto, las alternativas evaluadas y los trade-offs asumidos en [`docs/decisions/`](docs/decisions/README.md).

| ADR | Decisión |
|---|---|
| [0001](docs/decisions/0001-stack-backend-django-drf-celery.md) | Stack: Django + DRF, PostgreSQL, Redis y Celery |
| [0002](docs/decisions/0002-idempotencia-redis-y-constraint-bd.md) | Idempotencia: `Idempotency-Key` con lock en Redis y restricción `UNIQUE` en BD |
| [0003](docs/decisions/0003-flutter-web-frontend-y-lab.md) | Flutter Web para el frontend y el lab |
| [0004](docs/decisions/0004-modelo-de-datos.md) | Modelo de datos: `User`, `Workout` y `Exercise` |
| [0005](docs/decisions/0005-autenticacion-jwt.md) | Autenticación con JWT |
| [0006](docs/decisions/0006-rate-limiting-y-cache.md) | Rate limiting y caché con invalidación explícita |
| [0007](docs/decisions/0007-modelo-de-usuario-propio.md) | Modelo de usuario propio con login por email |
| [0008](docs/decisions/0008-paginacion-por-cursor.md) | Paginación por cursor |
| [0009](docs/decisions/0009-creacion-anidada-y-atomica.md) | Creación de entrenos anidada y atómica |
| [0010](docs/decisions/0010-consultas-expuestas.md) | Consultas: filtros, estadísticas, récords y progreso |
| [0011](docs/decisions/0011-decimales-como-texto.md) | Decimales como texto en toda la API |
| [0012](docs/decisions/0012-idempotency-key-obligatoria.md) | `Idempotency-Key` obligatoria al crear entrenos |
| [0013](docs/decisions/0013-limites-configurables-y-throttle-atomico.md) | Límites por entorno, throttle atómico e IP de cliente fiable |
| [0014](docs/decisions/0014-celery-precalentar-cache.md) | Celery para precalentar la caché tras cada escritura |
| [0015](docs/decisions/0015-flutter-build-en-docker.md) | Clientes Flutter compilados en Docker en varias etapas |
| [0016](docs/decisions/0016-riverpod-y-estructura-por-funcionalidad.md) | Riverpod y estructura por funcionalidad |
| [0017](docs/decisions/0017-nginx-proxy-mismo-origen.md) | nginx como proxy del mismo origen (sin CORS) |
| [0018](docs/decisions/0018-escenarios-del-lab.md) | Escenarios del lab de carga |
| [0019](docs/decisions/0019-topologia-local-red-compartida-y-modo-lab.md) | Red Docker compartida y modo lab por override |
| [0020](docs/decisions/0020-fl-chart-para-graficas.md) | `fl_chart` para las gráficas |
| [0021](docs/decisions/0021-alcance-de-workout-web.md) | Alcance de `workout-web` |
| [0022](docs/decisions/0022-diseno-de-workout-lab.md) | Diseño de `workout-lab`: usuario efímero, cliente propio, métricas y controles |
| [0023](docs/decisions/0023-sistema-visual-de-los-clientes.md) | Sistema visual de los clientes: paleta, tipografía y componentes |
| [0024](docs/decisions/0024-movimiento-e-iconografia.md) | Movimiento e iconografía de los clientes |

## Garantías de la API

| Mecanismo | Comportamiento observable | Cómo se garantiza |
|---|---|---|
| **Idempotencia** | `POST /api/workouts/` exige `Idempotency-Key: <uuid>`. Un reintento devuelve la respuesta original con `Idempotent-Replayed: true`. Una petición concurrente con la misma clave recibe `409`. La misma clave con otro cuerpo recibe `422` | Lock `SET NX` en Redis + respuesta cacheada 24 h + `UNIQUE (user, idempotency_key)` en PostgreSQL |
| **Rate limiting** | `429` con `Retry-After`. Límites separados de lectura y escritura por usuario, por IP para anónimos y uno estricto para registro y login | Contador atómico `INCR` por ventana en Redis, exacto bajo concurrencia |
| **Caché** | Las estadísticas devuelven `X-Cache: HIT` o `MISS` | *Cache-aside* por usuario, invalidado en `on_commit` y precalentado por Celery |
| **Degradación** | Si cae Redis, la API sigue respondiendo: la caché y el throttle se desactivan y los duplicados los frena la BD. Si cae el broker, las escrituras siguen funcionando | `safe_cache` y *fail open* en el throttle |

## Arquitectura

```
          ┌──────────────┐     ┌──────────────┐
          │ workout-web  │     │ workout-lab  │
          └──────┬───────┘     └──────┬───────┘
                 └─────────┬──────────┘
                           ▼
                 ┌───────────────────┐        ┌──────────────┐
                 │  api (gunicorn)   │───────▶│  PostgreSQL  │
                 │  Django + DRF     │        └──────────────┘
                 └────────┬──────────┘                ▲
                          ▼                           │
                 ┌───────────────────┐        ┌───────┴──────┐
                 │      Redis        │◀───────│ worker       │
                 │ caché · throttling│        │ (Celery)     │
                 │ idempotencia ·    │        └──────────────┘
                 │ broker            │
                 └───────────────────┘
```

## Puesta en marcha

Requisitos: Docker y Docker Compose.

```bash
cp .env.example .env
docker compose up --build
```

- API: http://localhost:8000
- Healthcheck: http://localhost:8000/health/ (comprueba PostgreSQL y Redis y devuelve `503` si alguno falla)
- Admin: http://localhost:8000/admin/ (antes, crea un superusuario con `docker compose run --rm api python manage.py createsuperuser`)

Los límites de peticiones y los proxies de confianza se configuran en `.env` (`THROTTLE_RATE_*`, `TRUSTED_PROXY_COUNT`). Consulta [`.env.example`](.env.example).

¿Algún problema al arrancar? Consulta [`docs/troubleshooting.md`](docs/troubleshooting.md).

## Endpoints

Todas las rutas, salvo el registro, la obtención de tokens y el healthcheck, requieren `Authorization: Bearer <access>`.

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/auth/register/` | Registro con email y contraseña |
| `POST` | `/api/auth/token/` | Login: devuelve el token de acceso y el de renovación |
| `POST` | `/api/auth/token/refresh/` | Renueva el token de acceso (rota el de renovación) |
| `POST` | `/api/auth/logout/` | Invalida el token de renovación (lista negra) |
| `GET` `PATCH` | `/api/me/` | Perfil del usuario autenticado |
| `GET` `POST` | `/api/workouts/` | Historial paginado por cursor, con filtros `?from=&to=&type=`, y creación anidada y atómica (requiere `Idempotency-Key`) |
| `GET` `PUT` `PATCH` `DELETE` | `/api/workouts/{id}/` | Detalle, edición (reemplaza los ejercicios) y borrado |
| `GET` | `/api/stats/weekly/?weeks=8` | Entrenos, minutos y volumen por semana |
| `GET` | `/api/stats/records/` | Récord de peso por ejercicio |
| `GET` | `/api/stats/progress/?exercise=` | Evolución de un ejercicio en el tiempo |

## Tests y calidad

```bash
docker compose run --rm api pytest
docker compose run --rm api ruff check .
```

## Estructura

```
config/          Settings, URLs, WSGI/ASGI y app de Celery
apps/core/       Piezas transversales: healthcheck, paginación, idempotencia, throttling, safe_cache
apps/users/      Usuario propio, registro y autenticación JWT
apps/workouts/   Entrenos y ejercicios: modelos, API, consultas (selectors.py),
                 caché de estadísticas (stats.py) y tareas de Celery (tasks.py)
docs/decisions/  ADRs
```
