"""Clasificación supervisada ST vs EC con validación por preparación y por día, con p exacto (o Monte Carlo) corregido por búsqueda.

Dos validaciones, ambas con la unidad = preparación (fecha, clase, concentración, portaobjetos, medio):
  A) DENTRO DEL DÍA: se deja fuera una preparación entera (todos sus espectros), se entrena con el resto del mismo día y se predice la excluida.
  B) ENTRE DÍAS:     se deja fuera un día entero, se entrena con los otros días (mismo portaobjetos y medio) y se predice el día excluido.
Clasificador principal: regresión ridge lineal (dual) sobre códigos de clase balanceados (+1/n+, -1/n-), equivalente a un LDA regularizado; es lineal en las
etiquetas, de modo que se pueden evaluar todas las permutaciones a la vez. Sensibilidad (solo cadena D por defecto): PLS-DA, SVM lineal y LDA sobre 5 PC.
Inferencia: se permutan las etiquetas de clase ENTRE preparaciones (en B, dentro de cada día). Si el número de asignaciones distintas es <= EXACT_MAX
se enumeran todas (p exacto); si no, Monte Carlo con P sorteos. La mejor configuración se compara con el máximo sobre TODAS las configuraciones en cada
asignación (max-T), de modo que el p ya descuenta la búsqueda. Estadístico: exactitud balanceada (promedio de recall de ST y EC).
Todo el preprocesamiento (ventana, derivada, normalización, resta de blanco, outliers de réplica, centrado por día) se decide sin mirar las etiquetas.
"""
import os, sys, math, itertools, time, pickle, pathlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'analisis_cadenas_por_escenario'))
import numpy as np, pandas as pd
import esc_motor2 as e2
from esc_motor import WINDOWS

TRS = ['raw', 'sg0', 'd1', 'd2_11', 'd2_21', 'lin']
NMS = ['none', 'snv', 'l2']
LAMS = [0.01, 0.3, 10.0]                 # multiplicadores de la traza media del núcleo
BLS = ['no', 'si']                       # resta del blanco pareado
POLS = ['ninguna', 'replica']
DEFAULT = dict(w='W1_1900-900', t='d2_11', nm='snv', b='no', pol='ninguna', lam=0.3)
EXACT_MAX = 3000


# ---------------------------------------------------------------- escenarios
def get_pair_scenarios():
    x, Y, Yv, inv = e2.load()
    sc = [s for s in e2.make_scenarios(inv) if s['fam'] == 'par ST-EC']
    return x, Y, Yv, inv, sc


def scn_arrays(s):
    ks = sorted(set(s['y']))                           # ['EC','ST'] -> EC = 0, ST = 1
    yi = np.array([ks.index(v) for v in s['y']]); uk = sorted(set(s['unit']))
    uidx = np.array([uk.index(u) for u in s['unit']]); ul = np.array([yi[uidx == j][0] for j in range(len(uk))])
    return yi, uidx, ul, uk


def assignments(ul, group=None, P=1000, seed=1):
    """Matriz (N+1, U) de etiquetas de unidad: fila 0 = observado; filas 1.. = todas las asignaciones (exacto) o P sorteos.
    group: grupo (día) de cada unidad; si se da, se permuta dentro de cada grupo conservando el nº de unidades por clase."""
    U = len(ul); rng = np.random.default_rng(seed)
    groups = [np.arange(U)] if group is None else [np.where(group == g)[0] for g in np.unique(group)]
    sizes = [(g, int(ul[g].sum())) for g in groups]
    n_tot = 1
    for g, k in sizes: n_tot *= math.comb(len(g), k)
    if n_tot <= EXACT_MAX:
        per = [list(itertools.combinations(range(len(g)), k)) for g, k in sizes]
        rows = []
        for combo in itertools.product(*per):
            l = np.zeros(U, int)
            for (g, k), c in zip(sizes, combo): l[g[list(c)]] = 1
            rows.append(l)
        L = np.vstack([ul[None, :], np.array(rows)]); exact = True
    else:
        rows = np.zeros((P, U), int)
        for r in range(P):
            for g, k in sizes:
                l = np.zeros(len(g), int); l[rng.permutation(len(g))[:k]] = 1; rows[r, g] = l
        L = np.vstack([ul[None, :], rows]); exact = False
    return L, exact, n_tot


