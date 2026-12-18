# ADR-0023 — Sistema visual de los clientes: paleta, tipografía y componentes

- **Estado:** Aceptada (completada por ADR-0024)
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-web`, `workout-lab`
- **Relacionado con:** ADR-0016, ADR-0020, ADR-0022

## Contexto

Los dos clientes nacieron con el tema que Flutter genera a partir de un color semilla. Funcionaban, pero parecían lo que eran: una plantilla de Material 3. Para un proyecto que habla de un producto de entrenamiento, el aspecto también cuenta. Es lo primero que ve quien abre la app, antes de llegar a la idempotencia o a la caché.

Como referencia tomé la app de Symmetry. Usa fondo casi negro (`#0A0A0A`) con capas un poco más claras (`#1E1E1E`, `#292929`) y texto blanco roto. Tiene un único acento azul (`#3781FA`) para la serie activa y los checks, y un naranja (`#F4530B`) reservado para la racha. Los titulares van en DM Sans muy gruesa y el texto en Albert Sans. Los botones son píldoras: blanco sólido para la acción principal y contorno para el resto. El registro de series es una tabla de celdas (`KG`, `REPES`) con la fila activa resaltada.

Cada componente se decidió por separado, viendo las opciones dibujadas una al lado de otra.

## Opciones consideradas

**Paleta**

| Opción | A favor | En contra |
|---|---|---|
| **Negro + azul eléctrico** | Encaja con el producto de referencia. En oscuro, los colores de estado del lab (`429`, `409`, HIT/MISS) resaltan mucho. | Si no se aporta nada propio, parece una copia. Leer tablas largas en oscuro cansa más. |
| Grafito + lima | Identidad propia y deportiva. | El lima choca con el verde de "200 / éxito" del lab. No conecta con la referencia. |
| Claro + azul | Mejor lectura de datos y más contraste. | Se aleja de la referencia y el lab pierde el aire de panel de control. |
| Oscuro en el lab, claro en la web | Cada app con el tono de su uso. | Dos temas que mantener y menos coherencia entre repos. |

**Tipografía:** DM Sans + Albert Sans (las de la referencia), Inter sola (una familia, cifras tabulares), o Space Grotesk + Inter + JetBrains Mono (aire técnico, tres familias).

**Botones y chips:** píldora (primario blanco, secundario con contorno), Material 3 redondeado (casi el que viene por defecto) o compacto cuadrado (denso, tipo panel).

**Navegación:** rail lateral, barra inferior, píldoras arriba, o **adaptativa** (rail en pantallas anchas y barra inferior en estrechas).

**Superficies:** tarjetas con relleno sin borde, tarjetas con contorno fino o filas densas sin tarjeta.

**Campos para registrar ejercicios:** celdas en tabla, campos con relleno redondeado o campos con contorno clásico.

**Gráficas:** barras píldora, línea con área, barras rectas con rejilla, o barras para el volumen semanal y línea para la progresión.

Al bajar al detalle aparecieron tres preguntas más:

| Pregunta | Opción elegida | Alternativa descartada |
|---|---|---|
| ¿Una fila de la tabla es un ejercicio o una serie? | **Un ejercicio** (`SERIES / REPES / KG`), que es lo que guarda la API | Una fila por serie: nuevo modelo `ExerciseSet`, migración y cambios en huella de idempotencia, estadísticas y tests |
| ¿Cómo se cargan las fuentes? | **Empaquetadas en `assets/fonts`** | Paquete `google_fonts`, que las descarga en tiempo de ejecución desde `fonts.gstatic.com` |
| ¿Cómo se comparte el tema entre los dos clientes? | **Copiando `theme.dart` y `adaptive_shell.dart`** | Un paquete Dart compartido (`workout-design`) |

## Decisión

