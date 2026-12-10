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
- Corrección (la concentración nominal es aproximada, ±1 log): el 24-11 no tiene concentraciones realmente disjuntas (EC 2, 4, 6, 8; ST 3, 5, 7, 9 caen dentro de ±1), así que el pareo anterior, que sólo igualaba SNR, se rehízo igualando también concentración (ver abajo). La permutación usó un solo pareo (semilla 0) y 100 permutaciones (p mínimo 0,0099).
- Conclusión: controlando el SNR no aparece una diferencia ST/EC detectable con estas cadenas; con estos datos (4 fechas, 4 a 8 unidades por especie y fecha) tampoco se puede afirmar que no exista.

### Pareo por concentración (±1) y SNR

Pareo 1:1 dentro de cada fecha y portaobjetos (algoritmo húngaro): una ST con una EC cuya concentración nominal difiera ≤ 1 log y cuyo log10 SNR difiera ≤ 0,2. Quedan 326 de 366 espectros. En 11-24 los pares siguen siendo ST = EC + 1 en promedio (5,0 vs 6,0), dentro de la tolerancia pero sistemático; por eso se repitió con concentraciones idénticas (226 espectros: 12-11, 17-11 y 25-11; el 24-11 queda fuera). Validación: entre fechas (LOGO) y dentro de fecha entrenando con un portaobjetos y probando en el otro (LSO). Nulo: especie permutada por unidad dentro de fecha, 200 permutaciones. La concentración nominal sola da BA 0,50 (LOGO) y 0,49 (LSO) en el conjunto pareado.

| Pareo | Esquema | BA A | BA C | BA D | nulo (media) | p (A / C / D) |
|---|---|---|---|---|---|---|
| ±1 | LOGO | 0,500 | 0,517 | 0,528 | 0,50 | 0,52 / 0,38 / 0,28 |
| ±1 | LSO | 0,513 | 0,560 | 0,553 | 0,50 | 0,40 / 0,09 / 0,15 |
| idéntica | LOGO | 0,560 | 0,546 | 0,520 | 0,50 | 0,055 / 0,11 / 0,34 |
| idéntica | LSO | 0,447 | 0,526 | 0,520 | 0,50 | 0,86 / 0,31 / 0,36 |

Ninguna combinación supera el nulo con p < 0,05 (la más cercana, LOGO con concentraciones idénticas, cadena A: 0,055; son 12 pruebas sin corrección por multiplicidad). Los pareos repetidos con distinta semilla dan el mismo conjunto, así que no aportan réplicas independientes. Archivos: `st_vs_ec_pareado_conc_snr_observado.csv`, `st_vs_ec_pareado_conc_snr_permutaciones.csv`.

## Anexo: la banda de ~1060 cm⁻¹ y excluir 900–1250 cm⁻¹

**Caso de los 20 espectros** (ST, 2511, MirrIR, 10² y 10³; cadena SG11 d2, 1900–900, SNV, sin vapor). PC1 explica 0,89 de la varianza y su carga está casi toda en 900–1100 cm⁻¹. PC1 no se relaciona con la concentración (promedios +0,01 y −0,01) ni con el número de réplica (ρ = 0,03). Sí con la altura de la banda de ~1060 sobre su valle local (ρ = −0,95), con la altura de amida I (−0,97) y, algo menos, con la profundidad del valle de 1200–1300 (−0,85); banda y valle covarían (ρ = 0,77). En 2511-MirrIR la dispersión de la razón banda/amida I es igual en blancos (0,51) y en muestras (EC 0,51; ST 0,44), es decir, esa variación no es propia de los microorganismos.

| Rango (SG11 d2 + SNV) | var. PC1 | ARI de 2 grupos vs grupo de banda | ARI vs concentración | ρ(PC1, concentración) |
|---|---|---|---|---|
| 1900–900 | 0,89 | 1,00 | −0,04 | 0,02 |
| 1800–1250 | 0,49 | 0,06 | 0,13 | 0,40 |
| 1800–1300 | 0,48 | 0,06 | 0,13 | 0,40 |
| 1700–1300 | 0,50 | 0,06 | 0,13 | 0,42 |
| 1700–1500 | 0,56 | 0,06 | 0,13 | 0,19 |

Al excluir 900–1250 los dos grupos desaparecen y PC1 deja de dominar, pero aparece sólo una relación débil con la concentración (ρ ≈ 0,4, n = 20, sin prueba de significación).

**Escenarios** (validación dejando una fecha fuera, PCA(10)+LDA; permutación por unidad dentro de fecha, 200 permutaciones; archivos `rangos_sin_zona_900_1250_*.csv`):

| Escenario | 1900–900 | 1800–1250 | 1800–1300 | 1700–1300 | 1300–900 |
|---|---|---|---|---|---|
| S1 MirrIR (blanco vs microorganismo), BA | 0,884 | 0,894 | 0,894 | 0,894 | 0,846 |
| S1 NORMAL, BA | 0,895 | 0,975 | 0,975 | 0,975 | 0,962 |
| S4 ST vs EC, BA | 0,560 | 0,544 | 0,540 | 0,542 | 0,537 |

Todas las S1 quedan sobre el nulo (≈ 0,50; p = 0,005, el mínimo posible); las S4 no (p entre 0,06 y 0,18). La silueta por clase en S1 sube al excluir 900–1250 (MirrIR 0,56 → 0,68; NORMAL 0,62 → 0,74) y la silueta por fecha baja (−0,07 → −0,18), pero cada fecha tiene una sola unidad de blanco, así que no se puede afirmar que la diferencia entre rangos sea real.

**Advertencia sobre S1:** las muestras tienen una absorbancia máxima de ~0,03–0,06 y los blancos de ~0,3–0,4 (6 a 8 veces más). Un clasificador con sólo log(A máx) alcanza BA 0,82 (MirrIR) y 0,67 (NORMAL) entre fechas, así que parte importante de la separación de S1 es cantidad de material depositado y no necesariamente presencia del microorganismo. Corrección de método: en la primera versión de esta prueba los blancos quedaron sin unidad asignada (la concentración vacía producía una cadena nula), por eso se rehízo.


## Anexo: ST vs EC por unidad, con filtro de señal, entre fechas y dentro del mismo día

**Qué se hizo.** Cada espectro se promedió por unidad (archivo/fecha, tipo, concentración, portaobjetos) y se descartaron los espectros con A máx < 0,15 en la parte de señal alta (ver abajo). Clasificador PCA(10)+LDA, exactitud balanceada (BA), cuatro cadenas fijas (A: vapor, SG15 d1, 1700–1600, SNV; C: vapor, SG11 d2, MSC, 1800–900; D: SG11 d2, 1900–900, SNV, la del dashboard; F: SG11 d2, 1800–1300, SNV). Tres esquemas: **entre fechas** (dejar una fecha fuera), **mismo día, otro portaobjetos** (entrenar en uno, probar en el otro) y **mismo día, otra concentración** (dejar fuera un intervalo de concentración de 2 log).

**Nulo.** Los dos portaobjetos de una preparación son gemelos (mismo tubo, misma concentración), así que la permutación mueve las etiquetas **por preparación** (archivo, especie, concentración), no por unidad. Con permutación por unidad los resultados de "otro portaobjetos" salían falsamente significativos por fuga entre gemelos; esa versión se descartó. Preparaciones independientes por especie y fecha: 3/2/4/4.

| Cadena | Esquema | BA | Nulo (media) | p |
|---|---|---|---|---|
| A | entre fechas | 0,500 | 0,504 | 0,571 |
| A | otro portaobjetos | 0,651 | 0,643 | 0,465 |
| A | otra concentración | 0,490 | 0,493 | 0,522 |
| C | entre fechas | 0,502 | 0,501 | 0,535 |
| C | otro portaobjetos | 0,609 | 0,603 | 0,468 |
| C | otra concentración | 0,562 | 0,496 | 0,173 |
| D | entre fechas | 0,623 | 0,502 | 0,050 |
| D | otro portaobjetos | 0,755 | 0,643 | 0,053 |
| D | otra concentración | 0,594 | 0,493 | 0,063 |
| F | entre fechas | 0,570 | 0,500 | 0,163 |
| F | otro portaobjetos | 0,714 | 0,652 | 0,216 |
| F | otra concentración | 0,583 | 0,500 | 0,146 |

Archivos: `st_vs_ec_por_unidad_nulo_por_preparacion.csv` (resumen y nulo), `st_vs_ec_por_unidad_folds.csv` (BA por pliegue).

