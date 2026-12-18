# ADR-0015 — Los clientes Flutter se compilan en Docker en varias etapas

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-web`, `workout-lab`

## Contexto

Los dos clientes son Flutter Web (ADR-0003), y el equipo de desarrollo no tiene el SDK de Flutter instalado. Eso no es un caso raro, es el caso normal para casi cualquiera que clone el repositorio para revisarlo: un reviewer de backend no tiene por qué tener Flutter, y aun así debería poder levantar el sistema completo en un par de minutos.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Docker en varias etapas** | Nadie necesita instalar Flutter. Build reproducible con la versión fijada. Mismo flujo que el backend. | Sin *hot reload*: cada cambio exige reconstruir la imagen (1-2 min). |
| SDK de Flutter local | *Hot reload* y la iteración más rápida. | Cada persona que clone el repo tiene que instalar y versionar el SDK. |
| Ambos | Docker para ejecutar y SDK para desarrollar. | Dos caminos que mantener y documentar. |

## Decisión

Cada cliente tiene un `Dockerfile` en dos etapas:

1. **build:** parte de una imagen oficial de Flutter con la versión fijada y ejecuta `flutter build web --release`.
2. **runtime:** copia solo los estáticos resultantes a `nginx:alpine`. La imagen final no lleva ni el SDK ni Dart, solo HTML, JS y assets, y pesa unas decenas de MB en lugar de varios GB.

La idea de fondo es la misma que en el backend: **`docker compose up` debe bastar para ver el sistema funcionando**, en el portátil de un reviewer, en CI o en un servidor. Fijar la versión de Flutter en la imagen elimina además la clásica conversación de "en mi máquina compila", porque todos compilan con exactamente el mismo toolchain.

Renunciamos al *hot reload*, y lo asumimos conscientemente. Estos clientes existen para visualizar y estresar la API, no son el producto. Optimizar el ciclo de desarrollo de una UI que se toca poco no compensa obligar a cada persona a instalar un SDK. Si más adelante hubiera que iterar mucho en la UI, añadir el SDK local como camino opcional no rompe nada de lo que hay.

## Consecuencias

- La caché de capas de Docker separa la descarga de dependencias (`pubspec.yaml`/`pubspec.lock`) del código, así que solo se descargan otra vez cuando cambian las dependencias.
- La misma imagen sirve para local y para despliegue. Lo que cambia entre entornos es la configuración de nginx (ADR-0017), no el build.
