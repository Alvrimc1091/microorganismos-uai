"""Las 5 comparaciones entre clases repetidas descartando los espectros con A máx ALTO (tope superior).

Contrapartida de ftir_umbral.py (que descartaba los de A máx bajo). Mismas condiciones: solo BPW, mismo portaobjetos, concentraciones
a <= 1 log, misma fecha, cadena D por espectro, p por reasignación de réplicas, solo pares del mismo nivel de amplitud (alto = A máx
mediana >= 0,2 con los espectros que quedan), >= 2 espectros por preparación. Se conservan los espectros con A máx <= tope.
Dos pisos: sin piso (solo el tope) y piso 0,03 (descarta además lo casi plano). Los blancos BPW quedan exentos del tope (como en el
dashboard); como control, las comparaciones con BPW se repiten recortando también los blancos (>= 3 espectros por fecha y portaobjetos).

Salidas: tope_pares.csv, tope_resumen.csv, tope_cruce_fechas.csv, tope_datos_restantes.csv
"""
import sys; sys.path.insert(0, '.')
import itertools
from math import comb
import numpy as np, pandas as pd
import ftir_clases as cl

CAPS = [None, 1.0, 0.5, 0.30, 0.20, 0.15, 0.10, 0.07, 0.05]       # None = sin tope
PISOS = [None, 0.03]                                             # None = sin piso
x, Y, inv = cl.load_all(); xr, Xall = cl.chain_D(x, Y)
tag = lambda u: f"{u.cl} {u.cn:g}"
NMIN = 2


def perm_test(A, B, rng, nmax=20000):
    Z = np.vstack([A, B]); n = len(A); N = len(Z); obs = np.linalg.norm(A.mean(0) - B.mean(0)); tot = comb(N, n); null = []
    if tot <= nmax:
        for idx in itertools.combinations(range(N), n):
            m = np.zeros(N, bool); m[list(idx)] = True; null.append(np.linalg.norm(Z[m].mean(0) - Z[~m].mean(0)))
    else:
        for _ in range(nmax):
            p = rng.permutation(N); m = np.zeros(N, bool); m[p[:n]] = True; null.append(np.linalg.norm(Z[m].mean(0) - Z[~m].mean(0)))
    null = np.array(null); return obs, float(np.mean(null >= obs - 1e-12)), float(null.mean()), tot