def p_value(null, obs, exact):
    null = np.asarray(null); return float((null >= obs - 1e-12).mean()) if exact else float((1 + (null >= obs - 1e-12).sum()) / (len(null) + 1))


# ---------------------------------------------------------------- clasificador ridge (dual) para todas las asignaciones a la vez
def ridge_stats(Z, lab, folds, lams, agg='pooled', want_obs=False):
    """Z (n,p) características; lab (N,n) etiquetas 0/1 por asignación (fila 0 = real); folds (n,) id de bloque que se deja fuera.
    Devuelve stat (len(lams), N): exactitud balanceada. agg='pooled': recall por clase sobre todos los espectros fuera; 'fold': promedio de la ex. balanceada por bloque."""
    n = len(Z); N = lab.shape[0]; nl = len(lams)
    c1 = np.zeros((nl, N)); c0 = np.zeros((nl, N)); t1 = np.zeros(N); t0 = np.zeros(N); fb = []
    corr_obs = np.zeros((nl, n), bool)
    for f in np.unique(folds):
        te = folds == f; tr = ~te
        Ltr = lab[:, tr]; npos = Ltr.sum(1).astype(float); nneg = Ltr.shape[1] - npos
        codes = np.where(Ltr == 1, 1.0 / np.maximum(npos, 1)[:, None], -1.0 / np.maximum(nneg, 1)[:, None]).T     # (ntr,N)
        mu = Z[tr].mean(0); A = Z[tr] - mu; K = A @ A.T; w, V = np.linalg.eigh(K); w = np.clip(w, 0, None)
        KV = ((Z[te] - mu) @ A.T) @ V; VtY = V.T @ codes; scale = w.sum() / len(w)
        yte = (lab[:, te] == 1).T                                                      # (nte,N)
        for li, lam in enumerate(lams):
            S = KV @ (VtY / (w[:, None] + lam * scale)); corr = (S > 0) == yte
            c1[li] += (corr & yte).sum(0); c0[li] += (corr & ~yte).sum(0)
            if want_obs: corr_obs[li, te] = corr[:, 0]
            if agg == 'fold':
                a1 = (corr & yte).sum(0) / np.maximum(yte.sum(0), 1); a0 = (corr & ~yte).sum(0) / np.maximum((~yte).sum(0), 1)
                ok1 = yte.sum(0) > 0; ok0 = (~yte).sum(0) > 0
                fb.append((li, np.where(ok1 & ok0, 0.5 * (a1 + a0), np.where(ok1, a1, a0))))
        t1 += yte.sum(0); t0 += (~yte).sum(0)
    if agg == 'pooled':
        stat = 0.5 * (c1 / np.maximum(t1, 1) + c0 / np.maximum(t0, 1))
    else:
        stat = np.zeros((nl, N))
        for li, v in fb: stat[li] += v / len(np.unique(folds))
    return (stat, corr_obs) if want_obs else stat


# ---------------------------------------------------------------- configuraciones
def cfg_iter(x, Y, inv, rows, uidx):
    """Genera (cfg, Zf, keep) para todas las configuraciones. cfg: dict(w,t,nm,b,pol). Zf: matriz de TODOS los espectros; keep: máscara de la política de outliers."""
    bases = {'no': Y[rows]}
    bm = e2.blank_mean_for(inv, Y, rows)
    if bm is not None: bases['si'] = Y[rows] - bm
    for b, Yb in bases.items():
        T = e2.transforms_for(x, Yb)
        for w in WINDOWS:
            for t in TRS:
                for nm in NMS:
                    Zf = e2.feature_matrix(x, T, w, t, nm).astype(np.float64); keep_rep = None
                    for pol in POLS:
                        if pol == 'ninguna': keep = np.ones(len(rows), bool)
                        else:
                            if keep_rep is None: keep_rep = ~e2.rep_outliers(e2.pca_scores(Zf, 5)[0], uidx)
                            keep = keep_rep
                            if keep.all(): continue                      # idéntica a 'ninguna'
                        yield dict(w=w, t=t, nm=nm, b=b, pol=pol), Zf, keep


