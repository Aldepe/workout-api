# ADR-0021 — Alcance de `workout-web`

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-web`

## Contexto

`workout-web` no es el producto: sirve para **ver y usar la API**. Aun así, si va a enseñarse, tiene que ejercitar de verdad el contrato de la API, no solo pintar un listado.

## Decisión

Cuatro pantallas, cada una ligada a una parte concreta del contrato:

| Pantalla | Qué ejercita de la API |
|---|---|
| **Login y registro** | JWT: obtención, renovación transparente ante un `401` (con rotación de tokens) y logout con lista negra (ADR-0005) |
| **Historial y nuevo entreno** | Scroll infinito con paginación por cursor y filtros (ADR-0008, ADR-0010). Creación anidada con `Idempotency-Key` generada por intención (ADR-0009, ADR-0012) |
| **Estadísticas semanales** | Agregaciones cacheadas: la cabecera `X-Cache` se muestra discretamente (ADR-0006, ADR-0014) |
| **Récords y progreso** | `DISTINCT ON` y progreso por ejercicio, pintados con `fl_chart` (ADR-0010, ADR-0020) |

Ese es el límite. Con estas cuatro pantallas, cualquier persona puede recorrer el flujo completo (registrarse, entrenar, ver progreso) y cada pieza importante del backend queda a la vista. Añadir más, como editar el perfil u objetivos, sería trabajo de UI sin nada nuevo que enseñar sobre la API.

## Consecuencias

- El botón de guardar entreno genera una `Idempotency-Key` al abrir el formulario y la reutiliza si el usuario pulsa dos veces o la red falla. Es el mismo comportamiento que se espera de la app móvil.
- La edición y el borrado de entrenos quedan fuera de la UI. La API los soporta y están cubiertos por los tests del backend.
