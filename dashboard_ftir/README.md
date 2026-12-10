# Dashboard FTIR

## Uso
Abre `dist/dashboard_ftir.html` en un navegador (probado sólo en Chrome). La versión aparece junto al título; si no ves la fila «Dimensiones» en «5 · Método», estás abriendo un archivo anterior a v4. No necesita internet ni instalación; los datos no salen del computador.

1. **Datos**: arrastra las planillas `.xlsx` de JASCO (cada hoja es un espectro: 20 filas de encabezado, `XYDATA`, pares x,y y pie «Extended Information»). Opcional: un CSV de metadatos con columnas `archivo`, `hoja` y las que quieras (tipo, portaobjetos, medio, concentracion…); ver `inventario_datos/inventario_espectros_FTIR.csv`.
2. **Selección de puntos**: filtros por categoría (con «solo», «Todos», «Ninguno», «Invertir»), casilla de blancos y exclusión a mano sobre el gráfico (lazo o caja en 2D; clic en 3D). El cluster puede recalcularse a mano o automáticamente.
   Desde v7.6.0 hay un botón **Calcular** (y **Detener**) también en la barra sobre el gráfico de la pestaña Clusters, junto al selector Lazo/Caja/Zoom, para no tener que volver a la sección 5 del panel izquierdo; usa el mismo método y parámetros y ambos pares de botones se habilitan/deshabilitan a la vez. `tests/e2e_boton_calcular.py` lo cubre.
   Desde v7.5.0 el filtro de absorbancia tiene **mínimo y máximo** (`A máx` = `Q_Amax`): se descartan los espectros con A máx < mínimo y los con A máx > máximo (vacío o 0 = sin ese límite; se pueden usar los dos a la vez para quedarse con una banda). La exención de blancos aplica a ambos, el histograma marca los dos límites y en gris lo que se descarta, y el selector «Clic en una barra fija el» elige qué límite se mueve. `tests/e2e_umbral.py` cubre ambos.
   Desde v7.4.0, en «6 · Visualización», la casilla **Elipses por grupo de color** dibuja (solo en 2D, tanto en PCA como en t-SNE/UMAP) una elipse semitransparente por cada grupo de color, debajo de los puntos y con su mismo color; se puede elegir que cubra el 68 % o el 95 % (elipse de confianza de una normal bivariada, con la covarianza del grupo) o todos los puntos del grupo (elipse de área mínima), y regular el relleno. Hacen falta al menos 3 puntos no alineados por grupo; clic en la leyenda oculta también la elipse. Ojo: una elipse supone una sola nube; si un grupo tiene dos nubes separadas (p. ej. dos niveles de absorbancia) la elipse cubrirá el vacío entre ellas, y conviene combinar el color con otra variable («× combinar con»). `tests/e2e_elipses.py` comprueba las coberturas (68 % ≈ 0,68, 95 % ≈ 0,95 sobre una nube sintética), el orden de dibujo y que no se dibujan en 3D.
   Desde v7.3.0 hay un **umbral de absorbancia mínima** (`A máx`, la columna `Q_Amax` de 1800–900 cm⁻¹): los espectros por debajo se descartan del cálculo como un filtro más (0 = desactivado; los blancos pueden quedar exentos con la casilla). Debajo se indica cuántos espectros se descartan y de qué tipo, y un histograma de `Q_Amax` (de los espectros que pasan los demás filtros) muestra el umbral en rojo; un clic en una barra fija el umbral en su borde izquierdo. El umbral se guarda con los ajustes y con la sesión. Sirve para quitar a mano los espectros de señal débil, cercanos al ruido; el valor adecuado no está fijado (en el análisis de clases, A máx < 0,03 ya se descartaba y 0,2 separa un nivel «alto»).
3. **Preprocesamiento**: bloques arrastrables (vapor de agua, recorte, Savitzky–Golay con derivada, línea base, normalización/dispersión) con una recomendación dinámica sobre el orden. El bloque **Vapor de agua** (desde v7.1.0) elimina o conserva la estructura rotacional fina del vapor sobre 1900–1300 y 3900–3500 cm⁻¹: se aprende sin etiquetas de todos los espectros cargados (pasa-altos SG(11,3), primer componente por banda, inversión del pasa-altos), no depende del filtro activo y va antes del recorte. «Conservar» no cambia nada; «Descargar amplitudes (.csv)» da la amplitud de vapor de cada espectro. La primera vez que se calcula tarda unos 5 s.
   Desde v7.2.0 se calculan, sobre el espectro crudo, tres columnas numéricas que aparecen en «Color por», «Símbolo» y la tabla: `Q_Amax` (absorbancia máxima 1800–900 cm⁻¹), `Q_ruido` (desviación residual de un ajuste lineal en 2000–2200 cm⁻¹) y `Q_SNR_amida1` ((máx. 1700–1600 − mín. 1800–900) / ruido). No pisan columnas del CSV (`SNR_amideI`, etc.): sirven para ver si los grupos de un UMAP/PCA siguen la calidad de señal y no la especie. Con el inventario, A máx y ruido coinciden hasta el redondeo a 4 decimales de éste (≤ 8×10⁻⁵).
