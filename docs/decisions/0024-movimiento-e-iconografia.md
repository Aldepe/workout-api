# ADR-0024 — Movimiento e iconografía de los clientes

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-web`, `workout-lab`
- **Completa a:** ADR-0023

## Contexto

El ADR-0023 dejó los colores, la tipografía y los componentes alineados con la referencia, pero faltaban dos cosas que en su web se notan enseguida.

La primera es el movimiento. Su web no usa vídeo: no hay ni un `<video>`, y todo son animaciones de código. Las secciones se quedan fijas a pantalla completa mientras el texto de una se funde con el de la siguiente. Los titulares suben con una curva propia (`headline-rise`: 350 ms, `cubic-bezier(0.22, 1, 0.36, 1)`), y las tarjetas de logros flotan con un leve balanceo y un brillo que las cruza. El indicador del menú se desliza entre pestañas, la flecha de los botones avanza al pasar el ratón, y todo respeta la opción del sistema de reducir movimiento. En nuestros clientes, en cambio, las pantallas aparecían de golpe y la espera era un spinner.

La segunda es la iconografía. Su web usa Lucide, de trazo fino y redondeado. Nuestros clientes usaban los iconos de Material, y se notaban de Android justo en lo más visible: la navegación.

## Opciones consideradas

| Pregunta | Opción elegida | Alternativas descartadas |
|---|---|---|
| Iconos | **Lucide** (`lucide_icons_flutter`, actualizado en noviembre de 2026, 160/160 puntos en pub.dev) | Phosphor (contorno y relleno, pero `phosphor_flutter` lleva sin actualizarse desde mayo de 2024 y tiene 55/160); Material Symbols Rounded (fiable, pero sigue siendo la familia de Android) |
| Cambio entre pestañas | **Subida con fundido**, la curva `headline-rise` de la referencia | Fundido con escala (*fade through* de Material); desplazamiento lateral (sugiere un carrusel y no encaja con el rail vertical) |
| Entrada del contenido | **Cascada con contadores** y **esqueleto con brillo** mientras carga | Fundido en bloque (apenas se nota) |
| Abrir «Nuevo entreno» | **El botón se transforma** en la pantalla (`OpenContainer`, paquete oficial `animations`) | Hoja desde abajo (rara en escritorio); subida con fundido (no conecta el botón con la pantalla) |
| Microinteracciones | **Las tres:** pulsar y guardar; récord flotante; resultados del lab con vida | — |
| Reducir movimiento | **Respetarlo siempre** | Ignorarlo |
| Esqueleto | **Widget propio** (`ShaderMask` con gradiente animado) | Paquete `shimmer` |

## Decisión

**Una sola curva para todo.** `Motion.rise` (`0.22, 1, 0.36, 1`) es la `headline-rise` de la referencia: arranca rápido y aterriza despacio. La usan el cambio de pestaña, la cascada, los contadores y el crecimiento de las gráficas. Las duraciones son tres (150, 350 y 600 ms) y el escalonado es de 50 ms. Con una curva y tres duraciones, todo se mueve con el mismo ritmo, y es ese ritmo lo que da la sensación de producto cuidado.

**Lucide en los dos clientes.** Es la familia de la referencia y su trazo combina con Albert Sans. Elegí el paquete por estar mantenido: Phosphor habría dado iconos rellenos para la pestaña activa, pero apoyarse en un paquete parado desde 2024 es un riesgo que no compensa. Como Lucide no tiene variante rellena, la pestaña activa se marca con la píldora azul y el color, como ya hacía el ADR-0023.

**Cambio de pestaña con subida y fundido.** El shell adaptativo envuelve el cuerpo en un `AnimatedSwitcher` con la pestaña como clave. La pantalla que sale desaparece al momento, porque superponer las dos parece un fallo, y la nueva entra subiendo 16 px. Encaja con montar solo la pestaña visible (troubleshooting #12): cada cambio es un montaje nuevo y la animación sale sola.

**Contenido que entra en cascada.** Las tarjetas del historial, los KPIs y los récords suben uno tras otro. Los KPIs cuentan desde cero hasta su valor, y las barras de la semana crecen desde la base. La cascada se limita a los 10 primeros elementos, y cada tarjeta se anima una sola vez gracias a su clave (el id del entreno). Así, al cargar la siguiente página del scroll infinito las tarjetas aparecen sin más, en vez de repetir el efecto por toda la lista.

**Esqueletos en lugar de spinners.** Mientras cargan, el historial, la semana, los récords y el progreso muestran la silueta de lo que viene, con un brillo que la cruza. La espera se percibe más corta y la pantalla no salta cuando llegan los datos. Es un `ShaderMask` de unas 40 líneas con los colores del tema: no merecía una dependencia.

**El botón se convierte en el formulario.** La píldora «Nuevo entreno» crece hasta ocupar la pantalla y al cerrar vuelve a encogerse en su sitio. Es la transición que mejor explica de dónde viene una pantalla, y `OpenContainer` es del equipo de Flutter. El resultado (`true` si se guardó) llega por `onClosed`, que refresca el historial igual que antes.

**Microinteracciones con sentido.**
- Los botones se encogen un 4 % al pulsarlos, y en los principales la flecha avanza al pasar el ratón.
- Al guardar un entreno se dibuja un check antes de volver. Retrasa el cierre unos 800 ms, pero confirma que la acción se registró.
- El récord seleccionado flota como las tarjetas de logros de la referencia. Es el único elemento de la app que se mueve solo, porque celebra algo.
- En el lab, cada petición aparece con un pequeño rebote al llegar su respuesta, el veredicto y las métricas cuentan hasta su valor, y las barras de latencia crecen. La ráfaga se ve llegar en tiempo real, que es justo lo que el escenario quiere demostrar.

**Reducir movimiento, siempre.** Cada widget consulta `MediaQuery.disableAnimations`, desde un único helper (`Motion.reduced`). Con la opción activa, las transiciones se quedan en un fundido corto y se paran la flotación, el brillo, los contadores y los rebotes. Hay personas a las que el movimiento en pantalla les marea, y la referencia también lo respeta.

**Un fichero compartido más.** `lib/ui/motion.dart` contiene la curva, las duraciones y los widgets: `RiseSwitcher`, `Rise`, `CountUp`, `CountUpText`, `Pressable`, `ArrowButton`, `Floating`, `PopIn`, `Shimmer`, `SkeletonBox` y `AnimatedCheck`. Se copia idéntico en los dos repos, junto a `theme.dart` y `adaptive_shell.dart`, con el criterio del ADR-0022. No depende de ningún paquete de iconos: cada app le pasa su icono de Lucide.

## Consecuencias

- `workout-web` suma dos dependencias (`lucide_icons_flutter` y `animations`) y `workout-lab` una (`lucide_icons_flutter`). Las dos están mantenidas, y Lucide solo empaqueta los iconos que se usan.
- Ahora son tres los ficheros que hay que mantener iguales en los dos repos. Si aparece un tercer cliente, se extraen juntos a un paquete de diseño.
- Guardar un entreno tarda unos 800 ms más en cerrar la pantalla. El guardado real no espera: la petición ya ha terminado y el check solo retrasa la navegación.
- Las animaciones son de opacidad, traslación y escala, que la GPU resuelve sin recalcular el layout. Con 100 peticiones en la ráfaga del lab habría 100 animaciones cortas a la vez. Con 30 va fluido, pero el caso de 100 no se ha medido.
