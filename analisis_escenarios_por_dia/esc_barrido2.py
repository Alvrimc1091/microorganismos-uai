"""Barrido v2 completo (todos los escenarios × 784 configuraciones × 4 políticas de outliers), 2 procesos."""
import os
os.environ['OMP_NUM_THREADS'] = '1'; os.environ['OPENBLAS_NUM_THREADS'] = '1'; os.environ['MKL_NUM_THREADS'] = '1'
import sys, time, pickle
import pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np, pandas as pd
import esc_motor2 as e2
from multiprocessing import Pool
P = int(sys.argv[1]) if len(sys.argv) > 1 else 300
OUT = str(HERE / 'datos') + '/'
G = {}


def init():
    G['x'], G['Y'], G['Yv'], G['inv'] = e2.load()


def work(sc):
    t = time.time(); r = e2.evaluate(sc, G['x'], G['Y'], G['Yv'], G['inv'], P=P); r['seg'] = time.time() - t; return r


if __name__ == '__main__':
    x, Y, Yv, inv = e2.load(); sc = e2.make_scenarios(inv)
    order = sorted(range(len(sc)), key=lambda i: -len(sc[i]['rows']) ** 2 * (len(set(sc[i]['y'])) + 1))
    t0 = time.time(); res = [None] * len(sc)
    with Pool(2, initializer=init) as pool:
        for k, (i, r) in enumerate(zip(order, pool.imap(work, [sc[i] for i in order]))):
            res[i] = r
            print(k, len(sc), round(time.time() - t0), 's', r['id'], round(r['seg'], 1), flush=True)
    pickle.dump(dict(res=res, sc=sc, P=P), open(OUT + 'esc2_raw.pkl', 'wb'))
    pd.DataFrame([{k: v for k, v in r.items() if k not in ('sil', 'top', 'null_max')} for r in res]).to_csv(OUT + 'esc2_resumen.csv', index=False)
    pd.DataFrame([dict(id=r['id'], rank=j + 1, **t) for r in res for j, t in enumerate(r['top'])]).to_csv(OUT + 'esc2_top10.csv', index=False)
    print('LISTO', round(time.time() - t0), 's')
