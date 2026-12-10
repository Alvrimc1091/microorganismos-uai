"""Comparaciones entre clases (ST, EC, mezcla, blanco BPW, enjuague sin inocular, enjuague inoculado con ST).

Reglas del usuario: no mezclar portaobjetos ni medio; concentraciones comparadas a <= 1 log; primero dentro de la misma fecha.
Unidad (preparación) = (fecha, clase, concentración, portaobjetos, medio); los espectros de una unidad son réplicas.
Cadena D (SG 11, 2.ª derivada, 1900-900 cm-1, SNV) sobre el promedio crudo de cada unidad.
"""
import sys; sys.path.insert(0, '/home/claude/results'); sys.path.insert(0, '/home/claude/microorganismos-uai/analisis_cadenas_por_escenario')
import numpy as np, pandas as pd
import ftir_unidades as fu

CL = {'Salmonella (ST)': 'ST', 'E. coli (EC)': 'EC', 'Blanco': 'BL', 'Mezcla ST+EC': 'MX', 'Enjuague': 'EN', 'Enjuague inoculado con ST': 'EI'}
NOMBRE = {'ST': 'Salmonella', 'EC': 'E. coli', 'BL': 'BPW (blanco)', 'MX': 'Mezcla ST+EC', 'EN': 'Enjuague sin inocular', 'EI': 'Enjuague inoculado con ST'}


def load_all():
    x, Y, Yv, inv = fu.load(); inv['fecha'] = inv.fecha.astype(str).str[:10]; inv['cl'] = inv.tipo.map(CL)
    s = inv.conc_log10_nominal.astype(str).str.replace('−', '-')
    lo = s.str.split('-').str[0]; hi = s.str.split('-').str[-1]
    inv['cn_lo'] = pd.to_numeric(lo, errors='coerce'); inv['cn_hi'] = pd.to_numeric(hi, errors='coerce')
    inv['slide'] = inv.portaobjetos
    return x, Y, inv


def build(inv, amin=0.03):
    """Unidades de muestra (no blancos) con A máx >= amin por espectro; los blancos se dejan como espectros sueltos."""
    S = inv[inv.cl.isin(['ST', 'EC', 'MX', 'EN', 'EI']) & (inv.A_max_1800_900 >= amin) & (inv.medio == 'BPW')].copy()
    S['ukey'] = (S.fecha + '|' + S.cl + '|' + S.cn_lo.astype(int).astype(str) + '-' + S.cn_hi.astype(int).astype(str) + '|' + S.slide + '|' + S.medio)
    U = S.groupby('ukey', sort=True).agg(fecha=('fecha', 'first'), cl=('cl', 'first'), cn_lo=('cn_lo', 'first'), cn_hi=('cn_hi', 'first'),
                                         slide=('slide', 'first'), medio=('medio', 'first'), rows=('row', list)).reset_index()
    U['cn'] = (U.cn_lo + U.cn_hi) / 2
    U['A_med'] = [float(np.median(inv.set_index('row').loc[r, 'A_max_1800_900'])) for r in U.rows]
    U['n_esp'] = U.rows.map(len)
    return S, U


def chain_D(x, M):
    xr, X, pend = fu.prep_chain(x, M, fu.CH['D']); assert not pend
    return xr, X


def conc_ok(a_lo, a_hi, b_lo, b_hi, tol=1.0):
    """True si los intervalos de concentración [lo, hi] de a y b están a <= tol log entre sí."""
    gap = max(a_lo - b_hi, b_lo - a_hi, 0.0)
    return gap <= tol + 1e-9


def pairs(U, c1, c2, tol=1.0):
    """Pares (i, j) de unidades de clases c1 y c2 del mismo (fecha, portaobjetos, medio) con concentraciones a <= tol log."""
    out = []
    for i in np.where(U.cl == c1)[0]:
        for j in np.where(U.cl == c2)[0]:
            a, b = U.iloc[i], U.iloc[j]
            if a.fecha == b.fecha and a.slide == b.slide and a.medio == b.medio and conc_ok(a.cn_lo, a.cn_hi, b.cn_lo, b.cn_hi, tol):
                out.append((i, j))
    return out
