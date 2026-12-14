# Análisis por día y escenario: qué agrupa y qué no

Barrido de 3.136 variantes de procesamiento en 118 escenarios (8 fechas, 612 espectros, 10 planillas), con control del azar a nivel de preparación y mini conclusión por día. El texto completo con las conclusiones está en el documento «FTIR por día: mejores agrupaciones, outliers y conclusión de cada fecha».

## Resultado en una línea

Salmonella y E. coli no forman grupos que resistan el azar en ningún día (p corregido entre 0,20 y 1,0 en los 9 escenarios ST vs EC). Lo único significativo es MirrIR vs NORMAL (24-11 y 25-11, p = 0,02, el mínimo posible con 4 vs 4). Blanco vs muestra separa fuerte (silhouette 0,57–0,98) pero no es evaluable: cada blanco es una sola preparación.

## Cómo reproducir

1. Requiere el caché de espectros y el inventario que usa `../analisis_cadenas_por_escenario/ftir_unidades.py` (rutas definidas allí).
2. `python3 esc_barrido2.py 300` corre todos los escenarios (≈7 min con 2 procesos; 300 permutaciones) y escribe `datos/esc2_raw.pkl`, `datos/esc2_resumen.csv` y `datos/esc2_top10.csv`.
3. `python3 esc_analisis.py` calcula las tablas de apoyo y redibuja las figuras. Las figuras publicadas usaron además el estilo de figuras de Claude Science (tamaños 8/7/7 pt); con `esc_analisis.py` salen con la tipografía por defecto de matplotlib.

`datos/esc2_raw.pkl` no se versiona (se regenera con el paso 2).

## Archivos

| Archivo | Qué contiene |
| --- | --- |
| `esc_motor.py` | Escenarios (`todo`, `par X-Y`, `conc`, `medio`, `portaobjetos`), PCA, silhouette vectorizada, permutaciones entre preparaciones |
| `esc_motor2.py` | Motor del barrido: 784 configuraciones × 4 políticas de outliers por escenario, p corregido por el máximo |
| `esc_barrido2.py` | Ejecuta los 118 escenarios en paralelo |
| `esc_analisis.py` | Efecto de parámetros, validación dejando un día fuera, varianza clase vs preparación, test espectral de máximo \|t\| |
| `esc_figuras.py` | Figura por día: espectros medios, 2ª derivada SNV, PCA cadena D, PCA de la mejor variante |
| `datos/esc2_resumen.csv` | Una fila por escenario: preparaciones por clase, p mínimo, mejor silhouette, p sin y con corrección, cadena D, amplitud sola |
| `datos/esc2_top10.csv` | Las 10 mejores variantes por escenario con silhouette k = 2/3/5, ARI de KMeans y exactitud dejando una preparación fuera |
| `datos/tabla_ST_EC_por_dia.csv` | Mejor variante de cada día para ST vs EC frente al azar |
| `datos/tabla_efecto_parametros.csv` | Rango medio de silhouette por nivel de cada parámetro |
| `datos/tabla_validacion_dejar_un_dia_fuera.csv` | Configuración elegida en otros días y su rango en el día excluido |
| `datos/tabla_varianza_clase_vs_preparacion.csv` | Fracción de varianza (3 PC) explicada por clase y por preparación |
| `datos/tabla_test_espectral_ST_EC.csv` | Máximo \|t\| por número de onda entre medias de preparaciones, con p exacto |
| `figuras/fig_dia_*.png` | Una figura por fecha |

## Cómo se decide (resumen)

- **Unidad independiente:** (fecha, clase, concentración, portaobjetos, medio). Las etiquetas se permutan entre unidades, no entre espectros.
- **Escenario evaluable:** el p mínimo posible (1 / nº de particiones distintas) es ≤ 0,05. Un blanco contra 3–5 muestras no lo es; los escenarios `conc` tampoco.
- **p corregido:** compara con el máximo que logra el azar entre todas las variantes válidas del escenario. El p es Monte Carlo (300 sorteos, error ≈ ±0,01).
- **Contrastes:** silhouette de la amplitud sola (log de A máx) y de la cadena D del dashboard (2ª derivada, SNV, 1900–900).
- **Reglas del análisis:** no mezclar MirrIR y NORMAL (salvo el diagnóstico `portaobjetos`), no mezclar BPW y SF, concentraciones comparadas a ≤ 1 log.

## Clasificación supervisada y bandas específicas (ST vs EC)

- `esc_supervisado.py dentro` clasifica ST vs EC dejando fuera una preparación (p exacto por enumeración de todas las asignaciones, corregido por máximo sobre todas las configuraciones); `esc_supervisado.py mirrir` y `esc_supervisado.py normal` dejan fuera un día entero (BPW, 4 días; 1.000 permutaciones dentro de cada día). Tardan unos 20 min cada uno con 2 procesos.
- `esc_bandas.py` calcula áreas de 10 bandas y 4 razones por preparación y las compara entre especies (por día y entre días).
- `esc_figuras_supervisado.py` dibuja las 3 figuras (con el estilo de figuras de Claude Science usado en el documento; sin él salen con la tipografía de matplotlib).
- Resultado: ningún día supera el techo del azar (p corregido ≥ 0,10; 5 de los 9 escenarios eran evaluables); entre días en MirrIR la mejor configuración da exactitud 0,71 con p corregido 0,17 (cadena D por defecto: 0,62, p = 0,027 sin corregir; se invierte en 25-11); ninguna banda es significativa. En 24-11 y 25-11 la preparación más parecida a cada una suele ser de la otra especie y de concentración vecina.
- Tablas: `datos/tabla_supervisado_dentro_del_dia.csv`, `datos/tabla_supervisado_entre_dias_*.csv`, `datos/tabla_bandas_por_dia.csv`, `datos/tabla_bandas_entre_dias.csv`. Los `.pkl` de resultados crudos no se versionan.

## Límites

- 2 a 5 preparaciones por clase; en 17-11 y 27-11 hay 2, así que el p mínimo es 0,33.
- Los blancos son una preparación por medio y día: blanco vs muestra no se puede probar.
- Concentración y preparación van confundidas (un tubo por concentración).
- Faltan 3 planillas de septiembre que sí tiene el dashboard del usuario (676 espectros contra 612 aquí).
- El blanco NORMAL del 18-11 («BPW C») no tiene portaobjetos etiquetado y su absorbancia es 3 veces la de otros blancos.