**Lectura.** Ninguna cadena separa ST de EC de forma robusta ni entre fechas ni dentro del mismo día. La cadena D queda en el borde (p ≈ 0,05–0,06 en los tres esquemas), pero son 12 pruebas sin corrección por multiplicidad y D es justamente la cadena que usa 900–1250 cm⁻¹, donde está la banda de ~1060 que no es propia del microorganismo (anexo anterior). El límite es el número de preparaciones independientes (2–4 por especie y fecha) y la señal débil de las películas delgadas, no la cadena de preprocesamiento.

**Señal alta (24-11, A máx ≥ 0,15, n = 36 espectros).** Sólo los grupos con concentración nominal 8–9 tienen señal fuerte (mediana de A máx ≈ 0,27–0,35; EC 4 tiene 0,53 con 3 espectros), de modo que ST vs EC con señal alta existe en la práctica sólo el 24-11 y sólo se puede mirar dentro del día, de forma descriptiva. Distancia media 1−r entre promedios de grupo:

| Tipo de par | Cadena D | Cadena F |
|---|---|---|
| misma preparación, otro portaobjetos | 0,131 | 0,117 |
| misma especie, otra concentración, mismo portaobjetos | 0,240 | 0,214 |
| otra especie, mismo portaobjetos | 0,154 | 0,134 |

La diferencia entre especies no es mayor que la diferencia entre concentraciones de la misma especie. En el PCA (figura) PC1 ordena por concentración (10⁴–10⁵ a la izquierda, 10⁸–10⁹ a la derecha), no por especie.

![PCA de los espectros de señal alta del 24-11](fig_2411_senal_alta.png)

*Cadena D (SG11 d2, 1900–900, SNV, sin vapor). (a) color por especie; (b) los mismos puntos por concentración nominal. Círculo: MirrIR; triángulo: portaobjetos normal.*

**Salvedades.** Los grupos son de 2–6 espectros y la concentración es nominal (±1 log). Con 10⁸–10⁹ en unos pocos grupos, no se puede separar concentración de portaobjetos ni de preparación. Hay también un 08-10 en SF con ST y EC a 10⁷ y 10⁹, pero con ~2 espectros por concentración y otro medio, así que no se usó.


## Anexo: restar el blanco pareado y repetir ST vs EC

**Qué se hizo.** A cada espectro de ST o EC se le asignó el promedio de los blancos del mismo día, portaobjetos y medio (1–10 blancos por grupo; el 14-10 en BPW tiene uno solo). Tres versiones: **directa** (muestra − blanco), **escalada 900–1800** (muestra − α·blanco − desplazamiento, α por mínimos cuadrados en 900–1800 cm⁻¹) y **escalada 1000–1150** (α ajustado sólo en la banda del medio). Se usaron las mismas 63 unidades (305 espectros con A máx ≥ 0,03 y blanco pareado), las cuatro cadenas (A, C, D, F), las tres validaciones del anexo anterior y el nulo por preparación (200 permutaciones). Resultados en `st_vs_ec_resta_blanco_resultados.csv`.

![ST vs EC con y sin restar el blanco](fig_resta_blanco_ST_vs_EC.png)

*(a) Ejemplo del 25-11. (b) Exactitud balanceada; * = p < 0,05 sin corregir por las 48 pruebas.*

**Lectura.**
- Las muestras equivalen a ~0,1 veces el blanco (α mediana 0,11). La resta directa queda dominada por el blanco (A máx mediana del residuo −0,024) y no es interpretable como espectro de microorganismo.
- La banda de ~1060 cm⁻¹ **no desaparece** al restar (panel a): la muestra la tiene más intensa de lo que el blanco escalado explica.
- Entre fechas sigue sin separar: BA 0,45–0,58 en las 16 combinaciones, y sólo una (cadena D, escalada 900–1800, 0,58) con p < 0,05. Con otro portaobjetos: BA 0,51–0,67 y sólo una con p < 0,05.
- El único patrón llamativo es "mismo día, otra concentración": 8 de 12 combinaciones restadas con p < 0,05 (BA 0,58–0,67), contra 0 de 4 sin restar (p ≥ 0,065). En total, 10 de 48 pruebas con p < 0,05; por azar se esperarían ~2–3 (las pruebas están correlacionadas, así que no es una cuenta exacta).
- **Ese patrón no es confiable.** En ese esquema el nulo queda bajo 0,5 (media 0,36–0,48) y la permutación por preparación no conserva cómo se reparten las concentraciones entre especies. Además, ni log(A máx), ni α, ni la concentración nominal solos clasifican la especie (BA 0,41–0,53, p ≥ 0,066; `st_vs_ec_resta_blanco_control_amplitud_concentracion.csv`), de modo que no se explica por amplitud o concentración simples.
- **Advertencia de reproducibilidad:** sin restar, la cadena D entre fechas da aquí BA 0,48 (p = 0,64), no 0,62 (p = 0,05) como en el anexo por unidad. La diferencia viene de qué unidades entran (aquí sólo las con blanco pareado y A máx ≥ 0,03). Que el resultado "borderline" dependa de ese filtro confirma que no hay una señal sólida.

**Conclusión:** restar el blanco pareado no hace aparecer una separación ST vs EC robusta; sólo queda una pista débil dentro del día que no resiste las salvedades anteriores.

## Anexo: de dónde viene la variación y cuántas preparaciones harían falta

**Descomposición** (suma de cuadrados secuencial del espectro preprocesado, 305 espectros, 63 unidades, 38 preparaciones; orden: fecha, portaobjetos, especie, concentración, preparación, portaobjetos dentro de la preparación, réplicas; `varianza_por_factor_secuencial.csv`):

| Factor | Cadena D (1900–900) | Cadena F (1800–1300) |
|---|---|---|
| Fecha | 32,6 % | 31,7 % |
| Preparación (resto) | 26,1 % | 38,0 % |
| Réplicas dentro de la unidad | 27,9 % | 9,4 % |
| Concentración nominal | 9,2 % | 18,5 % |
| Portaobjetos dentro de la preparación | 3,7 % | 2,2 % |
| Portaobjetos | 0,2 % | 0,2 % |
| **Especie** | **0,3 %** | **0,2 %** |

Si la especie entra primero, explica 0,7 % (D) y 0,6 % (F). La prueba de especie con el denominador correcto (variación entre preparaciones, no entre réplicas) da F = 0,36 (p = 0,72, D) y F = 0,16 (p = 0,67, F), con 500 permutaciones por preparación dentro de fecha (`prueba_especie_denominador_preparacion.csv`).

**Potencia simulada.** Modelo: 10 dimensiones, ruido entre preparaciones con la covarianza estimada de los residuos (cadena D), desfase por fecha de varianza igual a la de las preparaciones (estimación gruesa, MS fecha/MS preparación ≈ 7 con ~6 preparaciones por fecha), una diferencia de especie δ (distancia de Mahalanobis en unidades de ruido), PCA-LDA dejando una fecha fuera, 200 experimentos por punto (`potencia_simulada_ST_vs_EC*.csv`). El techo teórico de exactitud es Φ(δ/2): 0,69 con δ = 1, 0,77 con 1,5, 0,84 con 2.

![Variación y potencia](fig_varianza_y_potencia.png)

*(a) Reparto de la variación. (b, c) Probabilidad de BA ≥ 0,70 con 5 fechas, con y sin centrar cada fecha.*

- **Los datos actuales son compatibles con δ ≲ 1:** con ese δ el modelo reproduce BA 0,56–0,67 y los observados están en 0,45–0,62. Un δ ≥ 2 daría BA ≥ 0,68 y no se observa.
- Con δ = 1 **no se llega a BA 0,70 con ningún número de preparaciones** (P ≈ 0,3 como máximo): el límite es la señal frente al ruido entre preparaciones, no el tamaño de la muestra.
- Con 5 fechas y **centrando cada fecha** (restar el promedio de la fecha; exige que cada fecha tenga ambas especies en igual número): δ = 2 se alcanza con 2–3 preparaciones por especie y fecha (P = 0,88); δ = 1,5 necesita ≥ 8 (P = 0,82). Con 3 fechas, δ = 1,5 necesita 16 y δ = 2, 6.
- **Sin centrar**, el desfase entre fechas pone un tope: con δ = 2 la probabilidad nunca pasa de 0,70 aunque se agreguen preparaciones; sólo δ = 3 funciona.
- Lo que más ayudaría al diseño: medir ambas especies **el mismo día y en igual número**, y centrar por fecha. Agregar réplicas de espectro rinde poco: las réplicas son 9–28 % de la variación y la variación entre preparaciones es 26–38 %.

**Salvedades:** covarianza estimada con 38 preparaciones; un solo eje discriminante y ruido gaussiano; el desfase por fecha (λ = 1) es una estimación gruesa; los números son un orden de magnitud.