def evaluate_within(s, x, Y, inv, P=1000, seed=1, sens=True):
    """A) dentro del día, dejando fuera una preparación."""
    rows = s['rows']; yi, uidx, ul, uk = scn_arrays(s); L, exact, n_tot = assignments(ul, P=P, seed=seed)
    lab_full = L[:, uidx]                                              # (N+1, n)
    names, obs, null_max_cols = [], [], None
    best = (-1, None, None); stats_all = []
    t0 = time.time()
    for cfg, Zf, keep in cfg_iter(x, Y, inv, rows, uidx):
        cnt = [len(set(uidx[keep][yi[keep] == k])) for k in (0, 1)]
        if min(cnt) < 2: continue
        st = ridge_stats(Zf[keep], lab_full[:, keep], uidx[keep], LAMS, 'pooled')            # (nlam, N+1)
        for li, lam in enumerate(LAMS):
            names.append(dict(cfg, lam=lam, n_ret=int(keep.sum()))); stats_all.append(st[li])
    S = np.array(stats_all); o = S[:, 0]; null = S[:, 1:]; null_max = null.max(0)
    bi = int(np.argmax(o)); cfg_b = names[bi]
    di = [i for i, n_ in enumerate(names) if all(n_[k] == v for k, v in DEFAULT.items())]
    res = dict(id=s['id'], fecha=s['fecha'], strat=s['strat'], n=len(rows), U=len(uk), units_por_clase='/'.join(str(int((ul == k).sum())) for k in (0, 1)),
               exact=exact, n_asig=int(n_tot), p_min=(2.0 / n_tot if exact else 1.0 / (P + 1)), n_cfg=len(names),
               ba_best=float(o[bi]), cfg_best=cfg_b, p_corr=p_value(null_max, o[bi], exact), p_unc_best=p_value(null[bi], o[bi], exact),
               ba_med_cfg=float(np.median(o)), ba_default=float(o[di[0]]) if di else np.nan, p_default=p_value(null[di[0]], o[di[0]], exact) if di else np.nan,
               null_q95=float(np.quantile(null_max, 0.95)), null_med=float(np.median(null_max)), n_cfg_ge_best=int((o >= o[bi] - 1e-12).sum()), seg=time.time() - t0)
    # detalle de la mejor configuración: acierto por preparación
    keepb = None
    for cfg, Zf, keep in cfg_iter(x, Y, inv, rows, uidx):
        if all(cfg_b[k] == cfg[k] for k in ('w', 't', 'nm', 'b', 'pol')):
            _, co = ridge_stats(Zf[keep], lab_full[:1, keep], uidx[keep], [cfg_b['lam']], 'pooled', want_obs=True)
            u_ok = {uk[j]: float(co[0][uidx[keep] == j].mean()) for j in np.unique(uidx[keep])}; res['unit_acc_best'] = u_ok; break
    if sens: res.update(sens_default(s, x, Y, inv, rows, yi, uidx, lab_full, folds=uidx, agg='pooled', exact=exact, null_ridge=null[di[0]] if di else None))
    return res, dict(names=names, obs=o, null_max=null_max)


