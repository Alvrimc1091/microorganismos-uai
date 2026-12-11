"""Barrido de escenarios por día: preprocesamiento × ventana espectral × normalización, y métricas de agrupación.

Reglas del usuario (se respetan en todos los escenarios, salvo la familia diagnóstica «portaobjetos» que cruza portaobjetos a propósito):
  - no mezclar portaobjetos (NORMAL / MirrIR) ni medios de cultivo (BPW / SF) dentro de un escenario;
  - comparar clases solo entre concentraciones a <= 1 log;
  - primero dentro de una misma fecha (día).
Unidad = preparación (fecha, clase, concentración, portaobjetos, medio); sus espectros son réplicas.
Métrica principal = silueta (EUCLÍDEA, en las 3 primeras componentes principales) de las etiquetas reales; la significación se obtiene
permutando las etiquetas ENTRE UNIDADES (no entre espectros) y, para la mejor configuración, comparando con el máximo de la silueta
sobre todas las configuraciones probadas (corrección por búsqueda, «max-T»).
"""
import sys, math, itertools
import pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'analisis_cadenas_por_escenario'))
import numpy as np, pandas as pd
from scipy.signal import savgol_filter
import ftir_unidades as fu

WINDOWS = {'W1_1900-900': [(900, 1900)], 'W2_1800-900': [(900, 1800)], 'W3_1800-1300': [(1300, 1800)], 'W4_1700-1500': [(1500, 1700)],
           'W5_1500-900': [(900, 1500)], 'W6_1300-900': [(900, 1300)], 'W7_CH+1800-900': [(2800, 3050), (900, 1800)]}
TRANSFORMS = ['raw', 'sg0', 'd1', 'd2_11', 'd2_15', 'd2_21', 'lin']
NORMS = ['none', 'snv', 'msc', 'l2']
CONFIGS = [(w, t, n) for w in WINDOWS for t in TRANSFORMS for n in NORMS]
CFG_NAME = ['%s | %s | %s' % c for c in CONFIGS]
DEFAULT = ('W1_1900-900', 'd2_11', 'snv')            # cadena D del dashboard (SG 11, 2.ª derivada, 1900-900, SNV)
CL = {'Salmonella (ST)': 'ST', 'E. coli (EC)': 'EC', 'Blanco': 'BL', 'Mezcla ST+EC': 'MX', 'Enjuague': 'EN',
      'Enjuague inoculado con ST': 'EI', 'Jugo de pollo': 'JU'}


def load():
    x, Y, Yv, inv = fu.load()
    inv = inv.copy(); inv['fecha'] = inv.fecha.astype(str).str[:10]; inv['cl'] = inv.tipo.map(CL)
    s = inv.conc_log10_nominal.astype(str).str.replace('−', '-')
    inv['cn_lo'] = pd.to_numeric(s.str.split('-').str[0], errors='coerce'); inv['cn_hi'] = pd.to_numeric(s.str.split('-').str[-1], errors='coerce')
    inv['slide'] = inv.portaobjetos
    return x, Y, inv


def _sg(Y, wl, d, dx): return savgol_filter(Y, wl, 3, deriv=d, delta=dx, axis=1)


def build_matrices(x, Y):
    """Devuelve dict config -> matriz (n_espectros × p_ventana), float32. Transformación de espectro completo, luego recorte y normalización."""
    dx = float(np.median(np.diff(x)))
    T = {'raw': Y, 'sg0': _sg(Y, 11, 0, dx), 'd1': _sg(Y, 11, 1, dx), 'd2_11': _sg(Y, 11, 2, dx), 'd2_15': _sg(Y, 15, 2, dx), 'd2_21': _sg(Y, 21, 2, dx)}
    out = {}
    for w, segs in WINDOWS.items():
        m = np.zeros(len(x), bool)
        for lo, hi in segs: m |= (x >= lo) & (x <= hi)
        for t in TRANSFORMS:
            if t == 'lin':   # SG 11 y línea de base recta entre los extremos de cada segmento de la ventana
                B = []
                for lo, hi in segs:
                    mm = (x >= lo) & (x <= hi); xs = x[mm]; S = T['sg0'][:, mm]
                    a = S[:, [0]]; b = S[:, [-1]]; B.append(S - (a + (b - a) * (xs - xs[0]) / (xs[-1] - xs[0])))
                Z = np.concatenate(B, axis=1)
            else:
                Z = T[t][:, m]
            for nm in NORMS:
                if nm == 'none': R = Z
                elif nm == 'snv': R = (Z - Z.mean(1, keepdims=True)) / np.maximum(Z.std(1, keepdims=True), 1e-12)
                elif nm == 'l2': R = Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-12)
                else:  # msc con referencia = espectro medio de todos los espectros (fija)
                    ref = Z.mean(0); R = np.empty_like(Z)
                    for i in range(len(Z)):
                        p = np.polyfit(ref, Z[i], 1); R[i] = (Z[i] - p[1]) / (p[0] if abs(p[0]) > 1e-12 else 1e-12)
                out[(w, t, nm)] = R.astype(np.float32)
    return out


