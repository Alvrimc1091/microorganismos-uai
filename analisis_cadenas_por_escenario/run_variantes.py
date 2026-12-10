import sys; sys.path.insert(0,'.')
import numpy as np, pandas as pd, time
import ftir_unidades as fu, ftir_vapor as fv, ftir_preproc_variantes as pv
x,Y,Yv,inv=fu.load(); S=fu.samples(inv,Y); T,U=fu.build_units(S); comps=fv.vapor_fit(Y,x)
N=200; rows=[]; t=time.time()
for c in ('D','C'):
    for r in fu.run_chain(x,{0:Y,1:Yv},U,c,N=N,seed=1): r['variante']='REF cadena '+c; rows.append(r)
    pd.DataFrame(rows).to_csv('preproc_variantes_resultados.csv',index=False); print(c,round(time.time()-t),flush=True)
for k,spec in pv.VARIANTES.items():
    xr,X=pv.make_X(spec,x,Y,U,inv,comps); rows+=pv.run_X(xr,X,U,N=N,seed=1,nombre=k)
    pd.DataFrame(rows).to_csv('preproc_variantes_resultados.csv',index=False); print(k,round(time.time()-t),flush=True)
xr,F=pv.descriptores(x,Y,U,inv,comps); rows+=pv.run_X(xr,F,U,N=N,seed=1,nombre='D1 descriptores de banda (7)')
pd.DataFrame(rows).to_csv('preproc_variantes_resultados.csv',index=False); print('fin',round(time.time()-t),flush=True)
