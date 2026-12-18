"""Genera inventario_espectros_1512.csv: una fila por espectro de las planillas del 15-12-2026
(`uc christus_1512.xlsx` y `1512.xlsx`), con las mismas columnas y métricas que inventario_espectros_FTIR.csv.

Uso, desde la raíz de bacterias-uai:
    PYTHONUTF8=1 .venv/Scripts/python microorganismos-uai/inventario_datos/gen_inventario_1512.py [carpeta_con_las_planillas]

POR QUE UN ARCHIVO APARTE y no filas nuevas en inventario_espectros_FTIR.csv: el caché .cache_ftir/spectra_both.npz
indexa por POSICION sobre las 612 filas de ese inventario, y los motores de fase 1 y 2 dependen de ese orden.
Añadir filas ahí rompería construir_cache.py y los análisis. Este CSV es solo para el dashboard (Guía y metadatos).

Métricas, idénticas a las del inventario principal (notebook.ipynb, celda 29): alturas = máximo de la ventana menos
el mínimo de 1750-1800; ventanas 1620-1680, 1520-1565, 1040-1115, 2900-2940 y 3200-3400 (las tres últimas se
verificaron reproduciendo el inventario existente desde el caché, diferencia máxima 5e-5 = redondeo).

SUPUESTOS DECLARADOS sobre los metadatos de UC CHRISTUS (las hojas no los dicen):
  - medio: las hojas de UC no nombran el medio. Se asigna BPW a la ST y al blanco, porque el usuario describe ese
    blanco como «blanco BPW tratado». Es un supuesto, queda escrito en la nota de cada fila. El portaobjetos vacío
    lleva «no aplica».
  - concentración: desconocida (el usuario supone > 10^9 UFC/mL). Se deja vacía, no se inventa.
  - La columna `tratamiento` distingue UC («UC CHRISTUS (etanol y agua)») del resto («sin tratamiento»): son
    protocolos distintos y el usuario indicó el 16-12-2026 que no deben compararse.
"""
import pathlib, re, sys
import numpy as np, pandas as pd, openpyxl

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / '.claude/skills/ftir-datos/scripts'))
from construir_cache import leer_hoja
SALIDA = pathlib.Path(__file__).resolve().parent / 'inventario_espectros_1512.csv'
ORIGEN = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / 'Downloads'
PLANILLAS = {'uc christus_1512': 'uc christus_1512.xlsx', '1512': '1512.xlsx'}
FECHA = '2026-12-15'
COLS = ['archivo', 'fecha', 'hoja', 'tipo', 'conc_log10_nominal', 'portaobjetos', 'medio', 'replica', 'version',
        'tratamiento', 'acumulaciones', 'gain', 'A_max_1800_900', 'altura_1640', 'altura_1540', 'altura_1080',
        'altura_2920', 'altura_3300', 'ruido_2000_2200', 'CO2_2300_2400', 'SNR_amideI', 'nota',
        'concentracion_significado', 'grupo_enjuague']
NOTA_UC = ('sesión UC CHRISTUS: muestra tratada con etanol y agua; protocolo distinto del resto del proyecto, '
           'no comparar con las otras fechas; medio no escrito en la hoja, asignado BPW como supuesto')
NOTA_PO = 'portaobjetos vacío, sin depósito: control del sustrato, no pasó por el tratamiento'
NOTA_15 = 'planilla del 15-12-2026; cada espectro está dos veces, en versión ORIGINAL y CORREGIDA'


def meta_hoja(ws):
    m = {}
    for r in ws.iter_rows(values_only=True, max_col=2, min_row=1870):
        if r and isinstance(r[0], str) and len(r) > 1: m[r[0].strip()] = r[1]
    return m


