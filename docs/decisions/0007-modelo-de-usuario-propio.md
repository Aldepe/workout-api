# ADR-0007 — Modelo de usuario propio basado en `AbstractUser`, con login por email

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado

## Contexto

Todo en la API se personaliza por usuario: los datos, los tokens JWT (ADR-0005), el rate limiting y la caché (ADR-0006). Django ofrece un `User` por defecto, pero el modelo de usuario es de las pocas piezas que **casi no se pueden cambiar una vez hay migraciones aplicadas**. Las claves foráneas de todas las tablas apuntan a él.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **Modelo propio con `AbstractUser`** | Es lo que recomienda la documentación de Django al empezar un proyecto. Permite añadir campos sin tablas extra. | Unas líneas más de configuración al inicio. |
| `User` de Django + `Profile` 1:1 | Cero configuración. | Un JOIN más en cada lectura de perfil. Login por nombre de usuario. Migración muy costosa si luego hay que cambiarlo. |
| `AbstractBaseUser` desde cero | Control total. | Hay que reimplementar permisos, manager y admin. |

## Decisión

Se usa un **modelo propio que hereda de `AbstractUser`**, cuyo identificador de login es el **email** y que no tiene campo de nombre de usuario. Con este modelo:

- **Se reutiliza lo que el framework ya resuelve**: contraseñas, permisos, admin y compatibilidad con SimpleJWT.
- **Se deja la puerta abierta al futuro a coste cero.** Añadir campos como el objetivo o el peso corporal será una migración trivial, en lugar de una cirugía sobre todas las claves foráneas.

## Consecuencias

- `AUTH_USER_MODEL = "users.User"` queda fijado desde la primera migración del proyecto.
- El email es único y se normaliza a minúsculas para evitar cuentas duplicadas por mayúsculas.
- La relevancia de esta decisión se comprobó durante el propio desarrollo. La base de datos local ya tenía migraciones con el `User` por defecto, y el cambio exigió una migración manual del historial en dos pasos, con un runbook para bases de datos existentes (ver [troubleshooting #4](../troubleshooting.md#4-inconsistentmigrationhistory-al-pasar-a-un-modelo-de-usuario-propio)). Hacerlo desde el inicio evita ese coste.
