"""Genera src/guia_data.json (datos de la pestaña «Guía de archivos») y src/inventario_csv.json (el mismo inventario por espectro,
incrustado para aplicarlo automáticamente como metadatos) a partir del inventario por espectro.
Uso: python3 tools/gen_guia.py [inventario.csv]   (por defecto ../inventario_datos/inventario_espectros_FTIR.csv)"""
import json, os, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
INVDIR = os.path.join(HERE, '..', '..', 'inventario_datos')
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(INVDIR, 'inventario_espectros_FTIR.csv')
# Las planillas del 15-12-2026 van en un inventario APARTE (inventario_espectros_1512.csv, generado por
# inventario_datos/gen_inventario_1512.py): el caché spectra_both.npz indexa por posición sobre las 612 filas
# del inventario principal, así que no se le pueden añadir filas. Aquí se unen solo para la Guía y los metadatos.
src15 = os.path.join(INVDIR, 'inventario_espectros_1512.csv')
# La planilla del 16-12-2026 (enjuagues de pollo) va en un tercer inventario aparte, por lo mismo.
src16 = os.path.join(INVDIR, 'inventario_espectros_1612.csv')
# La del 22-12-2026 (lavados de carcasa), en un cuarto inventario aparte. Añade `muestra`, `filtrado`
# y `hora_medicion`: en las demás planillas quedan vacías.
src22 = os.path.join(INVDIR, 'inventario_espectros_2212.csv')
d = pd.read_csv(src)
ORDEN = ['0810_', '1410', '1211', '1711', '1811', '2411', '2511', '2711_M', '2711_E_N', '2711_E_M']
assert set(d.archivo) == set(ORDEN), set(d.archivo) ^ set(ORDEN)
N_BASE = len(d)
if os.path.exists(src15):
    d15 = pd.read_csv(src15)
    ORDEN += ['uc christus_1512', '1512']
    assert set(d15.archivo) == {'uc christus_1512', '1512'}, set(d15.archivo)
    d = pd.concat([d, d15], ignore_index=True)
if os.path.exists(src16):
    d16 = pd.read_csv(src16, dtype={'archivo': str})   # «1612» es texto, no el número 1612
    ORDEN += ['1612']
    assert set(d16.archivo) == {'1612'}, set(d16.archivo)
    d = pd.concat([d, d16], ignore_index=True)
if os.path.exists(src22):
    d22 = pd.read_csv(src22, dtype={'archivo': str})
    ORDEN += ['2212']
    assert set(d22.archivo) == {'2212'}, set(d22.archivo)
    d = pd.concat([d, d22], ignore_index=True)
def conc(v):
    if pd.isna(v): return ''
    try: return str(int(float(v)))
    except ValueError: return str(v)
# Al unir los inventarios, pandas promueve la columna a float y escribe «6.0» donde el inventario principal
# dice «6»: en el dashboard eso son DOS valores distintos del filtro «concentracion» y parte los grupos en dos.
# Se normaliza aquí, después del concat, para que todas las fuentes queden iguales. Las mezclas («2-3») no son
# numéricas y conc() las devuelve tal cual.
d['conc_log10_nominal'] = d.conc_log10_nominal.map(conc)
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
        'tratamiento': sorted(set(g.tratamiento.dropna())) if 'tratamiento' in g else [],
        'versiones': sorted(set(v for v in g.get('version', pd.Series(dtype=str)).dropna() if str(v).strip())),
        # orden numérico de la concentración: como texto, «11» quedaba antes que «7» en la ficha
        'filas': [[r.tipo, r.medio, r.portaobjetos, r.conc, int(r.n)] for r in
                  filas.sort_values(['tipo', 'medio', 'portaobjetos', 'conc'],
                                    key=lambda c: c.map(lambda v: f'{float(v):09.2f}'
                                                        if str(v).replace('.','',1).isdigit() else str(v))
                                    if c.name == 'conc' else c).itertuples()]})
assert sum(x['n'] for x in out['archivos']) == out['total']
assert N_BASE == 612, N_BASE
# encoding explicito: en Windows open(..., 'w') usa cp1252 y escribe «vacío» como 0xED suelto; esbuild lee el
# JSON como UTF-8 y los acentos llegan rotos al dashboard. Pasó al regenerar en Windows lo generado en Linux.
json.dump(out, open(os.path.join(HERE, '..', 'src', 'guia_data.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
# el CSV incrustado lleva TODAS las filas (612 + las del 15, 16 y 22-12), para que el dashboard aplique los metadatos solo
json.dump({'csv': d.to_csv(index=False)}, open(os.path.join(HERE, '..', 'src', 'inventario_csv.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok', out['total'], 'espectros;', {x['archivo']: x['notas'] for x in out['archivos']})