## Anexo: ¿el espectro predice la concentración?

Regresión PLS (3 componentes) de la concentración nominal sobre los promedios por unidad, dejando fuera una fecha o una preparación completa (los dos portaobjetos juntos). El nulo permuta las concentraciones entre preparaciones dentro de cada fecha (100–200 permutaciones; `pls_concentracion_resultados.csv`, `pls_concentracion_sin_senal_fuerte.csv`).

![Predicción de concentración](fig_pls_concentracion.png)

*(a) 63 unidades (cadena C). (b) Sin las 11 unidades de señal fuerte (A máx ≥ 0,15), que incluyen todas las de concentración 8–9.*

- **Con todas las unidades sí predice:** dejando una fecha fuera, RMSE 1,5–1,7 log contra 2,06 prediciendo el promedio (cociente 0,73–0,82; p ≤ 0,01), Spearman 0,37–0,60 (0,24–0,50 dentro de cada fecha). Sólo Salmonella con la cadena C: ρ = 0,66 (0,78 dentro de la fecha). Con E. coli no es consistente (RMSE peor que el promedio con C y F).
- **Pero lo impulsan las unidades de señal fuerte.** Sin ellas (52 unidades, conc ≤ 7), el RMSE no mejora al promedio (cociente 0,99–1,60); sólo quedan correlaciones débiles (ρ 0,09–0,39).
- Las 11 unidades fuertes vienen de tres fechas. Las de concentración 8–9 tienen A máx ≈ 0,34–0,38 en 14-10 y 24-11, pero también hay unidades fuertes a concentración 2, 5, 6 y 7 (24-11, 12-11), de modo que la amplitud no es función simple de la concentración nominal (Spearman A máx–concentración por fecha entre −0,27 y 0,82). Una unidad de E. coli 12-11 a 10⁶ tiene A máx 1,06 y conviene revisarla.
- **Lectura:** con este protocolo el espectro distingue las concentraciones más altas (≈10⁸–10⁹ nominal) del resto, pero no calibra por debajo de eso. Un límite de detección aproximado de ~10⁸ UFC/mL nominal es lo que sostienen estos datos; el real puede ser menor, pero no se ve aquí. El error de predicción (≥ 1,5 log) es mayor que la incertidumbre de ±1 de la concentración nominal.

## Anexo: calidad de los espectros y valores extremos

Se revisaron los 404 espectros de ST y EC con cuatro marcas: **F1** amplitud de un espectro más de 3 veces distinta de la mediana de su unidad (n ≥ 3); **F2** A máx > 0,5; **F3** ruido (2000–2200 cm⁻¹) sobre Q3 + 3·IQR; **F4** CO₂ con z robusto > 4 dentro de la fecha (`espectros_marcados_calidad.csv`).

- Quedan marcados **38 espectros**: 36 por F1 y 8 por F2 (se solapan); **ninguno por ruido ni por CO₂**. Los extremos de F2 son, entre otros, E. coli 10⁶ MirrIR del 12-11 (1,38 y 1,06), ST 10⁷ NORMAL del 24-11 (1,73), EC 10⁴ NORMAL del 24-11 (1,54) y ST 10⁵ NORMAL del 24-11 (1,00).
- La cantidad depositada varía más de 3 veces entre puntos de una misma preparación en muchas preparaciones: la amplitud de un espectro suelto es poco fiable.

**Efecto de descartarlos sobre ST vs EC** (200 permutaciones por preparación dentro de fecha; 63 unidades base, 63 sin los 8 extremos de F2, 60 sin los 38; `calidad_efecto_de_excluir.csv`):

- *Entre fechas:* BA 0,46–0,53 en los tres casos, ninguno con p < 0,05 (p 0,29–0,72). No cambia.
- *Mismo día, otra concentración:* **inestable.** Base BA 0,50–0,62 (p 0,065–0,37). Sin los 8 extremos sube a C 0,65 (p = 0,015), D 0,62 (p = 0,045) y F 0,68 (p = 0,015); sin los 38 baja a A 0,58 (p = 0,045) y p 0,07–0,23 en las demás.
- Que el resultado "borderline" aparezca o desaparezca según qué espectros se saquen, con un desplazamiento de ±0,05–0,12 de BA, es la señal de que **no hay una separación robusta de especies**; no debe leerse el p = 0,015 como hallazgo (son varias cadenas y esquemas de exclusión probados, sin corrección por comparaciones múltiples).

**Efecto sobre el PLS de concentración** (ST + EC juntos): la cadena C resiste (cociente de RMSE 0,73 → 0,76–0,77; ρ 0,57 → 0,45–0,51; p de ρ ≤ 0,03). La cadena D pierde la señal al descartar los 38 (ρ 0,60 → 0,22; p = 0,17): **parte de la predicción depende de las unidades extremas.**

**Salvedades:** los umbrales (×3, 0,5) son una elección razonable pero propia; las marcas no prueban que el espectro sea defectuoso (un depósito grueso es real) sino que no es representativo de su unidad.

## Anexo: ¿la banda de ~1060 cm⁻¹ viene del medio?

Hipótesis: es el fosfato del BPW (agua peptonada tamponada, con fosfato y peptona). Si lo fuera, los blancos en suero fisiológico (SF, sin fosfato ni peptona) deberían tener la banda mucho más débil, y las muestras en SF también. Banda = máx(1030–1100) − media(1200–1300), en espectros crudos (`banda_1060_por_medio_fecha_portaobjetos.csv`, `banda_1060_medio_comparaciones.csv`).

![Banda 1060 y medio](fig_banda_1060_medio.png)

*(a) Promedios del 14-10 (MirrIR) por grupo. (b) Forma entre 950 y 1250 cm⁻¹, escalada a 0–1. (c) Altura de la banda en todas las fechas (raya = mediana; valores < 10⁻³ recortados).*

- **Los blancos de SF están casi vacíos** (A máx 0,003–0,019; altura de la banda 0,003–0,006), mientras que los blancos de BPW tienen A máx 0,25–0,50 y banda de 0,12–0,28.
- **Las muestras en SF sí tienen la banda**, 6–10 veces más fuerte que su blanco de SF: mediana 0,036 vs 0,003 el 08-10 (p = 0,052; n = 20 vs 2) y 0,030 vs 0,006 el 14-10 (p = 0,60; n = 9 vs 3, poca potencia). Con una sola fecha y pocos blancos es **indicio, no prueba.**
- **A igual fecha y portaobjetos (14-10, MirrIR) la banda es igual de grande en relación con la amida I** en BPW y SF: fracción de la banda sobre A máx 0,852 vs 0,855 (p = 0,86), cociente 1060/1640 de 2,6 vs 2,0 (p = 0,16), posición del máximo 1058,7 vs 1056,8 cm⁻¹ (p = 0,21). Sólo la altura absoluta difiere (0,045 vs 0,030; p = 0,022).
- **La forma de las muestras no es la del blanco de BPW:** posición del máximo 1054,9 vs 1064,5 cm⁻¹, fracción de A máx 0,96 vs 0,57 y cociente 1060/1640 de 1,56 vs 0,83 (p ≈ 0 en todos, todas las fechas). Las muestras en SF no se distinguen de las de BPW (p 0,25–0,75).
- **No es específica del portaobjetos:** la fracción de la banda entre MirrIR y NORMAL cambia de signo según la fecha (p. ej. 0,57 vs 0,87 el 12-11; 1,12 vs 0,80 el 24-11).

**Lectura:** la banda **no se explica por el fosfato del BPW**; aparece también con SF, con otra posición y proporción que el blanco de BPW, y no depende del portaobjetos. Es compatible con un origen en el material depositado (fosfodiéster o polisacárido de la célula o de su matriz), pero **eso no está probado**: faltan blancos de SF en más fechas y portaobjetos y un depósito sin células con el mismo procedimiento. Un blanco de SF del 17-11 (NORMAL, n = 2) tiene A máx 0,87 con amida I de 0,008: parece un artefacto o contaminación y debería repetirse.

## Anexo: calibración univariada de la amplitud contra la concentración

Se usó la absorbancia máxima (1800–900 cm⁻¹) de los 400 espectros ST/EC con concentración nominal (6 fechas, 41 preparaciones, 67 portaobjetos). Código: `ftir_calibracion_amplitud.py`.

![Calibración de amplitud](fig_calibracion_amplitud.png)

*(a) Un punto por espectro, color por fecha; mediana por concentración y ajuste con quiebre. (b) 24-11, mediana y percentiles 10–90 por especie (se omiten los extremos de 1,0–1,7). (c) Reparto de la varianza de log₁₀ A.*