def sens_default(s, x, Y, inv, rows, yi, uidx, lab_full, folds, agg, exact, null_ridge=None, Pmax=300, day_center=None):
    """PLS-DA, SVM lineal, LDA(5 PC) sobre la cadena D por defecto (preespecificada: sin corrección por búsqueda)."""
    from sklearn.cross_decomposition import PLSRegression
    from sklearn.svm import LinearSVC
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA
    T = e2.transforms_for(x, Y[rows]); Z = e2.feature_matrix(x, T, DEFAULT['w'], DEFAULT['t'], DEFAULT['nm']).astype(np.float64)
    if day_center is not None:
        for d in np.unique(day_center): Z[day_center == d] -= Z[day_center == d].mean(0)
    N = lab_full.shape[0]
    if N > Pmax + 1: lab_full = lab_full[:Pmax + 1]; N = Pmax + 1
    out = {}
    def run(name, fit_pred):
        c1 = np.zeros(N); c0 = np.zeros(N); t1 = np.zeros(N); t0 = np.zeros(N); fb = []
        for f in np.unique(folds):
            te = folds == f; tr = ~te
            a1 = np.zeros(N); a0 = np.zeros(N); n1 = np.zeros(N); n0 = np.zeros(N)
            for a in range(N):
                ytr = lab_full[a, tr]; yte = lab_full[a, te] == 1
                if ytr.min() == ytr.max(): continue
                pred = fit_pred(Z[tr], ytr, Z[te])
                a1[a] = (pred & yte).sum(); a0[a] = (~pred & ~yte).sum(); n1[a] = yte.sum(); n0[a] = (~yte).sum()
            c1 += a1; c0 += a0; t1 += n1; t0 += n0
            ok1, ok0 = n1 > 0, n0 > 0; r1 = a1 / np.maximum(n1, 1); r0 = a0 / np.maximum(n0, 1)
            fb.append(np.where(ok1 & ok0, 0.5 * (r1 + r0), np.where(ok1, r1, r0)))
        stat = 0.5 * (c1 / np.maximum(t1, 1) + c0 / np.maximum(t0, 1)) if agg == 'pooled' else np.mean(fb, 0)
        out['ba_' + name] = float(stat[0]); out['p_' + name] = p_value(stat[1:], stat[0], exact)
    def pls(Xtr, ytr, Xte):
        n1 = ytr.sum(); n0 = len(ytr) - n1; c = np.where(ytr == 1, 1.0 / n1, -1.0 / n0)
        m = PLSRegression(n_components=2, scale=False).fit(Xtr, c); return m.predict(Xte).ravel() > 0
    def svm(Xtr, ytr, Xte): return LinearSVC(C=1.0, class_weight='balanced', max_iter=20000).fit(Xtr, ytr).predict(Xte) == 1
    def lda(Xtr, ytr, Xte):
        mu = Xtr.mean(0); U_, S_, Vt = np.linalg.svd(Xtr - mu, full_matrices=False); k = min(5, len(S_)); W = Vt[:k].T
        m = LDA(solver='lsqr', shrinkage='auto', priors=[0.5, 0.5]).fit((Xtr - mu) @ W, ytr); return m.predict((Xte - mu) @ W) == 1
    run('pls', pls); run('svm', svm); run('lda5pc', lda)
    return out