**Negro + azul, DM Sans + Albert Sans y botones en píldora.** Es el lenguaje visual de la referencia, y lo elijo a propósito. Si los clientes se ven como una pieza que podría vivir dentro de ese producto, quien los evalúa se centra en lo que hay debajo y no en un tema de plantilla. Lo propio está en cómo se aplica a este dominio:
- El acento azul marca solo lo "actual": la semana en curso en la gráfica, la fila enfocada y el filtro activo.
- El naranja se reserva para un único elemento por pantalla: el récord seleccionado.
- En el lab, el azul claro (`#5DA5FD`) significa "servido desde lo guardado", tanto un HIT de caché como un replay idempotente. Así el color dice lo mismo en los dos escenarios.

Los números (kg, ms) usan cifras tabulares para que no bailen al cambiar.

**Navegación adaptativa.** Con más de 720 px de ancho, un rail lateral siempre visible. Por debajo, una barra inferior como en una app móvil. Flutter ya trae `NavigationRail` y `NavigationBar`, así que cuesta un `LayoutBuilder` y no una librería. Se prueba en los dos tamaños porque son dos layouts distintos.

**Superficies por tono, sin bordes ni sombras.** Cada capa es un poco más clara que la de debajo (`#0A0A0A` → `#1E1E1E` → `#292929`). En oscuro es la forma más limpia de marcar jerarquía, y en Flutter es una `Card` sin elevación.

**Celdas en tabla, una fila por ejercicio.** Cada fila lleva el número, el nombre y tres celdas centradas (`SERIES`, `REPES`, `KG`), como el registro de series de la referencia. En pantallas estrechas el nombre ocupa una línea y las celdas pasan a la siguiente. Una fila por serie sería más fiel al dominio (pirámides, series descendentes), pero exige un modelo nuevo en la API y tocar la idempotencia, las estadísticas y los tests. No compensa por un cambio visual. Si algún día hace falta, se añade `ExerciseSet` y la fila por ejercicio pasa a ser el resumen de sus series.

**Barras para el volumen y línea para la progresión.** El volumen semanal es un dato discreto: una barra por semana, en gris salvo la actual en azul, para que "esta semana" se lea sin mirar números. La progresión de un ejercicio es una tendencia: una línea con área y un punto en la última sesión. Usar una sola forma para todo habría sugerido continuidad donde no la hay, o la habría escondido donde sí.

**Fuentes empaquetadas.** Los `.ttf` (DM Sans 700/900 y Albert Sans 400–700, unos 280 KB) están en el repo junto a sus licencias OFL, que permiten redistribuirlas. Con `google_fonts` cada primera carga pediría las fuentes a Google. Eso envía la IP del usuario a un tercero, falla sin internet o en redes cerradas y muestra la fuente por defecto hasta que llegan. Empaquetadas, nginx las sirve con ETag como al resto de la app (troubleshooting #13), y el precio es actualizarlas a mano.

**Tema copiado, no compartido.** `lib/ui/theme.dart` (tokens y `ThemeData`) y `lib/ui/adaptive_shell.dart` son idénticos en los dos repos. Es el mismo criterio del ADR-0022: un paquete compartido supone un cuarto repo, una dependencia por git y un build en Docker más complejo, y hoy solo hay dos clientes. Los tokens están arriba del fichero, así que un cambio de color se hace en dos sitios y una línea cada uno.

## Consecuencias

- Un cambio en el tema hay que replicarlo en el otro repo. El comentario de cabecera de los dos ficheros lo recuerda. Si aparece un tercer cliente (la app móvil), toca extraer `theme.dart` y `adaptive_shell.dart` a un paquete, igual que el cliente HTTP.
- La interfaz es solo oscura. Un tema claro sería otro `ColorScheme` sobre los mismos tokens, pero hoy no se ofrece.
- Los campos usan el estilo "relleno" de Material 3, con la etiqueta dentro y un subrayado de acento al enfocar. Con contorno, la etiqueta flotante cortaba el borde sobre un fondo relleno. Las celdas de la tabla sí llevan contorno, porque no tienen etiqueta.
- Cambiar el formulario a una fila por serie es un cambio de dominio, no de diseño. Si llega, irá en su propio ADR.
