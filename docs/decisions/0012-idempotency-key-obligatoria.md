# ADR-0012 — `Idempotency-Key` obligatoria en la creación de entrenos

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Amplía:** ADR-0002

## Contexto

El ADR-0002 define *cómo* se garantiza la idempotencia: lock `SET NX` en Redis, respuesta cacheada y restricción `UNIQUE (user_id, idempotency_key)` en PostgreSQL. Falta decidir **si la cabecera es obligatoria**. Si es opcional, la garantía de no duplicar depende de que cada cliente recuerde enviarla.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Obligatoria** (`400` si falta) | Garantía en el servidor, independiente de la disciplina del cliente. Contrato explícito. | Los clientes simples (curl, pruebas manuales) deben generar un UUID. |
| Opcional (modelo Stripe) | Retrocompatible y cómoda. | Un cliente que la olvide puede duplicar entrenos. |
| Opcional + deduplicación por hash del cuerpo | Protege también sin cabecera. | Rechaza dos entrenos legítimamente idénticos. Lógica implícita. |

## Decisión

En `POST /api/workouts/`, la cabecera **`Idempotency-Key` es obligatoria** y debe ser un **UUID**:

| Situación | Respuesta |
|---|---|
| Falta la cabecera o no es un UUID | `400 Bad Request` |
| Primera petición con esa clave | Se procesa → `201 Created` |
| La misma clave mientras la primera sigue en curso | `409 Conflict` + `Retry-After` |
| La misma clave y el mismo cuerpo, ya completada | Se devuelve la respuesta original (`201`) con la cabecera `Idempotent-Replayed: true`, sin volver a ejecutar |
| La misma clave con un cuerpo distinto | `422 Unprocessable Entity` (es un error del cliente, no un reintento) |

Justificación técnica:

- **La invariante "una intención = un entreno" se aplica en el servidor**, que es el único punto común a todos los clientes. Si la cabecera fuera opcional, la API no podría garantizarla.
- **Escala con el número de clientes y entornos.** Los clientes Flutter, el lab de carga y cualquier integración futura cumplen el mismo contrato sin acuerdos implícitos.
- **El ámbito de la clave es `(usuario, clave)`.** Dos usuarios que generen la misma clave por casualidad no colisionan, y nadie puede sondear las claves de otro.
- **La huella del cuerpo** (SHA-256 del JSON canónico) distingue un reintento legítimo de una reutilización errónea de la clave.

## Consecuencias

- Los clientes generan un UUID v4 **por intención de crear**, no por petición HTTP, y lo reutilizan en todos los reintentos de esa intención.
- La edición (`PUT`/`PATCH`) y el borrado ya son idempotentes por semántica HTTP y no requieren la cabecera.
- Solo se cachean las respuestas `2xx`. Un `400` de validación no consume la clave: el cliente puede corregir y reintentar con la misma.
