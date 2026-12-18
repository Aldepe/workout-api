# Registro de decisiones de arquitectura (ADRs)

Cada decisión relevante de diseño se documenta aquí: contexto, opciones evaluadas, decisión tomada y trade-offs asumidos. Las decisiones que afectan a varios repositorios (contrato de la API, idempotencia, clientes) viven en este repositorio y se enlazan desde `workout-web` y `workout-lab`.

| ADR | Título | Estado |
|---|---|---|
| [0001](0001-stack-backend-django-drf-celery.md) | Stack de backend: Django + DRF, PostgreSQL, Redis y Celery | Aceptada |
| [0002](0002-idempotencia-redis-y-constraint-bd.md) | Idempotencia: `Idempotency-Key` con lock en Redis y restricción única en PostgreSQL | Aceptada |
| [0003](0003-flutter-web-frontend-y-lab.md) | Flutter Web para el frontend y el lab de pruebas de carga | Aceptada |
| [0004](0004-modelo-de-datos.md) | Modelo de datos: `User`, `Workout` y `Exercise` | Aceptada |
| [0005](0005-autenticacion-jwt.md) | Autenticación con JWT (SimpleJWT) | Aceptada |
| [0006](0006-rate-limiting-y-cache.md) | Rate limiting con DRF throttling y caché cache-aside con invalidación explícita | Aceptada |
| [0007](0007-modelo-de-usuario-propio.md) | Modelo de usuario propio basado en `AbstractUser`, con login por email | Aceptada |
| [0008](0008-paginacion-por-cursor.md) | Paginación por cursor | Aceptada |
| [0009](0009-creacion-anidada-y-atomica.md) | Creación de entrenos anidada y atómica | Aceptada |
| [0010](0010-consultas-expuestas.md) | Consultas expuestas: filtros, estadísticas semanales, récords y progreso | Aceptada |