# ---------- escenarios ----------
def conc_ok(a, b, tol=1.0):
    gap = max(a[0] - b[1], b[0] - a[1], 0.0); return gap <= tol + 1e-9


def units_of(inv, rows):
    """Etiqueta de unidad por espectro: (fecha, clase, conc, portaobjetos, medio); blancos y jugo: una unidad por (fecha, portaobjetos, medio)."""
    d = inv.loc[rows]; u = []
    for r in d.itertuples():
        c = '' if r.cl in ('BL', 'JU') else '%d-%d' % (r.cn_lo, r.cn_hi)
        u.append('|'.join([r.fecha, r.cl, c, r.slide, str(r.medio)]))
    return np.array(u)


def make_scenarios(inv):
    """Lista de escenarios (dict). Cada uno: id, fecha, familia, strat, rows (índices en inv), y (etiqueta), unit (unidad), note."""
    sc = []
    cls_order = ['BL', 'ST', 'EC', 'MX', 'EN', 'EI', 'JU']

    def add(fam, fecha, strat, rows, ylab, note=''):
        rows = np.array(rows); ylab = np.array(ylab)
        ks, cnt = np.unique(ylab, return_counts=True)
        if len(ks) < 2 or (cnt < 2).any() or len(rows) < 6: return
        un = units_of(inv, rows)
        sc.append(dict(id='%s | %s | %s' % (fecha, strat, fam), fecha=fecha, fam=fam, strat=strat, rows=rows, y=ylab, unit=un, note=note))

    I = inv
    for (fecha, slide), g0 in I.groupby(['fecha', 'slide']):
        for medio in sorted(g0.medio.unique()):
            if medio == 'jugo': continue
            g = g0[(g0.medio == medio) | ((g0.cl == 'JU') & (medio == 'SF'))]
            strat = '%s %s' % (slide, medio)
            present = [c for c in cls_order if (g.cl == c).sum() >= 2]
            # todo
            if len(present) >= 2:
                gg = g[g.cl.isin(present)]; add('todo', fecha, strat, gg.index, gg.cl.values)
            # pares (concentraciones a <= 1 log; blancos y jugo sin concentración)
            for a, b in itertools.combinations(present, 2):
                ga, gb = g[g.cl == a], g[g.cl == b]
                def ivs(gx): return gx.groupby(['cn_lo', 'cn_hi']).size().index.tolist()
                nocn = lambda c: c in ('BL', 'JU')
                if nocn(a) or nocn(b):
                    ra, rb = ga, gb      # el blanco/jugo no tiene concentración: se usan todas las unidades de la otra clase
                else:
                    ia, ib = ivs(ga), ivs(gb)
                    keepa = [iv for iv in ia if any(conc_ok(iv, jv) for jv in ib)]; keepb = [jv for jv in ib if any(conc_ok(iv, jv) for iv in ia)]
                    ra = ga[[(r.cn_lo, r.cn_hi) in keepa for r in ga.itertuples()]]; rb = gb[[(r.cn_lo, r.cn_hi) in keepb for r in gb.itertuples()]]
                if len(ra) >= 2 and len(rb) >= 2:
                    add('par %s-%s' % (a, b), fecha, strat, list(ra.index) + list(rb.index), [a] * len(ra) + [b] * len(rb))
            # concentración dentro de una clase (descriptivo: 1 preparación por concentración)
            for c in ['ST', 'EC', 'MX', 'EN', 'EI']:
                gc = g[g.cl == c]; lab = (gc.cn_lo.astype(int).astype(str) + '-' + gc.cn_hi.astype(int).astype(str)).values
                if len(set(lab)) >= 3: add('conc %s' % c, fecha, strat, gc.index, lab, note='una preparación por concentración: solo descriptivo')
    # medio (BPW vs SF) en blancos, mismo día y portaobjetos
    for (fecha, slide), g0 in I[I.cl == 'BL'].groupby(['fecha', 'slide']):
        if g0.medio.nunique() >= 2: add('medio BL', fecha, slide, g0.index, g0.medio.values, note='blancos')
    # portaobjetos (diagnóstico: cruza portaobjetos a propósito)
    for (fecha, medio), g0 in I[I.medio != 'jugo'].groupby(['fecha', 'medio']):
        if g0.slide.nunique() < 2: continue
        for c in ['BL', 'ST', 'EC', 'MX', 'EN', 'EI']:
            gc = g0[g0.cl == c]
            if gc.slide.nunique() < 2: continue
            if c != 'BL':   # unidades a <= 1 log entre portaobjetos
                ivs = {s: gc[gc.slide == s].groupby(['cn_lo', 'cn_hi']).size().index.tolist() for s in gc.slide.unique()}
                s1, s2 = list(ivs)
                k1 = [iv for iv in ivs[s1] if any(conc_ok(iv, jv) for jv in ivs[s2])]; k2 = [jv for jv in ivs[s2] if any(conc_ok(iv, jv) for iv in ivs[s1])]
                in1 = np.array([(r.cn_lo, r.cn_hi) in k1 for r in gc.itertuples()]); in2 = np.array([(r.cn_lo, r.cn_hi) in k2 for r in gc.itertuples()])
                keep = ((gc.slide.values == s1) & in1) | ((gc.slide.values == s2) & in2)
                gc = gc[keep]
            add('portaobjetos %s' % c, fecha, medio, gc.index, gc.slide.values, note='diagnóstico: cruza portaobjetos')
    return sc


