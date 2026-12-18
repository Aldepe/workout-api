# Troubleshooting

Problemas encontrados durante el desarrollo, con su causa, las opciones evaluadas y la solución elegida.

---

## 1. La API no arranca: `Bind for 0.0.0.0:8000 failed: port is already allocated`

- **Fecha:** 2026-12-17

**Síntoma.** Con `docker compose up`, PostgreSQL, Redis y el worker de Celery arrancan correctamente, pero el contenedor `api` falla al publicar el puerto. Las peticiones a `http://localhost:8000/health/` las responde **otro servicio** con un `404`.

**Causa.** El puerto 8000 del host ya estaba publicado por otro proyecto Docker local. Docker solo permite publicar un puerto del host para un contenedor a la vez.

**Diagnóstico.**

```bash
docker ps --format "table {{.Names}}\t{{.Ports}}"   # qué contenedor publica el 8000
```

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Parar el proyecto que ocupa el puerto** | Sin cambios en el repo. Se mantiene el puerto estándar de Django. | Solución local: hay que repetirla si vuelve a darse el conflicto. |
| Puerto configurable (`${API_PORT:-8000}`) | Cualquiera puede cambiarlo desde `.env`. | Añade configuración para un caso puntual del entorno local. |
| Fijar otro puerto (8001) | Inmediato. | Solo traslada el conflicto a otro puerto. |

**Solución elegida.** Detener el proyecto que ocupaba el puerto (`docker compose -p <proyecto> stop`). El conflicto era del entorno local y no del proyecto, así que se resuelve sin añadir configuración al repositorio.

---

## 2. El primer push falla: `Could not read from remote repository`

- **Fecha:** 2026-12-17

**Síntoma.** `gh repo create --push` crea el repositorio en GitHub, pero el push posterior falla con `Could not read from remote repository`.

**Causa.** Git estaba configurado para usar SSH y `github.com` no figuraba en `~/.ssh/known_hosts`. En modo no interactivo, SSH rechaza conectarse a un host cuya clave no conoce. La autenticación del usuario no era el problema.

**Diagnóstico.**

```bash
ssh -T git@github.com                         # ¿autentica la clave del usuario?
ssh-keygen -lF github.com -f ~/.ssh/known_hosts  # huella de la clave de host guardada
```

La huella guardada (`SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU`) se contrastó con la [huella oficial publicada por GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) antes de confiar en ella.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Reintentar por SSH con la clave verificada** | Mantiene el protocolo configurado para todos los repositorios. | — |
| Cambiar el remote a HTTPS | No depende de `known_hosts`. | Rompe la coherencia con el protocolo elegido. |
| Borrar la clave y verificarla a mano | Control total. | Más pasos para llegar al mismo resultado ya verificado. |

**Solución elegida.** Reintentar el push por SSH, una vez verificada la clave de host contra la huella oficial de GitHub.

---

## 3. Récords personales: `FieldError: Cannot resolve keyword 'key' into field`

- **Fecha:** 2026-12-18

**Síntoma.** De 23 tests pasan 22. Falla `GET /api/stats/records/`.

**Causa.** La consulta agrupa por el nombre del ejercicio en minúsculas, mediante una anotación `key`, y se queda con la primera fila de cada grupo usando `DISTINCT ON`. El `.values()` final no incluía `key`, y Django la descartaba antes de construir la cláusula `DISTINCT ON`.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Incluir `key` en `.values()`** | Corrige la causa con el mínimo cambio. Mantiene una sola consulta con `DISTINCT ON`. | Ligado a PostgreSQL, como el resto del stack. |
| Subconsulta con `OuterRef` | SQL portable. | Más compleja y más lenta con muchos ejercicios. |
| Calcularlo en Python | Fácil de leer. | Contradice el ADR-0010 y el coste crece con el historial. |

**Solución elegida.** Incluir `key` en `.values()`, con un comentario en el código que explica por qué debe estar ahí.

