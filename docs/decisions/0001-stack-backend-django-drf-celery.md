# ADR-0001 — Stack de backend: Django + DRF, PostgreSQL, Redis y Celery

- **Estado:** Aceptada
- **Fecha:** 2026-12-17
- **Decisor:** Álvaro Delgado

## Contexto

Hay que construir una API de entrenamientos deportivos con usuarios, entrenos y consultas sobre ellos. El backend debe estar preparado para producción: caché, idempotencia, reintentos de tareas fallidas y protección frente a ráfagas de peticiones.

El proyecto tiene un destinatario concreto: un equipo que ya trabaja con **Python, Django/DRF, PostgreSQL, Redis y Celery**. Por eso, además de resolver bien el problema técnico, la elección del stack tiene que reducir al mínimo la fricción para quien lo reciba y vaya a mantenerlo.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Django + DRF** | Stack del equipo. ORM y migraciones maduros. Admin incluido. Throttling y caché integrados. | Más código repetitivo. Síncrono por defecto. |
| FastAPI + SQLAlchemy | Async nativo, alto rendimiento por petición, OpenAPI y tipado con Pydantic. | Fuera del stack del equipo. Migraciones (Alembic), auth y admin hay que montarlos a mano. |
| Django + Django Ninja | Mantiene el ecosistema Django con una API al estilo de FastAPI. | Menos adopción que DRF. No muestra dominio de DRF. |

Para las tareas en segundo plano y los reintentos se compararon **Celery**, RQ/Dramatiq y una arquitectura totalmente síncrona.

## Decisión

Se adopta **Django + Django REST Framework** sobre **PostgreSQL**, con **Redis** como caché y broker y **Celery** para tareas en segundo plano con reintentos y backoff exponencial.

El criterio principal es la **alineación con el stack del equipo receptor**. Una solución técnicamente brillante en una tecnología ajena tiene un coste oculto: curva de aprendizaje, código que nadie más sabe mantener y fricción en cada code review. Trabajar con su stack desde el primer día permite que el valor se aporte en el producto y no en la adaptación.

## Consecuencias y trade-offs asumidos

Esta decisión se toma con los trade-offs a la vista:

- **Rendimiento por petición.** FastAPI, con async nativo, ofrecería más throughput en endpoints de I/O intensivo. Hoy se compensa con caché en Redis, consultas optimizadas (`select_related`, índices) y trabajo diferido a Celery.
- **Complejidad operativa de Celery.** Añade un worker y un broker. Frente a alternativas más ligeras (Dramatiq, arq), Celery aporta madurez, reintentos declarativos y tareas programadas, y es lo que el equipo ya opera.
- **Evolución futura.** Si el proyecto crece y aparecen cuellos de botella propios de un modelo síncrono, como endpoints de streaming, mucha concurrencia de I/O o websockets, conviene evaluar una **migración progresiva**. Puede empezar por vistas async de Django o por extraer a FastAPI solo los servicios críticos, sin reescribir el sistema. Esta ADR se revisará cuando las métricas (p95, throughput) lo justifiquen, no antes.

> Principio aplicado: optimizar primero para el equipo y el producto, y migrar cuando los datos lo pidan.
