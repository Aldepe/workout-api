# ADR-0004 — Modelo de datos: `User`, `Workout` y `Exercise`

- **Estado:** Aceptada
- **Fecha:** 2026-12-17
- **Decisor:** Álvaro Delgado

## Contexto

La API da servicio a una app de entrenamiento sencilla. El modelo tiene que ser lo bastante rico para permitir consultas con interés real (historial, volumen, progreso) sin sobredimensionarse para el alcance del proyecto. Hay que tener en cuenta que el foco técnico está en la concurrencia, la idempotencia y el rendimiento.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| Solo `User` + `Workout` | Mínimo y rápido. | Consultas pobres, poco que optimizar o cachear. |
| **`User` + `Workout` + `Exercise`** | Refleja la estructura real de un entreno y permite consultas agregadas. | Algo más de modelado y migraciones. |
| Con catálogo de ejercicios (`WorkoutExercise` + `Exercise`) | Totalmente normalizado, como una app de producción. | Sobredimensionado para el alcance actual. |

## Decisión

Se modelan tres entidades:

- **`User`.** Imprescindible: toda la información está personalizada por usuario y es la base de la autenticación (ADR-0005), del rate limiting por usuario y de la caché por usuario (ADR-0006).
- **`Workout`.** Agrupa ejercicios, pero **no es una simple lista**. Tiene propiedades propias que describen la sesión en conjunto, como la fecha, el tipo, la duración total o las notas, y que no pertenecen a ningún ejercicio concreto. Por eso es una entidad independiente y no un atributo del usuario.
- **`Exercise`.** Pertenece a un `Workout` (relación 1:N) y tiene sus propias propiedades: nombre, series, repeticiones, peso y duración.

```
User 1 ── N Workout 1 ── N Exercise
```

## Consecuencias

- Las consultas agregadas, como el volumen semanal o el histórico por ejercicio, se resuelven en BD con agregaciones y `prefetch_related`, evitando el problema N+1.
- El modelo es **deliberadamente simple** y evolucionará según lo que pida el cliente. Si hiciera falta un catálogo compartido de ejercicios, por ejemplo para analítica entre usuarios o para normalizar nombres, la migración natural es extraer `Exercise` a un catálogo y convertir la relación actual en una tabla intermedia `WorkoutExercise`.
