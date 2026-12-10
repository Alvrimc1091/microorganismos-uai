"""Repite run_variantes.py con corrección ATR (multiplicar por número de onda / 1000 después de quitar interferentes)."""
import sys; sys.path.insert(0,'.')
import numpy as np, pandas as pd, time
import ftir_unidades as fu, ftir_vapor as fv, ftir_preproc_variantes as pv
x,Y,Yv,inv=fu.load(); S=fu.samples(inv,Y); T,U=fu.build_units(S); comps=fv.vapor_fit(Y,x)
N=200; rows=[]; t=time.time(); OUT='preproc_variantes_atr_resultados.csv'
k_atr=(x/1000.0)[None,:]
for c in ('D','C'):
    for r in fu.run_chain(x,{0:Y*k_atr,1:Yv*k_atr},U,c,N=N,seed=1): r['variante']='REF cadena '+c+' +ATR'; rows.append(r)
    pd.DataFrame(rows).to_csv(OUT,index=False); print(c,round(time.time()-t),flush=True)
for k,spec in pv.VARIANTES_ATR.items():
    xr,X=pv.make_X(spec,x,Y,U,inv,comps); rows+=pv.run_X(xr,X,U,N=N,seed=1,nombre=k)
    pd.DataFrame(rows).to_csv(OUT,index=False); print(k,round(time.time()-t),flush=True)
print('fin',round(time.time()-t),flush=True)
