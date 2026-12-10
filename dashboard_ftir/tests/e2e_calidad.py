"""Columnas automáticas de calidad (Q_Amax, Q_ruido, Q_SNR_amida1): existen, son numéricas, coinciden con las del
inventario (A máx 1800-900 y ruido 2000-2200) y se pueden usar en 'Color por' (continuo) sin errores.
Variables: FTIR_DATA, FTIR_META, FTIR_HTML, FTIR_CHROME."""
import asyncio, glob, os, re, csv, math
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA', 'datos') + '/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv'))
key = lambda a, h: re.sub(r'^[0-9a-f]{8}-', '', re.sub(r'\.xlsx?$', '', str(a).lower())).strip() + '|' + re.sub(r'\s+', ' ', str(h).lower()).strip()
DONE = "(()=>{const t=document.getElementById('stTxt').textContent; return t.startsWith('Listo')||t.startsWith('Error')||t.startsWith('Seleccione')})()"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        cols = await pg.evaluate("[...window.__ftir.state.cols]"); num = await pg.evaluate("[...window.__ftir.state.numeric]")
        for c in ('Q_Amax', 'Q_ruido', 'Q_SNR_amida1', 'SNR_amideI'):
            assert c in cols, ('falta', c)
            assert c in num, ('no numérica', c)
        opts = await pg.evaluate("[...document.querySelectorAll('#colorBy option')].map(o => o.textContent)")
        assert 'Q_SNR_amida1 (num.)' in opts and 'SNR_amideI (num.)' in opts, opts
        sp = await pg.evaluate("window.__ftir.state.spectra.map(s => [s.archivo, s.hoja, s.Q_Amax, s.Q_ruido, s.Q_SNR_amida1])")
        ref = {}
        for r in csv.DictReader(open(meta, encoding='utf-8')): ref[key(r['archivo'], r['hoja'])] = r
        da = dn = 0; n = 0; nan = 0; ratios = []
        for a, h, qa, qn, qs in sp:
            r = ref.get(key(a, h))
            if r is None: continue
            n += 1
            if qs is None or not math.isfinite(qs): nan += 1; continue
            # el inventario redondea a 4 decimales: se compara en absoluto (error de redondeo <= 5e-5)
            da = max(da, abs(qa - float(r['A_max_1800_900'])))
            dn = max(dn, abs(qn - float(r['ruido_2000_2200'])))
            if r['SNR_amideI']: ratios.append(qs / float(r['SNR_amideI']))
        print('espectros comparados', n, '| NaN en SNR', nan, '| err abs máx A máx', f'{da:.2e}', '| err abs máx ruido', f'{dn:.2e}')
        ratios.sort(); k = len(ratios)
        print('SNR propio / SNR del CSV: mediana', round(ratios[k // 2], 3), 'p5', round(ratios[k // 20], 3), 'p95', round(ratios[-k // 20], 3))
        assert n >= 600 and da < 1e-4 and dn < 1e-4 and nan == 0
        await pg.select_option('#colorBy', 'Q_SNR_amida1'); await pg.click('#runBtn')
        await pg.wait_for_function(DONE, timeout=180000)
        st = await pg.inner_text('#stTxt'); cb = await pg.evaluate("document.querySelectorAll('#plot .colorbar').length")
        print('estado:', st[:80], '| barras de color:', cb)
        assert st.startswith('Listo') and cb >= 1
        print('ERRORES', errs[:3]); assert not errs
        await b.close()
asyncio.run(main())