---

## 4. `InconsistentMigrationHistory` al pasar a un modelo de usuario propio

- **Fecha:** 2026-12-18

**Síntoma.** `migrate` falla con `Migration admin.0001_initial is applied before its dependency users.0001_initial`.

**Causa.** La base de datos se creó con el `User` por defecto de Django (`auth_user`). Al fijar `AUTH_USER_MODEL = "users.User"` (ADR-0007), las migraciones ya aplicadas (`admin`, `token_blacklist`) pasan a depender de una migración de `users` que nunca se aplicó.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| Recrear la BD local | Estándar en desarrollo, rápido. | Solo vale cuando no hay datos que conservar. No ejercita el procedimiento real. |
| **Migración manual del historial** | Es el procedimiento que exigiría producción. Queda probado y documentado. | Más trabajo y más delicado. |
| Usar una BD nueva | No borra nada. | Deja restos y hace divergir `.env` y `.env.example`. |

**Solución elegida.** Migración manual, siguiendo el procedimiento que se aplicaría en producción. Se hace en dos migraciones para que la tabla existente nunca se pierda:

1. **`users.0001_mirror_auth_user`.** Un `User` propio que replica exactamente `auth.User` y apunta a su tabla (`db_table = "auth_user"`). En una BD nueva crea esa tabla. En una BD existente **se marca como aplicada sin ejecutarse**, porque la tabla ya existe con ese esquema.
2. **`users.0002_email_login_and_own_table`.** Evoluciona el modelo a su forma final: elimina `username`, hace `email` único y renombra la tabla a `users_user`. Django renombra también las tablas M2M de grupos y permisos, y PostgreSQL mantiene las claves foráneas que apuntan a la tabla.

**Runbook para una base de datos existente**, en una sola transacción, antes de desplegar el código nuevo:

```sql
BEGIN;
INSERT INTO django_migrations (app, name, applied)
VALUES ('users', '0001_mirror_auth_user', now());
UPDATE django_content_type SET app_label = 'users'
WHERE app_label = 'auth' AND model = 'user';
COMMIT;
```

Después, `python manage.py migrate` aplica `0002` y el resto con normalidad.

> **En producción, con usuarios reales**, haría falta un paso de datos antes de `0002`: rellenar los emails vacíos y resolver los duplicados (sin distinguir mayúsculas). Si no, la restricción `UNIQUE` sobre `email` fallaría. Aquí la tabla estaba vacía y no fue necesario.

**Verificación.** La BD local migró sin perder tablas (`users_user`, `users_user_groups`, `users_user_user_permissions`). La suite de tests, que crea una BD nueva desde cero, confirma que el camino limpio también funciona.

---

## 5. `InsecureKeyLengthWarning`: clave de firma de JWT demasiado corta

- **Fecha:** 2026-12-18

**Síntoma.** Los tests de autenticación avisan de que la clave HMAC mide 22 bytes, por debajo de los 32 recomendados para HS256 (RFC 7518 §3.2).

**Causa.** SimpleJWT firma con `DJANGO_SECRET_KEY`, y la clave de ejemplo de `.env.example` era corta.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Clave larga + validación al arrancar** | Corrige la causa e impide desplegar con una clave débil (*fail fast*). | Unas líneas más en `settings`. |
| Solo alargar la clave de ejemplo | Cambio mínimo. | Nada impide desplegar con una clave corta o la de ejemplo. |
| Clave JWT separada | Permite rotar los JWT de forma independiente. | Otra variable más. Por sí sola no resuelve la longitud. |

**Solución elegida.** Una clave de ejemplo de más de 50 caracteres con el prefijo `dev-only`. Con `DEBUG=false`, la aplicación **se niega a arrancar** (`ImproperlyConfigured`) si la clave mide menos de 50 caracteres o es la de ejemplo.

---

## 6. `UserWarning: No directory at: /app/staticfiles/`

