# Mejores cadenas FTIR por escenario, validadas por fecha y condición

Datos: 612 espectros ATR-FTIR (JASCO FT/IR-4600), 10 archivos. Comparaciones con condiciones iguales: concentración ±1 log (los blancos se comparan con todas las concentraciones), mismo portaobjetos (MirrIR o normal, por separado; SF sólo MirrIR) y mismo medio de cultivo. Las mezclas ST+EC y el jugo de pollo quedan fuera.

## Qué se evaluó

- 44 cadenas de preprocesamiento (Savitzky–Golay 11/15/21 con derivadas 0–2, líneas base rubber band / lineal / offset, normalizaciones SNV, L2, área, MSC, EMSC, amida I, min–max, en los órdenes que acepta el dashboard) × 8 rangos espectrales × con y sin corrección de vapor de agua × 4 clasificadores (PCA+LDA, PLS-DA, SVM lineal, kNN) = 24 320 filas en `ranking_configuraciones.csv`.
- Criterio de «mejor»: exactitud balanceada dejando fuera una fecha completa (en el escenario 3, un par de concentraciones), con la silueta como desempate. La unidad independiente es (archivo, tipo, concentración, portaobjetos, medio), no el espectro: las réplicas de un mismo tubo no cuentan como muestras distintas.
- Se controló el sesgo de elegir la mejor entre muchas con dos pruebas: nulo de permutaciones de etiquetas por unidad dentro de cada fecha (sobre un conjunto fijo de 48 configuraciones) y selección anidada (la configuración se elige sin mirar la fecha evaluada).
- Los hiperparámetros de los clasificadores están fijos (PCA 10 + LDA con contracción, PLS-DA con 5 componentes, SVM lineal C = 0,02, kNN k = 5).
- t-SNE y UMAP son descriptivos: no se usan para decidir.

## Qué se puede afirmar

| Escenario | Configuración recomendada | Exactitud balanceada (fecha excluida) | Validación | Veredicto |
|---|---|---|---|---|
| 1. Microorganismo vs su medio | vapor corregido · SG15 d1 → SNV · 1700–1600 cm⁻¹ · PCA+LDA | MirrIR 0,997 · normal 1,000 (optimista por haberla elegido entre muchas) | anidada: 0,92 MirrIR y 0,96 normal; permutaciones p = 0,01 en ambos | **Robusto** |
| 2. Enjuague con flora vs blanco BPW | sin corregir · lineal → SNV · 1700–1600 cm⁻¹ · PCA+LDA | MirrIR 0,925 · normal 1,000 | sólo 2 fechas; tras la selección p = 0,25 (MirrIR) y 0,083 (normal) | **Sugerente, no concluyente** |
| 3. Enjuague inoculado vs sin inocular | sin corregir · rubber band → EMSC · 3050–2800 cm⁻¹ · PCA+LDA | MirrIR 0,69 · normal 0,50 | una sola fecha y 2 unidades por clase (8 vs 8 espectros): p mínimo posible 0,25 | **No validable** |
| 4. Salmonella vs E. coli | vapor corregido · SG11 d2 → MSC · 1800–900 cm⁻¹ · PCA+LDA | MirrIR 0,59 · normal 0,53 | anidada 0,48 (MirrIR) y 0,45 (normal); p = 0,16 y 0,87 | **No separables entre fechas** |
| Común (1 y 2; el 4 no aporta señal) | sin corregir · lineal → SNV · 1700–1600 cm⁻¹ · PCA+LDA | S1 0,997 / 1,000 · S2 0,925 / 1,000 · S4 0,49 / 0,49 | — | Punto de partida razonable |

Qué dicen los números, sin adornos:

- **Escenario 1.** Hay una meseta: decenas de cadenas con 1700–1600 cm⁻¹ (amida I) rinden igual dentro del error. Elegir entre ellas es cuestión de gusto; lo que importa es el rango, no la cadena. Con SF (sólo MirrIR, 2 fechas) la exactitud dentro de la fecha llega a 1,0 pero no está validada entre fechas.
- **Escenario 2.** La señal existe pero 2 fechas no bastan para descartar azar tras elegir configuración. Una tercera fecha con los mismos pares lo resolvería.
- **Escenario 3.** Con una fecha, la diferencia inoculado/no inoculado queda totalmente mezclada con el par de concentraciones. El archivo de ajustes se entrega sólo como punto de partida; no hay recomendación.
- **Escenario 4.** Ninguna combinación separa ST de EC entre fechas: lo que el modelo aprende en unos días no se sostiene en otro, así que la separación visible en los mapas (panel c de la figura) sigue a la fecha y no a la especie. Un análisis dentro de cada fecha (ST y EC pareadas por día) queda pendiente y no se hizo.
- **Portaobjetos.** Las recomendaciones son por portaobjetos: MirrIR y normal se evalúan por separado y no se mezclan en un mismo modelo.

## Corrección de vapor de agua

