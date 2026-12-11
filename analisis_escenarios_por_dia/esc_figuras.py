"""Figuras por día: espectros medios, PCA con la cadena por defecto del dashboard y PCA de la mejor configuración del barrido.
Uso: from esc_figuras import *; fig = plot_day(fecha, D, R, x, Y, Yv, inv)
"""
import sys
import pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'analisis_cadenas_por_escenario'))
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import esc_motor2 as e2
from esc_motor import pca_scores

COL = {'BL': '#222222', 'ST': '#D55E00', 'EC': '#0072B2', 'MX': '#CC79A7', 'JU': '#E69F00', 'EN': '#56B4E9', 'EI': '#009E73'}
NOM = {'BL': 'blanco', 'ST': 'Salmonella', 'EC': 'E. coli', 'MX': 'mezcla', 'JU': 'jugo', 'EN': 'enjuague', 'EI': 'enjuague+ST'}
MK = ['o', 's', '^', 'D', 'v', 'P', 'X', '<', '>', 'h']


def parse_cfg(s):
    w, t, n, v, b = [p.strip() for p in s.split('|')]
    return (w, t, n, v.split('=')[1], b.split('=')[1])


def feats(sc, cfg, pol, x, Y, Yv, inv):
    """PC (5) de la configuración cfg con la política pol dentro del escenario sc. Devuelve (Z5, keep, evr)."""
    rows = sc['rows']; ks = sorted(set(sc['y'])); yi = np.array([ks.index(v) for v in sc['y']])
    uk = sorted(set(sc['unit'])); uidx = np.array([uk.index(u) for u in sc['unit']])
    w, t, nm, v, b = cfg
    Ysrc = Y if v == 'no' else Yv
    Yb = Ysrc[rows]
    if b == 'si':
        bm = e2.blank_mean_for(inv, Ysrc, rows)
        Yb = Yb - bm
    T = e2.transforms_for(x, Yb)
    Zf = e2.feature_matrix(x, T, w, t, nm)
    Zs, _ = pca_scores(Zf, 5)
    A = inv.loc[rows, 'A_max_1800_900'].values; isbl = inv.loc[rows, 'cl'].isin(['BL', 'JU']).values
    keep = np.ones(len(rows), bool)
    if pol in ('replica', 'ambas'): keep &= ~e2.rep_outliers(Zs, uidx)
    if pol in ('A<0.03', 'ambas'): keep &= ~((A < e2.MIN_A) & ~isbl)
    Z, evr = pca_scores(Zf[keep], 5)
    return Z, keep, evr


def scatter_pc(ax, Z, evr, labs, units, keep, title=None, note=None, fs=7):
    labs = np.asarray(labs)[keep]; units = np.asarray(units)[keep]
    um = {}
    for l in sorted(set(labs)):
        for k, u in enumerate(sorted(set(units[labs == l]))): um[u] = MK[k % len(MK)]
    for l in sorted(set(labs)):
        m = labs == l
        for u in sorted(set(units[m])):
            mm = m & (units == u)
            ax.scatter(Z[mm, 0], Z[mm, 1], s=16, color=COL.get(l, 'k'), marker=um[u], alpha=.85, linewidths=.3, edgecolors='white')
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_xlabel('PC1 (%.0f%%)' % (100 * evr[0]), fontsize=fs, labelpad=1); ax.set_ylabel('PC2 (%.0f%%)' % (100 * evr[1]), fontsize=fs, labelpad=1)
    ax.set_title((title or '') + (('\n' + note) if note else ''), fontsize=fs, loc='left', pad=2)


def mean_sd(ax, xs, M, labs, mask, fs=7, classes=None):
    labs = np.asarray(labs)
    for l in (classes or sorted(set(labs))):
        m = labs == l
        if m.sum() == 0: continue
        mu = M[m].mean(0); sd = M[m].std(0)
        ax.plot(xs, mu, color=COL.get(l, 'k'), lw=1.0)
        ax.fill_between(xs, mu - sd, mu + sd, color=COL.get(l, 'k'), alpha=.15, lw=0)
    ax.invert_xaxis(); ax.tick_params(labelsize=fs)


