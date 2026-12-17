# ADR-0003 — Flutter Web para el frontend y el lab de pruebas de carga

- **Estado:** Aceptada
- **Fecha:** 2026-12-17
- **Decisor:** Álvaro Delgado

## Contexto

El proyecto tiene dos clientes además de la API, cada uno en su propio repositorio:

- **Frontend:** permite ver y usar la API (usuarios y entrenos). No pretende ser un producto completo.
- **Lab:** ejecuta pruebas de carga de los casos más comunes (ráfagas de peticiones, peticiones duplicadas simultáneas, caché) y muestra los resultados de forma muy visual.

El cliente de producción del equipo receptor es una **app Flutter**.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Flutter Web** | Mismo framework que el cliente real del equipo. El código y los patrones son reutilizables en móvil. | Bundle más pesado y build más lento que una SPA web clásica. |
| React + Vite | Estándar web, tooling muy ágil, gran ecosistema de gráficas. | Tecnología ajena al cliente del equipo. |
| HTML + JS vanilla | Sin build, ligerísimo, todo el foco en el backend. | Escala mal y visualmente es más básico. |

## Decisión

Se usa **Flutter Web** para los dos clientes, con el mismo criterio que en ADR-0001: **trabajar con las tecnologías del equipo**.

Así, la integración con la API se valida desde el mismo tipo de cliente que la consumirá en producción. Esto incluye la generación de `Idempotency-Key`, los reintentos con backoff y la gestión de `429` y `409`. Lo que se aprende aquí se traslada directamente a la app móvil.

## Consecuencias y trade-offs asumidos

- Para una herramienta interna como el lab, una SPA en React sería más ligera y rápida de iterar. Se asume ese coste a cambio de la coherencia con el stack.
- **Limitación técnica del lab.** Un navegador limita las conexiones simultáneas por host, unas 6 en HTTP/1.1. El lab no pretende sustituir a herramientas de carga profesionales como Locust o k6. Su objetivo es **demostrar visualmente** cada mecanismo de protección, y para eso esta concurrencia es suficiente.
