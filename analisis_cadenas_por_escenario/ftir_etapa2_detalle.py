"""Detalle de la etapa 2 (ST vs EC entre fechas, BPW, mismo portaobjetos, pares a <= 1 log; cadena D).

Salidas (en la carpeta de trabajo):
  etapa2_datos_usados.csv          una fila por preparación (unidad) con sus espectros
  etapa2_pares.csv                 pares ST-EC con puntuación del patrón de las otras fechas
  etapa2_matriz_confusion.csv      matrices de confusión (por unidad, centrando cada fecha) y exactitud
  etapa2_clusters_metricas.csv     silueta y ARI de k-means con su nulo
  etapa2_clusters_coordenadas.csv  coordenadas PCA de cada unidad (sin centrar y centradas por fecha)
  etapa2_patron_espectral.csv      diferencia media ST-EC por fecha y promedio, por número de onda
  etapa2_patron_consistencia.csv   similitud coseno entre fechas del patrón y su nulo
"""
import sys; sys.path.insert(0, '.')
import numpy as np, pandas as pd
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, adjusted_rand_score
import ftir_unidades as fu, ftir_vapor as fv, ftir_estratos as fe

x, Y, Yv, inv = fu.load(); S = fu.samples(inv, Y); T, U = fu.build_units(S)
U['fecha'] = U.fecha.astype(str).str[:10]
Mu = fu.unit_matrix(Y, U); xr, X, pend = fu.prep_chain(x, Mu, fu.CH['D']); assert not pend
MEDIO = 'BPW'; rng = np.random.default_rng(3); NPERM = 2000
labs = inv.set_index('row')

# 1) datos usados ---------------------------------------------------------------------------
rows = []
for i, u in U.iterrows():
    r = u.rows
    rows.append(dict(fecha=u.fecha, portaobjetos=u.slide, medio=u.medio, especie=u.sp, conc_log10=int(u.cn), preparacion=u.prep,
                     n_espectros=len(r), A_max_mediana=float(np.median(S.set_index('row').loc[r, 'A_max_1800_900'])),
                     hojas='; '.join(str(labs.loc[k, 'hoja']) for k in r)))
