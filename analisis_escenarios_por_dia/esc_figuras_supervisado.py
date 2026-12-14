"""Figuras de la clasificación supervisada ST vs EC y de las bandas específicas. Lee los CSV de datos/ (y los espectros para la figura de diferencias)."""
import sys, pathlib, ast
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'analisis_cadenas_por_escenario'))
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

COL = {'MIRRIR': '#0072B2', 'NORMAL': '#E69F00'}
DCOL = {'2026-11-12': '#0072B2', '2026-11-17': '#009E73', '2026-11-24': '#D55E00', '2026-11-25': '#CC79A7', '2026-10-08': '#56B4E9'}
DATOS = HERE / 'datos'; FIG = HERE / 'figuras'; KEEP = {}


def fig_dentro(apply_style=lambda **k: None, out=FIG / 'fig_supervisado_dentro_del_dia.png'):
    w = pd.read_csv(DATOS / 'tabla_supervisado_dentro_del_dia.csv')
    w['slide'] = w.strat.str.split().str[0]; w['lab'] = w.fecha.str[8:] + '-' + w.fecha.str[5:7] + ' ' + w.slide.map({'MIRRIR': 'MirrIR', 'NORMAL': 'NORMAL'}) + ' ' + w.strat.str.split().str[1]
    w = w.sort_values(['fecha', 'slide'], ascending=[False, True]).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7.2, 3.3)); y = np.arange(len(w))
    for i, r in w.iterrows():
        ax.plot([r.null_med, r.null_q95], [i, i], color='#d0d0d0', lw=7, solid_capstyle='butt', zorder=1)
        ax.plot(r.ba_default, i, 'o', mfc='white', mec=COL[r.slide], ms=5.5, mew=1.2, zorder=3)
        ax.plot(r.ba_best, i, 'o', color=COL[r.slide], ms=6, zorder=4)
        ax.text(1.04, i, ('p corr. = %.2f' % r.p_corr) + ('' if r.p_min <= 0.05 else ' †'), va='center', ha='left', transform=ax.get_yaxis_transform())
    ax.axvline(0.5, color='#777777', lw=0.8, ls=':', zorder=0)
    ax.set_yticks(y); ax.set_yticklabels([s for s in w.lab]); ax.set_xlim(0.0, 1.0); ax.set_ylim(-0.6, len(w) - 0.4)
    ax.set_xlabel('Exactitud balanceada dejando una preparación fuera'); 
    h = [plt.Line2D([], [], marker='o', color='#444444', ls='', ms=6, label='mejor configuración'), plt.Line2D([], [], marker='o', mfc='white', mec='#444444', ls='', ms=5.5, mew=1.2, label='cadena D por defecto'),
         plt.Line2D([], [], color='#d0d0d0', lw=7, label='azar (mediana a p95)')]
    ax.legend(handles=h, loc='lower left', bbox_to_anchor=(-0.02, 1.0), ncol=3, frameon=False, handlelength=1.2, columnspacing=1.0)
    fig.subplots_adjust(left=0.2, right=0.82, top=0.86, bottom=0.17); fig.savefig(out); KEEP[str(out.name)] = fig; return w


def fig_entre(apply_style=lambda **k: None, out=FIG / 'fig_supervisado_entre_dias.png'):
    rows = []
    for sl in ('MIRRIR', 'NORMAL'):
        f = DATOS / ('tabla_supervisado_entre_dias_%s.csv' % sl)
        if f.exists(): rows.append(pd.read_csv(f).iloc[0])
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.1), gridspec_kw=dict(width_ratios=[1.0, 1.0]))
    for i, r in enumerate(rows):
        c = COL[r.slide]
        ax.plot([r.null_med, r.null_q95], [i, i], color='#d0d0d0', lw=9, solid_capstyle='butt', zorder=1)
        ax.plot(r.ba_default, i + 0.2, 'o', mfc='white', mec=c, ms=5.5, mew=1.2, zorder=3); ax.plot(r.ba_best, i - 0.2, 'o', color=c, ms=6, zorder=4)
        ax.text(0.80, i - 0.2, 'p corr. = %.2f' % r.p_corr, va='center'); ax.text(0.80, i + 0.2, 'p = %.3f' % r.p_default, va='center', color='#555555')
    ax.axvline(0.5, color='#777777', lw=0.8, ls=':'); ax.set_yticks(range(len(rows))); ax.set_yticklabels(['MirrIR', 'NORMAL'][:len(rows)]); ax.set_xlim(0.4, 1.0); ax.set_ylim(len(rows) - 0.5, -0.6)
    ax.set_xlabel('Exactitud balanceada en el día excluido')
    xs = 0; ticks = []
    for r in rows:
        d = ast.literal_eval(r.recall_por_dia_best.replace('np.str_(', '').replace("')", "'").replace('(', ''))
        for k, v in d.items():
            ax2.bar(xs, v, color=COL[r.slide], width=0.8); ticks.append((xs, k[8:] + '-' + k[5:7])); xs += 1
        xs += 0.7
    ax2.axhline(0.5, color='#777777', lw=0.8, ls=':'); ax2.set_xticks([t[0] for t in ticks]); ax2.set_xticklabels([t[1] for t in ticks], rotation=45, ha='right'); ax2.set_ylim(0, 1.05)
    ax2.set_ylabel('Fracción de espectros acertados'); ax2.set_xlabel('Día excluido (mejor configuración)')
    h = [plt.Line2D([], [], marker='o', color='#444444', ls='', ms=6, label='mejor configuración (p corregido)'), plt.Line2D([], [], marker='o', mfc='white', mec='#444444', ls='', ms=5.5, mew=1.2, label='cadena D por defecto (p sin corregir)'),
         plt.Line2D([], [], color='#d0d0d0', lw=9, label='azar al elegir la mejor (mediana a p95)')]
    fig.legend(handles=h, loc='upper center', ncol=3, frameon=False, handlelength=1.2, columnspacing=1.0, bbox_to_anchor=(0.5, 1.0))
    fig.subplots_adjust(left=0.1, right=0.98, top=0.86, bottom=0.25, wspace=0.35); fig.savefig(out); KEEP[str(out.name)] = fig; return rows


