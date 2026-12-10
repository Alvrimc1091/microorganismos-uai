import sys; sys.path.insert(0,'.')
import numpy as np, pandas as pd
import ftir_unidades as fu
x,Y,Yv,inv=fu.load(); S=fu.samples(inv,Y)
Qf=pd.read_csv('espectros_marcados_calidad.csv'); key=lambda d: d.fecha.astype(str).str[:10]+'|'+d.hoja.astype(str)
ik=dict(zip(key(inv),inv.row)); allf={ik[k] for k in key(Qf) if k in ik}; ext=set(S[S.A_max_1800_900>0.5].row)
k=(x/1000.0)[None,:]; res=[]
for nm,exc in (('base',()),('sin los 8 extremos',ext),('sin los 38 marcados',allf)):
    T,U=fu.build_units(S,exclude_rows=exc); folds=fu.folds_for(U)['entre fechas']
    rng=np.random.default_rng(11); perms=[fu.perm_labels(U,rng) for _ in range(500)]
    for lab,Yu in (('cadena D',Y),('cadena D +ATR',Y*k)):
        Mu=fu.unit_matrix(Yu,U); xr,X,pend=fu.prep_chain(x,Mu,fu.CH['D'])
        obs=fu.cv_ba(X,xr,pend,U.y.values,folds); nul=np.array([fu.cv_ba(X,xr,pend,yp,folds) for yp in perms]); nul=nul[~np.isnan(nul)]
        d=dict(datos=nm,variante=lab,BA=obs,p=(1+np.sum(nul>=obs-1e-12))/(1+len(nul)),n_unidades=len(U))
        for fo in folds: d['BA_'+fo[0][5:]]=fu.cv_ba(X,xr,pend,U.y.values,[fo])
        res.append(d); print(nm,lab,round(obs,3),round(d['p'],3),flush=True)
pd.DataFrame(res).to_csv('preproc_confirmacion_D_ATR.csv',index=False)