- **Fecha:** 2026-12-18

**Síntoma.** El aviso aparece al ejecutar los tests con el código montado como volumen.

**Causa.** Los estáticos se generan dentro de la imagen con `collectstatic`, pero el volumen montado en `/app` oculta esa carpeta. No afecta a producción.

**Opciones evaluadas.** Filtrar el aviso en pytest (lo oculta en vez de resolverlo), **crear `STATIC_ROOT` si no existe** (elimina la causa) o dejarlo (ruido que puede esconder avisos importantes).

**Solución elegida.** `settings` crea `STATIC_ROOT` si no existe.

---

## 7. El build de Docker falla tras añadir la validación de la clave

- **Fecha:** 2026-12-18

**Síntoma.** `docker compose build` falla en el paso de `collectstatic` con `ImproperlyConfigured`.

**Causa.** Es una consecuencia directa del problema 5. El Dockerfile ejecutaba `collectstatic` con la clave provisional `build-only` (10 caracteres) y `DEBUG` desactivado, y la nueva validación lo detenía. Funcionaba tal y como se diseñó.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Clave aleatoria en el build** | La validación queda intacta en todos los entornos. La imagen no contiene ninguna clave fija. | Una línea de Dockerfile menos legible. |
| `DEBUG=true` solo en el build | Cambio mínimo. | Mete un flag de depuración en el build de producción. |
| Excepción para `collectstatic` en `settings` | El Dockerfile no cambia. | Casos especiales según `sys.argv`: frágil y sorprendente. |

**Solución elegida.** El paso de `collectstatic` genera una clave aleatoria de un solo uso con `secrets.token_urlsafe(64)`.

---

## 8. El throttle de DRF desborda el límite bajo concurrencia (y el ADR-0006 lo describía mal)

- **Fecha:** 2026-12-18

**Síntoma.** Detectado al revisar el código fuente de `rest_framework.throttling` antes de implementar el rate limiting, no en producción.

**Causa.** `SimpleRateThrottle` guarda en caché la lista de marcas de tiempo de cada cliente (una ventana deslizante, no fija como afirmaba el ADR-0006) y la actualiza así:

```python
self.history = self.cache.get(self.key, [])   # GET
...                                            # ¿len(history) < límite?
self.cache.set(self.key, self.history, ...)    # SET
```

Entre el `GET` y el `SET` no hay atomicidad. *N* peticiones simultáneas leen el mismo historial, todas ven hueco y todas pasan. El límite se desborda justo ante una ráfaga concurrente, que es el escenario que debe frenar.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Corregir el ADR + throttle atómico** | Límite exacto bajo concurrencia. O(1) por cliente. | Unas 30 líneas propias más sus tests. La ventana fija admite ráfagas en el borde. |
| Corregir el ADR y aceptarlo | Cero código propio. | El límite es aproximado en el escenario clave del lab. |
| Corregir el ADR y medirlo en el lab | Convierte la limitación en un hallazgo medido. | Demuestra un defecto en lugar de una protección. |

**Solución elegida.** Throttle propio de ventana fija con `ADD` (SET NX EX) + `INCR` atómico en Redis, que conserva la interfaz de DRF ([ADR-0013](decisions/0013-limites-configurables-y-throttle-atomico.md)). El ADR-0006 conserva su texto original con una fe de erratas.

**Verificación.** `test_limit_is_exact_under_concurrent_burst`: 40 peticiones desde 20 hilos con un límite de 5 → exactamente 5 `200` y 35 `429`.

---

## 9. El límite de login se puede saltar falsificando `X-Forwarded-For`

- **Fecha:** 2026-12-18

**Síntoma.** Detectado en la misma revisión del código de DRF.