- **Modelo mixto** log₁₀ A ~ concentración + (1 | fecha) + (1 | preparación): pendiente 0,047 ± 0,023 log A por log UFC/mL (p = 0,054) y **R² marginal 4 %.** Con una pendiente lineal única, la concentración casi no explica la amplitud.
- **Reparto de la varianza** (modelo nulo, `calibracion_componentes_varianza.csv`): fecha 2 %, preparación 32 %, portaobjetos dentro de la preparación 13 %, **réplica 53 %.** El punto de depósito domina y la fecha casi no cuenta.
- **La amplitud es plana de 10¹ a 10⁷ y salta en 10⁸–10⁹.** Medianas de log₁₀ A entre −1,26 y −1,49 (A ≈ 0,035–0,055) para concentración 1–7 y −0,46 (A ≈ 0,35) para 8 y 9. Pendiente restringida a concentración ≤ 7: 0,013 ± 0,018 (nula).
- **Ajuste con quiebre:** plano a A = 0,045 hasta c₀ = 6,75 y pendiente 0,31 log A por log UFC/mL después (mejora de AIC de 58 respecto de la recta plana). **Intervalo (bootstrap por preparación, 1000 réplicas): c₀ 3–8,25 (mediana 6,75); P(c₀ ≥ 7) = 0,41.**
- **Límite de detección aproximado** (plateau + 3 DE del tramo plano, DE = 0,35 log): **≈ 10¹⁰ UFC/mL nominal (IC95 % 8,5–25,7; 12 % de las réplicas sin cruce).** Está **por encima del máximo ensayado (9)**, de modo que es una extrapolación, no una medición. El criterio "~10⁸" que usábamos corresponde a donde se ve el salto, no a un límite de detección estadístico.
- **Todo descansa en una fecha.** Sin el 24-11 el quiebre desaparece (c₀ = 3, pendiente −0,006); sin cualquiera de las otras fechas es estable (c₀ = 6,75; LOD 9,4–10,8). En el 24-11, E. coli 10⁸ y Salmonella 10⁹ tienen A máx casi idéntica (0,343 y 0,351, rango 0,30–0,45): **es una meseta alta, no una rampa.** El 08-10 ST 10⁹ tiene 0,004 (n = 1) y el 14-10 ST 10⁹ 0,138 (n = 6, rango 0,007–0,48).
- **¿Concentración o cantidad depositada?** Los datos se parecen más a lo segundo. Por debajo de 10⁷ no hay relación (Spearman por fecha −0,26 a 0,22, salvo 0,53 en el 24-11 por los puntos de 10⁸–10⁹), la réplica explica más de la mitad de la varianza y aparecen A máx de 1,0–1,7 en concentraciones de 10⁴–10⁷. Pero un mismo nivel alto (≈ 0,35) en 12 espectros de 10⁸ y 12 de 10⁹, con rango estrecho, sugiere también **un depósito de capa gruesa más o menos saturado**, no lineal con la concentración. Con estos datos no se puede separar ambos, porque la cantidad depositada no se midió.

**Salvedades:** la concentración nominal es ±1 log, lo que aplana cualquier pendiente (atenuación); con 6 fechas, un solo día sostiene el quiebre, y el IC del LOD es muy ancho. Para calibrar de verdad hacen falta varias fechas con 10⁷–10⁹ y una medida del depósito (peso, área o amida I sobre una banda interna), idealmente con un blanco de medio **sin células** por portaobjetos.

## Anexo: variantes de preprocesamiento (independientes y mezcladas)

Se probaron 12 variantes nuevas y los descriptores de banda sobre las mismas 63 unidades (33 ST, 30 EC, 6 fechas) y los mismos tres esquemas de validación (dejar una fecha fuera, mismo día con otro portaobjetos, mismo día con otra concentración), con el mismo clasificador (PCA 10 + LDA con contracción) y el mismo nulo (200 permutaciones de la etiqueta por preparación dentro de fecha, **misma semilla en todas**). Todas actúan por espectro y sin etiquetas, de modo que no filtran información entre pliegues. Código: `ftir_preproc_variantes.py`, `run_variantes.py`; resultados completos en `preproc_variantes_resultados.csv`.

Cada variante recorta 1800–900 cm⁻¹ y combina: (i) **regresión de interferentes** por espectro (polinomio de orden 2, los dos componentes de vapor y/o el espectro del blanco del mismo día, portaobjetos y medio; se quita lo que explican); (ii) **línea base elástica** opcional; (iii) Savitzky-Golay (11, 3) con derivada 2 o con 0; (iv) normalización SNV, altura de amida I o norma L2; (v) **centrado por fecha** opcional.

![Variantes](fig_preproc_variantes.png)

*Exactitud balanceada por variante y esquema; la marca gris es la media del nulo y el rombo naranja un p < 0,05 sin corregir.*

- **Ninguna variante supera claramente a las cadenas de referencia (D y C)** ni al nulo. Entre fechas todas quedan en BA 0,47–0,57, salvo una (abajo).
- **Mismo día, otro portaobjetos:** las que quitan vapor y/o blanco por regresión (E1, E2, M1, M5) llegan a BA 0,67 contra 0,63 de las cadenas de referencia; el mejor p es 0,075 (E2 y M1). Es el único indicio, y es débil.
- **Mismo día, otra concentración:** 0,45–0,57 en todas; nada mejora sobre las referencias (0,57).
- **La línea base elástica no ayuda** (B1–B3, M2–M4, M6: 0,46–0,57), ni normalizar por amida I o L2. Quitar el blanco por regresión sobre la línea base (M2, M3) empeora respecto de hacerlo sobre la derivada (E2, M1).
- **Los descriptores de banda** (siete razones y posiciones de banda) no discriminan: BA 0,45–0,50 en los tres esquemas.
- **El único p < 0,05 es M1** (E2 + centrado por fecha, entre fechas: BA 0,64, p = 0,035; con otra semilla y 500 permutaciones, 0,030). **No es un hallazgo:** son 13 variantes × 3 esquemas = 39 pruebas sin corregir (se esperan ~2 de p < 0,05 por azar), no sobrevive a Holm, y **desaparece al quitar los 8 espectros extremos** (BA 0,555, p = 0,23) o los 38 marcados (0,547, p = 0,27). Por fecha va de 0,56 a 0,82 y la mitad de las fechas está cerca del azar (`preproc_confirmacion_M1.csv`).

**Lectura:** con estos datos el preprocesamiento no es el cuello de botella. Quitar vapor, blanco, línea base o escala cambia la exactitud en ±0,05–0,10, pero eso está dentro de lo que ya cambia al sacar o poner unos pocos espectros. Sigue sin haber separación robusta de especies; lo coherente con el análisis de potencia (δ ≲ 1) es que **la señal por especie es del orden del ruido entre preparaciones.**

**Salvedades:** 63 unidades de 6 fechas; las variantes se eligieron de antemano pero se miraron todas en los mismos datos (no hay conjunto independiente); el centrado por fecha exige que cada fecha tenga ambas especies; no se probó una corrección de profundidad de penetración (ATR) ni de ondas estacionarias (MirrIR), porque falta confirmar cómo se midió cada portaobjetos.

## Anexo: corrección ATR (profundidad de penetración)

Como las medidas son por ATR (dato aportado por el usuario; no verificado en los archivos), la profundidad de penetración crece con la longitud de onda y exagera las bandas de bajo número de onda respecto de las de alto. Se corrigió multiplicando cada espectro por (número de onda / 1000 cm⁻¹), **después** de quitar vapor, blanco y polinomio (esos aportes no dependen de la profundidad de penetración). Es la corrección de primer orden; no corrige el desplazamiento de bandas por dispersión del índice de refracción. Se repitieron las 12 variantes y las cadenas D y C con y sin ella, con la misma validación y las mismas permutaciones (`ftir_preproc_variantes.py`, `run_variantes_atr.py`, `preproc_variantes_atr_resultados.csv`).

![ATR](fig_preproc_atr.png)

*Cada punto es una configuración y un esquema de validación (42 en total); círculos naranjas: p < 0,05 sin corregir con ATR.*

