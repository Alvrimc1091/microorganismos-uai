"""Genera la referencia para validar_vapor.mjs a partir de los espectros (x, Y) y de ftir_vapor.py.
Uso: python3 exportar_referencia_vapor.py espectros.npz carpeta_salida   (el npz tiene x (N,) e Y (n,N); eje ascendente)
Los espectros crudos no se incluyen en el repositorio."""
import sys, json, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'analisis_cadenas_por_escenario'))
import ftir_vapor as fv
d = np.load(sys.argv[1]); x, Y = d['x'], d['Y']; out = sys.argv[2]; os.makedirs(out, exist_ok=True)
cf = fv.vapor_fit(Y, x); Yc, amps = fv.vapor_apply(Y, cf, x)
x.astype('<f8').tofile(out + '/x.bin'); Y.astype('<f8').tofile(out + '/Y.bin'); Yc.astype('<f8').tofile(out + '/Yc.bin')
json.dump(dict(n=int(Y.shape[0]), N=int(Y.shape[1]), bands=[list(b) for b in fv.BANDS],
               comps=[dict(rows=np.where(c['m'])[0].tolist(), l=c['l'].tolist(), v=c['v'].tolist(), ev=c['ev']) for c in cf],
               amps=[a.tolist() for a in amps]), open(out + '/ref.json', 'w'))
