# Dashboard FTIR

## Uso
Abre `dist/dashboard_ftir.html` en un navegador (probado sólo en Chrome). La versión aparece junto al título; si no ves la fila «Dimensiones» en «5 · Método», estás abriendo un archivo anterior a v4. No necesita internet ni instalación; los datos no salen del computador.

1. **Datos**: arrastra las planillas `.xlsx` de JASCO (cada hoja es un espectro: 20 filas de encabezado, `XYDATA`, pares x,y y pie «Extended Information»). Opcional: un CSV de metadatos con columnas `archivo`, `hoja` y las que quieras (tipo, portaobjetos, medio, concentracion…); ver `inventario_datos/inventario_espectros_FTIR.csv`.
2. **Selección de puntos**: filtros por categoría (con «solo», «Todos», «Ninguno», «Invertir»), casilla de blancos y exclusión a mano sobre el gráfico (lazo o caja en 2D; clic en 3D). El cluster puede recalcularse a mano o automáticamente.
3. **Preprocesamiento**: bloques arrastrables (recorte, Savitzky–Golay con derivada, línea base, normalización/dispersión) con una recomendación dinámica sobre el orden.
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
- `src/core.js`: funciones puras (lectura JASCO, nombres de hoja, Savitzky–Golay, líneas base, normalizaciones, PCA, t-SNE, UMAP, outliers).
- `src/main.js`: interfaz, estado y gráficos.
- `src/template.html`: página.

## Pruebas
- `tests/e2e_*.py`: pruebas de extremo a extremo con Playwright (Chrome). Variables de entorno: `FTIR_DATA` (carpeta con las `.xlsx`), `FTIR_META` (CSV de metadatos), `FTIR_HTML` (ruta del HTML), `FTIR_CHROME` (ejecutable de Chrome, opcional). Para WebGL en modo headless, `e2e_2d_3d.py` y `e2e_click3d.py` usan los argumentos de SwiftShader; hay que ajustar los argumentos de lanzamiento si tu equipo no los necesita. Los scripts imprimen resultados; no usan un framework de aserciones.
- `tests/validacion_numerica/`: scripts de Node que exportan resultados intermedios (binarios) para compararlos con scipy / scikit-learn. La comparación se hizo en una sesión de Python que **no** está en este repositorio, así que estos scripts no son una prueba autónoma.

## Limitaciones conocidas
- Probado sólo en Chrome.
- `umap-js` no es idéntico a `umap-learn`; las proyecciones pueden diferir.
- SheetJS 0.18.5 (npm) tiene vulnerabilidades conocidas con archivos maliciosos: abrir sólo archivos propios.
- En 3D no hay selección con lazo; las formas de punto se reducen a 8 opciones.
- No incluye dendrograma (HCA) ni PLS-DA.
