
import numpy as np, pickle, itertools
import ftir_chain as fc, ftir_sweep as fs

POOL_CHAINS = ['SG11,3,d2|sinLB|snv','SG15,3,d2|sinLB|area','SG11,3,d1|sinLB|snv','sinSG|rubber|snv','sinSG|linear|area','sinSG|rubber|emsc']
POOL_RANGES = ['R1_1800-900','R2_1700-1500','R3_1500-900','R7_1700-1600']
POOL = [(v,c,r) for v in (0,1) for c in POOL_CHAINS for r in POOL_RANGES]          # 48 configuraciones de preprocesamiento

_CACHE = {}
def prep(vap, cname, rname, path='.cache/spectra_both.npz'):
    k = (vap, cname, rname)
    if k not in _CACHE:
        d = np.load(path); x = d['x']; Y = d['Y_vapor'] if vap else d['Y']
        ch = fs.build_chains()[cname]
        xr, X, _, pend = fc.preprocess_blocks(x, Y, fs.blocks_for(ch, fs.RANGES[rname]), defer_ref=True)
        _CACHE[k] = (xr, X, pend)
    return _CACHE[k]

def fit_predict(X, y, tr, te, pend, xr, clf):
    Xtr, Xte = X[tr], X[te]
    for p in pend:
        ref = Xtr.mean(0); a = fc.normalize(Xtr, xr, p['method'], p.get('order',2), ref=ref); Xte = fc.normalize(Xte, xr, p['method'], p.get('order',2), ref=ref); Xtr = a
    return fs.clf_scores(clf, Xtr, y[tr], Xte)

def ba_of(y, grp, s):
    return fs.metrics(y, grp, s)['BA']

def labelings(y, grp, unit, n, seed=0):
    """Etiquetas permutadas a nivel de unidad (archivo, tipo, conc, portaobjetos, medio) dentro de cada grupo. Incluye la real."""
    rng = np.random.default_rng(seed); ug = {}
    for g in np.unique(grp):
        us = [u for u in dict.fromkeys(unit[grp==g])]; ul = np.array([y[(grp==g)&(unit==u)][0] for u in us]); ug[g]=(us, ul)
    seen = {tuple(y)}; out = [y.copy()]; tries = 0
    while len(out) < n and tries < 40*n:
        tries += 1; yp = y.copy()
        for g,(us,ul) in ug.items():
            pl = rng.permutation(ul)
            for u,l in zip(us,pl): yp[(grp==g)&(unit==u)] = l
        t = tuple(yp)
        if t not in seen: seen.add(t); out.append(yp)
    return out

def perm_task(key, idx, y_list, grp, clf='PLS-DA'):
    """Devuelve matriz (n_etiquetados, n_configs) de exactitud balanceada."""
    res = np.zeros((len(y_list), len(POOL)))
    for j,(v,c,r) in enumerate(POOL):
        xr, X, pend = prep(v,c,r); Xs = X[idx]
        for i,yp in enumerate(y_list):
            res[i,j] = ba_of(yp, grp, fs.cv_scores(Xs, xr, pend, yp, grp, clf))
    return res

def nested(idx, y, grp, clfs=('PCA+LDA','PLS-DA')):
    """Selección anidada: en cada pliegue externo se elige la configuración con mejor BA interna (dejando fuera un grupo del entrenamiento) y se evalúa en el pliegue externo."""
    groups = np.unique(grp); s_out = np.full(len(y), np.nan); chosen = {}
    cfgs = [(v,c,r,k) for (v,c,r) in POOL for k in clfs]
    for g in groups:
        te = grp==g; tr = ~te
        inner = []
        for (v,c,r,k) in cfgs:
            xr, X, pend = prep(v,c,r); Xs = X[idx]
            s = fs.cv_scores(Xs[tr], xr, pend, y[tr], grp[tr], k); inner.append(ba_of(y[tr], grp[tr], s))
        b = int(np.nanargmax(inner)); v,c,r,k = cfgs[b]; chosen[g] = (v,c,r,k,float(inner[b]))
        xr, X, pend = prep(v,c,r); Xs = X[idx]
        s_out[te] = fit_predict(Xs, y, tr, te, pend, xr, k)
    return s_out, chosen