def clasifica(archivo, hoja):
    """(tipo, conc, portaobjetos, medio, replica, version, tratamiento, nota)"""
    s = re.sub(r'\s+', ' ', str(hoja).upper().strip())
    porta = 'MIRRIR' if 'MIRRIR' in s else ('NORMAL' if 'NORMAL' in s else 'sin indicar')
    # la planilla 1512 escribe «ORIGINA;» en ocho hojas: es un error de tipeo, no otra versión
    version = 'CORREGIDO' if 'CORREG' in s else ('ORIGINAL' if 'ORIGINA' in s else '')
    resto = re.sub(r'\s*(CORREGIDO|ORIGINAL|ORIGINA;?)\s*$', '', s).strip()
    m = re.search(r'10E(\d)', resto); conc = m.group(1) if m else ''
    r = re.search(r'(\d+(?:\.\d+)?)\s*$', resto); replica = r.group(1) if r else ''
    if archivo == 'uc christus_1512':
        trat, nota = 'UC CHRISTUS (etanol y agua)', NOTA_UC
        if resto.startswith('PO'): tipo, medio, nota = 'Portaobjetos vacío', 'no aplica', NOTA_PO
        elif resto.startswith('BLANCO'): tipo, medio = 'Blanco', 'BPW'
        elif resto.startswith('ST'): tipo, medio = 'Salmonella (ST)', 'BPW'
        else: raise ValueError(hoja)
    else:
        trat, medio, nota = 'sin tratamiento', 'BPW', NOTA_15
        if resto.startswith('BLANCO'): tipo = 'Blanco'
        elif resto.startswith('ST'): tipo = 'Salmonella (ST)'
        elif resto.startswith('EC'): tipo = 'E. coli (EC)'
        else: raise ValueError(hoja)
    return tipo, conc, porta, medio, replica, version, trat, nota


filas, espectros, x = [], [], None
for archivo, nombre in PLANILLAS.items():
    ruta = ORIGEN / nombre
    if not ruta.exists(): sys.exit(f'ERROR: no existe {ruta}')
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    for ws in wb.worksheets:
        par = leer_hoja(ws)
        if par is None: continue
        xx, y = par
        if x is None: x = xx
        assert len(xx) == 1869 and np.allclose(xx, x, atol=2e-4), f'{nombre} | {ws.title}: otro eje'
        md = meta_hoja(ws)
        tipo, conc, porta, medio, rep, ver, trat, nota = clasifica(archivo, ws.title)
        filas.append(dict(archivo=archivo, fecha=FECHA, hoja=ws.title, tipo=tipo, conc_log10_nominal=conc,
                          portaobjetos=porta, medio=medio, replica=rep, version=ver, tratamiento=trat,
                          acumulaciones=md.get('Accumulation'), gain=md.get('Gain'), nota=nota,
                          concentracion_significado=('desconocida: el usuario supone > 10^9 UFC/mL'
                                                     if archivo == 'uc christus_1512' and tipo == 'Salmonella (ST)'
                                                     else ('UFC/mL nominales (±1 log)' if tipo in ('Salmonella (ST)', 'E. coli (EC)') else '')),
                          grupo_enjuague=''))
        espectros.append(y)
    wb.close()

A = np.vstack(espectros); w = lambda a, b: (x >= a) & (x <= b)
base = A[:, w(1750, 1800)].min(1)
d = pd.DataFrame(filas)
d['A_max_1800_900'] = A[:, w(900, 1800)].max(1)
for col, (a, b) in {'altura_1640': (1620, 1680), 'altura_1540': (1520, 1565), 'altura_1080': (1040, 1115),
                    'altura_2920': (2900, 2940), 'altura_3300': (3200, 3400)}.items():
    d[col] = A[:, w(a, b)].max(1) - base
xx = x[w(2000, 2200)]
d['ruido_2000_2200'] = [float(np.std(r - np.polyval(np.polyfit(xx, r, 1), xx))) for r in A[:, w(2000, 2200)]]
d['CO2_2300_2400'] = A[:, w(2300, 2400)].max(1) - A[:, w(2300, 2400)].min(1)
d['SNR_amideI'] = d.altura_1640 / d.ruido_2000_2200
for c in ('A_max_1800_900', 'altura_1640', 'altura_1540', 'altura_1080', 'altura_2920', 'altura_3300'):
    d[c] = d[c].round(4)
d['ruido_2000_2200'] = d.ruido_2000_2200.round(4); d['CO2_2300_2400'] = d.CO2_2300_2400.round(4)
d['SNR_amideI'] = d.SNR_amideI.round(4)
# el inventario principal guarda la réplica como decimal (1.0); se mantiene igual para que el filtro del
# dashboard no muestre «1» y «1.0» como dos valores distintos
d['replica'] = pd.to_numeric(d.replica, errors='coerce')
d = d[COLS]
assert len(d) == 98, len(d)                      # 18 de UC + 80 de 1512
assert (d[d.archivo == '1512'].version != '').all()
d.to_csv(SALIDA, index=False, encoding='utf-8')
print(f'Escrito {SALIDA} con {len(d)} filas')
print(d.groupby(['archivo', 'tipo', 'portaobjetos']).size().to_string())
