"""Variantes de preprocesamiento para ST vs EC por unidad (todas sin etiquetas y por espectro, así que no filtran información entre pliegues).

Orden de cada variante: recorte 1800-900 cm-1 -> regresión de interferentes (polinomio, vapor, blanco del mismo día/portaobjetos/medio)
-> línea base -> Savitzky-Golay -> normalización -> centrado por fecha (opcional).
Uso: ver run_variantes() y el anexo del REPORT.
"""
import warnings; warnings.filterwarnings('ignore')
import numpy as np
from scipy.signal import savgol_filter
import ftir_unidades as fu, ftir_chain as fc, ftir_sweep as fs, ftir_vapor as fv

RANGE = (900.0, 1800.0)

# interf: 'poly' | 'vap' | 'blank' (combinables con +); base: None|'rubber'; d: derivada SG; norm: snv|amide1|l2|none
VARIANTES = {
    'E1 interf. polinomio+vapor':          dict(interf='poly+vap', base=None, d=2, norm='snv'),
    'E2 interf. polinomio+vapor+blanco':   dict(interf='poly+vap+blank', base=None, d=2, norm='snv'),
    'E3 interf. polinomio+blanco':         dict(interf='poly+blank', base=None, d=2, norm='snv'),
    'B1 línea base elástica, SNV':         dict(interf='poly+vap', base='rubber', d=0, norm='snv'),
    'B2 línea base elástica, amida I':     dict(interf='poly+vap', base='rubber', d=0, norm='amide1'),
    'B3 línea base elástica, norma L2':    dict(interf='poly+vap', base='rubber', d=0, norm='l2'),
    'M1 E2 + centrado por fecha':          dict(interf='poly+vap+blank', base=None, d=2, norm='snv', center=True),
    'M2 línea base+blanco, SNV':           dict(interf='poly+vap+blank', base='rubber', d=0, norm='snv'),
    'M3 línea base+blanco, amida I':       dict(interf='poly+vap+blank', base='rubber', d=0, norm='amide1'),
    'M4 B1 + centrado por fecha':          dict(interf='poly+vap', base='rubber', d=0, norm='snv', center=True),
    'M5 E1 + centrado por fecha':          dict(interf='poly+vap', base=None, d=2, norm='snv', center=True),
    'M6 B2 + centrado por fecha':          dict(interf='poly+vap', base='rubber', d=0, norm='amide1', center=True),
}


def _poly(xr, order=2):
    mn, mx = xr.min(), xr.max(); c = (mx + mn) / 2; hw = (mx - mn) / 2
    return np.vstack([((xr - c) / hw) ** j for j in range(order + 1)])


def make_X(spec, x, Yraw, U, inv, comps):
    """Devuelve (xr, X) para las unidades U. Todo es por espectro: no hay estimación que dependa del pliegue."""
    sel = (x >= RANGE[0]) & (x <= RANGE[1]); xr = x[sel]
    M = fu.unit_matrix(Yraw, U)[:, sel]
    interf = spec['interf']
    vp = [c['v'][sel] for c in comps]; vp = [v for v in vp if np.linalg.norm(v) > 1e-8]
    X = M.copy()
    P = _poly(xr)
    for i, (f, s, m) in enumerate(zip(U.fecha, U.slide, U.medio)):
        cols = list(P) if 'poly' in interf else []
        extra = []
        if 'vap' in interf: extra += vp
        if 'blank' in interf: extra.append(fu.blank_mean(Yraw, inv, f, s, m)[0][sel])
        A = np.vstack(cols + extra).T
        coef = np.linalg.lstsq(A, M[i], rcond=None)[0]
        X[i] = M[i] - A @ coef          # se resta lo explicado por polinomio (línea base de orden 2), vapor y blanco
    if spec.get('atr'):
        # corrección ATR: la profundidad de penetración crece con la longitud de onda, así que se multiplica por el número de onda
        # (relativo a 1000 cm-1). Va después de quitar vapor/blanco/polinomio, que no dependen de la profundidad de penetración.
        X = X * (xr / 1000.0)
    if spec['base'] == 'rubber':
        X = fc.baseline_seg(xr, X, 'rubber')
    d = spec['d']
    delta = np.median(np.abs(np.diff(xr)))
    X = savgol_filter(X, 11, 3, deriv=d, delta=delta, axis=1, mode='interp')
    X = fc.normalize(X, xr, spec['norm'], 2) if spec['norm'] != 'none' else X
    if spec.get('center'):
        for f in U.fecha.unique():
            k = (U.fecha == f).values; X[k] = X[k] - X[k].mean(0)
    return xr, X


def run_X(xr, X, U, N=200, seed=1, nombre=''):
    F = fu.folds_for(U); rng = np.random.default_rng(seed)
    perms = [fu.perm_labels(U, rng) for _ in range(N)]; out = []
    for sch, folds in F.items():
        obs = fu.cv_ba(X, xr, [], U.y.values, folds)
        nul = np.array([fu.cv_ba(X, xr, [], yp, folds) for yp in perms]); nul = nul[~np.isnan(nul)]
        out.append(dict(variante=nombre, esquema=sch, BA=obs, nulo_media=nul.mean(),
                        p=(1 + np.sum(nul >= obs - 1e-12)) / (1 + len(nul)), n_pliegues=len(folds)))
    return out


def descriptores(x, Yraw, U, inv, comps):
    """Siete descriptores de forma (razones y posiciones de banda) sobre el espectro con interferentes y línea base elástica quitados."""
    xr, A = make_X(dict(interf='poly+vap', base='rubber', d=0, norm='none'), x, Yraw, U, inv, comps)
    def hmax(lo, hi):
        m = (xr >= lo) & (xr <= hi); i = np.argmax(A[:, m], axis=1); return A[:, m].max(1), xr[m][i]
    h1640, p1640 = hmax(1620, 1670); h1540, p1540 = hmax(1520, 1560); h1240, _ = hmax(1220, 1260)
    h1400, _ = hmax(1380, 1420); h1060, p1060 = hmax(1030, 1100)
    den = np.where(np.abs(h1640) < 1e-6, 1e-6, h1640)
    F = np.c_[h1540 / den, h1240 / den, h1400 / den, h1060 / den, h1060 / np.where(np.abs(h1540) < 1e-6, 1e-6, h1540), p1640, p1060]
    F = (F - F.mean(0)) / (F.std(0) + 1e-12)
    return xr, F


VARIANTES_ATR = {k + ' +ATR': dict(v, atr=True) for k, v in VARIANTES.items()}
