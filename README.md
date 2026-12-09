# microorganismos-uai
repositorio para el estudio de microorganismos

## Contenido

Análisis de espectros FTIR (JASCO FT/IR-4600, ATR PRO ONE) de *Salmonella* (ST), *E. coli* (EC), mezclas y enjuagues de pollo. Objetivos: detección de presencia y diferenciación ST vs EC.

| Directorio | Contenido |
|---|---|
| [`dashboard_ftir/`](dashboard_ftir/) | Dashboard en un solo archivo HTML (sin instalar nada, funciona sin conexión): carga de planillas JASCO, preprocesamiento por bloques, outliers, PCA / t-SNE / UMAP en 2D y 3D. |
| [`inventario_datos/`](inventario_datos/) | Inventario de las 10 planillas (612 espectros, 121 condiciones), cuaderno que lo generó y repaso de técnicas de preprocesamiento y visualización. |

Los datos crudos (`.xlsx`) no están en este repositorio.