**Causa.** Con `NUM_PROXIES = None` (el valor por defecto), `get_ident()` devuelve la cabecera `X-Forwarded-For` completa si existe. Esa cabecera la escribe el cliente. Basta con enviar un valor distinto en cada petición para que cada intento de login cuente como un cliente nuevo: la fuerza bruta de contraseñas queda sin límite.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **`NUM_PROXIES` por entorno** | Mecanismo nativo de DRF. Correcto en local y tras un balanceador. | Hay que configurarlo bien al desplegar. |
| Ignorar siempre `X-Forwarded-For` | No se puede falsificar. | Tras un balanceador, todos los clientes comparten una IP y se bloquean entre ellos. |
| Limitar también por email | Frena la fuerza bruta aunque se falsifique la IP. | Permite bloquear la cuenta de otro a propósito. No arregla la causa. |

**Solución elegida.** `TRUSTED_PROXY_COUNT` (por defecto `0`) alimenta `NUM_PROXIES`. Con `0` se usa la IP de la conexión TCP. Con `N` se toma el salto que añadió nuestro propio proxy, y lo que el cliente escriba a su izquierda se descarta.

**Verificación.** `test_login_is_limited_per_ip_and_spoofed_forwarded_for_is_ignored`: 5 intentos con 5 `X-Forwarded-For` distintos y un límite de 3 → `401, 401, 401, 429, 429`.

---

## 10. `ruff format --check` falla por un bloque de código dentro de la documentación

- **Fecha:** 2026-12-18

**Síntoma.** Con los tests y el linter en verde, `ruff format --check .` informa de que `docs/troubleshooting.md` se reformatearía.

**Causa.** Ruff también formatea los bloques de código Python incrustados en Markdown. El fragmento del problema #8 tiene los comentarios alineados a mano para que se lea mejor.

**Opciones evaluadas.** **Excluir `docs/` de ruff** (ruff se ocupa solo del código), dejar que ruff reformatee el fragmento (pierde la alineación pensada para leerse) o marcar el bloque como texto (pierde el resaltado y el problema reaparece con el siguiente bloque).

**Solución elegida.** `docs` añadido a `extend-exclude` en `pyproject.toml`.

---

## 11. `workout-web` muestra estadísticas desactualizadas tras crear un entreno

- **Fecha:** 2026-12-18
- **Repositorio:** `workout-web`

**Síntoma.** Tras crear un entreno de press banca a 85 kg, el historial lo muestra, pero Estadísticas sigue con 2 entrenos y Récords con 80 kg. La API, consultada en ese mismo momento, devuelve 3 entrenos y 6950 kg (`X-Cache: HIT`, porque Celery ya había recalentado la caché).

**Causa.** No es la caché de la API. Las tres pantallas viven en un `IndexedStack`, así que se construyen al iniciar sesión y no se destruyen al cambiar de pestaña. Sus `FutureProvider` siguen vivos con la primera respuesta y nada les avisa de que los datos han cambiado.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Invalidar al guardar** | Solo pide datos cuando algo cambia. Es el mismo modelo que el backend: invalidación explícita en la escritura. | Un cambio hecho desde otro dispositivo no se ve hasta pulsar recargar. |
| Recargar al cambiar de pestaña | Siempre fresco, también con cambios de otros dispositivos. | Una petición por cada cambio de pestaña aunque no haya cambios, que además consume cuota del rate limit. |
| Las dos | Lo más fresco posible. | La invalidación sobra si ya se recarga en cada visita. |

**Solución elegida.** Tras un `201`, el formulario invalida `weeklyStatsProvider`, `recordsProvider` y `progressProvider`. Se vuelven a pedir en ese momento y, gracias al calentamiento de Celery (ADR-0014), suelen llegar como `HIT`. El botón de recargar de cada pantalla cubre los cambios hechos desde otro dispositivo. Por sí sola no bastó con pestañas ocultas: ver el #12.

---

## 12. La invalidación del #11 no llega a las pestañas ocultas

- **Fecha:** 2026-12-18
- **Repositorio:** `workout-web`

