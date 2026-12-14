"""Bandas espectrales específicas, ST vs EC: diferencia por día (a nivel de preparación) y consistencia entre días.

Características por espectro (sobre el espectro suavizado SG 11, sin derivar): área de cada banda sobre una línea de base recta entre sus extremos,
dividida por el área total 1800-900 cm-1 sobre línea de base recta (así no depende de la absorbancia total). Las asignaciones de banda son las habituales
en la literatura de espectroscopía IR de bacterias y NO se verificaron aquí contra una fuente. Más 4 razones calculadas a nivel de preparación.
Estadístico: t de Welch entre preparaciones (EC vs ST; se promedian los espectros dentro de cada preparación, que son réplicas), p por permutación de
etiquetas entre preparaciones (exacto si hay <= 3000 asignaciones) y p corregido por máx |t| sobre las 14 características del día.
Entre días: media de los t por día, p por permutación de etiquetas dentro de cada día (Monte Carlo) y corregido por máx |media t| sobre las características.
Sensibilidad: se repite quitando de cada característica la tendencia lineal con el log10 de la concentración nominal dentro de cada día (ajuste que no usa la clase).
"""
import os, sys, math, itertools, time, pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'analisis_cadenas_por_escenario'))
import numpy as np, pandas as pd
import esc_motor2 as e2
import esc_supervisado as es

BANDAS = {  # nombre: (lo, hi, asignación habitual)
    'CH 3000-2800': (2800, 3000, 'estiramiento CH (lípidos)'),
    'éster 1760-1715': (1715, 1760, 'C=O éster (lípidos)'),
    'amida I': (1600, 1700, 'amida I (proteínas)'),
    'amida II': (1490, 1590, 'amida II (proteínas)'),
    'CH2/CH3 1480-1420': (1420, 1480, 'deformación CH2/CH3'),
    'COO- 1420-1370': (1370, 1420, 'COO- simétrico'),
    'PO2- as 1280-1200': (1200, 1280, 'PO2- asimétrico, amida III'),
    'PO2- s 1120-1060': (1060, 1120, 'PO2- simétrico, C-O'),
    'polisac. 1060-970': (970, 1060, 'carbohidratos / C-O-C'),
    'huella 970-900': (900, 970, 'región de huella'),
}
RAZONES = {'éster/amida I': ('éster 1760-1715', 'amida I'), 'CH/amida I': ('CH 3000-2800', 'amida I'),
           'PO2- as/amida I': ('PO2- as 1280-1200', 'amida I'), 'amida I/amida II': ('amida I', 'amida II')}
FEATS = list(BANDAS) + list(RAZONES)


def band_areas(x, S):
    """Área de cada banda sobre línea de base recta entre extremos / área total 1800-900 (misma base)."""
    def area(lo, hi):
        m = (x >= lo) & (x <= hi); xs = x[m]; Sm = S[:, m]; a = Sm[:, [0]]; b = Sm[:, [-1]]
        base = a + (b - a) * (xs - xs[0]) / (xs[-1] - xs[0]); return np.trapezoid(Sm - base, xs, axis=1)
    tot = area(900, 1800)
    return {k: area(lo, hi) / np.where(np.abs(tot) < 1e-12, np.nan, tot) for k, (lo, hi, _) in BANDAS.items()}, tot


def unit_features(x, Y, rows, unit):
    from scipy.signal import savgol_filter
    S = savgol_filter(Y[rows], 11, 3, deriv=0, delta=float(np.median(np.diff(x))), axis=1)
    A, tot = band_areas(x, S); uk = sorted(set(unit)); uidx = np.array([uk.index(u) for u in unit])
    F = pd.DataFrame({k: [np.nanmean(v[uidx == j]) for j in range(len(uk))] for k, v in A.items()}, index=uk)
    for k, (num, den) in RAZONES.items(): F[k] = F[num] / F[den].where(F[den].abs() > 1e-6)
    return F, tot, uidx


def welch_all(F, lab):
    """F (U,f); lab (N,U) 0/1 (1 = ST). Devuelve t (N,f) = (media ST - media EC)/EE y diferencia."""
    lab = lab.astype(float); n1 = lab.sum(1)[:, None]; n0 = (1 - lab).sum(1)[:, None]
    F = np.nan_to_num(F, nan=0.0)
    m1 = (lab @ F) / n1; m0 = ((1 - lab) @ F) / n0
    v1 = ((lab @ F ** 2) / n1 - m1 ** 2) * n1 / np.maximum(n1 - 1, 1); v0 = (((1 - lab) @ F ** 2) / n0 - m0 ** 2) * n0 / np.maximum(n0 - 1, 1)
    se = np.sqrt(np.maximum(v1, 0) / n1 + np.maximum(v0, 0) / n0) + 1e-12
    return (m1 - m0) / se, m1 - m0


