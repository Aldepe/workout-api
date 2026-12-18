# ADR-0011 — Decimales serializados como texto en toda la API

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado

## Contexto

Los pesos (`weight_kg`) y los volúmenes (`volume_kg`) se almacenan como `NUMERIC` en PostgreSQL y se manejan como `Decimal` en Python. El CRUD de entrenos los devolvía como texto (`"100.00"`), porque es lo que hace por defecto `DecimalField` de DRF con `COERCE_DECIMAL_TO_STRING`. Los endpoints de estadísticas, en cambio, devolvían `Decimal` sin serializer y el encoder JSON los convertía a `float` (`100.0`). Un mismo concepto tenía dos representaciones en el contrato.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Texto en toda la API** | Precisión exacta de extremo a extremo. Es el comportamiento por defecto de DRF. | El cliente debe convertir el texto a número. |
| Número en toda la API | Cómodo para clientes y gráficas. | IEEE-754 no representa con exactitud valores como `0.1`. Los errores se acumulan en sumas de volumen. |
| Enteros en gramos | Sin decimales, como las APIs de pagos con céntimos. | Cambia el modelo y el contrato. Menos legible. |

## Decisión

Todos los decimales se serializan como **texto con escala fija** (`"100.00"`). Los endpoints de estadísticas pasan a tener **serializers de salida explícitos** con `DecimalField`, en lugar de devolver diccionarios en bruto.

Justificación técnica:

- **Sin pérdida de precisión en ningún tramo.** `NUMERIC` → `Decimal` → texto. El redondeo binario solo puede aparecer en el cliente, si este decide convertir a `double`, y no se propaga a otros consumidores.
- **Contrato explícito y verificable.** Los serializers de salida documentan el esquema de cada endpoint y fallan en los tests si cambia un tipo. Un `dict` en bruto puede cambiar sin que nadie lo note.
- **Valores que se pueden cachear con seguridad.** Al cachear la salida ya serializada (ADR-0014), lo que vive en Redis son tipos JSON primitivos. No dependemos de cómo serializa el backend de caché un `Decimal`.
- **Mismo comportamiento en todos los entornos y clientes.** Flutter (`workout-web`, `workout-lab`) y cualquier cliente futuro reciben el mismo formato.

## Consecuencias

- Los clientes convierten con `Decimal.parse` (paquete `decimal` de Dart) o `double.parse` si solo van a mostrar el valor.
- Si el día de mañana un consumidor necesitara números, se puede añadir negociando el formato con un parámetro o un nuevo tipo de contenido, sin romper el actual.