# ---------------------------------------------------------------- B) entre días
def evaluate_between(slide, medio, x, Y, inv, sc, P=1000, seed=1, sens=True, cfg_centering=('none', 'dia')):
    parts = [s for s in sc if s['strat'] == '%s %s' % (slide, medio)]
    parts = [s for s in parts if len(set(s['y'])) == 2]
    rows = np.concatenate([s['rows'] for s in parts]); yl = np.concatenate([s['y'] for s in parts]); un = np.concatenate([s['unit'] for s in parts])
    days = np.array([inv.loc[r, 'fecha'] for r in rows]); ks = sorted(set(yl)); yi = np.array([ks.index(v) for v in yl])
    uk = sorted(set(un)); uidx = np.array([uk.index(u) for u in un]); ul = np.array([yi[uidx == j][0] for j in range(len(uk))])
    uday = np.array([days[uidx == j][0] for j in range(len(uk))])
    L, exact, n_tot = assignments(ul, group=uday, P=P, seed=seed); lab_full = L[:, uidx]
    names, stats_all = [], []; t0 = time.time(); fold_obs = {}
    dayid = np.array([sorted(set(days)).index(d) for d in days])
    for cfg, Zf, keep in cfg_iter(x, Y, inv, rows, uidx):
        d_k = dayid[keep]
        for cen in cfg_centering:
            Zc = Zf[keep].copy()
            if cen == 'dia':
                for d in np.unique(d_k): Zc[d_k == d] -= Zc[d_k == d].mean(0)
            st, co = ridge_stats(Zc, lab_full[:, keep], d_k, LAMS, 'fold', want_obs=True)
            for li, lam in enumerate(LAMS):
                names.append(dict(cfg, lam=lam, cen=cen, n_ret=int(keep.sum()))); stats_all.append(st[li])
                # recall por día observado
                fold_obs[len(names) - 1] = {sorted(set(days))[d]: float(co[li][d_k == d].mean()) for d in np.unique(d_k)}
    S = np.array(stats_all); o = S[:, 0]; null = S[:, 1:]; null_max = null.max(0); bi = int(np.argmax(o))
    cd = dict(DEFAULT, cen='none'); dd = dict(DEFAULT, cen='dia')
    di = [i for i, n_ in enumerate(names) if all(n_[k] == v for k, v in cd.items())]; di2 = [i for i, n_ in enumerate(names) if all(n_[k] == v for k, v in dd.items())]
    res = dict(id='%s %s' % (slide, medio), slide=slide, medio=medio, dias='/'.join(sorted(set(days))), n=len(rows), U=len(uk), exact=exact, n_asig=float(n_tot),
               n_cfg=len(names), ba_best=float(o[bi]), cfg_best=names[bi], p_corr=p_value(null_max, o[bi], exact), p_unc_best=p_value(null[bi], o[bi], exact),
               ba_med_cfg=float(np.median(o)), ba_default=float(o[di[0]]), p_default=p_value(null[di[0]], o[di[0]], exact),
               ba_default_dia=float(o[di2[0]]), p_default_dia=p_value(null[di2[0]], o[di2[0]], exact),
               null_q95=float(np.quantile(null_max, 0.95)), null_med=float(np.median(null_max)), recall_por_dia_best=fold_obs[bi], seg=time.time() - t0)
    if sens:
        for cen in ('none', 'dia'):
            r = sens_default(None, x, Y, inv, rows, yi, uidx, lab_full, folds=dayid, agg='fold', exact=exact, day_center=(dayid if cen == 'dia' else None), Pmax=100)
            res.update({k + '_' + cen: v for k, v in r.items()})
    return res, dict(names=names, obs=o, null_max=null_max)


# ---------------------------------------------------------------- ejecución
G = {}


def _init():
    G['x'], G['Y'], G['Yv'], G['inv'], G['sc'] = get_pair_scenarios()


def _w_within(i):
    return evaluate_within(G['sc'][i], G['x'], G['Y'], G['inv'])


def _flat(r): return {k: (v if not isinstance(v, (dict, np.ndarray)) else str(v)) for k, v in r.items()}


def run_within(nproc=2):
    from multiprocessing import Pool
    out = HERE / 'datos'; out.mkdir(exist_ok=True); x, Y, Yv, inv, sc = get_pair_scenarios(); t0 = time.time(); within = []; raw = {}
    with Pool(nproc, initializer=_init) as pool:
        for r, d in pool.imap(_w_within, range(len(sc))):
            within.append(r); raw[r['id']] = d; print('dentro', r['id'], round(r['seg']), 's', 'BA', round(r['ba_best'], 3), 'p_corr', round(r['p_corr'], 3), flush=True)
    pickle.dump(dict(within=within, raw=raw), open(out / 'supervisado_dentro_raw.pkl', 'wb'))
    pd.DataFrame([_flat(r) for r in within]).to_csv(out / 'tabla_supervisado_dentro_del_dia.csv', index=False); print('LISTO dentro', round(time.time() - t0), 's')


def run_between(slide, medio, P=1000):
    out = HERE / 'datos'; out.mkdir(exist_ok=True); x, Y, Yv, inv, sc = get_pair_scenarios(); t0 = time.time()
    r, d = evaluate_between(slide, medio, x, Y, inv, sc, P=P)
    pickle.dump(dict(res=r, raw=d), open(out / ('supervisado_entre_%s_raw.pkl' % slide), 'wb'))
    pd.DataFrame([_flat(r)]).to_csv(out / ('tabla_supervisado_entre_dias_%s.csv' % slide), index=False)
    print('LISTO entre', r['id'], round(time.time() - t0), 's', 'BA', round(r['ba_best'], 3), 'p_corr', round(r['p_corr'], 3), flush=True)


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'dentro'
    if what == 'dentro': run_within()
    else: run_between(what.upper(), 'BPW')
