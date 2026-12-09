
import numpy as np, warnings
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.metrics import silhouette_score
from sklearn.neighbors import NearestNeighbors
import ftir_chain as fc, ftir_sweep as fs
warnings.filterwarnings('ignore')

def prep_stratum(vap, cname, rname, idx, path='.cache/spectra_both.npz'):
    d = np.load(path); x = d['x']; Y = (d['Y_vapor'] if vap else d['Y'])[idx]
    xr, X, _, pend = fc.preprocess_blocks(x, Y, fs.blocks_for(fs.build_chains()[cname], fs.RANGES[rname]), defer_ref=True)
    for p in pend: X = fc.normalize(X, xr, p['method'], p.get('order',2), ref=X.mean(0))      # como el dashboard: referencia = media de la selección
    return xr, X

def knn_cross_group(Z, y, grp, k=5):
    """exactitud balanceada de kNN en el plano, con vecinos de OTROS grupos (fechas) solamente: evita contar réplicas del mismo tubo."""
    pred = np.zeros(len(y), int)
    for g in np.unique(grp):
        te = grp==g; tr = ~te
        if len(np.unique(y[tr]))<2: pred[te] = -1; continue
        nn = NearestNeighbors(n_neighbors=min(k, tr.sum())).fit(Z[tr]); _, ix = nn.kneighbors(Z[te])
        yt = y[tr][ix]; pred[te] = (yt.mean(1) >= 0.5).astype(int)
    ok = pred>=0; yy=y[ok]; pp=pred[ok]
    return 0.5*(np.mean(pp[yy==1]==1) + np.mean(pp[yy==0]==0))

def embeddings(X, y, grp):
    n = len(y); k = int(min(30, n-1, X.shape[1])); S = PCA(n_components=k, random_state=0).fit_transform(X - X.mean(0))
    out = {'PCA': S[:, :2]}
    for per in (10, 30, 50):
        pe = float(min(per, max(2, (n-1)/3)))
        out['tSNE p=%d'%per] = TSNE(n_components=2, perplexity=pe, init='pca', learning_rate='auto', max_iter=1000, random_state=0).fit_transform(S)
    import umap
    for nn in (10, 30):
        for md in (0.1, 0.5):
            out['UMAP nn=%d md=%.1f'%(nn,md)] = umap.UMAP(n_neighbors=int(min(nn, n-1)), min_dist=md, n_components=2, random_state=0, n_jobs=1).fit_transform(S)
    return out

def run(task, scen_path='.cache/scen.pkl'):
    import pickle
    sc, rank, cfg, stratum = task; SC = pickle.load(open(scen_path,'rb'))
    idx,y,grp,unit,fecha,conc = SC[stratum]
    xr, X = prep_stratum(cfg['vapor'], cfg['chain'], cfg['range'], idx)
    res = []
    for name, Z in embeddings(X, y, grp).items():
        sil_c = silhouette_score(Z, y) if len(np.unique(y))>1 else np.nan
        sil_g = silhouette_score(Z, grp) if len(np.unique(grp))>1 else np.nan
        res.append(dict(escenario=sc, rank=rank, vapor=cfg['vapor'], chain=cfg['chain'], range=cfg['range'], clf=cfg['clf'], estrato='%s/%s'%(stratum[1],stratum[2]),
                        metodo=name, sil_clase=sil_c, sil_fecha=sil_g, knn_BA=knn_cross_group(Z, y, grp), Z=Z))
    return res
