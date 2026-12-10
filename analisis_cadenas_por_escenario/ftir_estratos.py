"""ST vs EC DENTRO de cada estrato (fecha, portaobjetos, medio), comparando solo preparaciones con |dif. de concentración| <= 1 log.

Unidad = preparación de un estrato (promedio de sus espectros). Un 'par' = (preparación ST, preparación EC) del mismo estrato con
|cn_ST - cn_EC| <= 1. Patrón = promedio de las diferencias ST - EC de los pares de entrenamiento (dirección de diferencia de medias).
Prueba: para cada par de prueba, la puntuación w·(x_ST - x_EC) debe ser > 0. Entrenamiento = pares que no comparten ninguna
preparación con el par de prueba (se deja fuera el par completo). Nulo = todas las reasignaciones de la especie entre las
preparaciones del estrato (mismo número de ST y EC), rehaciendo los pares con las etiquetas permutadas (exacto, sin muestreo).
"""
import itertools, numpy as np, pandas as pd


def make_pairs(cn, sp, max_dif=1.0, exact=False):
    st = np.where(sp == 'ST')[0]; ec = np.where(sp == 'EC')[0]
    lim = 0.0 if exact else max_dif
    return [(a, b) for a in st for b in ec if abs(cn[a] - cn[b]) <= lim + 1e-9]


def acc_pairs(X, cn, sp, max_dif=1.0, exact=False, detail=False):
    """Exactitud pareada dejando fuera el par de prueba completo (todo par que comparta preparación con él)."""
    pairs = make_pairs(cn, sp, max_dif, exact)
    if len(pairs) < 2: return (np.nan, []) if detail else np.nan
    D = {p: X[p[0]] - X[p[1]] for p in pairs}; out = []
    for p in pairs:
        tr = [q for q in pairs if q[0] != p[0] and q[1] != p[1]]
        if not tr: continue
        w = np.mean([D[q] for q in tr], axis=0); s = float(w @ D[p])
        out.append((p, s, 1.0 if s > 0 else 0.5 if s == 0 else 0.0, len(tr)))
    if not out: return (np.nan, []) if detail else np.nan
    a = float(np.mean([o[2] for o in out]))
    return (a, out) if detail else a


def test_estrato(X, cn, sp, exact=False):
    obs, det = acc_pairs(X, cn, sp, exact=exact, detail=True)
    if np.isnan(obs): return dict(acc=np.nan, p=np.nan, n_pares_prueba=0, n_asignaciones=0, nulo_media=np.nan), det
    n = len(sp); ns = int((sp == 'ST').sum()); nul = []
    for idx in itertools.combinations(range(n), ns):
        s2 = np.array(['EC'] * n, dtype=object); s2[list(idx)] = 'ST'
        a = acc_pairs(X, cn, s2, exact=exact)
        if not np.isnan(a): nul.append(a)
    nul = np.array(nul)
    return dict(acc=obs, p=float(np.mean(nul >= obs - 1e-12)), n_pares_prueba=len(det), n_asignaciones=len(nul), nulo_media=float(nul.mean())), det


def _fecha_means(X, fechas, cn, sp, exact):
    """Por fecha: diferencia media ST-EC de sus pares (cada fecha pesa igual) y las diferencias de cada par."""
    out = {}
    for f in np.unique(fechas):
        k = np.where(fechas == f)[0]
        pr = make_pairs(cn[k], sp[k], 1.0, exact)
        if not pr: continue
        D = np.array([X[k[a]] - X[k[b]] for a, b in pr])
        out[f] = (D.mean(0), D)
    return out


def cross_date(X, fechas, cn, sp, exact=False):
    """Deja una fecha fuera: patrón = promedio (entre fechas) de la diferencia media ST-EC de las demás; prueba en los pares de la fecha retenida.
    Devuelve (exactitud media por fecha, dict fecha -> exactitud, nº de pares de prueba)."""
    fm = _fecha_means(X, fechas, cn, sp, exact); res = {}
    for f, (_, D) in fm.items():
        tr = [m for g, (m, _) in fm.items() if g != f]
        if not tr: continue
        w = np.mean(tr, axis=0); s = D @ w
        res[f] = float(np.mean(np.where(s > 0, 1.0, np.where(s == 0, 0.5, 0.0))))
    if not res: return np.nan, res
    return float(np.mean(list(res.values()))), res


def perm_species_by_date(sp, fechas, rng):
    s2 = sp.copy()
    for f in np.unique(fechas):
        k = np.where(fechas == f)[0]; s2[k] = rng.permutation(sp[k])
    return s2


def test_cross_date(X, fechas, cn, sp, exact=False, N=2000, seed=5):
    obs, per = cross_date(X, fechas, cn, sp, exact)
    if np.isnan(obs) or len(per) < 2: return dict(acc=np.nan, p=np.nan, n_fechas=len(per), nulo_media=np.nan), per
    rng = np.random.default_rng(seed); nul = []
    for _ in range(N):
        a, _p = cross_date(X, fechas, cn, perm_species_by_date(sp, fechas, rng), exact)
        if not np.isnan(a): nul.append(a)
    nul = np.array(nul)
    return dict(acc=obs, p=float((1 + np.sum(nul >= obs - 1e-12)) / (1 + len(nul))), n_fechas=len(per), nulo_media=float(nul.mean())), per