4. **Outliers**: T² de Hotelling, Q (SPE), LOF, criterios por grupo (distancia y forma, z modificado con MAD) y de calidad cruda; acciones marcar o descartar, con tope del 30 %.
5. **Método**: PCA, t-SNE (exacto, implementado en JS) o UMAP (`umap-js`), en 2 o 3 dimensiones. Cada parámetro de t-SNE/UMAP tiene casilla «auto» (se calcula según el número de espectros) o se fija a mano.
6. **Persistencia**: los espectros, metadatos y ajustes se guardan en IndexedDB del navegador y vuelven al recargar la página. La cabecera muestra la versión del archivo y el estado del guardado (✔ activo / ⚠ no disponible). «Vaciar» borra también lo guardado. Si el navegador o la ventana no permite almacenamiento (por ejemplo una vista previa aislada o modo privado), usa **Guardar sesión (.json)** y **Abrir sesión**: el archivo incluye espectros, metadatos y ajustes y también sirve para pasarlos a otro equipo.

## Compilar
```bash
npm ci
npm run build        # genera dashboard_ftir.html en la carpeta actual
```
`build.mjs` empaqueta `src/` con esbuild e incrusta Plotly (básico, y el módulo `gl3d` que se carga sólo al usar 3D) y SheetJS. `dist/dashboard_ftir.html` es la salida de este build.

## Estructura
- `src/core.js`: funciones puras (lectura JASCO, nombres de hoja, Savitzky–Golay, líneas base, normalizaciones, vapor de agua, PCA, t-SNE, UMAP, outliers).
- `src/main.js`: interfaz, estado y gráficos.
- `src/template.html`: página.

## Pruebas
- `tests/e2e_*.py`: pruebas de extremo a extremo con Playwright (Chrome). Variables de entorno: `FTIR_DATA` (carpeta con las `.xlsx`), `FTIR_META` (CSV de metadatos), `FTIR_HTML` (ruta del HTML), `FTIR_CHROME` (ejecutable de Chrome, opcional). Para WebGL en modo headless, `e2e_2d_3d.py` y `e2e_click3d.py` usan los argumentos de SwiftShader; hay que ajustar los argumentos de lanzamiento si tu equipo no los necesita. Los scripts imprimen resultados; no usan un framework de aserciones.
- `tests/e2e_pocos_espectros.py`: selecciones de 1 a 5 espectros (PCA y t-SNE) y puntos dibujados.
- `tests/e2e_umbral.py`: umbral de absorbancia mínima (0 no descarta; el recuento coincide con `Q_Amax`; exención de blancos; histograma y clic en una barra; el cálculo usa solo los espectros que pasan).
- `tests/e2e_calidad.py`: columnas automáticas de calidad (existen, son numéricas, coinciden con el inventario y sirven de «Color por» continuo).
- `tests/e2e_vapor.py`: bloque de vapor de agua (eliminar/conservar, avisos de orden, CSV de amplitudes, carga de ajustes; `FTIR_AJUSTES` apunta a `analisis_cadenas_por_escenario/` para cargar los `ftir_ajustes_*.json`).
- `tests/validacion_numerica/validar_vapor.mjs`: compara la corrección de vapor de `core.js` con la referencia en Python (`analisis_cadenas_por_escenario/ftir_vapor.py`); la carpeta de referencia se genera con `exportar_referencia_vapor.py` (necesita los espectros). Diferencia máxima obtenida con los 612 espectros: 1,2×10⁻¹⁰ de absorbancia.
- `tests/validacion_numerica/` (resto): scripts de Node que exportan resultados intermedios (binarios) para compararlos con scipy / scikit-learn. La comparación se hizo en una sesión de Python que **no** está en este repositorio, así que estos scripts no son una prueba autónoma.

## Limitaciones conocidas
- Probado sólo en Chrome.
- `umap-js` no es idéntico a `umap-learn`; las proyecciones pueden diferir.
- SheetJS 0.18.5 (npm) tiene vulnerabilidades conocidas con archivos maliciosos: abrir sólo archivos propios.
- En 3D no hay selección con lazo; las formas de punto se reducen a 8 opciones.
- No incluye dendrograma (HCA) ni PLS-DA.
- Con menos de 5 espectros seleccionados se grafican todos con PCA descriptiva: no se evalúan outliers ni se descarta nada, y t-SNE/UMAP se sustituyen por PCA. Desde 5 espectros todo funciona como antes.
- Vapor de agua: se aprende de todos los espectros cargados (no de la selección); con muy pocos espectros la carga de vapor es poco fiable. Un archivo de ajustes con el bloque de vapor no se abre en versiones anteriores a v7.1.0. La corrección no cambia 1200–900 ni 3050–2800 cm⁻¹. En la validación por fecha su efecto sobre la clasificación fue neutro en promedio; su función es quitar un confusor que varía con el día.
