"""Análisis posterior al barrido: efecto de los parámetros, validación dejando un día fuera, varianza por clase vs preparación,
test espectral de máximo |t| para ST vs EC y tabla resumen ST vs EC por día.
Entrada: datos/esc2_raw.pkl (lo escribe esc_barrido2.py; no se versiona por tamaño, se regenera en ~7 min con 2 núcleos).
Salida: datos/tabla_*.csv
Uso: python3 esc_analisis.py
"""
import pathlib, pickle, itertools, sys
import numpy as np, pandas as pd
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'analisis_cadenas_por_escenario'))
import esc_motor2 as e2
import esc_figuras as ef

OUT = HERE / 'datos'


def cargar():
    D = pickle.load(open(OUT / 'esc2_raw.pkl', 'rb'))
    return D['res'], {s['id']: s for s in D['sc']}


def tabla_larga(res):
    """Una fila por (escenario, configuración, política) con su silhouette y el rango percentil dentro del escenario."""
    rows = []
    for r in res:
        S = r['sil']
        for i in range(S.shape[0]):
            for j in range(S.shape[1]):
                if np.isfinite(S[i, j]): rows.append((r['id'], r['fam'], r['strat'], r['fecha'], i, j, S[i, j]))
    L = pd.DataFrame(rows, columns=['id', 'fam', 'strat', 'fecha', 'ci', 'pj', 'sil'])
    L = L.join(pd.DataFrame(e2.CONFIGS, columns=['win', 'tr', 'norm', 'vap', 'blk']), on='ci')
    L['pol'] = [e2.POL[j] for j in L.pj]
    L['rk'] = L.groupby('id').sil.rank(pct=True)
    def grupo(f):
        if f in ('todo', 'par ST-EC'): return 'bio_todo/ST-EC'
        if f.startswith('par BL'): return 'blanco-vs-X'
        if f.startswith('par'): return 'par bio otros'
        return f.split()[0]
    L['grp'] = L.fam.map(grupo)
    return L


def efecto_parametros(L):
    fac = []
    for g in ['bio_todo/ST-EC', 'blanco-vs-X', 'par bio otros']:
        Lg = L[L.grp == g]
        for fct in ['win', 'tr', 'norm', 'vap', 'blk', 'pol']:
            for lv, v in Lg.groupby(fct).rk.mean().items(): fac.append((g, fct, lv, round(float(v), 3), Lg.id.nunique()))
    return pd.DataFrame(fac, columns=['grupo', 'factor', 'nivel', 'rango_medio_silhouette', 'n_escenarios'])


def dejar_dia_fuera(L):
    """Para cada escenario ST-EC: configuración con mejor rango en los demás días, evaluada en el día excluido."""
    Ls = L[L.fam == 'par ST-EC'].copy(); Ls['cfgk'] = Ls.ci.astype(str) + '_' + Ls.pj.astype(str)
    piv = Ls.pivot_table(index='cfgk', columns='id', values='rk')
    ids = sorted(Ls.id.unique()); fe = dict(zip(Ls.id, Ls.fecha)); nm = {str(i) + '_' + str(j): (e2.CONFIGS[i], e2.POL[j]) for i in range(len(e2.CONFIGS)) for j in range(4)}
    out = []
    for i in ids:
        otros = [j for j in ids if fe[j] != fe[i]]
        m = piv[otros].dropna(thresh=len(otros) - 2).mean(axis=1); top = m.idxmax()
        out.append((i, m.max(), piv.loc[top, i], nm[top][0], nm[top][1]))
    return pd.DataFrame(out, columns=['id', 'rk_medio_otros', 'rk_excluido', 'cfg', 'pol'])


def r2(Z, evr, g):
    g = np.asarray(g); tot = ((Z - Z.mean(0)) ** 2).sum(0)
    ss = sum((g == u).sum() * (Z[g == u].mean(0) - Z.mean(0)) ** 2 for u in set(g))
    return float((ss / tot * evr[:Z.shape[1]]).sum() / evr[:Z.shape[1]].sum())


