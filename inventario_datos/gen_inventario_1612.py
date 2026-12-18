"""Genera inventario_espectros_1612.csv: una fila por espectro de la planilla del 16-12-2026
(`1612.xlsx`, enjuagues de pollo), con las mismas columnas y métricas que inventario_espectros_FTIR.csv.

Uso, desde la raíz de bacterias-uai:
    .venv/Scripts/python microorganismos-uai/inventario_datos/gen_inventario_1612.py [ruta_de_1612.xlsx]

POR QUE UN ARCHIVO APARTE: igual que con 1512, el caché .cache_ftir/spectra_both.npz indexa por POSICION
sobre las 612 filas del inventario principal y los motores de fase 1 y 2 dependen de ese orden. Añadir filas
ahí rompería construir_cache.py. Este CSV es solo para el dashboard (Guía y metadatos).

CONTENIDO: 80 hojas = BLANCO BPW (8) + ENJUAGUE 10E{4,6,8} (24) + EN EC 10E{5,7,9} (24) +
EN ST 10E{7,9,11} (24), cada combinación en MIRRIR y NORMAL con 4 lecturas. Eje idéntico en las 80
(1869 puntos), 32 acumulaciones, sin espectros duplicados.

LO QUE DICEN LAS HOJAS Y LO QUE SE DEDUCE
  - portaobjetos y concentración: ESCRITOS en el nombre de hoja, no inferidos.
  - medio BPW: escrito en los blancos («BLANCO BPW»); en los enjuagues se asigna BPW porque el enriquecimiento
    es en BPW, igual que las filas de enjuague del inventario principal. Supuesto declarado en la nota.
  - `replica` 1-4: son LECTURAS DEL MISMO DEPÓSITO, no preparaciones independientes (una preparación por celda).
    Está en la nota de cada fila para que nadie las cuente como réplicas biológicas.

SIGNIFICADO DE LA CONCENTRACION (confirmado por el usuario el 17-12-2026)
  ENJUAGUE            -> recuento de flora natural total
  EN EC / EN ST       -> INÓCULO de la bacteria añadida, no el recuento total
  Difiere de lo registrado para los enjuagues del 27-11 (recuento total, confirmado el 03-12-2026). No se
  extiende esta lectura a otras fechas.

COLUMNA NUEVA `posicion_bloque`
  Cada clase se midió en un bloque seguido (EC 15-43 min, ST 59-86, ENJUAGUE 98-134) y dentro de cada bloque
  las tres concentraciones en orden creciente. `posicion_bloque` es 1, 2 o 3 según ese orden. El análisis
  (analisis_1612/) mostró que los espectros se agrupan por esta variable y no por la clase: silueta +0,480
  por posición contra -0,027 por clase. Se incluye para que se pueda filtrar y verlo en el dashboard.
"""
import pathlib, re, sys
import numpy as np, pandas as pd, openpyxl

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / '.claude/skills/ftir-datos/scripts'))
from construir_cache import leer_hoja

SALIDA = pathlib.Path(__file__).resolve().parent / 'inventario_espectros_1612.csv'
ORIGEN = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (
    pathlib.Path.home() / '.claude/uploads/20231a30-746d-43ad-bf91-8256a6cbb3e8/8641b923-1612.xlsx')
ARCHIVO, FECHA = '1612', '2026-12-16'

COLS = ['archivo', 'fecha', 'hoja', 'tipo', 'conc_log10_nominal', 'portaobjetos', 'medio', 'replica', 'version',
        'tratamiento', 'posicion_bloque', 'acumulaciones', 'gain', 'A_max_1800_900', 'altura_1640', 'altura_1540',
        'altura_1080', 'altura_2920', 'altura_3300', 'ruido_2000_2200', 'CO2_2300_2400', 'SNR_amideI', 'nota',
        'concentracion_significado', 'grupo_enjuague']

ORDEN_CONC = {'Enjuague': [4, 6, 8], 'Enjuague inoculado con EC': [5, 7, 9], 'Enjuague inoculado con ST': [7, 9, 11]}
TIPO = {'ENJUAGUE': 'Enjuague', 'EN EC': 'Enjuague inoculado con EC', 'EN ST': 'Enjuague inoculado con ST'}
SIGNIF = {
    'Enjuague': 'Recuento de flora total del enjuague (UFC/mL); no es Salmonella',
    'Enjuague inoculado con EC': 'Inóculo de E. coli añadido al enjuague (UFC/mL, ±1 log); el recuento total es ese inóculo MÁS la flora natural, que no se informó',
    'Enjuague inoculado con ST': 'Inóculo de Salmonella añadido al enjuague (UFC/mL, ±1 log); el recuento total es ese inóculo MÁS la flora natural, que no se informó',
}
GRUPO = {
    'Enjuague': 'Enjuague sin inocular: comparación; presencia de Salmonella no asumida',
    'Enjuague inoculado con EC': 'Enjuague inoculado con E. coli',
    'Enjuague inoculado con ST': 'Enjuague inoculado con Salmonella',
}
N_LECTURA = ('las 4 hojas numeradas de cada grupo son lecturas del MISMO depósito, no preparaciones '
             'independientes: hay una preparación por celda y nada es evaluable estadísticamente')
