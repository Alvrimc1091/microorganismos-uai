"""Genera inventario_espectros_2212.csv: una fila por espectro de la planilla del 22-12-2026
(`2212.xlsx`, lavados de pollo), con las mismas métricas que inventario_espectros_FTIR.csv.

Uso, desde la raíz de bacterias-uai:
    .venv/Scripts/python microorganismos-uai/inventario_datos/gen_inventario_2212.py [ruta_de_2212.xlsx]

POR QUE UN ARCHIVO APARTE: igual que con 1512 y 1612, el caché spectra_both.npz indexa por POSICION sobre las
612 filas del inventario principal. Este CSV es para el dashboard y la aplicación de escritorio.

LO QUE DICE LA HOJA: muestra (PLUMAS, EVISCERADA, FRIA), FILTRADO o no, número 1-3, y BPW en los dos blancos.
LO QUE DIJO EL LABORATORIO (mensaje de envío): que se midió por triplicado en MirrIR.
LO QUE ACLARÓ EL USUARIO (28-12-2026): las tres mediciones son del mismo depósito, con el secado estándar de las otras
fechas; EVISCERADA 1 se midió en MirrIR y por la cara recubierta; no hay recuento de Salmonella (es una medición
preliminar); y esta fecha se compara solo consigo misma.
LO QUE NO CONSTA, y va declarado en `nota`: el líquido del lavado (se asigna BPW como supuesto).

`tipo` separa filtrado de sin filtrar porque son dos preparaciones, y la preparación se identifica por
(fecha, tipo, concentración, portaobjetos, medio). `muestra` y `filtrado` permiten agrupar por un solo factor.
"""
import pathlib, re, sys
from datetime import datetime
import numpy as np, pandas as pd, openpyxl

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / '.claude/skills/ftir-datos/scripts'))
from construir_cache import leer_hoja

SALIDA = pathlib.Path(__file__).resolve().parent / 'inventario_espectros_2212.csv'
ORIGEN = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / 'ftir_jasco' / 'data' / '2212.xlsx'
ARCHIVO, FECHA = '2212', '2026-12-22'

COLS = ['archivo', 'fecha', 'hoja', 'tipo', 'conc_log10_nominal', 'portaobjetos', 'medio', 'replica', 'version',
        'tratamiento', 'muestra', 'filtrado', 'hora_medicion', 'acumulaciones', 'gain',
        'A_max_1800_900', 'altura_1640', 'altura_1540', 'altura_1080', 'altura_2920', 'altura_3300',
        'ruido_2000_2200', 'CO2_2300_2400', 'SNR_amideI', 'nota', 'concentracion_significado', 'grupo_enjuague']
MUESTRA = {'PLUMAS': 'con plumas', 'EVISCERADA': 'eviscerada', 'FRIA': 'fría'}
N_PORTA = 'portaobjetos no escrito en la hoja: MIRRIR según el laboratorio'
N_MEDIO = 'líquido del lavado no informado: medio BPW asignado como supuesto, porque el blanco de la sesión es BPW'
N_TRIP = 'las 3 mediciones son del mismo depósito: cuentan como una sola preparación'
N_CONC = 'sin recuento de Salmonella: es una medición preliminar'


def clasifica(hoja):
    """(tipo, muestra, filtrado, replica, notas)"""
    s = re.sub(r'\s+', ' ', str(hoja).upper().strip())
    m = re.match(r'BLANCO BPW ([12])$', s)
    if m: return 'Blanco', '', '', int(m.group(1)), [N_PORTA]
    m = re.match(r'(PLUMAS|EVISCERADA|FRIA)( FILTRADO)? ([1-3])$', s)
    if not m: raise ValueError(f'nombre de hoja no reconocido: {hoja!r}')
    nombre = MUESTRA[m.group(1)]; filt = bool(m.group(2))
    return (f'Lavado carcasa {nombre}' + (' (filtrado)' if filt else ''), nombre, 'sí' if filt else 'no',
            int(m.group(3)), [N_PORTA, N_MEDIO, N_TRIP, N_CONC])


filas, espectros, x = [], [], None
wb = openpyxl.load_workbook(ORIGEN, read_only=True, data_only=True)
for ws in wb.worksheets:
    par = leer_hoja(ws)
    if par is None: continue
    xx, y = par
    if x is None: x = xx
    assert len(xx) == 1869 and np.allclose(xx, x, atol=2e-4), f'{ws.title}: otro eje'
    md = {r[0].strip(): r[1] for r in ws.iter_rows(values_only=True, max_col=2, min_row=1870) if r and isinstance(r[0], str)}
    tipo, muestra, filt, rep, notas = clasifica(ws.title)
    t = datetime.strptime(md['Measurement Date'], '%m/%d/%Y %I:%M %p'); assert t.strftime('%Y-%m-%d') == FECHA, ws.title
    if y[(x >= 900) & (x <= 1800)].max() > 1.2: notas = ['absorbancia >1.2 en 1800-900'] + notas
    filas.append(dict(archivo=ARCHIVO, fecha=FECHA, hoja=ws.title, tipo=tipo, conc_log10_nominal='', portaobjetos='MIRRIR',
                      medio='BPW', replica=rep, version='', tratamiento='sin tratamiento', muestra=muestra, filtrado=filt,
                      hora_medicion=t.strftime('%H:%M'), acumulaciones=md.get('Accumulation'),
                      gain=md.get('Gain'), nota='; '.join(notas),
                      concentracion_significado='' if tipo == 'Blanco' else 'Sin recuento: medición preliminar',
                      grupo_enjuague=''))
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
num = ['A_max_1800_900', 'altura_1640', 'altura_1540', 'altura_1080', 'altura_2920', 'altura_3300',
       'ruido_2000_2200', 'CO2_2300_2400', 'SNR_amideI']
d[num] = d[num].round(4)
d = d[COLS]
assert len(d) == 20 and (d.tipo == 'Blanco').sum() == 2 and d[d.tipo != 'Blanco'].groupby('tipo').size().tolist() == [3] * 6
d.to_csv(SALIDA, index=False, encoding='utf-8')
print(f'Escrito {SALIDA} con {len(d)} filas')
print(d.sort_values('hora_medicion')[['hora_medicion', 'hoja', 'tipo', *num]].to_string(index=False))
