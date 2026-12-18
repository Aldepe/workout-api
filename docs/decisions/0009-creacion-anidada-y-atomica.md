# ADR-0009 — Creación de entrenos anidada y atómica

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado

## Contexto

Un entreno solo tiene sentido completo, con todos sus ejercicios. El cliente es una app móvil con una red potencialmente inestable, y la API garantiza la idempotencia por operación (ADR-0002).

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Anidado y atómico** (`POST /workouts` con los ejercicios dentro) | Una petición equivale a una operación y a una `Idempotency-Key`. Nunca quedan entrenos a medias. Menos viajes desde el móvil. | Un serializer anidado algo más complejo. |
| Endpoints separados por ejercicio | Serializers simples. | N+1 peticiones. Entrenos incompletos si una falla. Idempotencia por cada llamada. |
| Ambos | Máxima flexibilidad. | Más superficie que mantener y testear. |

## Decisión

Un entreno y sus ejercicios se crean y se actualizan en **una sola petición, dentro de una transacción** (`transaction.atomic`). Si cualquier ejercicio no es válido, no se guarda nada.

Esta decisión **encaja con la de idempotencia** (ADR-0002): la unidad de negocio (el entreno), la unidad de transacción y la unidad de idempotencia son la misma. Así un reintento se razona de forma trivial: o se aplicó la operación entera o no se aplicó nada.

## Consecuencias

- Los ejercicios se insertan con `bulk_create`, en una consulta fija sin importar cuántos sean.
- En la actualización (`PUT` o `PATCH` con `exercises`), la lista de ejercicios **se reemplaza entera**, lo que mantiene la semántica simple y predecible.
- Si en el futuro hiciera falta editar ejercicios sueltos, se pueden añadir endpoints específicos sin romper el contrato actual.
