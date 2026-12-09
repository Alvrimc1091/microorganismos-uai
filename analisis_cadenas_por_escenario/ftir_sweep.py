
import numpy as np, pickle, warnings, time
from sklearn.decomposition import PCA
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.cross_decomposition import PLSRegression
from sklearn.svm import LinearSVC
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import roc_auc_score
import ftir_chain as fc
warnings.filterwarnings('ignore')

RANGES = {'R1_1800-900':'1800-900','R2_1700-1500':'1700-1500','R3_1500-900':'1500-900','R4_1200-900':'1200-900',
          'R5_1800-1400':'1800-1400','R6_1800-900+CH':'1800-900, 3050-2800','R7_1700-1600':'1700-1600','R8_CH_3050-2800':'3050-2800'}
NO_VAPOR_EFFECT = {'R4_1200-900','R8_CH_3050-2800'}

def build_chains():
    C = {}
    def add(sg, base, norm):
        name = '|'.join([('SG%d,%d,d%d'%sg) if sg else 'sinSG', base or 'sinLB', norm or 'sinNorm'])
        C[name] = dict(sg=sg, base=base, norm=norm)
    for b,nl in [(None,['snv','area','l2','msc','emsc']),('linear',['snv','area','msc','emsc']),
                 ('rubber',['snv','area','l2','msc','emsc','amide1','minmax']),('offset',['snv','area'])]:
        for n in nl: add(None,b,n)
    for b,n in [('rubber','snv'),('rubber','area'),('rubber','msc'),('linear','snv'),(None,'snv'),('rubber','amide1')]: add((11,3,0),b,n)
    for n in [None,'snv','l2','area','msc']: add((11,3,1),None,n)
    for n in [None,'snv','l2']: add((15,3,1),None,n)
    for n in [None,'snv','l2','area','msc']: add((11,3,2),None,n)
    for n in [None,'snv','l2','area']: add((15,3,2),None,n)
    for n in [None,'snv','l2']: add((21,3,2),None,n)
    return C

def blocks_for(ch, rng):
    b = []
    if ch['sg']: b.append(dict(type='sg', params=dict(window=ch['sg'][0], poly=ch['sg'][1], deriv=ch['sg'][2])))
    b.append(dict(type='crop', params=dict(mode='keep', ranges=rng)))
    if ch['base']: b.append(dict(type='baseline', params=dict(method=ch['base'], order=3)))
    if ch['norm']: b.append(dict(type='norm', params=dict(method=ch['norm'], order=2)))
    return b

def clf_scores(name, Xtr, ytr, Xte):
    mu = Xtr.mean(0); A = Xtr - mu; B = Xte - mu
    sc = A.std() or 1.0; A = A/sc; B = B/sc
    if name == 'PCA+LDA':
        k = int(min(10, A.shape[0]-1, A.shape[1])); p = PCA(n_components=k, random_state=0).fit(A)
        m = LinearDiscriminantAnalysis(solver='lsqr', shrinkage='auto').fit(p.transform(A), ytr)
        return m.decision_function(p.transform(B))
    if name == 'PLS-DA':
        k = int(min(5, A.shape[0]-1, A.shape[1])); m = PLSRegression(n_components=k, scale=False).fit(A, ytr.astype(float))
        ptr = m.predict(A).ravel(); thr = 0.5*(ptr[ytr==1].mean() + ptr[ytr==0].mean())
        return m.predict(B).ravel() - thr
    if name == 'SVM-lin':
        m = LinearSVC(C=0.02, class_weight='balanced', max_iter=3000, tol=1e-3, dual=True, random_state=0).fit(A, ytr)
        return m.decision_function(B)
    if name == 'kNN':
        k = int(min(10, A.shape[0]-1, A.shape[1])); p = PCA(n_components=k, random_state=0).fit(A)
        m = KNeighborsClassifier(n_neighbors=5).fit(p.transform(A), ytr); pr = m.predict_proba(p.transform(B))
        p1 = ytr.mean(); eps = 1e-3
        return np.log((pr[:,1]+eps)/p1) - np.log((pr[:,0]+eps)/(1-p1))
    raise ValueError(name)

CLFS = ['PCA+LDA','PLS-DA','SVM-lin','kNN']

def cv_scores(X, x, pending, y, grp, clf):
    """Validación dejando fuera un grupo (fecha, par o concentración). MSC/EMSC con referencia del entrenamiento."""
    s = np.full(len(y), np.nan); folds = []
    for g in np.unique(grp):
        te = grp == g; tr = ~te
        if te.sum()==0 or len(np.unique(y[tr]))<2: continue
        Xtr, Xte = X[tr], X[te]
        for p in pending:
            ref = Xtr.mean(0); Xtr2 = fc.normalize(Xtr, x, p['method'], p.get('order',2), ref=ref); Xte = fc.normalize(Xte, x, p['method'], p.get('order',2), ref=ref); Xtr = Xtr2
        s[te] = clf_scores(clf, Xtr, y[tr], Xte); folds.append(g)
    return s

def metrics(y, grp, s):
    ok = ~np.isnan(s); y=y[ok]; g=grp[ok]; s=s[ok]; pred = (s>0).astype(int)
    sens = np.mean(pred[y==1]==1); spec = np.mean(pred[y==0]==0); ba = 0.5*(sens+spec)
    aucs=[]; bas=[]
    for gg in np.unique(g):
        m = g==gg
        if len(np.unique(y[m]))==2:
            aucs.append(roc_auc_score(y[m], s[m]))
            bas.append(0.5*(np.mean(pred[m][y[m]==1]==1)+np.mean(pred[m][y[m]==0]==0)))
    return dict(BA=ba, sens=sens, spec=spec, AUC=float(np.mean(aucs)) if aucs else np.nan, BA_min=float(np.min(bas)) if bas else np.nan)

def run_task(task, Ysrc_path, scen_path):
    vap, cname, ch, rname = task
    d = np.load(Ysrc_path); x = d['x']; Y = d['Y_vapor'] if vap else d['Y']
    SC = pickle.load(open(scen_path,'rb'))
    try:
        xr, X, orig, pending = fc.preprocess_blocks(x, Y, blocks_for(ch, RANGES[rname]), defer_ref=True)
    except Exception as e:
        return [dict(vapor=vap, chain=cname, range=rname, error=str(e))]
    if not np.isfinite(X).all(): return [dict(vapor=vap, chain=cname, range=rname, error='nan')]
    out = []
    for key,(idx,y,grp,unit,fecha,conc) in SC.items():
        for clf in CLFS:
            s = cv_scores(X[idx], xr, pending, y, grp, clf)
            r = dict(vapor=vap, chain=cname, range=rname, escenario=key[0], portaobjetos=key[1], medio=key[2], clf=clf, n=len(y))
            r.update(metrics(y, grp, s)); out.append(r)
    return out
