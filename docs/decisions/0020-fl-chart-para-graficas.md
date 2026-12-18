# ADR-0020 — `fl_chart` para las gráficas de los clientes

- **Estado:** Aceptada
- **Fecha:** 2026-12-18
- **Decisor:** Álvaro Delgado
- **Afecta a:** `workout-web`, `workout-lab`

## Contexto

Los dos clientes pintan gráficas. `workout-web` muestra el volumen y los minutos por semana y la evolución de un ejercicio. `workout-lab` muestra latencias por petición y la comparación entre HIT y MISS de caché.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| **`fl_chart`** | La más usada del ecosistema Flutter. MIT. Dart puro. Animaciones incluidas. | API algo verbosa en gráficas complejas. |
| Syncfusion Charts | Muy completa y vistosa. | Licencia comercial con condiciones. Dependencia pesada. |
| `CustomPainter` propio | Control total, sin dependencias. | Reinventar ejes, escalas y animaciones. |

## Decisión

Usamos **`fl_chart`**. Nuestras gráficas son de barras y líneas, sin nada exótico, y para eso es la opción estándar. Al ser Dart puro funciona igual en web y en móvil, y su licencia MIT no condiciona nada si el código acaba en un producto.

Escribir las gráficas a mano con `CustomPainter` sería tiempo invertido en algo que no aporta valor a este proyecto. Syncfusion es más vistosa, pero su licencia obliga a revisar condiciones de uso en un contexto comercial, una fricción que no merece la pena para gráficas sencillas.

## Consecuencias

- Los colores y estilos de las gráficas se centralizan en un tema común, para que las dos apps se vean coherentes.