def varianza_clase_vs_unidad(res, scs, x, Y, Yv, inv):
    rows = []
    for r in res:
        if r['fam'] != 'todo': continue
        sc = scs[r['id']]; lab = np.array(sc['y']); un = np.array(sc['unit'])
        Z, keep, evr = ef.feats(sc, e2.DEFAULT, 'ninguna', x, Y, Yv, inv)
        la = np.log10(np.maximum(inv.loc[sc['rows'], 'A_max_1800_900'].values, 1e-3))
        d = dict(id=r['id'], n=r['n'], r2_clase=r2(Z[:, :3], evr, lab), r2_unidad=r2(Z[:, :3], evr, un), corrPC1_logA=float(np.corrcoef(Z[:, 0], la)[0, 1]))
        nb = ~np.isin(lab, ['BL', 'JU'])
        if nb.sum() > 3:
            sc2 = {**sc, 'rows': [a for a, b in zip(sc['rows'], nb) if b], 'y': [a for a, b in zip(sc['y'], nb) if b], 'unit': [a for a, b in zip(sc['unit'], nb) if b]}
            Zn, kn, en = ef.feats(sc2, e2.DEFAULT, 'ninguna', x, Y, Yv, inv)
            d.update(r2_clase_sinBL=r2(Zn[:, :3], en, np.array(sc2['y'])), r2_unidad_sinBL=r2(Zn[:, :3], en, np.array(sc2['unit'])), var3=float(en[:3].sum()))
        rows.append(d)
    return pd.DataFrame(rows).round(3)


def maxT_espectral(sc, x, Y, w='W1_1900-900', t='d2_11', nm='snv', cls=('ST', 'EC')):
    """Test de máximo |t| sobre el espectro entre medias de preparaciones; p exacto por todas las particiones de preparaciones."""
    rows = np.array(sc['rows']); lab = np.array(sc['y']); un = np.array(sc['unit'])
    T = e2.transforms_for(x, Y[rows]); F = e2.feature_matrix(x, T, w, t, nm); xs = x[e2.window_mask(x, e2.WINDOWS[w])]
    units = sorted(set(un)); yl = np.array([lab[un == u][0] for u in units]); M = np.array([F[un == u].mean(0) for u in units])
    ia = np.where(yl == cls[0])[0]; ib = np.where(yl == cls[1])[0]
    def stat(a, b):
        se = np.sqrt(M[a].var(0, ddof=1) / len(a) + M[b].var(0, ddof=1) / len(b)) + 1e-12
        return (M[a].mean(0) - M[b].mean(0)) / se
    tobs = stat(ia, ib); obs = np.abs(tobs).max(); n = len(units); k = len(ia); nulls = []
    for comb in itertools.combinations(range(n), k):
        rest = [i for i in range(n) if i not in comb]; nulls.append(np.abs(stat(list(comb), rest)).max())
    nulls = np.array(nulls)
    return dict(nA=len(ia), nB=len(ib), n_part=len(nulls), maxT=float(obs), nu_max=float(xs[np.abs(tobs).argmax()]), p=float((nulls >= obs - 1e-12).mean()))


def main():
    res, scs = cargar(); x, Y, Yv, inv = e2.load()
    L = tabla_larga(res)
    efecto_parametros(L).to_csv(OUT / 'tabla_efecto_parametros.csv', index=False)
    dejar_dia_fuera(L).to_csv(OUT / 'tabla_validacion_dejar_un_dia_fuera.csv', index=False)
    varianza_clase_vs_unidad(res, scs, x, Y, Yv, inv).to_csv(OUT / 'tabla_varianza_clase_vs_preparacion.csv', index=False)
    rt = []
    for r in res:
        if r['fam'] == 'par ST-EC':
            for tr, nm in [('d2_11', 'snv'), ('sg0', 'snv')]:
                d = maxT_espectral(scs[r['id']], x, Y, t=tr, nm=nm); d.update(id=r['id'], trans=tr + '+' + nm); rt.append(d)
    pd.DataFrame(rt)[['id', 'trans', 'nA', 'nB', 'n_part', 'maxT', 'nu_max', 'p']].round(3).to_csv(OUT / 'tabla_test_espectral_ST_EC.csv', index=False)
    rs = []
    for r in res:
        if r['fam'] == 'par ST-EC':
            t0 = r['top'][0]
            rs.append(dict(dia=r['fecha'][8:10] + '-' + r['fecha'][5:7], slide=r['strat'], unidades=r['units_por_clase'], n=r['n'], sil_mejor=round(r['sil_best'], 2), azar95=round(r['null_q95'], 2),
                           p_corr=round(r['p_best_corr'], 2), sil_D=round(r['sil_default'], 2), p_D=round(r['p_default'], 2), lopo=round(t0['lopo_ba'], 2), ret=f"{t0['n_ret']}/{r['n']}"))
    pd.DataFrame(rs).to_csv(OUT / 'tabla_ST_EC_por_dia.csv', index=False)
    import matplotlib; matplotlib.use('Agg')
    (HERE / 'figuras').mkdir(exist_ok=True)
    for d in sorted({r['fecha'] for r in res}):
        fig = ef.plot_day(d, {'res': res, 'sc': list(scs.values())}, pd.read_csv(OUT / 'esc2_resumen.csv'), x, Y, Yv, inv)
        fig.savefig(HERE / 'figuras' / f'fig_dia_{d}.png', dpi=200)


if __name__ == '__main__':
    main()