# ---------- métricas ----------
def pca_scores(X, k=3):
    Xc = X.astype(np.float64) - X.mean(0)
    U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    k = min(k, len(S)); return U[:, :k] * S[:k], (S ** 2) / max((S ** 2).sum(), 1e-300)


def dist_mat(Z):
    sq = (Z ** 2).sum(1); D2 = sq[:, None] + sq[None, :] - 2 * Z @ Z.T; np.maximum(D2, 0, out=D2); return np.sqrt(D2)


def silhouette_batch(D, labs, K):
    """labs: (P, n) enteros 0..K-1. Devuelve silueta media (P,)."""
    P, n = labs.shape
    L = np.zeros((P, n, K), np.float64); L[np.arange(P)[:, None], np.arange(n)[None, :], labs] = 1.0
    S = np.einsum('ij,pjk->pik', D, L)                       # (P,n,K): suma de distancias de i a cada clase
    nk = L.sum(1)                                            # (P,K)
    own = np.take_along_axis(nk, labs, axis=1)               # (P,n) tamaño de la clase propia
    a = np.take_along_axis(S, labs[:, :, None], axis=2)[:, :, 0] / np.maximum(own - 1, 1)
    M = S / np.maximum(nk[:, None, :], 1)
    M = np.where(nk[:, None, :] > 0, M, np.inf)
    M[np.arange(P)[:, None], np.arange(n)[None, :], labs] = np.inf
    b = M.min(2)
    s = (b - a) / np.maximum(np.maximum(a, b), 1e-300)
    s = np.where(own > 1, s, 0.0)
    return s.mean(1)


def perm_labels(ylab_idx, unit_idx, ul, P, rng):
    """Permuta las etiquetas de clase entre unidades. ul: etiqueta (0..K-1) de cada unidad; unit_idx: unidad de cada espectro."""
    U = len(ul)
    perm = np.argsort(rng.random((P, U)), axis=1)
    out = ul[perm][:, unit_idx]
    return np.vstack([ylab_idx[None, :], out])              # la fila 0 es lo observado


def n_distinct_labelings(ul, K):
    U = len(ul); cnt = np.bincount(ul, minlength=K)
    return math.exp(math.lgamma(U + 1) - sum(math.lgamma(c + 1) for c in cnt))


