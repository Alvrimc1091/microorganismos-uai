"""Motor v2 del barrido de escenarios (preprocesamiento a demanda por escenario, con más factores).

Factores de cada configuración (784 × 4 políticas de outliers):
  ventana espectral (7) × transformación (7) × normalización (4) × corrección de vapor de agua (no/sí) × resta del blanco pareado (no/sí)
  política de outliers: ninguna | réplica (espectro lejano a la mediana de su preparación) | A máx < 0,03 (no blancos) | ambas.
Todo lo anterior se decide SIN mirar las etiquetas de clase, así que es legítimo repetirlo en cada permutación.
Métrica: silueta euclídea en 3 PC de las etiquetas reales; p por permutación de etiquetas ENTRE preparaciones, corregido por búsqueda (max sobre todas las
configuraciones válidas del escenario). Se reporta aparte la configuración por defecto (cadena D del dashboard), que no tiene corrección porque no se busca.
"""
import sys, math, itertools
import pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'analisis_cadenas_por_escenario'))
import numpy as np, pandas as pd
from scipy.signal import savgol_filter
import esc_motor as m1
from esc_motor import WINDOWS, TRANSFORMS, NORMS, pca_scores, dist_mat, silhouette_batch, lopo_ba, make_scenarios, units_of, load as load1

VAP = ['no', 'si']; BLS = ['no', 'si']; POL = ['ninguna', 'replica', 'A<0.03', 'ambas']
CONFIGS = [(w, t, n, v, b) for w in WINDOWS for t in TRANSFORMS for n in NORMS for v in VAP for b in BLS]
CFG_NAME = ['%s | %s | %s | vap=%s | -blanco=%s' % c for c in CONFIGS]
DEFAULT = ('W1_1900-900', 'd2_11', 'snv', 'no', 'no')
MIN_A = 0.03


def load():
    x, Y, Yv, inv = __import__('ftir_unidades').load()
    inv = inv.copy(); inv['fecha'] = inv.fecha.astype(str).str[:10]; inv['cl'] = inv.tipo.map(m1.CL)
    s = inv.conc_log10_nominal.astype(str).str.replace('−', '-')
    inv['cn_lo'] = pd.to_numeric(s.str.split('-').str[0], errors='coerce'); inv['cn_hi'] = pd.to_numeric(s.str.split('-').str[-1], errors='coerce')
    inv['slide'] = inv.portaobjetos
    return x, Y, Yv, inv


def blank_mean_for(inv, Ysrc, rows):
    """Media de los blancos (mismo fecha, portaobjetos y medio) de cada espectro; None si falta alguno o si hay un blanco entre los espectros."""
    out = np.zeros((len(rows), Ysrc.shape[1])); cache = {}
    for k, r in enumerate(rows):
        a = inv.loc[r]
        if a.cl in ('BL', 'JU'): return None
        key = (a.fecha, a.slide, a.medio)
        if key not in cache:
            bl = inv[(inv.cl == 'BL') & (inv.fecha == a.fecha) & (inv.slide == a.slide) & (inv.medio == a.medio)].index.values
            cache[key] = Ysrc[bl].mean(0) if len(bl) else None
        if cache[key] is None: return None
        out[k] = cache[key]
    return out


def transforms_for(x, Yb):
    dx = float(np.median(np.diff(x)))
    sg = lambda wl, d: savgol_filter(Yb, wl, 3, deriv=d, delta=dx, axis=1)
    return {'raw': Yb, 'sg0': sg(11, 0), 'd1': sg(11, 1), 'd2_11': sg(11, 2), 'd2_15': sg(15, 2), 'd2_21': sg(21, 2)}


def window_mask(x, segs):
    mk = np.zeros(len(x), bool)
    for lo, hi in segs: mk |= (x >= lo) & (x <= hi)
    return mk


