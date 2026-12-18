# ADR-0010 — Consultas expuestas: filtros, estadísticas semanales, récords y progreso

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado

## Contexto

Además del CRUD, una app de entrenamiento vive de que el usuario **vea su progreso**: es lo que impulsa la retención. Las consultas elegidas también tienen que ejercitar de verdad la base de datos y la caché, que es donde este proyecto quiere demostrar criterio técnico.

## Decisión

| Endpoint | Qué devuelve | Valor de producto | Interés técnico |
|---|---|---|---|
| `GET /api/workouts/?from=&to=&type=` | Historial filtrado por fechas y tipo | Lo mínimo de una app real | Índice compuesto `(user, -performed_at)` |
| `GET /api/stats/weekly/?weeks=N` | Entrenos, minutos y volumen (series × reps × peso) por semana | Resumen de constancia | Agregaciones con `TruncWeek`, candidata clara a caché |
| `GET /api/stats/records/` | Peso máximo por ejercicio y cuándo se logró | El "momento wow" que engancha | `DISTINCT ON` de PostgreSQL, una sola consulta |
| `GET /api/stats/progress/?exercise=` | Evolución de un ejercicio en el tiempo | Gráfica de progreso en el frontend | Agregación por entreno sobre un índice |

Todas las agregaciones se resuelven **en la base de datos** y no en Python, de modo que el coste no crece con el número de registros que viajan a la aplicación.

## Consecuencias

- Los récords y el progreso agrupan por nombre de ejercicio sin distinguir mayúsculas. Si los nombres libres resultan inconsistentes ("press banca" frente a "press de banca"), la evolución natural es un catálogo de ejercicios (ver ADR-0004).
- Las estadísticas, los récords y el progreso son las lecturas más costosas, así que son las primeras candidatas a la caché con invalidación al escribir (ADR-0006).