def run(cap, piso, blcap):
    amin = -9.0 if piso is None else piso
    inv_f = inv if cap is None else inv[(inv.cl == 'BL') | (inv.A_max_1800_900 <= cap)]
    BLr = inv[(inv.cl == 'BL') & (inv.medio == 'BPW')]
    if blcap and cap is not None: BLr = BLr[BLr.A_max_1800_900 <= cap]
    S, U = cl.build(inv_f, amin=amin); Us = U[U.n_esp >= 1].reset_index(drop=True); Us['lvl'] = np.where(Us.A_med >= 0.2, 'alto', 'bajo')
    rng = np.random.default_rng(11); rows = []
    Xu = np.vstack([Xall[r].mean(0) for r in Us.rows])
    def add(comp, f, s, a, b, ra, rb, same):
        if len(ra) < NMIN or len(rb) < NMIN: return
        o, p, nm, tot = perm_test(ra, rb, rng)
        rows.append(dict(tope='sin tope' if cap is None else cap, piso='sin piso' if piso is None else piso, blancos='recortados' if blcap else 'exentos', comparacion=comp, fecha=f, portaobjetos=s, A=a, B=b, n_A=len(ra), n_B=len(rb), dist=o, nulo_media=nm,
                         razon=o / nm, p=p, p_min_posible=1.0 / tot, mismo_nivel=same))
    for f in sorted(Us.fecha.unique()):
        for s in ('MIRRIR', 'NORMAL'):
            sub = Us[(Us.fecha == f) & (Us.slide == s)].reset_index(drop=True)
            for comp, c1, c2 in (('5 enjuague inoculado vs sin inocular', 'EI', 'EN'), ('3 ST vs mezcla', 'ST', 'MX')):
                for i, j in cl.pairs(sub, c1, c2):
                    a, b = sub.iloc[i], sub.iloc[j]; add(comp, f, s, tag(a), tag(b), Xall[a.rows], Xall[b.rows], bool(a.lvl == b.lvl))
            br = BLr[(BLr.fecha == f) & (BLr.slide == s)].row.values
            if len(br) < 3: continue
            for _, u in sub.iterrows():
                if u.cl in ('ST', 'EC'): add('4 ST vs BPW' if u.cl == 'ST' else '4c E. coli vs BPW (control)', f, s, tag(u), f'BPW (n={len(br)})', Xall[u.rows], Xall[br], True)
    # entre fechas (exploratorio): distancia entre preparaciones de fechas distintas, mismo portaobjetos, <= 1 log, mismo nivel
    cd = []
    for s in ('MIRRIR', 'NORMAL'):
        sub = Us[Us.slide == s]
        for c1, c2, same in (('ST', 'EN', False), ('ST', 'EI', False), ('ST', 'ST', True), ('EC', 'EC', True)):
            for i in sub.index[sub.cl == c1]:
                for j in sub.index[sub.cl == c2]:
                    a, b = Us.loc[i], Us.loc[j]
                    if a.fecha == b.fecha or (same and j <= i) or a.lvl != b.lvl or a.n_esp < NMIN or b.n_esp < NMIN: continue
                    if cl.conc_ok(a.cn_lo, a.cn_hi, b.cn_lo, b.cn_hi): cd.append(dict(tope='sin tope' if cap is None else cap, piso='sin piso' if piso is None else piso, blancos='recortados' if blcap else 'exentos', portaobjetos=s, tipo=f'{c1}-{c2}', A=tag(a) + ' ' + a.fecha[5:], B=tag(b) + ' ' + b.fecha[5:], nivel=a.lvl, dist=float(np.linalg.norm(Xu[i] - Xu[j]))))
    # datos que quedan
    rest = Us.groupby('cl').agg(preparaciones=('ukey', 'count'), espectros=('n_esp', 'sum')).reset_index(); rest.insert(0, 'tope', 'sin tope' if cap is None else cap); rest.insert(1, 'piso', 'sin piso' if piso is None else piso)
    rest['preparaciones_alto'] = [int(((Us.cl == c) & (Us.lvl == 'alto')).sum()) for c in rest.cl]
    return rows, cd, rest


P, C, D = [], [], []
for blcap in (False, True):
    for piso in PISOS:
        for cap in CAPS:
            if blcap and cap is None: continue
            r, c, d = run(cap, piso, blcap)
            if blcap:                                  # solo el control con blancos recortados: comparaciones con BPW
                r = [q for q in r if q['comparacion'].startswith('4')]; c = []; d = None
            P += r; C += c
            if d is not None: D.append(d)
P = pd.DataFrame(P); C = pd.DataFrame(C); D = pd.concat(D)
P.to_csv('tope_pares.csv', index=False); C.to_csv('tope_cruce_fechas.csv', index=False); D.to_csv('tope_datos_restantes.csv', index=False)

# resumen por comparación, piso y tope (solo pares del mismo nivel de amplitud)
res = []
keys = ['comparacion', 'blancos', 'piso', 'tope']
for k, g in P[P.mismo_nivel].groupby(keys, sort=False):
    res.append(dict(zip(keys, k), pares=len(g), p_menor_05=int((g.p < 0.05).sum()), razon_mediana=float(g.razon.median()), p_min=float(g.p.min()), p_min_posible_mediano=float(g.p_min_posible.median())))
for k, g in C.groupby(['tipo', 'piso', 'tope'], sort=False):
    res.append(dict(comparacion='entre fechas ' + k[0], blancos='-', piso=k[1], tope=k[2], pares=len(g), p_menor_05=np.nan, razon_mediana=float(g.dist.median()), p_min=np.nan, p_min_posible_mediano=np.nan))
R = pd.DataFrame(res); R.to_csv('tope_resumen.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); print(R.round(3).to_string())
