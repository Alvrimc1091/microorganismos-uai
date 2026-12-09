"""Con menos de 5 espectros seleccionados se grafican todos (PCA descriptiva, sin outliers).
Variables: FTIR_DATA, FTIR_META, FTIR_HTML, FTIR_CHROME."""
import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA', 'datos') + '/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv'))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        for m in ('pca', 'tsne'):
            await pg.select_option('#method', m)
            for n in (1, 2, 3, 4, 5):
                await pg.evaluate("n => { const s = window.__ftir.state; s.excluded = new Set(s.spectra.map(x => x.__i).filter(i => i >= n)); }", n)
                await pg.evaluate("document.getElementById('runBtn').disabled = false")
                await pg.click('#runBtn')
                await pg.wait_for_function("(()=>{const t=document.getElementById('stTxt').textContent; return t.startsWith('Listo')||t.startsWith('Error')||t.startsWith('Seleccione')})()", timeout=120000)
                st = await pg.inner_text('#stTxt'); pts = await pg.evaluate("(window.Plotly && document.querySelector('#plot .scatterlayer')) ? document.querySelectorAll('#plot .scatterlayer .point').length : -1")
                print(m, n, '|', st[:90], '| puntos dibujados:', pts)
        print('ERRORES', errs[:3])
        await b.close()
asyncio.run(main())