- **Cambia poco:** la diferencia media de BA es +0,012 (desviación 0,031, rango −0,055 a +0,099) y la correlación entre las versiones con y sin ATR es 0,86.
- **Ningún resultado robusto aparece.** Con ATR hay 2 de 42 con p < 0,05 (esperables por azar): la cadena D entre fechas (BA 0,58, p = 0,025) y la variante línea base + blanco con amida I, otra concentración (BA 0,58, p = 0,0498). La variante M1, que antes tenía p = 0,035, pasa a p = 0,13.
- **Confirmación de la cadena D con ATR** (500 permutaciones, otra semilla; `preproc_confirmacion_D_ATR.csv`): sube a BA 0,58 pero con p = 0,064, y **pasa a 0,45 (p = 0,83) sin los 8 extremos y a 0,51 (p = 0,41) sin los 38 marcados.** No se sostiene.

**Lectura:** corregir por ATR es físicamente correcto y conviene dejarlo en la cadena final, pero no cambia la conclusión: no hay separación robusta de ST y EC con estos datos.

**Salvedades:** el tipo de cristal y el ángulo no se usaron (la corrección de primer orden solo depende del número de onda); no se corrigió el desplazamiento de bandas ni se confirmó con los archivos que todos los portaobjetos se midieron por ATR.

## Anexo: ST vs EC dentro de cada estrato (mismo portaobjetos, medio y fecha; pares a ≤ 1 log)

**Alcance de los análisis anteriores.** Los anexos previos de ST vs EC por unidad, de resta de blanco, de variantes de preprocesamiento, de ATR, de calibración de amplitud y de PLS de concentración **mezclaron portaobjetos (MirrIR y NORMAL) y, en parte, medios (BPW y SF)**, y el esquema "mismo día, otro portaobjetos" entrenaba con un tipo de portaobjetos y probaba con otro. Con el criterio correcto (no mezclar condiciones distintas) esos resultados no son comparables entre sí y deben leerse solo como exploratorios. Este anexo rehace ST vs EC con el diseño estricto; los demás análisis quedan pendientes de rehacerse por estrato.

**Diseño.** Estrato = fecha × portaobjetos × medio. Dentro del estrato, un *par* es una preparación ST y una EC con |diferencia de concentración| ≤ 1 log; nunca se comparan concentraciones más lejanas. El patrón es la diferencia media ST − EC de los pares de entrenamiento (dirección de diferencia de medias, sin clasificador con parámetros libres) y se prueba en cada par que **no comparte ninguna preparación** con los de entrenamiento: acierta si la puntuación del ST supera a la del EC. Nulo exacto: todas las reasignaciones de especie entre las preparaciones del estrato, rehaciendo los pares. Se corrió también con **solo pares de la misma concentración**, que elimina la confusión con la concentración. Cadenas: D, F, E1 + ATR y E2 + ATR (todas con normalización SNV por espectro). Resultados en `estratos_resultados.csv` y `estratos_pares_detalle.csv`; código en `ftir_estratos.py`.

**Qué estratos existen.** Solo 9 estratos tienen ambas especies, con 2–4 preparaciones por especie cada uno: 08-10 (MirrIR, SF); 12-11, 17-11, 24-11 y 25-11 (MirrIR y NORMAL, BPW). El 14-10 solo tiene ST y queda fuera; SF solo existe el 08-10.

**Resultados** (exactitud pareada y p exacto; pares con dif. ≤ 1 log, cadena D / E2 + ATR):

| Estrato | pares de prueba | D | E2 + ATR |
|---|---|---|---|
| 08-10 MirrIR SF | 3 | 0,67 (p 0,50) | 0,67 (p 0,50) |
| 12-11 MirrIR BPW | 5 | 0,80 (p 0,33) | 0,60 (p 0,50) |
| 12-11 NORMAL BPW | 3 | 0,00 (p 1,0) | 1,00 (p 0,33) |
| 17-11 MirrIR BPW | 2 | 1,00 (p 0,50) | 1,00 (p 0,50) |
| 17-11 NORMAL BPW | 2 | 1,00 (p 0,50) | 1,00 (p 0,50) |
| 24-11 MirrIR BPW | 7 | 0,43 (p 0,56) | 0,43 (p 0,50) |
| 24-11 NORMAL BPW | 7 | 0,29 (p 0,65) | 0,29 (p 0,65) |
| 25-11 MirrIR BPW | 8 | 0,62 (p 0,43) | 0,50 (p 0,57) |
| 25-11 NORMAL BPW | 8 | 0,12 (p 0,86) | 0,00 (p 1,0) |

- **Ninguna de las 64 combinaciones con resultado (9 estratos × 4 cadenas × 2 tipos de pares, menos las 8 de 24-11 sin pares de misma concentración) llega a p < 0,05** (el mínimo es 0,25).
- **En los estratos con más pares (24-11 y 25-11) la exactitud está en o por debajo del azar** (0,00–0,62); en 23 de las 64 combinaciones con resultado es < 0,5. Un valor muy por debajo de 0,5 significa que el patrón aprendido con otras preparaciones del día apunta al revés en la preparación probada: **la diferencia entre preparaciones pesa más que la diferencia de especie.**
- Los valores altos (1,00) aparecen en estratos con solo 2 pares, donde el p mínimo alcanzable es 0,25: **no son evidencia.**
- Con pares de **misma concentración** pasa lo mismo (24-11 no tiene pares así: ST en concentraciones impares y EC en pares).

**Potencia.** Con el diseño actual, el p mínimo alcanzable por estrato es 0,25 en 17-11, 0,17 en 12-11 NORMAL, 0,08 en 12-11 MirrIR, 0,05 en 08-10 y ≈ 0,015 en 24-11 y 25-11. Es decir, **solo 24-11 y 25-11 podrían dar un resultado significativo dentro de un día, y no lo dan.** Para poder concluir dentro de una fecha, cada estrato necesita al menos **5–6 preparaciones por especie a la misma concentración (o a ≤ 1 log)**: con 5 pares independientes, el p mínimo con permutación dentro del par es 1/32 ≈ 0,03.

**Lectura:** con las reglas de comparación estrictas **no se encuentra un patrón de ST vs EC que se sostenga dentro de una misma fecha**, y el diseño no permite descartarlo tampoco: la mayoría de los estratos son demasiado pequeños para ser informativos.

**Salvedades:** preparación = promedio de espectros con A máx ≥ 0,03 y blanco disponible (la misma selección que antes); el patrón es una dirección de diferencia de medias, no un clasificador ajustado (con 2–7 pares es lo razonable); los pares de un mismo estrato comparten preparaciones, por lo que el p exacto se calculó reasignando las etiquetas de las preparaciones y no los pares; los dos portaobjetos de una misma fecha son gemelos (misma preparación), no réplicas independientes.

## Anexo: ST vs EC entre fechas, dentro del mismo portaobjetos y medio (etapa 2)

**Diseño.** Después de la etapa 1 (dentro de una fecha), el patrón se entrena con los pares ST–EC de las otras fechas y se prueba en los pares de la fecha retenida, **siempre con el mismo portaobjetos y medio** y con pares a ≤ 1 log dentro de cada fecha (así el desfase entre fechas se cancela dentro del par). Cada fecha pesa igual en el patrón. El estadístico es la exactitud media por fecha retenida; el nulo reasigna la especie entre las preparaciones de cada fecha (2000 permutaciones, rehaciendo los pares). Solo hay estrato entre fechas con BPW: MirrIR y NORMAL, 4 fechas cada uno (12-11, 17-11, 24-11, 25-11); SF existe solo el 08-10 y el 14-10 no tiene EC. Código `ftir_estratos.py` (`cross_date`); resultados en `entre_fechas_estratos_resultados.csv`, `entre_fechas_estratos_robustez.csv` y `entre_fechas_estratos_pares_detalle.csv`.

![Pares entre fechas](fig_entre_fechas_pares.png)

*Cada punto es un par ST–EC de la fecha retenida (cadena D); azul = el patrón de las otras fechas lo clasifica bien.*

**Resultado principal** (16 combinaciones: 2 portaobjetos × 4 cadenas × 2 tipos de pares):

| Portaobjetos | Pares | Cadena D | E1 + ATR | E2 + ATR | Cadena F |
|---|---|---|---|---|---|
| MirrIR | dif. ≤ 1 log | 0,76 (p 0,087) | 0,76 (p 0,099) | 0,44 (p 0,61) | 0,54 (p 0,42) |
| MirrIR | misma concentración | 0,89 (p 0,10) | 0,89 (p 0,099) | 0,64 (p 0,42) | 0,44 (p 0,58) |
| NORMAL | dif. ≤ 1 log | 0,63 (p 0,28) | 0,67 (p 0,26) | 0,77 (p 0,098) | 0,45 (p 0,60) |
| NORMAL | misma concentración | 0,75 (p 0,30) | 0,75 (p 0,29) | 0,75 (p 0,31) | 0,67 (p 0,39) |

