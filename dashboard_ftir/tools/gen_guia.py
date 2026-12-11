"""Genera src/guia_data.json (datos de la pestaña «Guía de archivos») y src/inventario_csv.json (el mismo inventario por espectro,
incrustado para aplicarlo automáticamente como metadatos) a partir del inventario por espectro.
Uso: python3 tools/gen_guia.py [inventario.csv]   (por defecto ../inventario_datos/inventario_espectros_FTIR.csv)"""
import json, os, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv')
d = pd.read_csv(src)
ORDEN = ['0810_', '1410', '1211', '1711', '1811', '2411', '2511', '2711_M', '2711_E_N', '2711_E_M']
assert set(d.archivo) == set(ORDEN), set(d.archivo) ^ set(ORDEN)
def conc(v):
    if pd.isna(v): return ''
    try: return str(int(float(v)))
    except ValueError: return str(v)
out = {'total': int(len(d)), 'archivos': [], 'significado': {}}
for t, g in d.dropna(subset=['concentracion_significado']).groupby('tipo'):
    out['significado'][t] = g.concentracion_significado.iloc[0]
for a in ORDEN:
    g = d[d.archivo == a]
    notas = {}
    for n in g.nota.dropna():
        for frag in [x.strip() for x in n.split(';') if x.strip()]: notas[frag] = notas.get(frag, 0) + 1
    filas = (g.assign(conc=g.conc_log10_nominal.map(conc)).groupby(['tipo', 'medio', 'portaobjetos', 'conc'], dropna=False)
             .size().reset_index(name='n'))
    out['archivos'].append({
        'archivo': a, 'fecha': sorted(set(g.fecha))[-1], 'fechas': sorted(set(g.fecha)), 'n': int(len(g)),
        'acum': sorted(int(x) for x in set(g.acumulaciones)), 'gain': {k: int(v) for k, v in g.gain.value_counts().items()},
        'notas': notas, 'hojas_ej': [str(g.hoja.iloc[0]), str(g.hoja.iloc[-1])],
        'filas': [[r.tipo, r.medio, r.portaobjetos, r.conc, int(r.n)] for r in filas.itertuples()]})
assert sum(x['n'] for x in out['archivos']) == out['total'] == 612
json.dump(out, open(os.path.join(HERE, '..', 'src', 'guia_data.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump({'csv': open(src, encoding='utf-8').read()}, open(os.path.join(HERE, '..', 'src', 'inventario_csv.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('ok', out['total'], 'espectros;', {x['archivo']: x['notas'] for x in out['archivos']})
