"""Figuras de las comparaciones entre clases (lee los CSV de ftir_clases_analisis.py y recalcula las réplicas del enjuague).

Salidas: fig_clases_enjuague.png, fig_clases_resumen.png, fig_clases_distancias_alto.png
"""
import sys; sys.path.insert(0, '.')
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from sklearn.decomposition import PCA
import ftir_clases as cl
import ftir_clases_analisis as an   # recalcula todo (rápido) y deja en memoria Us, Xall, perm_test

plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight'})
Us, Xall, perm_test = an.Us, an.Xall, an.perm_test
CEN, CEI = '#D55E00', '#0072B2'
DF = pd.read_csv('clases_enjuague_diferencia.csv')

# Figura 1: enjuague inoculado vs sin inocular (27-11, BPW)
fig = plt.figure(figsize=(7.2, 5.4)); gs = fig.add_gridspec(2, 4, height_ratios=[1, 1.05], hspace=0.55, wspace=0.45)
slides = {'MIRRIR': 'MirrIR', 'NORMAL': 'NORMAL'}; lv = {'bajo': {'EI': 6, 'EN': 7}, 'alto': {'EI': 8, 'EN': 9}}; k = 0
for s in ('MIRRIR', 'NORMAL'):
    sub = Us[(Us.fecha == '2026-11-27') & (Us.slide == s)]
    for nivel in ('bajo', 'alto'):
        ax = fig.add_subplot(gs[0, k]); k += 1
        a = sub[(sub.cl == 'EI') & (sub.cn == lv[nivel]['EI'])].iloc[0]; b = sub[(sub.cl == 'EN') & (sub.cn == lv[nivel]['EN'])].iloc[0]
        M = np.vstack([Xall[a.rows], Xall[b.rows]]); Z = PCA(n_components=2, random_state=0).fit_transform(M); n = len(a.rows)
        ax.scatter(Z[:n, 0], Z[:n, 1], s=22, color=CEI, marker='o', label='Inoculado'); ax.scatter(Z[n:, 0], Z[n:, 1], s=22, color=CEN, marker='s', label='Sin inocular')
        ax.set_xticks([]); ax.set_yticks([]); ax.set_xlabel('PC1'); ax.set_ylabel('PC2'); ax.margins(0.15); ax.set_title(f'{slides[s]}, nivel {nivel}', loc='left', fontsize=8)
        o, p, nm, tot = perm_test(Xall[a.rows], Xall[b.rows]); ax.text(0.02, 0.04, f'p = {p:.2f}', transform=ax.transAxes, fontsize=7)
fig.axes[0].legend(loc='upper left', bbox_to_anchor=(0.0, 1.42), ncol=2, fontsize=7, frameon=False)
for j, par in enumerate(('bajo (EI 6 − EN 7)', 'alto (EI 8 − EN 9)')):
    ax = fig.add_subplot(gs[1, 2 * j:2 * j + 2])
    for s, c in (('MIRRIR', '#009E73'), ('NORMAL', '#CC79A7')):
        d = DF[(DF.portaobjetos == s) & (DF.par == par)]
        ax.fill_between(d.numero_onda, d['dif'] - 2 * d.ee, d['dif'] + 2 * d.ee, color=c, alpha=0.25, lw=0); ax.plot(d.numero_onda, d['dif'], color=c, lw=0.9, label=slides[s])
    ax.axhline(0, color='#888', lw=0.5); ax.invert_xaxis(); ax.set_xlabel('Número de onda (cm$^{-1}$)'); ax.set_title(f'Inoculado − sin inocular, nivel {par.split()[0]}', loc='left', fontsize=8)
    if j == 0: ax.set_ylabel('Diferencia (2.ª derivada, SNV)')
    if j == 1: ax.legend(fontsize=7, loc='upper left', frameon=False)
fig.savefig('fig_clases_enjuague.png'); plt.close(fig)

# Figura 2: resumen de todas las comparaciones
R = pd.read_csv('clases_comparaciones.csv'); R['cls'] = R.A.str[:2]; b4 = R.comparacion.str.startswith('4')
grp = [('ST vs BPW (blanco)', R[b4 & (R.cls == 'ST')]), ('E. coli vs BPW (control)', R[b4 & (R.cls == 'EC')]), ('Mezcla vs BPW', R[b4 & (R.cls == 'MX')]),
       ('Enjuague sin inocular vs BPW', R[b4 & (R.cls == 'EN')]), ('Enjuague inoculado vs BPW', R[b4 & (R.cls == 'EI')]), ('ST vs mezcla', R[R.comparacion.str.startswith('3')]),
       ('Enjuague inoculado vs sin inocular', R[R.comparacion.str.startswith('5') & (R.nota == 'mismo nivel de amplitud')])]
fig, ax = plt.subplots(figsize=(7.2, 3.6)); rg = np.random.default_rng(2)
for i, (nm, d) in enumerate(grp):
    y = len(grp) - 1 - i + rg.uniform(-0.18, 0.18, len(d)); sig = (d.p < 0.05).values
    ax.scatter(d.razon[sig], y[sig], s=26, color='#0072B2', zorder=3); ax.scatter(d.razon[~sig], y[~sig], s=26, facecolors='white', edgecolors='#555', linewidths=0.9, zorder=3)
    ax.plot([d.razon.median()] * 2, [len(grp) - 1 - i - 0.3, len(grp) - 1 - i + 0.3], color='k', lw=1.4, zorder=4)
ax.axvline(1, color='#888', lw=0.7, ls='--'); ax.set_yticks(range(len(grp))); ax.set_yticklabels([f'{g[0]}  (n = {len(g[1])})' for g in grp][::-1])
ax.set_xlabel('Distancia entre promedios / distancia esperada por azar entre réplicas'); ax.margins(x=0.05, y=0.08)
ax.legend(handles=[Line2D([], [], marker='o', ls='', color='#0072B2', label='p < 0,05'), Line2D([], [], marker='o', ls='', mfc='white', mec='#555', label='p ≥ 0,05'), Line2D([], [], color='k', lw=1.4, label='mediana')], fontsize=7, frameon=False, loc='lower right')
fig.savefig('fig_clases_resumen.png'); plt.close(fig)

# Figura 3: distancias entre preparaciones de nivel alto
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.9), gridspec_kw=dict(wspace=0.55)); order = ['ST', 'EC', 'MX', 'EN', 'EI']
for ax, s in zip(axs, ('MIRRIR', 'NORMAL')):
    df = pd.read_csv(f'clases_distancias_nivel_alto_{s}.csv', index_col=0); idx = sorted(df.index, key=lambda t: (order.index(t[:2]), t)); D = df.loc[idx, idx].values
    ax.imshow(D, cmap='Blues_r', vmin=0, vmax=30)
    for a in range(len(idx)):
        for b in range(len(idx)): ax.text(b, a, f'{D[a, b]:.0f}' if D[a, b] >= 10 else f'{D[a, b]:.1f}', ha='center', va='center', fontsize=6.5, color='white' if D[a, b] < 12 else 'black')
    ax.set_xticks(range(len(idx))); ax.set_xticklabels(idx, rotation=90, fontsize=7); ax.set_yticks(range(len(idx))); ax.set_yticklabels(idx, fontsize=7)
    ax.set_title({'MIRRIR': 'MirrIR', 'NORMAL': 'NORMAL'}[s], loc='left', fontsize=8)
    for sp_ in ax.spines.values(): sp_.set_visible(False)
    ax.tick_params(length=0)
fig.savefig('fig_clases_distancias_alto.png'); plt.close(fig)
print('figuras listas')
