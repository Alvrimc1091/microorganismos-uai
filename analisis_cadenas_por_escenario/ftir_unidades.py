"""Utilidades compartidas del análisis ST vs EC por unidad (unidad = fecha, especie, concentración, portaobjetos, medio)."""
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, os, sys
sys.path.insert(0, '/home/claude/results')
import ftir_chain as fc, ftir_sweep as fs
from sklearn.cross_decomposition import PLSRegression
from scipy.stats import spearmanr

CACHE = os.environ.get('FTIR_CACHE', '/home/claude/results/.cache/spectra_both.npz')
INV = os.environ.get('FTIR_INV', '/home/claude/results/inventario_espectros_FTIR.csv')
CH = {'A': dict(sg=(15, 3, 1), base=None, norm='snv', rng='1700-1600', vap=1),
      'C': dict(sg=(11, 3, 2), base=None, norm='msc', rng='1800-900', vap=1),
      'D': dict(sg=(11, 3, 2), base=None, norm='snv', rng='1900-900', vap=0),
      'F': dict(sg=(11, 3, 2), base=None, norm='snv', rng='1800-1300', vap=0)}


def load():
    d = np.load(CACHE, allow_pickle=True); x, Y, Yv = d['x'], d['Y'], d['Y_vapor']
    inv = pd.read_csv(INV); inv['row'] = np.arange(len(inv))
    inv['sp'] = inv.tipo.map({'Salmonella (ST)': 'ST', 'E. coli (EC)': 'EC', 'Blanco': 'BL', 'Mezcla ST+EC': 'MX'}).fillna('otro')
    inv['cn'] = pd.to_numeric(inv.conc_log10_nominal, errors='coerce')
    return x, Y, Yv, inv


def band(x, lo, hi): return (x >= lo) & (x <= hi)


def blank_mean(Ysrc, inv, f, s, m):
    r = inv[(inv.sp == 'BL') & (inv.fecha == f) & (inv.portaobjetos == s) & (inv.medio == m)].row.values
    return (Ysrc[r].mean(0), len(r)) if len(r) else (None, 0)


def samples(inv, Y):
    S = inv[inv.sp.isin(['ST', 'EC'])].copy()
    S['nbl'] = [blank_mean(Y, inv, f, s, m)[1] for f, s, m in zip(S.fecha, S.portaobjetos, S.medio)]
    return S