def day_diff_spectra(x, Y, sc, slide='MIRRIR', medio='BPW'):
    from scipy.signal import savgol_filter
    import esc_supervisado as es
    out = {}
    for s in sc:
        if s['strat'] != '%s %s' % (slide, medio): continue
        yi, uidx, ul, uk = es.scn_arrays(s); S = savgol_filter(Y[s['rows']], 11, 3, deriv=0, delta=float(np.median(np.diff(x))), axis=1)
        def base_area(lo, hi):
            m = (x >= lo) & (x <= hi); xs = x[m]; Sm = S[:, m]; a = Sm[:, [0]]; b = Sm[:, [-1]]; B = a + (b - a) * (xs - xs[0]) / (xs[-1] - xs[0]); return m, Sm - B, np.trapezoid(Sm - B, xs, axis=1)
        res = {}
        for name, (lo, hi), tot_rng in (('huella', (900, 1800), (900, 1800)), ('CH', (2750, 3050), (900, 1800))):
            m, C, _ = base_area(lo, hi); _, _, tot = base_area(*tot_rng); Cn = C / tot[:, None]
            U = np.array([Cn[uidx == j].mean(0) for j in range(len(uk))]); d = U[ul == 1].mean(0) - U[ul == 0].mean(0)
            se = np.sqrt(U[ul == 1].var(0, ddof=1) / (ul == 1).sum() + U[ul == 0].var(0, ddof=1) / (ul == 0).sum()); res[name] = (x[m], d, se)
        out[s['fecha']] = res
    return out


def fig_bandas(x, Y, sc, out=FIG / 'fig_bandas_ST_EC.png'):
    b = pd.read_csv(DATOS / 'tabla_bandas_por_dia.csv'); b = b[~b.ajustado_conc]; m = pd.read_csv(DATOS / 'tabla_bandas_entre_dias.csv'); m = m[(~m.ajustado_conc) & (m.slide == 'MIRRIR')]
    feats = list(m.caract); b = b[b.strat.str.startswith('MIRRIR')]
    cols = sorted(b.fecha.unique()); G = np.array([[b[(b.fecha == d) & (b.caract == f)].g.iloc[0] for d in cols] for f in feats])
    fig = plt.figure(figsize=(7.2, 4.4)); gs = fig.add_gridspec(2, 2, width_ratios=[1.0, 1.0], height_ratios=[1, 1], left=0.2, right=0.98, top=0.88, bottom=0.1, wspace=0.5, hspace=0.45)
    ax = fig.add_subplot(gs[:, 0]); vmax = 3.0; im = ax.imshow(np.clip(G, -vmax, vmax), cmap='RdBu_r', vmin=-vmax, vmax=vmax, aspect='auto')
    for i in range(G.shape[0]):
        for j in range(G.shape[1]): ax.text(j, i, '%.1f' % G[i, j], ha='center', va='center', color='white' if abs(G[i, j]) > 2.0 else 'black')
    ax.set_yticks(range(len(feats))); ax.set_yticklabels(feats); ax.set_xticks(range(len(cols))); ax.set_xticklabels([c[8:] + '-' + c[5:7] for c in cols])
    for i, f in enumerate(feats):
        r = m[m.caract == f].iloc[0]; k = max(r.dias_ST_mayor, r.dias_EC_mayor)
    ax.set_title('Efecto ST − EC (g)', loc='left')
    cb = fig.colorbar(im, ax=ax, orientation='horizontal', pad=0.08, fraction=0.04, ticks=[-3, -1.5, 0, 1.5, 3]); cb.set_label('g (rojo: ST mayor; azul: EC mayor; recortado a ±3)')
    D = day_diff_spectra(x, Y, sc)
    for gi, (name, ttl, xl) in enumerate((('huella', 'Diferencia de espectros, huella', (1800, 900)), ('CH', 'Región CH', (3050, 2750)))):
        a = fig.add_subplot(gs[gi, 1])
        for d, res in D.items():
            xx, dd, se = res[name]; a.plot(xx, dd, color=DCOL[d], lw=1.0, label=d[8:] + '-' + d[5:7])
        a.axhline(0, color='#777777', lw=0.6); a.set_xlim(*xl); a.set_title(ttl, loc='left'); a.set_ylabel('ST − EC')
        if gi == 1: a.set_xlabel('Número de onda (cm⁻¹)')
        if gi == 0: hl = a.get_lines()
    h = [plt.Line2D([], [], color=DCOL[d], lw=1.5, label=d[8:] + '-' + d[5:7]) for d in D]
    fig.legend(handles=h, loc='upper center', bbox_to_anchor=(0.75, 1.0), ncol=len(h), frameon=False, handlelength=1.5, columnspacing=1.0)
    fig.savefig(out); KEEP[str(out.name)] = fig; return G