- **Ninguna combinación llega a p < 0,05** (mínimo 0,087).
- **MirrIR (cadenas D y E1 + ATR) es la única línea que se repite:** 16 de 22 pares bien con la cadena D, y acierto por encima de 0,5 en las 4 fechas (0,60; 1,0; 0,57; 0,88). Con pares de **la misma concentración** acierta 8 de 9 (0,89), lo que quita la confusión con la concentración, pero con solo 9 pares el p es ≈ 0,09–0,10.
- **NORMAL no lo reproduce:** 9 de 20 pares bien con la cadena D, con 24-11 y 25-11 bajo 0,5 y errores sistemáticos cuando el EC es más concentrado que el ST (0 de 5 pares).
- **Confusión parcial con la concentración:** en MirrIR el patrón acierta 0,71 si el ST es más concentrado y 0,50 si lo es menos; la mayor parte del acierto viene de los pares de igual concentración (0,89).

**Sensibilidad a los espectros extremos** (`entre_fechas_estratos_robustez.csv`). Sin los 8 espectros con A máx > 0,5, MirrIR sube a BA 0,85 con p = 0,016 (cadena D) y 0,021 (E1 + ATR), y sin los 38 marcados queda en p = 0,10 (D) y 0,020 (E1 + ATR); con pares de la misma concentración llega a 1,00 (9 de 9) con p = 0,07–0,10. En NORMAL ningún caso baja de p = 0,14.

**Lectura:** hay una **pista en MirrIR con BPW** (acierto consistente en las 4 fechas, 8 de 9 con la misma concentración y p ≈ 0,02 si se quitan los extremos), que **no aparece en NORMAL** y que **no se puede considerar un hallazgo todavía**: el p de la prueba definida de antemano es 0,087; las exclusiones se probaron después de ver los resultados y en este conjunto ya cambiaron antes otros resultados; se han mirado unas 40 combinaciones sin corregir; y 4 fechas con 2–4 preparaciones por especie son muy pocas. Que NORMAL, con las mismas preparaciones, no lo muestre pide cautela: si la señal fuera de especie, debería verse en ambos (a menos que el portaobjetos la modifique).

**Qué la confirmaría:** más fechas con MirrIR y BPW, con ≥ 5–6 pares de la misma concentración por fecha, y fijar de antemano la cadena (D o E1 + ATR), el tipo de par y el criterio de exclusión; con eso el mismo análisis tendría potencia para decidir.

**Salvedades:** MirrIR y NORMAL de una misma fecha son preparaciones gemelas, no réplicas independientes, así que no se pueden sumar sus evidencias; el p se calcula reasignando especie entre preparaciones dentro de cada fecha; el patrón es una dirección de diferencia de medias, sin parámetros ajustados.

## Anexo: etapa 2 en detalle — datos usados, matrices de confusión, clusters y patrón espectral

Código `ftir_etapa2_detalle.py`; tablas `etapa2_*.csv`. Todo con BPW, cada portaobjetos por separado, cadena D (SG 2.ª derivada, 1900–900 cm⁻¹, SNV) y espectro promedio por unidad.

**Datos usados** (`etapa2_datos_usados.csv`; unidad = fecha, especie, concentración; solo unidades con A máx ≥ 0,03 y blanco disponible):

| Portaobjetos | Fecha | EC (log₁₀ UFC/mL; espectros) | ST (log₁₀ UFC/mL; espectros) |
|---|---|---|---|
| MirrIR | 12-11 | 3, 4, 6 (10) | 3, 4, 6 (6) |
| MirrIR | 17-11 | 4, 6 (9) | 4, 6 (8) |
| MirrIR | 24-11 | 2, 4, 6, 8 (17) | 3, 5, 7, 9 (17) |
| MirrIR | 25-11 | 2, 3, 4, 6 (40) | 2, 3, 4, 6 (35) |
| NORMAL | 12-11 | 3, 4, 6 (5) | 4, 6 (5) |
| NORMAL | 17-11 | 4, 6 (9) | 4, 6 (6) |
| NORMAL | 24-11 | 2, 4, 6, 8 (20) | 3, 5, 7, 9 (18) |
| NORMAL | 25-11 | 2, 3, 4, 6 (38) | 2, 3, 4, 6 (37) |

26 unidades en MirrIR y 25 en NORMAL; 59 pares ST–EC a ≤ 1 log (`etapa2_pares.csv`). Quedan fuera 08-10 (SF, una sola fecha) y 14-10 (solo ST).

**Matrices de confusión por unidad** (`etapa2_matriz_confusion.csv`). El patrón se entrena con los pares de las otras fechas; cada unidad de la fecha retenida se proyecta sobre él, la puntuación se centra por fecha (sin usar etiquetas, pero usa todas las unidades de esa fecha) y se predice ST si es > 0.

| Portaobjetos | Pares de entrenamiento | ST→ST | ST→EC | EC→ST | EC→EC | Exactitud | BA |
|---|---|---|---|---|---|---|---|
| MirrIR | dif. ≤ 1 log | 6 | 7 | 3 | 10 | 0,62 | 0,62 |
| MirrIR | misma concentración | 4 | 5 | 1 | 8 | 0,67 | 0,67 |
| NORMAL | dif. ≤ 1 log | 6 | 6 | 5 | 8 | 0,56 | 0,56 |
| NORMAL | misma concentración | 3 | 5 | 2 | 6 | 0,56 | 0,56 |

BA por fecha (MirrIR, ≤ 1 log): 0,83 / 0,75 / 0,50 / 0,50 en 12-11 / 17-11 / 24-11 / 25-11. Con esta unidad de análisis (26 unidades) el resultado es más débil que con pares (0,76): el patrón detecta la diferencia relativa dentro de un par, pero no clasifica bien una unidad aislada.

![Matrices de confusión](fig_etapa2_matriz_confusion.png)

**Clusters** (`etapa2_clusters_metricas.csv`, `etapa2_clusters_coordenadas.csv`). PCA de 10 componentes sobre las unidades; k-means con k = 2; nulo reasignando la especie dentro de cada fecha (2000 permutaciones).

| Portaobjetos | Espacio | Silueta por especie (p) | ARI k-means vs especie (p) | ARI k-means vs fecha |
|---|---|---|---|---|
| MirrIR | sin centrar | −0,014 (0,35) | 0,003 (0,57) | 0,16 |
| MirrIR | centrado por fecha | −0,010 (0,38) | 0,003 (0,60) | 0,05 |
| NORMAL | sin centrar | −0,017 (0,37) | −0,004 (0,61) | 0,12 |
| NORMAL | centrado por fecha | −0,013 (0,39) | −0,012 (1,00) | 0,01 |

**No hay clusters por especie** en ningún caso; la estructura que existe es de fecha (24-11 se separa en PC1/PC2 sin centrar).

![Clusters](fig_etapa2_clusters.png)

**Patrón espectral y su consistencia entre fechas** (`etapa2_patron_espectral.csv`, `etapa2_patron_consistencia.csv`). Coseno medio entre los patrones ST − EC de cada par de fechas: MirrIR 0,38 (nulo 95 % = 0,37; p = 0,048; los 6 cosenos son positivos, 0,16–0,53); NORMAL 0,08 (p = 0,23; 24-11 va en sentido contrario a las demás). El patrón es difuso: ninguna zona contigua de ≥ 3 puntos es consistente en las 4 fechas en MirrIR; en NORMAL solo 1600,6–1604,5 cm⁻¹. El ≈ 70 % de la energía del patrón promedio cae en 1180–900 cm⁻¹ en ambos portaobjetos (MirrIR 0,40 + 0,28; NORMAL 0,43 + 0,23), zona que ya se mostró ligada al medio y a la banda de 1060 cm⁻¹ (anexos anteriores), por lo que no se puede atribuir a la especie.

![Patrón espectral](fig_etapa2_patron_espectral.png)

**Lectura y salvedades.** Los clusters no separan especies y las matrices de confusión por unidad son modestas (BA 0,62 en MirrIR, 0,56 en NORMAL, con 26 y 25 unidades: un intervalo de ±0,2 no excluiría el azar). La consistencia del patrón en MirrIR (p = 0,048) es una prueba más entre muchas, sin corregir, y se apoya en una zona de 1180–900 cm⁻¹ que es compatible con el medio. Es una pista, no un hallazgo; la confirmación requiere el experimento descrito en el anexo anterior.

## Anexo: ST, mezcla, BPW y enjuague de pollo (comparaciones entre clases)

