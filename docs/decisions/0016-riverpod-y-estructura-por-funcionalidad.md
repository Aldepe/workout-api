# ADR-0016 — Riverpod y estructura por funcionalidad en los clientes Flutter

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-web`, `workout-lab`

## Contexto

Las dos apps son pequeñas, pero no triviales. Tienen que gestionar la sesión con JWT y su renovación, el estado remoto de entrenos y estadísticas y, en el lab, muchas peticiones concurrentes cuyo progreso se pinta en tiempo real. Si el estado vive en cualquier sitio, este tipo de app se vuelve frágil enseguida.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Riverpod + estructura por funcionalidad** | Estándar actual en Flutter. Testeable sin `BuildContext`. Inyección de dependencias integrada. | Algo más de estructura inicial. |
| Bloc | Muy extendido. Flujo de eventos explícito. | Mucho código repetitivo (eventos y estados) para dos apps sencillas. |
| `setState` + servicios | Mínimo código. | No escala, es difícil de testear y es una mala señal ante un equipo que usa Flutter a fondo. |

## Decisión

Usamos **Riverpod** y organizamos el código **por funcionalidad** y no por tipo de fichero:

```
lib/
  core/           cliente HTTP, configuración, errores comunes
  features/
    auth/         data/ (repositorio) · presentation/ (pantallas, providers)
    workouts/
    stats/
```

La razón práctica es que con Riverpod **las dependencias son providers que se pueden sustituir**. En un test se reemplaza el `ApiClient` por uno falso con una línea (`overrides`), sin *mocks* globales ni montar widgets. Y al agrupar por funcionalidad, todo lo que hay que tocar para cambiar, por ejemplo, las estadísticas vive en una sola carpeta. Esa estructura aguanta bien si la app crece, y si no crece tampoco estorba.

Es la misma filosofía que en el backend: apostar por lo que ya es estándar en el ecosistema (como DRF en la API) y no inventar una arquitectura propia.

## Consecuencias

- El cliente HTTP es un único provider compartido. Ahí viven en un solo sitio el token, la renovación automática ante un `401` y la generación de `Idempotency-Key`.
- El lab comparte el mismo patrón, de modo que cada escenario es un provider con su propio estado (en curso, resultados, métricas) que la UI simplemente observa.
