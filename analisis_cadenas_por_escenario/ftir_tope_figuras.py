"""Figura del barrido de TOPE superior de absorbancia (A máx) para las comparaciones entre clases.

Lee tope_pares.csv, tope_cruce_fechas.csv y tope_datos_restantes.csv (generados por
ftir_tope.py) y dibuja fig_tope_barrido.png (sin piso inferior, blancos exentos).  Solo matplotlib/pandas/numpy.
Uso:  python ftir_tope_figuras.py [carpeta_con_los_csv]
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ORDEN = ['sin tope', '1.0', '0.5', '0.3', '0.2', '0.15', '0.1', '0.07', '0.05']
ETIQ = ['sin', '1,0', '0,5', '0,30', '0,20', '0,15', '0,10', '0,07', '0,05']
COL = {'ST': '#D55E00', 'EC': '#0072B2', 'MX': '#009E73', 'EN': '#CC79A7', 'EI': '#6A3D9A'}
GRIS = '#555555'


def cargar(carpeta):
    c = Path(carpeta)
    P = pd.read_csv(c / 'tope_pares.csv', dtype={'tope': str, 'piso': str})
    C = pd.read_csv(c / 'tope_cruce_fechas.csv', dtype={'tope': str, 'piso': str})
    D = pd.read_csv(c / 'tope_datos_restantes.csv', dtype={'tope': str, 'piso': str})
    P = P[(P.blancos == 'exentos') & (P.piso == 'sin piso')]; C = C[C.piso == 'sin piso']; D = D[D.piso == 'sin piso']
    return P, C, D


def panel_pares(ax, P, comparacion, color, titulo, ymax, rng):
    ax.axhline(1, color='#999999', lw=0.8, ls='--', zorder=0)
    n_por_u = []
    for k, u in enumerate(ORDEN):
        s = P[(P.comparacion == comparacion) & (P.tope == u) & (P.mismo_nivel)]
        n_por_u.append(len(s))
        if len(s) == 0:
            continue
        x = k + rng.uniform(-0.17, 0.17, len(s))
        sig = (s.p < 0.05).values
        ax.scatter(x[sig], s.razon.values[sig], s=16, color=color, zorder=3, lw=0.6, edgecolor=color)
        ax.scatter(x[~sig], s.razon.values[~sig], s=16, facecolor='white', edgecolor=color, lw=0.9, zorder=3)
        ax.plot([k - 0.3, k + 0.3], [s.razon.median()] * 2, color='black', lw=1.6, zorder=4,
                solid_capstyle='butt')
    ax.set_xlim(-0.6, len(ORDEN) - 0.4)
    ax.set_ylim(0, ymax)
    ax.set_xticks(range(len(ORDEN)))
    ax.set_xticklabels(ETIQ, rotation=90)
    for k, n in enumerate(n_por_u):
        ax.text(k, ymax * 0.985, str(n), ha='center', va='top', color=GRIS)
    ax.set_title(titulo, loc='left')


def dibujar(P, C, D, semilla=3):
    rng = np.random.default_rng(semilla)
    fig, axs = plt.subplots(2, 3, figsize=(7.6, 6.2), gridspec_kw=dict(hspace=0.62, wspace=0.34))
    ymax = float(np.ceil(P[P.mismo_nivel & P.comparacion.str[0].isin(list('345'))].razon.max() + 0.6))
    panel_pares(axs[0, 0], P, '4 ST vs BPW', COL['ST'], 'ST se separa del blanco', ymax, rng)
    panel_pares(axs[0, 1], P, '4c E. coli vs BPW (control)', COL['EC'], 'E. coli también (control)', ymax, rng)
    panel_pares(axs[0, 2], P, '3 ST vs mezcla', COL['MX'], 'ST y mezcla casi no se separan', ymax, rng)
    panel_pares(axs[1, 0], P, '5 enjuague inoculado vs sin inocular', COL['EI'],
                'Enjuague inoculado vs\nsin inocular: casi no se separa', ymax, rng)
    axs[0, 1].sharey(axs[0, 0]); axs[0, 2].sharey(axs[0, 0])
    axs[0, 1].tick_params(labelleft=False); axs[0, 2].tick_params(labelleft=False)
    axs[0, 0].set_ylabel('distancia / distancia nula')
    axs[1, 0].set_ylabel('distancia / distancia nula')
    for a in (axs[0, 0], axs[0, 1], axs[0, 2], axs[1, 0]):
        a.set_xlabel('tope de A máx')

    # entre fechas: distancia mediana
    ax = axs[1, 1]
    tipos = [('ST-EN', COL['EN'], '-', 'ST–EN'), ('ST-EI', COL['EI'], '-', 'ST–EI'),
             ('ST-ST', COL['ST'], '--', 'ST–ST'), ('EC-EC', COL['EC'], '--', 'EC–EC')]
    for t, col, ls, lab in tipos:
        xs, ys, ns = [], [], []
        for k, u in enumerate(ORDEN):
            s = C[(C.tipo == t) & (C.tope == u)]
            if len(s):
                xs.append(k); ys.append(s.dist.median()); ns.append(len(s))
        ax.plot(xs, ys, color=col, ls=ls, lw=1.2, zorder=2)
        ax.scatter(xs, ys, s=[6 + 3.2 * n for n in ns], color=col, zorder=3, edgecolor='white', lw=0.4)
    ax.set_xlim(-0.6, len(ORDEN) - 0.4)
    ax.set_xticks(range(len(ORDEN))); ax.set_xticklabels(ETIQ, rotation=90)
    ax.set_xlabel('tope de A máx'); ax.set_ylabel('distancia mediana entre fechas')
    ax.set_ylim(0, None)
    ax.set_title('Entre fechas: ST vs enjuague', loc='left')
    ax.legend(handles=[Line2D([], [], color=c, ls=ls, lw=1.4, label=l) for _, c, ls, l in tipos],
              loc='lower right', ncol=2, handlelength=1.6, columnspacing=0.9, borderaxespad=0.2)

    # datos que quedan
    ax = axs[1, 2]
    for cl in ['ST', 'EC', 'MX', 'EN', 'EI']:
        ys = [D[(D.cl == cl) & (D.tope == u)].preparaciones.sum() for u in ORDEN]
        ax.plot(range(len(ORDEN)), ys, color=COL[cl], lw=1.3, marker='o', ms=3, label=cl)
    ax.legend(loc='center', bbox_to_anchor=(0.55, 0.62), ncol=3, handlelength=1.2, columnspacing=0.8, borderaxespad=0.2)
    ax.set_xlim(-0.6, len(ORDEN) - 0.4)
    ax.set_xticks(range(len(ORDEN))); ax.set_xticklabels(ETIQ, rotation=90)
    ax.set_xlabel('tope de A máx'); ax.set_ylabel('preparaciones que quedan')
    ax.set_title('Datos que quedan', loc='left')
    ax.set_ylim(0, None)

    fig.legend(handles=[
        Line2D([], [], marker='o', ls='', color=GRIS, label='par con p < 0,05'),
        Line2D([], [], marker='o', ls='', mfc='white', mec=GRIS, label='par con p ≥ 0,05'),
        Line2D([], [], color='black', lw=1.6, label='mediana'),
        Line2D([], [], color='#999999', ls='--', lw=0.8, label='razón 1 (como el azar)')],
        loc='lower center', ncol=4, bbox_to_anchor=(0.5, -0.005), frameon=False)
    return fig


if __name__ == '__main__':
    carpeta = sys.argv[1] if len(sys.argv) > 1 else '.'
    plt.rcParams.update({'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'xtick.labelsize': 7,
                         'ytick.labelsize': 7, 'legend.fontsize': 7, 'axes.spines.top': False,
                         'axes.spines.right': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight',
                         'axes.titleweight': 'regular'})
    P, C, D = cargar(carpeta)
    fig = dibujar(P, C, D)
    fig.savefig(Path(carpeta) / 'fig_tope_barrido.png')
