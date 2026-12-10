"""Comparaciones entre clases dentro de BPW (misma fecha, mismo portaobjetos, concentraciones a <= 1 log), cadena D.

Comparaciones pedidas: 1) ST vs enjuague sin inocular, 2) ST vs enjuague inoculado, 3) ST vs mezcla, 4) ST vs BPW (blanco),
5) enjuague sin inocular vs inoculado. Las comparaciones 1 y 2 no tienen ninguna fecha en común (el enjuague se midió el 18-11 y
el 27-11; la Salmonella pura, otros días): solo hay un análisis exploratorio entre fechas (clases_cruce_fechas.csv).

Estadístico de cada par: distancia euclidiana entre los espectros promedio (cada espectro procesado por separado con la cadena D);
nulo: reasignar las réplicas entre las dos preparaciones (exacto si hay <= 20000 asignaciones). Es una prueba de que las dos
PREPARACIONES difieren más que sus réplicas; con una sola preparación por celda no separa clase de preparación.

Salidas: clases_comparaciones.csv, clases_cruce_fechas.csv, clases_distancias_nivel_alto_{MIRRIR,NORMAL}.csv,
clases_control_ST_EC_vs_blanco.csv, clases_enjuague_pca.csv, clases_enjuague_diferencia.csv, clases_enjuague_consistencia.csv
"""
import sys; sys.path.insert(0, '.')
import itertools
from math import comb
import numpy as np, pandas as pd
from sklearn.decomposition import PCA
import ftir_clases as cl

x, Y, inv = cl.load_all(); S, U = cl.build(inv); Us = U.reset_index(drop=True)
xr, Xall = cl.chain_D(x, Y)
rng = np.random.default_rng(11)
Xu = np.vstack([Xall[r].mean(0) for r in Us.rows]); Us['lvl'] = np.where(Us.A_med >= 0.2, 'alto', 'bajo')   # nivel de amplitud
BLr = inv[(inv.cl == 'BL') & (inv.medio == 'BPW')]
tag = lambda u: f"{u.cl} {u.cn:g}"
cosv = lambda a, b: float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))
blank_rows = lambda f, s: BLr[(BLr.fecha == f) & (BLr.slide == s)].row.values


def perm_test(A, B, nmax=20000):
    Z = np.vstack([A, B]); n = len(A); N = len(Z); obs = np.linalg.norm(A.mean(0) - B.mean(0)); tot = comb(N, n); null = []
    if tot <= nmax:
        for idx in itertools.combinations(range(N), n):
            m = np.zeros(N, bool); m[list(idx)] = True; null.append(np.linalg.norm(Z[m].mean(0) - Z[~m].mean(0)))
    else:
        for _ in range(nmax):
            p = rng.permutation(N); m = np.zeros(N, bool); m[p[:n]] = True; null.append(np.linalg.norm(Z[m].mean(0) - Z[~m].mean(0)))
    null = np.array(null); return obs, float(np.mean(null >= obs - 1e-12)), float(null.mean()), tot


res = []
def add(comp, f, s, a, b, ra, rb, nota=''):
    o, p, nm, tot = perm_test(ra, rb)
    res.append(dict(comparacion=comp, fecha=f, portaobjetos=s, A=a, B=b, n_A=len(ra), n_B=len(rb), dist=o, nulo_media=nm, razon=o / nm, p=p, asignaciones=tot, nota=nota))

for f in sorted(Us.fecha.unique()):
    for s in ('MIRRIR', 'NORMAL'):
        sub = Us[(Us.fecha == f) & (Us.slide == s)].reset_index(drop=True)
        for comp, c1, c2 in (('5 enjuague inoculado vs sin inocular', 'EI', 'EN'), ('3 ST vs mezcla', 'ST', 'MX')):
            for i, j in cl.pairs(sub, c1, c2):
                a, b = sub.iloc[i], sub.iloc[j]; same = (a.A_med >= 0.2) == (b.A_med >= 0.2)
                add(comp, f, s, tag(a), tag(b), Xall[a.rows], Xall[b.rows], 'mismo nivel de amplitud' if same else 'niveles de amplitud distintos')
        br = blank_rows(f, s)
        if len(br) < 3: continue
        for _, u in Us[(Us.fecha == f) & (Us.slide == s)].iterrows():
            add('4 clase vs blanco BPW', f, s, tag(u), f'BPW (n={len(br)})', Xall[u.rows], Xall[br], f'amplitud unidad {u.A_med:.2f}')
pd.DataFrame(res).to_csv('clases_comparaciones.csv', index=False)