Pausadas las pruebas ST vs EC. Código `ftir_clases.py`, `ftir_clases_analisis.py` (tablas `clases_*.csv`) y `ftir_clases_figuras.py`. Se mantienen las reglas: solo BPW, mismo portaobjetos, concentraciones a ≤ 1 log (la mezcla cuenta con su rango, p. ej. 10²⁻³), primero dentro de la misma fecha, cadena D aplicada a cada espectro por separado. Se descartan espectros con A máx < 0,03 (en la mezcla del 24-11 NORMAL no queda ninguno). **Estadístico por par:** distancia entre los espectros promedio de las dos preparaciones; **p:** reasignación de las réplicas entre ambas (exacta si cabe). Esto prueba que las dos *preparaciones* difieren más que sus réplicas; con una preparación por celda no separa clase de preparación. Con 2–4 réplicas el p mínimo posible es 0,03–0,1.

**Qué se puede probar (inventario).**

| Comparación | Fechas en común (BPW) | Resultado |
|---|---|---|
| ST vs enjuague sin inocular | ninguna (enjuague: 18-11 y 27-11; ST: 14-10, 12-11, 17-11, 24-11, 25-11) | no se puede probar dentro de una fecha; solo exploración entre fechas |
| ST vs enjuague inoculado | ninguna (inoculado: solo 27-11) | ídem |
| ST vs mezcla | 17-11 y 24-11 | 6 pares, ninguno con p < 0,05 (p 0,10–0,75; razón 0,7–2,2) |
| ST vs BPW | 12-11, 17-11, 24-11, 25-11 (ambos portaobjetos) | 20 de 25 comparaciones con p < 0,05 (razón mediana 3,1) |
| Enjuague sin inocular vs inoculado | 27-11, ambos portaobjetos | 4 pares del mismo nivel, ninguno con p < 0,05 |

**Enjuague sin inocular vs inoculado (27-11).** Hay dos niveles de amplitud: bajo (sin inocular 10⁷, A ≈ 0,03; inoculado 10⁶, A ≈ 0,04) y alto (10⁹ y 10⁸, A ≈ 0,37). El 99 % de la varianza (PC1) separa los niveles; la clase no aparece. A igual nivel: MirrIR bajo p = 0,057 (razón 2,0; el sin inocular tiene solo 3 espectros), MirrIR alto p = 0,17 (1,35), NORMAL bajo p = 0,46 (1,05), NORMAL alto p = 0,11 (1,77). Entre niveles la razón es 2,9–3,6 (p = 0,029, el mínimo posible). La diferencia inoculado − sin inocular no se repite entre los portaobjetos gemelos (coseno 0,49 en el nivel bajo y −0,36 en el alto) y en el nivel alto solo un 2–3 % de los números de onda supera 3 errores estándar. Con esto no se distingue el enjuague inoculado del sin inocular.

![Enjuague](fig_clases_enjuague.png)

**Mapa a nivel alto** (`clases_distancias_nivel_alto_*.csv`): los enjuagues del 27-11 (sin inocular 10⁹ e inoculado 10⁸) están a 1,3–1,8 entre sí y a 9,5–12 del enjuague del 18-11, y a 14–23 de todas las preparaciones de ST, EC y mezcla. La mezcla 10⁸ del mismo 27-11 está a 18–23 de ambos enjuagues, de modo que no es un efecto de fecha: el enjuague (matriz de pollo) se separa del cultivo puro, y la inoculación con Salmonella no se ve por encima de eso. Faltan datos para saber cuánta flora nativa tiene el enjuague inoculado.

![Distancias](fig_clases_distancias_alto.png)

**ST vs BPW no es específico de Salmonella.** El blanco tiene una amplitud unas 5–8 veces mayor (A máx ≈ 0,3 frente a 0,04–0,06) que las preparaciones de baja concentración. E. coli frente al mismo blanco da 20 de 26 con p < 0,05 y el patrón (ST − BPW) se parece al (EC − BPW) con un coseno mediano de 0,99 (`clases_control_ST_EC_vs_blanco.csv`): lo que separa del blanco es «cultivo frente a medio», no la especie.

![Resumen](fig_clases_resumen.png)

**ST vs enjuague (exploratorio, entre fechas, `clases_cruce_fechas.csv`).** A nivel bajo, ST–enjuague sin inocular (distancia mediana 6,7 en MirrIR y 4,5 en NORMAL) no es mayor que ST–ST entre fechas (9,5 y 6,3) ni EC–EC (5,4 y 5,8). A nivel alto ST–enjuague es 16–21, frente a 7–13 de ST–ST (solo 1–2 pares). El efecto fecha no se puede separar de la clase porque ninguna fecha tiene ambas.

**Salvedades.** Una sola preparación por clase y concentración en cada fecha; los dos portaobjetos de una fecha son gemelos, no réplicas independientes; el «nivel de amplitud» (A máx ≥ 0,2) es un criterio mío a posteriori; la concentración del enjuague sin inocular es un recuento de flora total (no Salmonella) y la del inoculado es el inóculo, por lo que el pareo a ≤ 1 log es nominal.

## Anexo: efecto de descartar espectros de baja absorbancia (barrido de umbral)

Código `ftir_umbral.py` (análisis) y `ftir_umbral_figuras.py` (figura); tablas `umbral_pares.csv` (un par por fila), `umbral_resumen.csv`, `umbral_cruce_fechas.csv` y `umbral_datos_restantes.csv`. Es el mismo filtro que el control «Absorbancia mínima (A máx)» del dashboard v7.3.0: se descartan **por espectro** los que tienen A máx (1800–900 cm⁻¹) < umbral; los blancos BPW quedan exentos. Umbrales: sin filtro, 0,03, 0,05, 0,07, 0,10, 0,15, 0,20 y 0,30. Se mantienen las condiciones de los anexos anteriores: solo BPW, mismo portaobjetos, misma fecha, concentraciones a ≤ 1 log, cadena D por espectro, p por reasignación de réplicas, y solo pares del mismo nivel de amplitud (alto = A máx mediana ≥ 0,2, calculada con los espectros que quedan). Cada preparación necesita ≥ 2 espectros para entrar a una prueba (en el anexo anterior ST 3 vs mezcla 2,5 entraba con 1 espectro; por eso allí eran 6 pares y aquí 5 al umbral 0,03).

| Comparación | Umbral | Pares | p < 0,05 | Razón mediana | p mínimo |
|---|---|---|---|---|---|
| ST vs BPW | sin filtro / 0,03 / 0,05 / 0,07 / 0,10 / 0,15 / 0,20 / 0,30 | 26 / 25 / 20 / 10 / 6 / 5 / 5 / 3 | 25 / 20 / 18 / 9 / 6 / 5 / 5 / 3 | 3,45 / 3,06 / 2,97 / 2,79 / 2,89 / 2,93 / 2,93 / 3,01 | 0,000 |
| E. coli vs BPW (control) | ídem | 26 / 23 / 18 / 10 / 7 / 5 / 5 / 5 | 26 / 20 / 14 / 9 / 6 / 4 / 4 / 4 | 3,67 / 3,36 / 3,12 / 3,06 / 3,01 / 3,01 / 3,01 / 3,01 | 0,000 |
| ST vs mezcla | sin filtro / 0,03 / 0,05 / ≥ 0,07 | 9 / 5 / 2 / 0 | 1 / 0 / 0 / – | 1,22 / 1,35 / 1,35 / – | 0,048 / 0,10 / 0,20 / – |
| Enjuague inoculado vs sin inocular | sin filtro / 0,03 / 0,05 / 0,07–0,30 | 4 / 4 / 3 / 2 | 1 / 0 / 0 / 0 | 1,56 / 1,56 / 1,35 / 1,56 | 0,029 / 0,057 / 0,114 / 0,114 |

![Barrido de umbral](fig_umbral_barrido.png)