**Síntoma.** Con la solución del #11 aplicada, se guarda un entreno a 90 kg. En la red se ve que el cliente vuelve a pedir semanas y récords, y la respuesta ya trae 90 kg. Aun así, la pestaña de Récords sigue mostrando 85 kg, y el gráfico de progreso ni siquiera repite su petición.

**Causa.** Desde Riverpod 3, un `Consumer` pausa sus suscripciones cuando su widget deja de verse, y lo detecta con `TickerMode`. `IndexedStack` desactiva `TickerMode` en las pestañas ocultas, así que sus providers están pausados, y un provider pausado no programa su recarga al invalidarse (`riverpod-3.5.0/lib/src/core/element.dart:881`). Es una optimización del framework que choca con mantener pantallas ocultas vivas.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Montar solo la pestaña visible** | Sin pausas no hay ambigüedad. Al volver a una pestaña se ven los datos que ya había, y solo se piden de nuevo si se invalidaron. Mantiene la decisión del #11. | El historial vuelve arriba al cambiar de pestaña. Los datos sobreviven al widget, así que hay que descartarlos al cambiar de usuario. |
| Contador de revisión del que dependen los providers | Idiomático en Riverpod 3 y respeta la pausa. | Depende de la misma recarga al reanudar que acababa de fallar con `invalidate`. |
| `Stack` con `Offstage` en lugar de `IndexedStack` | El cambio más pequeño. Conserva el scroll. | Rodea una optimización del framework: las pantallas ocultas siguen escuchando y animando. |

**Solución elegida.** El shell monta solo la pestaña visible. Los providers de estadísticas dejan de ser `autoDispose`, y así conservan los datos entre visitas. Tanto ellos como el historial observan `currentUserProvider` (el email de la sesión), de modo que un logout o un cambio de cuenta los descarta y el siguiente usuario nunca ve datos ajenos.

**Verificación.** Al cargar, solo se pide `/api/workouts/`. Con Récords mostrando 4 puntos de progreso, se guarda un entreno a 95 kg: justo después se piden `stats/records/` y `stats/progress/`, y al abrir la pestaña aparecen 5 puntos. Estadísticas, que no se visitó, no hace ninguna petición.

---

## 13. El navegador sigue ejecutando una build antigua de `workout-web`

- **Fecha:** 2026-12-18
- **Repositorio:** `workout-web`

**Síntoma.** Tras reconstruir la imagen y recargar la página, el comportamiento es el de la build anterior. El navegador tiene `main.dart.js` con `Last-Modified` 02:04, el servidor sirve el de 02:55, y `performance.getEntriesByType('resource')` muestra `transferSize: 0` (servido desde caché, sin preguntar al servidor).

**Causa.** La plantilla de nginx daba `Cache-Control: public, max-age=604800` a todo `.js`, suponiendo que los ficheros llevaban hash en el nombre. Flutter Web no lo hace: `main.dart.js`, `flutter_bootstrap.js` y los assets mantienen el mismo nombre en cada build. Con esa cabecera, el navegador usa su copia durante 7 días sin revalidar, y un despliegue no llega a los usuarios hasta que caduca. Mezclar un `index.html` nuevo con un `main.dart.js` viejo puede romper la app.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Revalidar siempre (`no-cache` + `ETag`)** | Un despliegue llega en la siguiente recarga. Si nada cambió, la revalidación es un `304` sin cuerpo. Un CDN delante respeta las mismas cabeceras. | Una petición de ida y vuelta por fichero en cada carga. |
| Caché corta (`max-age=300`) | Casi ninguna petición en recargas seguidas. | Durante 5 minutos puede mezclarse un `index.html` nuevo con un `main.dart.js` viejo. |
| Renombrar con hash en el Dockerfile | Lo óptimo: ficheros `immutable` cacheados un año. | Flutter no lo soporta de forma nativa. Es un script propio que puede romperse con cada versión. |