# cruce de fechas (exploratorio): mismo portaobjetos, <= 1 log, mismo nivel de amplitud
rows = []
for s in ('MIRRIR', 'NORMAL'):
    sub = Us[Us.slide == s]
    for c1, c2, same in (('ST', 'EN', False), ('ST', 'EI', False), ('ST', 'ST', True), ('EC', 'EC', True), ('EN', 'EN', True), ('ST', 'EC', False)):
        for i in sub.index[sub.cl == c1]:
            for j in sub.index[sub.cl == c2]:
                a, b = Us.loc[i], Us.loc[j]
                if a.fecha == b.fecha or (same and j <= i): continue
                if cl.conc_ok(a.cn_lo, a.cn_hi, b.cn_lo, b.cn_hi) and a.lvl == b.lvl:
                    rows.append(dict(portaobjetos=s, tipo=f'{c1}-{c2}', A=tag(a) + ' ' + a.fecha[5:], B=tag(b) + ' ' + b.fecha[5:], nivel=a.lvl, dist=float(np.linalg.norm(Xu[i] - Xu[j]))))
pd.DataFrame(rows).to_csv('clases_cruce_fechas.csv', index=False)

# distancias entre unidades de nivel alto
for s in ('MIRRIR', 'NORMAL'):
    sub = Us[(Us.slide == s) & (Us.lvl == 'alto')]; lab = [tag(u) + ' ' + u.fecha[5:] for _, u in sub.iterrows()]
    D = np.array([[np.linalg.norm(Xu[i] - Xu[j]) for j in sub.index] for i in sub.index])
    pd.DataFrame(D, index=lab, columns=lab).round(1).to_csv(f'clases_distancias_nivel_alto_{s}.csv')

# control: (ST - BPW) vs (EC - BPW)
rows = []
for f in sorted(Us.fecha.unique()):
    for s in ('MIRRIR', 'NORMAL'):
        br = blank_rows(f, s)
        if len(br) < 3: continue
        bm = Xall[br].mean(0); sub = Us[(Us.fecha == f) & (Us.slide == s)]
        for i in sub.index[sub.cl == 'ST']:
            for j in sub.index[sub.cl == 'EC']:
                a, b = Us.loc[i], Us.loc[j]
                if cl.conc_ok(a.cn_lo, a.cn_hi, b.cn_lo, b.cn_hi): rows.append(dict(fecha=f, portaobjetos=s, ST=tag(a), EC=tag(b), coseno_ST_BPW_vs_EC_BPW=cosv(Xu[i] - bm, Xu[j] - bm)))
pd.DataFrame(rows).to_csv('clases_control_ST_EC_vs_blanco.csv', index=False)

# enjuague: PCA, diferencia EI - EN y consistencia entre portaobjetos
co, dif, pat = [], [], {}
for s in ('MIRRIR', 'NORMAL'):
    sub = Us[(Us.fecha == '2026-11-27') & (Us.slide == s)]
    e = sub[sub.cl.isin(['EN', 'EI'])]; rws = [(r, u.cl, u.cn) for _, u in e.iterrows() for r in u.rows]
    Z = PCA(n_components=5, random_state=0).fit(Xall[[r for r, _, _ in rws]]); P = Z.transform(Xall[[r for r, _, _ in rws]])
    for k, (r, c, n) in enumerate(rws): co.append(dict(portaobjetos=s, clase=c, conc=n, PC1=P[k, 0], PC2=P[k, 1], var1=Z.explained_variance_ratio_[0], var2=Z.explained_variance_ratio_[1]))
    pat[s] = {}
    for nivel, (ei, en) in {'bajo (EI 6 − EN 7)': (6, 7), 'alto (EI 8 − EN 9)': (8, 9)}.items():
        a = sub[(sub.cl == 'EI') & (sub.cn == ei)].iloc[0]; b = sub[(sub.cl == 'EN') & (sub.cn == en)].iloc[0]
        A, B = Xall[a.rows], Xall[b.rows]; d = A.mean(0) - B.mean(0); se = np.sqrt(A.var(0, ddof=1) / len(A) + B.var(0, ddof=1) / len(B)); pat[s][nivel] = d
        for k in range(len(xr)): dif.append(dict(portaobjetos=s, par=nivel, numero_onda=float(xr[k]), dif=d[k], ee=se[k]))
pd.DataFrame(co).to_csv('clases_enjuague_pca.csv', index=False); pd.DataFrame(dif).to_csv('clases_enjuague_diferencia.csv', index=False)
k0 = list(pat['MIRRIR'])
pd.DataFrame([dict(par=k, coseno_entre_portaobjetos=cosv(pat['MIRRIR'][k], pat['NORMAL'][k])) for k in k0] +
             [dict(par='bajo vs alto, MirrIR', coseno_entre_portaobjetos=cosv(pat['MIRRIR'][k0[0]], pat['MIRRIR'][k0[1]])),
              dict(par='bajo vs alto, NORMAL', coseno_entre_portaobjetos=cosv(pat['NORMAL'][k0[0]], pat['NORMAL'][k0[1]]))]).to_csv('clases_enjuague_consistencia.csv', index=False)
print('listo')
