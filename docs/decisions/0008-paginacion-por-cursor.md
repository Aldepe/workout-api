# ADR-0008 — Paginación por cursor

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado

## Contexto

El historial de entrenos es el listado principal de la app. Hoy un usuario tiene pocos entrenos, pero un usuario constante acumula cientos en pocos años, y el cliente móvil lo consume como **scroll infinito**.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Cursor** | Coste constante sin importar la profundidad. Estable si se insertan registros mientras se pagina. | No permite saltar a la página N ni devolver un total. |
| Número de página | Simple y da el total. | `OFFSET` se degrada con el volumen. Un `COUNT(*)` por petición. Duplica o salta elementos si hay inserciones. |
| Limit / offset | Flexible. | Mismos problemas que la paginación por número de página. |

## Decisión

Se usa **`CursorPagination`** de DRF, ordenada por `(-performed_at, -id)` y apoyada en un índice compuesto `(user, -performed_at)`.

El criterio aplicado es **diseñar pensando en el crecimiento cuando hacerlo es barato**. DRF ya ofrece la paginación por cursor, así que elegir la opción escalable no cuesta más horas de desarrollo ni recursos. Dejar la opción simple ahora solo aplazaría una migración del contrato de la API, que es justo lo más caro de cambiar cuando hay clientes móviles en producción con versiones antiguas.

## Consecuencias

- Las respuestas devuelven `next` y `previous` como URLs opacas en lugar de números de página.
- El cliente no puede mostrar "página 3 de 10". Para el caso de uso real, el scroll infinito, no es necesario.
- Añadir `-id` al orden garantiza que sea estable aunque dos entrenos compartan la misma `performed_at`.
