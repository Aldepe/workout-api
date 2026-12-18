# ADR-0022 — Diseño de `workout-lab`: usuario efímero, cliente propio, métricas y controles

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-lab`
- **Completa a:** ADR-0018

## Contexto

El ADR-0018 dice *qué* enseña el lab. Este dice *cómo*, y parte de un problema concreto: el throttle va por usuario y con ventana fija de 60 segundos. Si la ráfaga gasta la cuota de lectura y justo después lanzas el escenario de caché, este recibe `429` y no enseña nada. Un lab cuyos resultados dependen del orden en que pulsas los botones no convence a nadie.

Quedaban cuatro preguntas abiertas: con qué usuario se hacen las peticiones, cómo se comparte el código con `workout-web`, qué métricas se muestran y cuánto control tiene quien lo usa.

## Opciones consideradas

**Identidad**

| Opción | A favor | En contra |
|---|---|---|
| **Usuario efímero por ejecución** | Cada ejecución empieza con cuota y BD limpias: resultados reproducibles y comparables. No ensucia datos de nadie. | Se acumulan usuarios en la BD. Registro + login gastan 2 peticiones del límite de autenticación. |
| Efímero por sesión + cuenta atrás | Menos usuarios. Enseña la ventana fija en acción. | Esperas de hasta 60 s. El resultado depende del orden de los escenarios. |
| Cuenta propia | Lo más parecido a un usuario real. | El lab llena esa cuenta de entrenos de prueba. La cuota sigue siendo compartida. |

**Código común con `workout-web`**

| Opción | A favor | En contra |
|---|---|---|
| **Copiar y adaptar** | Cada repo se clona y compila solo. El lab necesita de todas formas un cliente distinto. | Un arreglo común hay que aplicarlo dos veces. |
| Paquete Dart compartido | Una sola implementación; escala a más clientes. | Un cuarto repo que versionar. Sobreingeniería para dos clientes pequeños. |
| Cliente generado con OpenAPI | Contrato tipado y sincronizado. | Cambia la API y añade un paso de generación. El lab seguiría necesitando controlar tiempos y reintentos a mano. |

**Métricas:** p50/p95/máximo con detalle por petición, solo la media, o lo anterior más exportación a CSV.

**Controles:** parámetros por escenario, valores fijos con un botón, o parámetros más un "ejecutar todo".

## Decisión

**Un usuario efímero por ejecución.** Antes de cada escenario el lab registra `lab-<id>@lab.example.com` con una contraseña aleatoria y hace login. Así cada ejecución tiene su propia ventana de throttle y una base de datos vacía. Cuando el doble envío dice "1 entreno", ese 1 no se mezcla con nada anterior. Y si alguien repite la ráfaga diez veces, verá diez veces exactamente 20 verdes. Esa reproducibilidad es lo que convierte la demo en una prueba. El precio son 2 peticiones de autenticación por ejecución: con 10/min por IP en modo lab caben unas 5 por minuto, de sobra para una demo. Si se supera, el lab explica en pantalla que es el propio rate limit de login haciendo su trabajo. Los usuarios acumulados son datos de un entorno local y se limpian con la base de datos.

**Copiar y adaptar el núcleo HTTP.** El cliente de `workout-web` existe para *ocultar* la red: renueva tokens solo y trata los errores para que el usuario no los vea. El lab necesita lo contrario: ver cada `401`, `409` o `429` tal cual, medir cada petición con un cronómetro y decidir él cuándo reintentar. Compartir paquete obligaría a llenarlo de opciones para dos usos opuestos. Al final son unas 150 líneas propias, y cada repo sigue clonándose y compilando solo, en línea con la separación en tres repos. Si mañana aparece la app móvil como tercer cliente, ese sí sería el momento de extraer un paquete o generar el cliente desde OpenAPI. Queda anotado como camino de migración.

**p50, p95 y máximo, con el detalle de cada petición.** La media esconde justo lo interesante: la cola. Un `429` o un `MISS` no mueven la media, pero sí el p95, que es lo que mira un equipo de producto cuando alguien dice "a veces va lento". Los percentiles se calculan por *nearest-rank*, así que siempre son un valor observado y nunca una interpolación inventada. Con menos de 20 muestras el p95 es orientativo, y el lab lo dice junto al número. El detalle por petición (rejilla, gráfica o línea temporal) permite explicar cualquier caso raro sin abrir los logs. El CSV queda fuera: la gracia del lab es que se entienda en pantalla.

**Parámetros por escenario.** Los valores por defecto enseñan el efecto a la primera, pero poder moverlos es lo que demuestra que no está preparado. Pones la ráfaga en 21 y salen 20 verdes y 1 roja, la pones en 20 y salen todas verdes. Subes las respuestas perdidas a 5 y sigue siendo 1 entreno. Apagas "reutilizar la clave" y aparecen los duplicados. Lo de "ejecutar todo" se descarta: gastaría 8 peticiones de autenticación de golpe y escondería el porqué de cada resultado.

## Ajuste respecto al ADR-0018: cómo se pierde una respuesta

El ADR-0018 planteaba que el cliente cortara la petición antes de recibir la respuesta. Al implementarlo, eso resulta poco fiable: si el corte llega antes de que la petición salga del navegador, el servidor ni se entera, y el escenario enseña otra cosa según la latencia de cada momento.

El lab hace algo más determinista. **Cada intento llega al servidor y se procesa entero, y el cliente descarta la respuesta como si se hubiera perdido de vuelta.** Es exactamente el caso que importa en móvil: "el servidor lo guardó, pero el teléfono nunca se enteró". La pantalla muestra lo que el servidor respondió en cada intento: `201` el primero y la respuesta guardada después. Los reintentos esperan con backoff exponencial y jitter (`base·2^(n-1)` más hasta media base al azar), para que muchos clientes que fallaron a la vez no vuelvan a la vez.

## Consecuencias

- Los resultados son reproducibles: la misma configuración da el mismo veredicto en cada ejecución.
- La tabla de usuarios crece con cada ejecución del lab. Es aceptable en local. Si el lab se usara contra un entorno compartido, haría falta una limpieza periódica de usuarios `lab-*`.
- El cliente del lab y el de `workout-web` pueden divergir. Es intencionado, porque sirven a propósitos opuestos. La extracción a un paquete queda condicionada a que aparezca un tercer cliente.
- El escenario de reintentos no prueba cortes reales de red en el servidor. Prueba el caso que la idempotencia resuelve, que es el que se quiere enseñar.