def lopo_ba(Z, y, groups):
    """Exactitud balanceada al dejar fuera una preparación (o un espectro si la clase tiene una sola) — LDA con encogimiento en Z."""
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA
    pred = np.full(len(y), -1)
    for g in np.unique(groups):
        te = groups == g; tr = ~te
        if len(np.unique(y[tr])) < len(np.unique(y)): pred[te] = -2; continue
        try:
            m = LDA(solver='lsqr', shrinkage='auto').fit(Z[tr], y[tr]); pred[te] = m.predict(Z[te])
        except Exception:
            pred[te] = -2
    ks = np.unique(y); rec = [np.mean(pred[y == k] == k) for k in ks]
    return float(np.mean(rec))


def evaluate(sc, mats, A, P=200, seed=1):
    """Evalúa un escenario en todas las configuraciones. Devuelve dict con silueta por configuración, nulos y métricas de las mejores."""
    rng = np.random.default_rng(seed)
    rows = sc['rows']; labs_txt = sc['y']; ks = sorted(set(labs_txt)); K = len(ks)
    yi = np.array([ks.index(v) for v in labs_txt]); uk = sorted(set(sc['unit'])); uidx = np.array([uk.index(u) for u in sc['unit']])
    ul = np.zeros(len(uk), int)
    for j, u in enumerate(uk): ul[j] = yi[uidx == j][0]
    assert all(len(set(yi[uidx == j])) == 1 for j in range(len(uk))), 'unidad con dos etiquetas'
    PL = perm_labels(yi, uidx, ul, P, rng)                   # (P+1, n)
    nd = n_distinct_labelings(ul, K)
    sil = np.zeros((len(CONFIGS), P + 1))
    for ci, c in enumerate(CONFIGS):
        Z, _ = pca_scores(mats[c][rows], 3); sil[ci] = silhouette_batch(dist_mat(Z), PL, K)
    obs = sil[:, 0]; null_max = sil[:, 1:].max(0)
    best = int(np.argmax(obs)); di = CONFIGS.index(DEFAULT)
    # baseline de amplitud sola (log10 A máx)
    la = np.log10(np.maximum(A[rows], 1e-4)); Za = la[:, None]; amp = silhouette_batch(dist_mat(Za), PL, K)
    res = dict(id=sc['id'], fecha=sc['fecha'], fam=sc['fam'], strat=sc['strat'], n=len(rows), K=K, U=len(uk),
               units_por_clase='/'.join(str(int((ul == k).sum())) for k in range(K)), clases='/'.join(ks), n_perm_distintas=nd,
               p_min=1.0 / nd, sil=obs, sil_best=float(obs[best]), cfg_best=CFG_NAME[best],
               p_best_unc=float((1 + (sil[best, 1:] >= obs[best] - 1e-12).sum()) / (P + 1)),
               p_best_corr=float((1 + (null_max >= obs[best] - 1e-12).sum()) / (P + 1)),
               sil_default=float(obs[di]), p_default=float((1 + (sil[di, 1:] >= obs[di] - 1e-12).sum()) / (P + 1)),
               sil_amp=float(amp[0]), p_amp=float((1 + (amp[1:] >= amp[0] - 1e-12).sum()) / (P + 1)),
               null_q95=float(np.quantile(null_max, 0.95)), null_med=float(np.median(null_max)), note=sc['note'])
    # segunda etapa: top-10 configuraciones -> dimensiones, outliers, ARI, LOPO
    top = np.argsort(-obs)[:10]; ref = []
    for ci in top:
        Zs, evr = pca_scores(mats[CONFIGS[ci]][rows], 5)
        row = dict(cfg=CFG_NAME[ci], sil_k3=float(obs[ci]))
        for k in (2, 5):
            kk = min(k, Zs.shape[1]); row['sil_k%d' % k] = float(silhouette_batch(dist_mat(Zs[:, :kk]), yi[None, :], K)[0])
        from sklearn.cluster import KMeans
        from sklearn.metrics import adjusted_rand_score
        km = KMeans(n_clusters=K, n_init=10, random_state=0).fit(Zs[:, :3]); row['ari'] = float(adjusted_rand_score(yi, km.labels_))
        cnt_units = {k: len(set(uidx[yi == k])) for k in range(K)}
        grp = np.where(np.array([cnt_units[k] for k in yi]) >= 2, uidx, 10000 + np.arange(len(yi)))
        row['lopo_ba'] = lopo_ba(Zs[:, :3], yi, grp); row['lopo_ok'] = all(v >= 2 for v in cnt_units.values()); row['var3'] = float(evr[:3].sum())
        ref.append(row)
    res['top'] = ref
    return res