def build_units(S, amin=0.03, exclude_rows=()):
    ok = (S.A_max_1800_900 >= amin) & (S.nbl > 0) & (~S.row.isin(list(exclude_rows)))
    T = S[ok].copy(); T['slide'] = T.portaobjetos
    T['ukey'] = T.fecha + '|' + T.sp + '|' + T.cn.astype(int).astype(str) + '|' + T.slide + '|' + T.medio
    pos = {r: i for i, r in enumerate(S.row)}
    U = T.groupby('ukey', sort=True).agg(fecha=('fecha', 'first'), sp=('sp', 'first'), cn=('cn', 'first'), slide=('slide', 'first'),
                                       medio=('medio', 'first'), rows=('row', list)).reset_index()
    U['prep'] = U.fecha + '|' + U.sp + '|' + U.cn.astype(int).astype(str) + '|' + U.medio
    U['y'] = (U.sp == 'ST').astype(int); U['bin'] = (U.cn // 2 * 2).astype(int)
    return T, U


def unit_matrix(Yfull, U):
    return np.vstack([Yfull[r].mean(0) for r in U.rows])


def folds_for(U):
    F = {'entre fechas': [], 'mismo día: otro portaobjetos': [], 'mismo día: otra concentración': []}
    for f in [f for f in U.fecha.unique() if U[U.fecha == f].sp.nunique() == 2]:
        te = np.where(U.fecha == f)[0]; tr = np.where(U.fecha != f)[0]; F['entre fechas'].append((f, tr, te))
        sub = U[U.fecha == f]
        for a in sub.slide.unique():
            for b in sub.slide.unique():
                if a == b: continue
                tr = np.where((U.fecha == f) & (U.slide == a))[0]; te = np.where((U.fecha == f) & (U.slide == b))[0]
                if len(tr) and len(te): F['mismo día: otro portaobjetos'].append((f + a, tr, te))
        for bb in sub.bin.unique():
            te = np.where((U.fecha == f) & (U.bin == bb))[0]; tr = np.where((U.fecha == f) & (U.bin != bb))[0]
            if len(tr) and len(te): F['mismo día: otra concentración'].append((f + str(bb), tr, te))
    return F


def prep_chain(x, M, cfg):
    blocks = fs.blocks_for(dict(sg=cfg['sg'], base=cfg['base'], norm=cfg['norm']), cfg['rng'])
    xr, X, _, pend = fc.preprocess_blocks(x, M, blocks, defer_ref=True)
    return xr, X, pend


def _norm_pending(Xtr, Xte, xr, pend):
    for pp in pend:
        ref = Xtr.mean(0); a = fc.normalize(Xtr, xr, pp['method'], pp.get('order', 2), ref=ref)
        Xte = fc.normalize(Xte, xr, pp['method'], pp.get('order', 2), ref=ref); Xtr = a
    return Xtr, Xte


def cv_ba(X, xr, pend, y, folds):
    pred = np.full(len(y), -1)
    for _, tr, te in folds:
        if len(np.unique(y[tr])) < 2: continue
        Xtr, Xte = _norm_pending(X[tr], X[te], xr, pend)
        pred[te] = (fs.clf_scores('PCA+LDA', Xtr, y[tr], Xte) > 0).astype(int)
    m = pred >= 0
    if m.sum() == 0 or len(np.unique(y[m])) < 2: return np.nan
    return 0.5 * (np.mean(pred[m][y[m] == 1] == 1) + np.mean(pred[m][y[m] == 0] == 0))


def perm_labels(U, rng):
    y = U.y.values.copy(); yp = y.copy()
    for f in U.fecha.unique():
        preps = U[U.fecha == f].prep.unique(); lab = np.array([U[U.prep == q].y.iloc[0] for q in preps]); lab = rng.permutation(lab)
        for q, l in zip(preps, lab): yp[(U.prep == q).values] = l
    return yp


def run_chain(x, Ysrc_by_vap, U, cname, N=200, seed=1):
    cfg = CH[cname]; Mu = unit_matrix(Ysrc_by_vap[cfg['vap']], U); xr, X, pend = prep_chain(x, Mu, cfg)
    F = folds_for(U); rng = np.random.default_rng(seed); perms = [perm_labels(U, rng) for _ in range(N)]; out = []
    for sch, folds in F.items():
        obs = cv_ba(X, xr, pend, U.y.values, folds); nul = np.array([cv_ba(X, xr, pend, yp, folds) for yp in perms]); nul = nul[~np.isnan(nul)]
        out.append(dict(cadena=cname, esquema=sch, BA=obs, nulo_media=nul.mean(), p=(1 + np.sum(nul >= obs - 1e-12)) / (1 + len(nul)), n_pliegues=len(folds)))
    return out


def cv_pls(X, xr, pend, y, groups, k=3):
    oof = np.full(len(y), np.nan)
    for g in np.unique(groups):
        te = groups == g; tr = ~te
        if tr.sum() < 5: continue
        Xtr, Xte = _norm_pending(X[tr], X[te], xr, pend)
        mu = Xtr.mean(0); sc = Xtr.std() or 1.0; kk = int(min(k, tr.sum() - 1, Xtr.shape[1]))
        m = PLSRegression(n_components=kk, scale=False).fit((Xtr - mu) / sc, y[tr]); oof[te] = m.predict((Xte - mu) / sc).ravel()
    return oof


def pls_stats(oof, y, fechas, groups):
    ok = ~np.isnan(oof); rmse = np.sqrt(np.mean((oof[ok] - y[ok]) ** 2)); base = np.full(len(y), np.nan)
    for g in np.unique(groups):
        te = groups == g; base[te] = y[~te].mean()
    rb = np.sqrt(np.mean((base[ok] - y[ok]) ** 2)); rho = spearmanr(oof[ok], y[ok])[0]
    return rmse, rb, rho


def perm_cn(U, rng):
    y = U.cn.values.astype(float).copy(); yp = y.copy()
    for f in U.fecha.unique():
        preps = U[U.fecha == f].prep.unique(); vals = rng.permutation(np.array([U[U.prep == q].cn.iloc[0] for q in preps], float))
        for q, v in zip(preps, vals): yp[(U.prep == q).values] = v
    return yp


def run_pls(x, Ysrc_by_vap, U, cname, N=100, seed=3):
    cfg = CH[cname]; Mu = unit_matrix(Ysrc_by_vap[cfg['vap']], U); xr, X, pend = prep_chain(x, Mu, cfg); y = U.cn.values.astype(float); out = []
    for sch, grp in (('dejar una fecha fuera', U.fecha.values), ('dejar una preparación fuera', U.prep.values)):
        oof = cv_pls(X, xr, pend, y, grp); rm, rb, rho = pls_stats(oof, y, U.fecha.values, grp)
        rng = np.random.default_rng(seed); nr = []; nrho = []
        for _ in range(N):
            yp = perm_cn(U, rng); o2 = cv_pls(X, xr, pend, yp, grp); a, b, c = pls_stats(o2, yp, U.fecha.values, grp); nr.append(a / b); nrho.append(c)
        nr = np.array(nr); nrho = np.array(nrho)
        out.append(dict(cadena=cname, esquema=sch, n_unidades=len(U), RMSE=rm, RMSE_base=rb, cociente=rm / rb, p_cociente=(1 + np.sum(nr <= rm / rb)) / (1 + N), rho=rho, p_rho=(1 + np.sum(nrho >= rho)) / (1 + N)))
    return out