def feature_matrix(x, T, w, t, nm):
    segs = WINDOWS[w]
    if t == 'lin':
        B = []
        for lo, hi in segs:
            mm = (x >= lo) & (x <= hi); xs = x[mm]; S = T['sg0'][:, mm]
            a = S[:, [0]]; b = S[:, [-1]]; B.append(S - (a + (b - a) * (xs - xs[0]) / (xs[-1] - xs[0])))
        Z = np.concatenate(B, axis=1)
    else:
        Z = T[t][:, window_mask(x, segs)]
    if nm == 'none': return Z
    if nm == 'snv': return (Z - Z.mean(1, keepdims=True)) / np.maximum(Z.std(1, keepdims=True), 1e-12)
    if nm == 'l2': return Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-12)
    ref = Z.mean(0); R = np.empty_like(Z)
    for i in range(len(Z)):
        p = np.polyfit(ref, Z[i], 1); R[i] = (Z[i] - p[1]) / (p[0] if abs(p[0]) > 1e-12 else 1e-12)
    return R


def rep_outliers(Z5, uidx):
    """Espectros lejanos a la mediana de su preparación (solo preparaciones con >= 3 espectros): distancia > mediana + 3.5 MAD robustos."""
    d = np.full(len(Z5), np.nan)
    for u in np.unique(uidx):
        ii = np.where(uidx == u)[0]
        if len(ii) >= 3: d[ii] = np.linalg.norm(Z5[ii] - np.median(Z5[ii], axis=0), axis=1)
    ok = ~np.isnan(d)
    if ok.sum() < 6: return np.zeros(len(Z5), bool)
    med = np.median(d[ok]); mad = 1.4826 * np.median(np.abs(d[ok] - med)) + 1e-12
    out = np.zeros(len(Z5), bool); out[ok] = d[ok] > med + 3.5 * mad
    return out