**Solución elegida.** `location /` sirve todo con `Cache-Control: no-cache` y `ETag`. Las rutas `/api/` y `/health/` no se tocan: sus cabeceras las decide la API.

**Verificación.** `curl -I /main.dart.js` → `Cache-Control: no-cache` y `ETag`. Con `If-None-Match` → `304`, 0 bytes. Un navegador que ya tenía la cabecera de 7 días conserva su copia hasta que caduque; aquí se forzó con `fetch(url, {cache: "reload"})`. No afecta a nadie más porque esa configuración nunca se publicó.

---

## 14. La etiqueta flotante corta el borde de los campos con relleno

- **Fecha:** 2026-12-18
- **Repositorio:** `workout-web`, `workout-lab` (tema compartido del ADR-0023)

**Síntoma.** Al enfocar un campo con etiqueta (por ejemplo «Notas»), la etiqueta sube y abre un hueco en el borde azul. Sobre un fondo relleno, el corte se ve como un defecto.

**Causa.** El primer tema usaba `OutlineInputBorder`, que está pensado para campos sin relleno: coloca la etiqueta flotante sobre la línea del borde y recorta el contorno para dejarle sitio. Con `filled: true` el recorte deja a la vista el fondo de la página.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Estilo «relleno» de M3 (`UnderlineInputBorder` redondeado)** | Es el patrón de Material 3 para campos con relleno: la etiqueta flota dentro del campo. Un cambio en el tema, cero en las pantallas. | Al enfocar se ve un subrayado de acento en lugar de un contorno completo. |
| Sin etiqueta flotante (`FloatingLabelBehavior.never`) | El contorno se mantiene entero. | La etiqueta desaparece al escribir: en «Duración (min)» no se sabe qué número es. |
| Etiquetas encima del campo, fuera del `InputDecoration` | Control total del aspecto. | Hay que tocar todos los formularios de los dos clientes. |

**Solución aplicada.** Estilo «relleno» de M3 en `theme.dart` (en los dos repos). Las celdas de la tabla de ejercicios, que no tienen etiqueta, conservan su contorno y un foco azul completo.

**Verificación.** Al enfocar «Notas» y «Duración (min)», la etiqueta queda dentro del campo y el borde no se corta. Las celdas `SERIES / REPES / KG` muestran el contorno azul al enfocarse.

---

## 15. La etiqueta superior del eje Y se solapa en las gráficas de barras

- **Fecha:** 2026-12-18
- **Repositorio:** `workout-web` (volumen semanal), `workout-lab` (caché)

**Síntoma.** Arriba del eje Y aparecen dos etiquetas encimadas: «22K» sobre «20K» en el volumen semanal, «80.2» sobre «80» en la latencia del lab.

**Causa.** Las dos gráficas fijan `maxY` con margen (`máximo × 1,2`) para que la barra más alta no toque el borde. `fl_chart` siempre dibuja la etiqueta de `maxY` aunque no caiga en la rejilla, y queda a pocos píxeles de la última línea. El fallo ya estaba antes del rediseño, pero con la nueva tipografía se nota más.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Ocultar la etiqueta de `maxY` si no cae en la rejilla** | Unas líneas en `getTitlesWidget`; el margen superior se mantiene. | La parte alta del eje queda sin número (es solo margen). |
| Redondear `maxY` al siguiente múltiplo del intervalo | Todas las etiquetas caen en la rejilla. | Hay que calcular el intervalo a mano, y el margen varía mucho según los datos. |
| Quitar el margen (`maxY = máximo`) | Sin código extra. | La barra más alta toca el borde y su tooltip queda cortado. |

**Solución aplicada.** Ocultar la etiqueta de `maxY` cuando no es múltiplo del intervalo aplicado (`meta.appliedInterval`), en las dos gráficas.

**Verificación.** El eje del volumen semanal termina en «20K» y el de la latencia del lab en un múltiplo de 10 («90» en una ejecución con un MISS de 76 ms), sin solapes.
