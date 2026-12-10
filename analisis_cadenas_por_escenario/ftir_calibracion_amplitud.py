"""Calibración univariada de la amplitud (A máx 1800-900 cm-1) contra la concentración nominal.

Reproduce: componentes de varianza (modelo mixto), ajuste con quiebre ("hockey stick"),
bootstrap por preparación y dejar una fecha fuera. Requiere statsmodels.
Uso: python ftir_calibracion_amplitud.py   (desde la carpeta con inventario y ftir_unidades.py)
"""
import numpy as np, pandas as pd, statsmodels.formula.api as smf, warnings
import ftir_unidades as fu
warnings.filterwarnings('ignore')

x, Y, Yv, inv = fu.load()
S = fu.samples(inv, Y)
D = S[['fecha', 'sp', 'cn', 'portaobjetos', 'medio', 'A_max_1800_900']].copy()
D['fecha'] = D.fecha.astype(str).str[:10]
D['A'] = D.A_max_1800_900.astype(float)
D['logA'] = np.log10(D.A)
D['prep'] = D.fecha + '|' + D.sp + '|' + D.cn.astype(str) + '|' + D.medio
D['unit'] = D.prep + '|' + D.portaobjetos
D = D.dropna(subset=['cn', 'logA']).reset_index(drop=True)


def vcfit(formula):
    r = smf.mixedlm(formula, D, groups='fecha', re_formula='1',
                    vc_formula={'prep': '0+C(prep)', 'unit': '0+C(unit)'}).fit(reml=True)
    v = dict(fecha=float(r.cov_re.iloc[0, 0]), prep=float(r.vcomp[0]),
             portaobjetos_en_prep=float(r.vcomp[1]), replica=float(r.scale))
    return r, v


r0, v0 = vcfit('logA ~ 1')
r1, v1 = vcfit('logA ~ cn')
t0, t1 = sum(v0.values()), sum(v1.values())
pd.DataFrame({'componente': list(v0), 'var_nulo': list(v0.values()), 'frac_nulo': [a / t0 for a in v0.values()],
              'var_con_cn': list(v1.values()), 'frac_con_cn': [a / t1 for a in v1.values()]}
             ).to_csv('calibracion_componentes_varianza.csv', index=False)

GRID = np.arange(3.0, 8.51, 0.25)


def hockey(d):
    X, y = d.cn.values, d.logA.values
    best = None
    for c0 in GRID:
        A = np.c_[np.ones(len(X)), np.maximum(0, X - c0)]
        coef = np.linalg.lstsq(A, y, rcond=None)[0]
        sse = ((y - A @ coef) ** 2).sum()
        if best is None or sse < best[0]:
            best = (sse, c0, coef)
    sse, c0, coef = best
    sd_plat = np.std(y[X <= c0], ddof=1) if (X <= c0).sum() > 2 else np.sqrt(sse / (len(y) - 3))
    lod = c0 + 3 * sd_plat / coef[1] if coef[1] > 0 else np.nan   # plateau + 3 SD
    return c0, coef[0], coef[1], lod, sd_plat


rng = np.random.default_rng(7)
preps = D.prep.unique()
idx = {p: np.where(D.prep.values == p)[0] for p in preps}
R = pd.DataFrame([hockey(D.iloc[np.concatenate([idx[p] for p in rng.choice(preps, len(preps))])])
                  for _ in range(1000)], columns=['c0', 'plateau', 'pend', 'lod', 'sd'])
R.quantile([.025, .5, .975]).reset_index().rename(columns={'index': 'cuantil'}
                                                  ).to_csv('calibracion_hockey_bootstrap_cuantiles.csv', index=False)
R.to_csv('calibracion_hockey_bootstrap_replicas.csv', index=False)
loo = []
for f in D.fecha.unique():
    r = hockey(D[D.fecha != f])
    loo.append(dict(sin_fecha=f, n=int((D.fecha != f).sum()), c0=r[0], plateau_A=10 ** r[1], pend=r[2], lod=r[3]))
pd.DataFrame(loo).to_csv('calibracion_hockey_dejar_fecha_fuera.csv', index=False)
print('ajuste completo:', hockey(D))
