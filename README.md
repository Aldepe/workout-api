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

¿Algún problema al arrancar? Consulta [`docs/troubleshooting.md`](docs/troubleshooting.md).

## Tests y calidad

```bash
docker compose run --rm api pytest
docker compose run --rm api ruff check .
```

## Estructura

```
config/          Settings, URLs, WSGI/ASGI y app de Celery
apps/core/       Piezas transversales (healthcheck)
docs/decisions/  ADRs
```