def adjust_conc(F, conc, ul=None):
    """Quita de cada característica la tendencia lineal con la concentración (ajuste conjunto, sin usar la clase)."""
    X = np.c_[np.ones(len(conc)), conc]; B = np.linalg.lstsq(X, np.nan_to_num(F.values), rcond=None)[0]
    return F.values - X @ B + np.nan_to_num(F.values).mean(0)


def conc_of(u):    # 'fecha|clase|lo-hi|slide|medio'
    return float(u.split('|')[2].split('-')[0])


def test_day(s, x, Y, adjust=False, P=3000, seed=1):
    yi, uidx, ul, uk = es.scn_arrays(s); F, tot, ui = unit_features(x, Y, s['rows'], s['unit']); assert list(F.index) == uk
    Fv = F.values.copy()
    if adjust: Fv = adjust_conc(F, np.array([conc_of(u) for u in uk]))
    L, exact, n_tot = es.assignments(ul, P=P, seed=seed); T, D = welch_all(Fv, L)
    t0 = T[0]; null = T[1:]; pmax = np.array([es.p_value(np.abs(null).max(1), abs(t0[j]), exact) for j in range(len(FEATS))])
    punc = np.array([es.p_value(np.abs(null[:, j]), abs(t0[j]), exact) for j in range(len(FEATS))])
    ra = Fv[ul == 0]; rb = Fv[ul == 1]; sp = np.sqrt(((len(ra) - 1) * ra.var(0, ddof=1) + (len(rb) - 1) * rb.var(0, ddof=1)) / (len(ra) + len(rb) - 2) + 1e-24)
    tab = pd.DataFrame(dict(fecha=s['fecha'], strat=s['strat'], caract=FEATS, media_EC=ra.mean(0), media_ST=rb.mean(0), dif_ST_menos_EC=D[0], t=t0,
                            g=(rb.mean(0) - ra.mean(0)) / sp, p_unc=punc, p_corr_maxT=pmax, n_EC=len(ra), n_ST=len(rb), exact=exact, n_asig=n_tot, p_min=2.0 / n_tot if exact else 1.0 / (P + 1)))
    return tab, F, ul


def meta_between(days, P=20000, seed=3):
    """days: lista de (nombre, Fv (U,f), ul). Permuta dentro de cada día. Estadístico: media de t por característica sobre los días."""
    rng = np.random.default_rng(seed); nd = len(days)
    obs = np.mean([welch_all(F, ul[None, :])[0][0] for _, F, ul in days], axis=0)
    acc = np.zeros((P, len(FEATS)))
    for _, F, ul in days:
        U = len(ul); k = int(ul.sum()); lab = np.zeros((P, U), int)
        for r in range(P): lab[r, rng.permutation(U)[:k]] = 1
        acc += welch_all(F, lab)[0]
    null = acc / nd
    pmax = np.array([(1 + (np.abs(null).max(1) >= abs(obs[j]) - 1e-12).sum()) / (P + 1) for j in range(len(FEATS))])
    punc = np.array([(1 + (np.abs(null[:, j]) >= abs(obs[j]) - 1e-12).sum()) / (P + 1) for j in range(len(FEATS))])
    return obs, punc, pmax


def main():
    x, Y, Yv, inv, sc = es.get_pair_scenarios(); out = HERE / 'datos'; out.mkdir(exist_ok=True)
    day_tabs, adj_tabs, store, store_adj = [], [], {}, {}
    for s in sc:
        tab, F, ul = test_day(s, x, Y, adjust=False); tab2, _, _ = test_day(s, x, Y, adjust=True)
        tab['ajustado_conc'] = False; tab2['ajustado_conc'] = True; day_tabs += [tab, tab2]
        store[s['id']] = (F, ul)
    pd.concat(day_tabs).to_csv(out / 'tabla_bandas_por_dia.csv', index=False)
    rows = []
    for slide, medio in [('MIRRIR', 'BPW'), ('NORMAL', 'BPW')]:
        for adj in (False, True):
            days = []
            for s in sc:
                if s['strat'] != '%s %s' % (slide, medio): continue
                F, ul = store[s['id']]; Fv = F.values.copy()
                if adj: Fv = adjust_conc(F, np.array([conc_of(u) for u in F.index]))
                days.append((s['fecha'], Fv, ul))
            obs, punc, pmax = meta_between(days)
            sg = np.array([[np.sign(F[:, j][ul == 1].mean() - F[:, j][ul == 0].mean()) for _, F, ul in days] for j in range(len(FEATS))])
            for j, f in enumerate(FEATS):
                rows.append(dict(slide=slide, medio=medio, ajustado_conc=adj, caract=f, dias=len(days), media_t=obs[j], p_unc=punc[j], p_corr_maxT=pmax[j],
                                 dias_ST_mayor=int((sg[j] > 0).sum()), dias_EC_mayor=int((sg[j] < 0).sum())))
    pd.DataFrame(rows).to_csv(out / 'tabla_bandas_entre_dias.csv', index=False)
    print('LISTO')


if __name__ == '__main__':
    main()