def evaluate(sc, x, Y, Yv, inv, P=300, seed=1, detail=True):
    rng = np.random.default_rng(seed)
    rows = sc['rows']; labs_txt = sc['y']; ks = sorted(set(labs_txt)); K = len(ks)
    yi = np.array([ks.index(v) for v in labs_txt]); uk = sorted(set(sc['unit'])); uidx = np.array([uk.index(u) for u in sc['unit']])
    ul = np.array([yi[uidx == j][0] for j in range(len(uk))])
    PL = m1.perm_labels(yi, uidx, ul, P, rng)
    # nº de particiones distintas de unidades (clases del mismo tamaño son intercambiables)
    from collections import Counter
    nd = m1.n_distinct_labelings(ul, K)
    for sz, mult in Counter(np.bincount(ul, minlength=K)).items(): nd /= math.factorial(mult)
    A = inv.loc[rows, 'A_max_1800_900'].values; isbl = inv.loc[rows, 'cl'].isin(['BL', 'JU']).values
    lowA = (A < MIN_A) & ~isbl
    nC = len(CONFIGS); sil = np.full((nC, len(POL), P + 1), np.nan)
    bases = {}
    for v in VAP:
        Ysrc = Y if v == 'no' else Yv
        bases[(v, 'no')] = Ysrc[rows]
        bm = blank_mean_for(inv, Ysrc, rows)
        bases[(v, 'si')] = None if bm is None else Ysrc[rows] - bm
    keepinfo = {}
    for (v, b), Yb in bases.items():
        if Yb is None: continue
        T = transforms_for(x, Yb)
        for w in WINDOWS:
            for t in TRANSFORMS:
                for nm in NORMS:
                    ci = CONFIGS.index((w, t, nm, v, b)); Zf = feature_matrix(x, T, w, t, nm)
                    Zs, _ = pca_scores(Zf, 5); seen = {}
                    for pi, pol in enumerate(POL):
                        keep = np.ones(len(rows), bool)
                        if pol in ('replica', 'ambas'): keep &= ~rep_outliers(Zs, uidx)
                        if pol in ('A<0.03', 'ambas'): keep &= ~lowA
                        if pol != 'ninguna':
                            cnt = np.bincount(yi[keep], minlength=K)
                            if (cnt < 2).any(): continue
                        kb = keep.tobytes()
                        if kb in seen: sil[ci, pi] = sil[ci, seen[kb]]; continue
                        seen[kb] = pi
                        Zk = Zs[keep, :3] if keep.all() else pca_scores(Zf[keep], 3)[0]
                        sil[ci, pi] = silhouette_batch(dist_mat(Zk), PL[:, keep], K)
                        keepinfo[(ci, pi)] = int((~keep).sum())
    obs = sil[:, :, 0]
    valid = ~np.isnan(obs)
    flat = np.where(valid, obs, -np.inf); bi = np.unravel_index(np.argmax(flat), flat.shape)
    null_max = np.nanmax(np.nanmax(sil[:, :, 1:], axis=1), axis=0)
    di = CONFIGS.index(DEFAULT)
    pc = lambda a, o: float((1 + (a >= o - 1e-12).sum()) / (len(a) + 1))
    la = np.log10(np.maximum(A, 1e-4)); amp = silhouette_batch(dist_mat(la[:, None]), PL, K)
    res = dict(id=sc['id'], fecha=sc['fecha'], fam=sc['fam'], strat=sc['strat'], n=len(rows), K=K, U=len(uk),
               units_por_clase='/'.join(str(int((ul == k).sum())) for k in range(K)), clases='/'.join(ks), n_particiones=nd, p_min=1.0 / nd,
               n_validas=int(valid.sum()), sil_best=float(obs[bi]), cfg_best=CFG_NAME[bi[0]], pol_best=POL[bi[1]], desc_best=keepinfo.get(bi, 0),
               p_best_unc=pc(sil[bi[0], bi[1], 1:], obs[bi]), p_best_corr=pc(null_max, obs[bi]),
               sil_default=float(obs[di, 0]), p_default=pc(sil[di, 0, 1:], obs[di, 0]),
               sil_amp=float(amp[0]), p_amp=pc(amp[1:], amp[0]), null_q95=float(np.quantile(null_max, 0.95)), null_med=float(np.median(null_max)), note=sc['note'],
               n_blanco_ok=int(bases[('no', 'si')] is not None))
    res['sil'] = obs.astype(np.float32); res['null_max'] = null_max.astype(np.float32)
    if detail:
        from sklearn.cluster import KMeans
        from sklearn.metrics import adjusted_rand_score
        order = np.argsort(-flat, axis=None)[:10]; top = []
        for o in order:
            ci, pi = np.unravel_index(o, flat.shape)
            if not np.isfinite(flat[ci, pi]): continue
            v, b = CONFIGS[ci][3], CONFIGS[ci][4]; T = transforms_for(x, bases[(v, b)])
            Zf = feature_matrix(x, T, CONFIGS[ci][0], CONFIGS[ci][1], CONFIGS[ci][2]); Zs, evr = pca_scores(Zf, 5)
            keep = np.ones(len(rows), bool)
            if POL[pi] in ('replica', 'ambas'): keep &= ~rep_outliers(Zs, uidx)
            if POL[pi] in ('A<0.03', 'ambas'): keep &= ~lowA
            Zs, evr = pca_scores(Zf[keep], 5); yk = yi[keep]; uk_ = uidx[keep]
            row = dict(cfg=CFG_NAME[ci], pol=POL[pi], sil_k3=float(obs[ci, pi]))
            for k in (2, 5): row['sil_k%d' % k] = float(silhouette_batch(dist_mat(Zs[:, :min(k, Zs.shape[1])]), yk[None, :], K)[0])
            km = KMeans(n_clusters=K, n_init=10, random_state=0).fit(Zs[:, :3]); row['ari'] = float(adjusted_rand_score(yk, km.labels_))
            cu = {k: len(set(uk_[yk == k])) for k in range(K)}
            grp = np.where(np.array([cu[k] for k in yk]) >= 2, uk_, 10000 + np.arange(len(yk)))
            row['lopo_ba'] = lopo_ba(Zs[:, :3], yk, grp); row['lopo_ok'] = all(c >= 2 for c in cu.values()); row['var3'] = float(evr[:3].sum()); row['n_ret'] = int(keep.sum())
            top.append(row)
        res['top'] = top
    return res
