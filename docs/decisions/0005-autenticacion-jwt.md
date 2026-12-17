# ADR-0005 — Autenticación con JWT (SimpleJWT)

- **Estado:** Aceptada
- **Fecha:** 2026-12-17
- **Decisor:** Álvaro Delgado

## Contexto

El foco de este proyecto está en la **integridad de los datos bajo concurrencia**: evitar duplicados, absorber ráfagas de peticiones y reintentar de forma segura. La autenticación no es el problema central, pero no puede faltar. La API y sus clientes son **públicos**, así que dejarla abierta expondría los datos y la infraestructura a cualquiera. Además, el rate limiting y la caché por usuario necesitan una identidad fiable.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **JWT (SimpleJWT)** | Habitual en apps móviles. No consulta la BD en cada petición. Escala horizontalmente. | Revocar antes de la expiración es más complejo. Una dependencia más. |
| Token de DRF | Nativo, sin dependencias, revocación trivial. | Una consulta a BD por petición. Sin expiración por defecto. |
| Sin autenticación | Lo más simple. | Inaceptable en una API pública. Anula el rate limiting por usuario. |

## Decisión

Se adopta **JWT con `djangorestframework-simplejwt`** como **punto medio** entre robustez y coste de implementación:

- **Token de acceso de corta duración**, unos 15 minutos, que se valida sin acceder a la BD.
- **Token de renovación con rotación y lista negra**, para invalidar sesiones al cerrar sesión o ante un compromiso.
- Encaja con el tipo de cliente del equipo, una app Flutter móvil, donde JWT es el estándar de facto.

## Alternativas mejores descartadas por alcance

Existen opciones más completas: un proveedor de identidad dedicado con OAuth2/OIDC, login social (Sign in with Apple o Google) o tokens ligados al dispositivo. Se descartan conscientemente porque **no aportan a lo que este proyecto quiere demostrar**, y el tiempo se invierte en concurrencia, idempotencia y rendimiento. Son el siguiente paso natural si la API pasa a producción real.

## Consecuencias

- Todas las rutas, salvo el registro y la obtención de tokens, requieren autenticación.
- La identidad del token es la clave del throttling y de la caché por usuario (ADR-0006).
- Los clientes (`workout-web`, `workout-lab`) deben gestionar la renovación transparente del token.