N_BLOQUE = ('cada clase se midió en un bloque seguido y las concentraciones en orden creciente, así que clase, '
            'hora de medición y posición en el bloque están confundidas')
N_MEDIO = 'medio BPW no escrito en la hoja para los enjuagues; asignado por el enriquecimiento, es un supuesto'
N_POS3 = ('3ª medición de su bloque: absorbancia al nivel del blanco de BPW y espectro casi idéntico al de las '
          'otras dos clases en la misma posición (r +0,997); dominado por la película de medio, no por la muestra')


def meta_hoja(ws):
    m = {}
    for r in ws.iter_rows(values_only=True, max_col=2, min_row=1870):
        if r and isinstance(r[0], str) and len(r) > 1:
            m[r[0].strip()] = r[1]
    return m


def clasifica(hoja):
    """(tipo, conc, portaobjetos, replica, posicion, notas)"""
    s = re.sub(r'\s+', ' ', str(hoja).upper().strip())
    m = re.match(r'BLANCO BPW (MIRRIR|NORMAL) ([1-4])$', s)
    if m:
        return 'Blanco', '', m.group(1), int(m.group(2)), '', [N_LECTURA]   # el blanco no pertenece a ningún bloque
    m = re.match(r'(EN EC|EN ST|ENJUAGUE) 10E(\d+) (MIRRIR|NORMAL) ([1-4])$', s)
    if not m:
        raise ValueError(f'nombre de hoja no reconocido: {hoja!r}')
    tipo, conc, porta, rep = TIPO[m.group(1)], int(m.group(2)), m.group(3), int(m.group(4))
    pos = ORDEN_CONC[tipo].index(conc) + 1
    notas = [N_LECTURA, N_BLOQUE, N_MEDIO] + ([N_POS3] if pos == 3 else [])
    # texto y no número: con tres valores discretos el dashboard pinta una leyenda de 3 colores en vez de una
    # barra continua, que es lo que hace legible el hallazgo de un vistazo. `sortKey` los ordena por el dígito.
    return tipo, conc, porta, rep, f'{pos}ª del bloque', notas


if not ORIGEN.exists():
    sys.exit(f'ERROR: no existe {ORIGEN}')
filas, espectros, x = [], [], None
wb = openpyxl.load_workbook(ORIGEN, read_only=True, data_only=True)
for ws in wb.worksheets:
    par = leer_hoja(ws)
    if par is None:
        continue
    xx, y = par
    if x is None:
        x = xx
    assert len(xx) == 1869 and np.allclose(xx, x, atol=2e-4), f'{ws.title}: otro eje'
    md = meta_hoja(ws)
    tipo, conc, porta, rep, pos, notas = clasifica(ws.title)
    filas.append(dict(archivo=ARCHIVO, fecha=FECHA, hoja=ws.title, tipo=tipo, conc_log10_nominal=conc,
                      portaobjetos=porta, medio='BPW', replica=rep, version='', tratamiento='sin tratamiento',
                      posicion_bloque=pos, acumulaciones=md.get('Accumulation'), gain=md.get('Gain'),
                      nota='; '.join(notas), concentracion_significado=SIGNIF.get(tipo, ''),
                      grupo_enjuague=GRUPO.get(tipo, '')))
    espectros.append(y)
wb.close()

A = np.vstack(espectros)
w = lambda a, b: (x >= a) & (x <= b)
base = A[:, w(1750, 1800)].min(1)
d = pd.DataFrame(filas)
d['A_max_1800_900'] = A[:, w(900, 1800)].max(1)
for col, (a, b) in {'altura_1640': (1620, 1680), 'altura_1540': (1520, 1565), 'altura_1080': (1040, 1115),
                    'altura_2920': (2900, 2940), 'altura_3300': (3200, 3400)}.items():
    d[col] = A[:, w(a, b)].max(1) - base
xw = x[w(2000, 2200)]
d['ruido_2000_2200'] = [float(np.std(r - np.polyval(np.polyfit(xw, r, 1), xw))) for r in A[:, w(2000, 2200)]]
d['CO2_2300_2400'] = A[:, w(2300, 2400)].max(1) - A[:, w(2300, 2400)].min(1)
d['SNR_amideI'] = d.altura_1640 / d.ruido_2000_2200
for c in ('A_max_1800_900', 'altura_1640', 'altura_1540', 'altura_1080', 'altura_2920', 'altura_3300',
          'ruido_2000_2200', 'CO2_2300_2400', 'SNR_amideI'):
    d[c] = d[c].round(4)
d['replica'] = pd.to_numeric(d.replica, errors='coerce')   # igual que el inventario principal (1.0, no 1)
d = d[COLS]

assert len(d) == 80, len(d)
assert set(d.tipo) == {'Blanco'} | set(TIPO.values()), set(d.tipo)
assert (d[d.tipo != 'Blanco'].posicion_bloque.isin(['1ª del bloque', '2ª del bloque', '3ª del bloque'])).all()
assert d.groupby(['tipo', 'conc_log10_nominal', 'portaobjetos'], dropna=False).size().eq(4).all()
d.to_csv(SALIDA, index=False, encoding='utf-8')
print(f'Escrito {SALIDA} con {len(d)} filas')
print(d.groupby(['tipo', 'conc_log10_nominal', 'portaobjetos'], dropna=False).size().to_string())
