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
| [0011](0011-decimales-como-texto.md) | Decimales serializados como texto en toda la API | Aceptada |
| [0012](0012-idempotency-key-obligatoria.md) | `Idempotency-Key` obligatoria en la creación de entrenos | Aceptada |
| [0013](0013-limites-configurables-y-throttle-atomico.md) | Límites configurables por entorno, throttle atómico e IP de cliente fiable | Aceptada (corrige 0006) |
| [0014](0014-celery-precalentar-cache.md) | Celery para precalentar la caché de estadísticas tras cada escritura | Aceptada |
| [0015](0015-flutter-build-en-docker.md) | Los clientes Flutter se compilan en Docker en varias etapas | Aceptada |
| [0016](0016-riverpod-y-estructura-por-funcionalidad.md) | Riverpod y estructura por funcionalidad en los clientes Flutter | Aceptada |
| [0017](0017-nginx-proxy-mismo-origen.md) | nginx como proxy inverso: los clientes y la API comparten origen | Aceptada |
| [0018](0018-escenarios-del-lab.md) | Escenarios del lab de carga | Aceptada |
| [0019](0019-topologia-local-red-compartida-y-modo-lab.md) | Topología local: red Docker compartida y modo lab por fichero de override | Aceptada |
| [0020](0020-fl-chart-para-graficas.md) | `fl_chart` para las gráficas de los clientes | Aceptada |
| [0021](0021-alcance-de-workout-web.md) | Alcance de `workout-web` | Aceptada |
| [0022](0022-diseno-de-workout-lab.md) | Diseño de `workout-lab`: usuario efímero, cliente propio, métricas y controles | Aceptada |
| [0023](0023-sistema-visual-de-los-clientes.md) | Sistema visual de los clientes: paleta, tipografía y componentes | Aceptada (completada por 0024) |
| [0024](0024-movimiento-e-iconografia.md) | Movimiento e iconografía de los clientes | Aceptada |