def plot_day(fecha, D, R, x, Y, Yv, inv, fs=7):
    scs = {s['id']: s for s in D['sc']}; res = {r['id']: r for r in D['res']}
    strata = [s for s in ['MIRRIR BPW', 'NORMAL BPW', 'MIRRIR SF', 'NORMAL SF'] if (R.fecha == fecha).any() and ((R.fecha == fecha) & (R.strat == s) & (R.fam == 'todo')).any()]
    nr = len(strata)
    fig, axs = plt.subplots(nr, 4, figsize=(7.2, 2.2 * nr + 0.3), squeeze=False)
    wmask = (x >= 900) & (x <= 1800); dmask = (x >= 900) & (x <= 1900)
    for i, st in enumerate(strata):
        sid = '%s | %s | todo' % (fecha, st); sc = scs[sid]; r = res[sid]; rows = sc['rows']; labs = np.array(sc['y'])
        clases = [c for c in ['BL', 'JU', 'ST', 'EC', 'MX', 'EN', 'EI'] if c in set(labs)]
        # (a) absorbancia media, sin blancos (su amplitud es ~10x mayor)
        ax = axs[i, 0]; mean_sd(ax, x[wmask], Y[rows][:, wmask], labs, None, fs, [c for c in clases if c not in ('BL', 'JU')])
        ax.set_title('%s · absorbancia' % st, fontsize=fs, loc='left', pad=2)
        ax.set_ylabel('A', fontsize=fs, labelpad=1)
        if i == nr - 1: ax.set_xlabel('cm$^{-1}$', fontsize=fs, labelpad=1)
        # (b) 2ª derivada SNV (cadena D)
        ax = axs[i, 1]; T = e2.transforms_for(x, Y[rows]); Fd = e2.feature_matrix(x, T, 'W1_1900-900', 'd2_11', 'snv')
        xs = x[e2.window_mask(x, e2.WINDOWS['W1_1900-900'])]
        mean_sd(ax, xs, Fd, labs, None, fs, clases); ax.set_title('2ª derivada SNV', fontsize=fs, loc='left', pad=2)
        if i == nr - 1: ax.set_xlabel('cm$^{-1}$', fontsize=fs, labelpad=1)
        # (c) PCA cadena por defecto
        ax = axs[i, 2]; Z, keep, evr = feats(sc, e2.DEFAULT, 'ninguna', x, Y, Yv, inv)
        scatter_pc(ax, Z, evr, labs, sc['unit'], keep, 'PCA cadena D', 'sil %.2f · p %.3f' % (r['sil_default'], r['p_default']), fs)
        # (d) PCA mejor configuración (par ST-EC si existe)
        bid = '%s | %s | par ST-EC' % (fecha, st); bid = bid if bid in res else sid
        rb = res[bid]; scb = scs[bid]; cfg = parse_cfg(rb['cfg_best'])
        Zb, kb, evb = feats(scb, cfg, rb['pol_best'], x, Y, Yv, inv)
        ttl = 'mejor: ST-EC' if 'ST-EC' in bid else 'mejor: todo'
        scatter_pc(axs[i, 3], Zb, evb, np.array(scb['y']), scb['unit'], kb, ttl, 'sil %.2f · p$_{corr}$ %.2f\n%s %s %s' % (rb['sil_best'], rb['p_best_corr'], cfg[0][:2], cfg[1], cfg[2]), fs)
    hs = [Line2D([], [], color=COL[c], lw=2, label=NOM[c]) for c in ['BL', 'JU', 'ST', 'EC', 'MX', 'EN', 'EI'] if any(c in set(scs[s]['y']) for s in scs if s.startswith(fecha))]
    fig.legend(handles=hs, loc='lower center', ncol=len(hs), fontsize=fs, frameon=False, bbox_to_anchor=(0.5, -0.005))
    fig.suptitle(fecha, fontsize=fs + 1, x=0.01, ha='left', y=0.995)
    fig.tight_layout(rect=(0, 0.035, 1, 0.975), h_pad=0.8, w_pad=0.6)
    return fig