- Se aprende sin etiquetas, en las bandas 1900–1300 y 3900–3500 cm⁻¹, a partir de los 612 espectros: la fina estructura rotacional queda en el residuo del filtro pasa-altos, y la amplitud por espectro se proyecta sobre el vapor reconstruido invirtiendo el operador pasa-altos. La estructura fina se reduce 91–94 % y los cambios en la envolvente son ≤ 2,3 × 10⁻³ de absorbancia.
- La estimación es estable: el vapor aprendido con cada mitad de las sesiones tiene coseno 0,99 con el de la otra mitad.
- Efecto en la clasificación: neutro en promedio (diferencia de exactitud balanceada vapor corregido − sin corregir: +0,005 en el escenario 1, −0,021 en el 2, +0,002 en el 3, 0,000 en el 4). Su valor es otro: la amplitud de vapor por sí sola separa las clases dentro de una fecha en los escenarios 1 a 3, es decir, es un confusor que depende del día. Corregirlo quita esa vía de trampa; sin corregir, el modelo podría estar aprendiendo la humedad del día.
- En rangos sin bandas de vapor (1200–900 y 3050–2800 cm⁻¹) la corrección no cambia nada.

![vapor](vapor_diagnostico.png)

## Figuras

Cada figura: a) exactitud balanceada de las 44 cadenas × 8 rangos (sin corrección de vapor; cuadro negro = recomendada); b) y c) la proyección con mejor kNN entre vecinos de otras fechas (descriptiva), coloreada por clase y por fecha.

![Escenario 1](fig_escenario1_microorganismo_vs_blanco.png)

![Escenario 2](fig_escenario2_enjuague_vs_blanco.png)

![Escenario 3](fig_escenario3_inoculado_vs_no.png)

![Escenario 4](fig_escenario4_ST_vs_EC.png)

## Archivos

- `ranking_configuraciones.csv`: una fila por escenario × portaobjetos × medio × vapor × cadena × rango × clasificador, con exactitud balanceada, sensibilidad, especificidad, AUC, peor pliegue, unidades por clase y fechas.
- `ranking_resumen_por_escenario.csv`: lo mismo promediado sobre clasificadores y portaobjetos (BPW), con el orden por escenario.
- `ftir_ajustes_escenario1…4.json` y `ftir_ajustes_comun.json`: se cargan con «Cargar ajustes» del dashboard (v7.1.0 o posterior, que incluye el bloque de vapor de agua). Llevan el filtro de tipo, portaobjetos, medio y archivo; la regla de ±1 log de concentración se aplicó en el análisis y no se puede expresar como filtro simple.
- `validacion_permutaciones.csv`, `embebidos_metricas.csv`, `escenarios_pares.csv`: detalle de las validaciones y de los estratos.
- Código (los scripts leen los espectros desde `.cache/`, que no se incluye porque se genera a partir de las 10 planillas): `ftir_chain.py` (réplica en Python del preprocesamiento del dashboard, verificada contra el JavaScript con diferencia máxima de 7 × 10⁻¹⁰), `ftir_sweep.py`, `ftir_validate.py`, `ftir_embed.py`.

## Advertencias

- El ranking elige el máximo entre 2 432 combinaciones por escenario: la cifra de la mejor siempre es optimista. Las cifras anidadas (0,92 y 0,96 en el escenario 1) son las que se pueden citar.
- Con 4 o 5 fechas por estrato, un pliegue es un día entero de mediciones; una fecha atípica mueve mucho la exactitud.
- Las conclusiones valen para estos protocolos y estos días. Para el escenario 2 y el 3 hacen falta más fechas, no más espectros por fecha.

## Anexo: ST vs EC con calidad de señal (SNR) pareada

Pregunta: ¿queda alguna diferencia entre *Salmonella* y *E. coli* cuando se controla la calidad de señal? Subconjunto: BPW, fechas 12-11, 17-11, 24-11 y 25-11 (366 espectros). Pareo: dentro de cada fecha y portaobjetos se dividió log10(SNR amida I) en 4 cuantiles y, en cada cuantil, se submuestreó la especie más abundante hasta igualar a la otra (286 espectros; medianas de log SNR por fecha y especie casi iguales, p. ej. 1,64 vs 1,67 el 25-11). Se evaluaron tres cadenas fijadas de antemano (A: vapor, SG15 d1, 1700–1600, SNV; C: vapor, SG11 d2, MSC, 1800–900; D: SG11 d2, 1900–900, SNV) con PCA(10)+LDA.

- Entre fechas (dejar una fecha fuera): BA pareada 0,50 / 0,55 / 0,52 (A / C / D) frente a un nulo de 0,50 (permutando la especie por unidad dentro de fecha; 100 permutaciones, un solo pareo): p = 0,58 / 0,07 / 0,33. Sin pareo la BA fue 0,46 / 0,57 / 0,56 (`st_vs_ec_snr_pareado_observado.csv`). No hay separación de especies que se mantenga entre días.
- Dentro de fecha (dejar una unidad archivo-tipo-concentración-portaobjetos fuera): BA 0,35 / 0,23 / 0,29, por debajo del nulo (0,41 / 0,39 / 0,38; `st_vs_ec_snr_pareado_permutaciones.csv`). Este esquema queda bajo 0,5 incluso con etiquetas permutadas, porque la unidad retenida se parece a la unidad de la otra especie medida en el mismo portaobjetos y concentración; la BA observada no supera el nulo (p ≥ 0,8). No se interpreta como señal.
- Límite: el 24-11 tiene EC y ST a concentraciones disjuntas (EC 2, 4, 6, 8; ST 3, 5, 7, 9), así que ahí concentración y especie no se pueden separar. La permutación usó un solo pareo (semilla 0) y 100 permutaciones (p mínimo 0,0099).
- Conclusión: controlando el SNR no aparece una diferencia ST/EC detectable con estas cadenas; con estos datos (4 fechas, 4 a 8 unidades por especie y fecha) tampoco se puede afirmar que no exista.