D0 = pd.DataFrame(rows); D0['unidad_idx'] = range(len(D0))
res = {}; conf_rows = []; pair_rows = []; clus_rows = []; coord_rows = []; pat_rows = []; cons_rows = []
for s in ('MIRRIR', 'NORMAL'):
    fechas = [f for f, g in U[(U.slide == s) & (U.medio == MEDIO)].groupby('fecha') if g.sp.nunique() == 2]
    idx = np.where((U.slide == s) & (U.medio == MEDIO) & (U.fecha.isin(fechas)))[0]
    fe_ = U.fecha.values[idx]; cn = U.cn.values[idx].astype(float); sp = U.sp.values[idx].astype(object); Xs = X[idx]
    D0.loc[D0.unidad_idx.isin(idx), 'en_etapa2'] = True

    for exact in (False, True):
        tipo = 'misma concentración' if exact else 'dif. ≤ 1 log'
        fm = fe._fecha_means(Xs, fe_, cn, sp, exact)
        cm = np.zeros((2, 2)); cmd = {}
        for f in fm:
            tr = [m for g, (m, _) in fm.items() if g != f]
            if not tr: continue
            w = np.mean(tr, axis=0); k = np.where(fe_ == f)[0]
            pr = fe.make_pairs(cn[k], sp[k], 1.0, exact)
            for a, b in pr:
                pair_rows.append(dict(portaobjetos=s, tipo_pares=tipo, fecha=f, cn_ST=cn[k[a]], cn_EC=cn[k[b]], dif_ST_menos_EC=cn[k[a]] - cn[k[b]],
                                      puntuacion=float(w @ (Xs[k[a]] - Xs[k[b]]))))
            ids = sorted({a for a, _ in pr} | {b for _, b in pr})
            sc = np.array([w @ Xs[k[i]] for i in ids]); sc = sc - sc.mean()      # se centra la fecha (sin etiquetas)
            pred = np.where(sc > 0, 'ST', 'EC'); true = np.array([sp[k[i]] for i in ids])
            c = np.array([[np.sum((true == 'ST') & (pred == 'ST')), np.sum((true == 'ST') & (pred == 'EC'))],
                          [np.sum((true == 'EC') & (pred == 'ST')), np.sum((true == 'EC') & (pred == 'EC'))]])
            cmd[f] = c; cm += c
        for f, c in list(cmd.items()) + [('todas', cm)]:
            tp, fn, fp, tn = c[0, 0], c[0, 1], c[1, 0], c[1, 1]
            conf_rows.append(dict(portaobjetos=s, tipo_pares=tipo, fecha=f, ST_pred_ST=tp, ST_pred_EC=fn, EC_pred_ST=fp, EC_pred_EC=tn,
                                  exactitud=(tp + tn) / c.sum(), sensibilidad_ST=tp / max(tp + fn, 1), especificidad_EC=tn / max(tn + fp, 1),
                                  BA=0.5 * (tp / max(tp + fn, 1) + tn / max(tn + fp, 1))))

    # 2) clusters --------------------------------------------------------------------------------
    Xc = Xs.copy()
    for f in np.unique(fe_): Xc[fe_ == f] -= Xs[fe_ == f].mean(0)
    for lab, M in (('sin centrar', Xs), ('centrado por fecha', Xc)):
        p = PCA(n_components=10, random_state=0).fit(M); Z = p.transform(M)
        for i in range(len(idx)):
            coord_rows.append(dict(portaobjetos=s, espacio=lab, fecha=fe_[i], especie=sp[i], conc_log10=cn[i], PC1=Z[i, 0], PC2=Z[i, 1],
                                   var_PC1=p.explained_variance_ratio_[0], var_PC2=p.explained_variance_ratio_[1]))
        y = (sp == 'ST').astype(int)
        km2 = KMeans(2, n_init=20, random_state=0).fit(Z); kmd = KMeans(len(fechas), n_init=20, random_state=0).fit(Z)
        sil = silhouette_score(Z, y); ari_sp = adjusted_rand_score(y, km2.labels_); ari_fe = adjusted_rand_score(fe_, kmd.labels_)
        ns, na = [], []
        for _ in range(NPERM):
            yp = np.zeros(len(y), int)
            for f in np.unique(fe_):
                k = np.where(fe_ == f)[0]; yp[k] = rng.permutation(y[k])
            ns.append(silhouette_score(Z, yp)); na.append(adjusted_rand_score(yp, km2.labels_))
        clus_rows.append(dict(portaobjetos=s, espacio=lab, n_unidades=len(idx), silueta_especie=sil, p_silueta=(1 + np.sum(np.array(ns) >= sil)) / (1 + NPERM),
                              ARI_kmeans2_vs_especie=ari_sp, p_ARI=(1 + np.sum(np.array(na) >= ari_sp)) / (1 + NPERM),
                              ARI_kmeans_vs_fecha=ari_fe, var_PC1_PC2=p.explained_variance_ratio_[:2].sum()))

    # 3) patrón espectral y consistencia entre fechas ---------------------------------------------
    fm = fe._fecha_means(Xs, fe_, cn, sp, False); fl = list(fm)
    Mdf = np.array([fm[f][0] for f in fl]); mean_d = Mdf.mean(0)
    for f, v in zip(fl, Mdf):
        for wv, val in zip(xr, v): pat_rows.append(dict(portaobjetos=s, serie=f, numero_onda=wv, dif_ST_menos_EC=val))
    for wv, val, sd, sg in zip(xr, mean_d, Mdf.std(0, ddof=1), (np.sign(Mdf) == np.sign(mean_d)).mean(0)):
        pat_rows.append(dict(portaobjetos=s, serie='promedio', numero_onda=wv, dif_ST_menos_EC=val, desv_entre_fechas=sd, fraccion_fechas_mismo_signo=sg))
    def cos_mean(Mx):
        Mn = Mx / np.linalg.norm(Mx, axis=1, keepdims=True); C = Mn @ Mn.T; return C[np.triu_indices(len(Mx), 1)].mean(), C
    obs, C = cos_mean(Mdf); nulc = []
    for _ in range(NPERM):
        sp2 = fe.perm_species_by_date(sp, fe_, rng); fm2 = fe._fecha_means(Xs, fe_, cn, sp2, False)
        if len(fm2) == len(fl): nulc.append(cos_mean(np.array([fm2[f][0] for f in fl]))[0])
    nulc = np.array(nulc)
    cons_rows.append(dict(portaobjetos=s, fechas=','.join(fl), coseno_medio_entre_fechas=obs, nulo_media=nulc.mean(), nulo_p95=np.quantile(nulc, .95),
                          p=(1 + np.sum(nulc >= obs)) / (1 + len(nulc)), **{f'coseno_{a[5:]}_{b[5:]}': C[i, j] for i, a in enumerate(fl) for j, b in enumerate(fl) if i < j}))

D0['en_etapa2'] = D0.en_etapa2.fillna(False)
D0.drop(columns='unidad_idx').to_csv('etapa2_datos_usados.csv', index=False)
pd.DataFrame(pair_rows).to_csv('etapa2_pares.csv', index=False); pd.DataFrame(conf_rows).to_csv('etapa2_matriz_confusion.csv', index=False)
pd.DataFrame(clus_rows).to_csv('etapa2_clusters_metricas.csv', index=False); pd.DataFrame(coord_rows).to_csv('etapa2_clusters_coordenadas.csv', index=False)
pd.DataFrame(pat_rows).to_csv('etapa2_patron_espectral.csv', index=False); pd.DataFrame(cons_rows).to_csv('etapa2_patron_consistencia.csv', index=False)
pd.set_option('display.width', 250)
print(D0[D0.en_etapa2].groupby(['portaobjetos', 'fecha', 'especie']).agg(unidades=('conc_log10', 'size'), conc=('conc_log10', lambda v: ','.join(map(str, sorted(v)))), espectros=('n_espectros', 'sum')).to_string())
print(pd.DataFrame(conf_rows).round(2).to_string()); print(pd.DataFrame(clus_rows).round(3).to_string()); print(pd.DataFrame(cons_rows).round(3).to_string())