**Lectura.**
- **ST vs BPW** se mantiene separado a todos los umbrales (razón mediana ≈ 2,8–3,1; 3 de 3 pares con p < 0,05 al umbral 0,30), pero E. coli frente al mismo blanco se comporta igual (razón 3,0–3,7), de modo que no es una señal específica de Salmonella: sigue siendo «cultivo frente a medio». Al subir el umbral quedan solo 3–7 pares.
- **ST vs mezcla** no llega nunca a una separación estable: con filtro ningún par tiene p < 0,05 y desde 0,07 no queda ningún par (la mezcla pierde espectros: 56 → 26 con 0,07 y 8 con 0,30). El único p < 0,05 sin filtro (0,048) es el mínimo de 9 pruebas.
- **Enjuague inoculado vs sin inocular** no se separa a ningún umbral. Sin filtro hay un par con p = 0,029 (MirrIR, nivel bajo, razón 2,3), que al descartar espectros de A máx < 0,03 pasa a p = 0,057 (el sin inocular queda con 3 espectros) y desaparece de los pares siguientes. Desde 0,07 quedan solo los dos pares del nivel alto (27-11, 10⁹ vs 10⁸, ambos portaobjetos; razón 1,35–1,77, p = 0,11–0,17), idénticos en todos los umbrales porque esos espectros no se descartan (A máx ≈ 0,37).
- **ST vs enjuague (entre fechas)**: sin filtro y a 0,03 la distancia mediana ST–enjuague (5,0–7,6 ST–EN; 6,5–14,7 ST–EI) es del orden de la que hay entre fechas dentro de la misma clase (ST–ST 6,5–8,9; EC–EC 5,0–5,7). A partir de 0,05 sube a 14–20, pero las referencias del mismo tipo caen a 1–3 pares (ST–ST 12,9 con 3 pares a 0,07 y con 1 par desde 0,10; EC–EC 2 pares a 0,07 y 1 par a 0,10), así que no hay con qué comparar. Además, ninguna fecha tiene ST y enjuague juntos: el efecto fecha sigue confundido con la clase.

**Datos que quedan** (`umbral_datos_restantes.csv`; preparaciones con ≥ 1 espectro / espectros): ST 29/195 (sin filtro), 26/74 (0,05), 14/33 (0,10), 6/18 (0,30); EC 26/180, 21/72, 13/34, 6/20; mezcla 14/56, 10/32, 6/18, 2/8; enjuague sin inocular 10/40, 8/23, 6/18, 5/15; enjuague inoculado 4/16, 3/10, 3/9, 2/8. Entre 0,03 y 0,05 se pierde casi la mitad de los espectros de ST y EC (140 → 74 y 148 → 72) porque están justo en la zona de A máx 0,03–0,06.

**Conclusión y salvedades.** Subir el umbral no hace aparecer ninguna diferencia que no estuviera: ST vs mezcla y enjuague inoculado vs sin inocular no son significativos a ningún umbral, y lo único que sobrevive (ST vs BPW) tampoco distingue la especie. Lo que cambia es cuánta evidencia queda: de 4–26 pares sin filtro a 0–7 con 0,10 o más, con p mínimos posibles de 0,01–0,1, de modo que «no se separa» a umbral alto significa sobre todo «no hay datos suficientes». Los umbrales se recorrieron todos y no se eligió uno a posteriori; las pruebas no están corregidas por comparaciones múltiples. Una preparación por celda y fecha, portaobjetos gemelos no independientes, y el nivel 0,2 es un criterio mío a posteriori.

## Anexo: tope superior de absorbancia (descartar los espectros con A máx alto)

Contrapartida del anexo anterior. Código `ftir_tope.py` (análisis) y `ftir_tope_figuras.py` (figura); tablas `tope_pares.csv`, `tope_resumen.csv`, `tope_cruce_fechas.csv` y `tope_datos_restantes.csv`. Se conservan **por espectro** solo los que tienen A máx (1800–900 cm⁻¹) ≤ tope; topes: sin tope, 1,0, 0,5, 0,30, 0,20, 0,15, 0,10, 0,07 y 0,05. Mismas condiciones que antes (solo BPW, misma fecha y portaobjetos, ≤ 1 log, cadena D por espectro, p por reasignación de réplicas, pares del mismo nivel, ≥ 2 espectros por preparación). La tabla y la figura son **sin piso inferior** y con los blancos BPW sin recortar (el dashboard los exime). Variantes en `tope_resumen.csv`: con piso 0,03 y con los blancos recortados al mismo tope.

| Comparación | Pares / con p < 0,05 / razón mediana, por tope (sin tope · 1,0 · 0,5 · 0,30 · 0,20 · 0,15 · 0,10 · 0,07 · 0,05) |
|---|---|
| ST vs BPW | 26/25/3,45 · 26/25/3,76 · 26/25/3,76 · 24/22/4,00 · 24/22/3,81 · 24/22/3,81 · 24/21/3,81 · 24/21/3,81 · 24/20/3,60 |
| E. coli vs BPW (control) | 26/26/3,67 · 26/25/3,78 · 26/24/3,74 · 24/22/3,83 · 24/22/3,83 · 24/21/3,77 · 24/21/3,65 · 24/20/3,54 · 19/18/3,76 |
| ST vs mezcla | 9/1/1,22 · 10/1/1,24 · 10/1/1,24 · 10/1/1,24 · 9/1/1,27 · 9/1/1,27 · 8/1/1,43 · 8/1/1,48 · 7/0/1,48 |
| Enjuague inoculado vs sin inocular | 4/1/1,56 · 4/1/1,56 · 4/1/1,56 · 2/1/1,68 · 2/1/1,68 · 2/1/1,55 · 2/1/1,63 · 2/1/1,65 · 2/1/1,52 |

![Barrido de tope](fig_tope_barrido.png)

**Lectura.**
- **El tope casi no cambia nada, porque la mayoría de los espectros ya es de A máx bajo** (mediana de ST y EC ≈ 0,045; 75 % bajo 0,07). Con tope 0,07 quedan 151 de 195 espectros de ST y 136 de 180 de EC; con 0,05, 121 y 108. Los espectros altos (> 0,3) son pocos, sobre todo del enjuague (EN 40 → 25 espectros, EI 16 → 8 con tope 0,30) y de algunos puntos de ST/EC.
- **ST vs BPW** sigue separado a todos los topes (20–25 de 24–26 pares), pero E. coli frente al mismo blanco da lo mismo (18–25 de 19–26): no es específico de especie. Además el blanco tiene A máx ≈ 0,3, así que al recortar solo las muestras se compara un espectro de A ≈ 0,05 con uno de A ≈ 0,3, y la diferencia de amplitud basta para separarlos. Al recortar también los blancos solo sobreviven con topes ≥ 0,30 (con 0,30 quedan 9 pares y siguen separados, 9/9 en ST y 9/9 en EC); con topes menores no queda blanco con ≥ 3 espectros.
- **ST vs mezcla**: el único par con p < 0,05 es ST 3 vs mezcla 4,5, 24-11 NORMAL (p = 0,048, razón 1,76), y desaparece con tope 0,05. Con piso 0,03 ese par ya no existe, porque la mezcla del 24-11 NORMAL tiene todos sus espectros bajo 0,03: la única evidencia a favor de una diferencia descansa en espectros casi planos. Con piso 0,03 ningún par es significativo a ningún tope.
- **Enjuague inoculado vs sin inocular**: el par con p = 0,029 (el mínimo posible, 1/70) es el del nivel bajo del 27-11 MirrIR (inoculado 10⁶ vs sin inocular 10⁷, razón 2,3) y se mantiene a todos los topes, pero su gemelo en NORMAL da p = 0,46 (razón 1,05) y con piso 0,03 pasa a p = 0,057, porque depende de un espectro del sin inocular bajo 0,03. Con tope ≤ 0,30 solo quedan 2 pares (los del nivel bajo). Es una pista débil, no replicada entre portaobjetos.
- **ST vs enjuague (entre fechas)**: al recortar lo alto, la distancia mediana ST–enjuague sin inocular es 4,6–5,0 (sin piso) frente a 6,3–6,6 de ST–ST y 3,5–4,8 de EC–EC entre fechas; es decir, a nivel bajo ST y el enjuague no están más lejos que una misma clase entre fechas. El 27-11 no tiene ST, así que sigue confundido con la fecha.

**Datos que quedan** (preparaciones/espectros, sin piso; ver `tope_datos_restantes.csv`): ST 29/195 (sin tope), 27/177 (0,30), 26/151 (0,07), 26/121 (0,05); EC 26/180, 24/160, 24/136, 24/108; mezcla 14/56, 14/48, 11/30, 9/24; enjuague sin inocular 10/40, 7/25, 6/21, 6/17; enjuague inoculado 4/16, 2/8, 2/7, 2/6.

**Conclusión y salvedades.** Quitar lo de absorbancia alta no abre ninguna diferencia: ST vs mezcla y enjuague inoculado vs sin inocular siguen sin separarse de forma replicada, y ST vs BPW sigue siendo «cultivo contra medio». Esta mitad del barrido deja un conjunto de preparaciones casi idéntico al original (el nivel alto aporta pocas preparaciones), por lo que sus resultados son sobre todo los de los espectros de baja absorbancia, que son los más ruidosos; para saber si la absorbancia alta ayuda hay que mirarla sola (por ejemplo, solo A ≥ 0,2), que tiene muy pocas preparaciones (3–7 por clase). Las pruebas no están corregidas por comparaciones múltiples; una preparación por celda y fecha, portaobjetos gemelos no independientes.
