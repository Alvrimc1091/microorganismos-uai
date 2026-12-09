"""Bloque «vapor de agua»: eliminar/conservar, orden, amplitudes, carga de ajustes con el bloque y descarga de CSV.
Variables: FTIR_DATA, FTIR_META, FTIR_HTML, FTIR_CHROME, FTIR_AJUSTES (carpeta con ftir_ajustes_*.json, opcional)."""
import asyncio, glob, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA', 'datos') + '/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv'))
aj = os.environ.get('FTIR_AJUSTES')
BL = lambda action: [{'type': 'vapor', 'enabled': True, 'params': {'action': action}}, {'type': 'sg', 'enabled': True, 'params': {'window': 15, 'poly': 3, 'deriv': 1}},
                     {'type': 'crop', 'enabled': True, 'params': {'mode': 'keep', 'ranges': '1800-900'}}, {'type': 'norm', 'enabled': True, 'params': {'method': 'snv', 'order': 2}}]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True, accept_downloads=True)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        print('opción en el menú:', await pg.evaluate("[...document.querySelectorAll('#addBlock option')].map(o=>o.value).includes('vapor')"))
        # 1) conservar vs eliminar: la base preprocesada cambia sólo con «eliminar»
        async def base(action):
            await pg.evaluate("a => window.__ftir.setBlocks(a.map((b,i)=>({...b,id:900+i})))", BL(action))
            await pg.select_option('#method', 'pca'); await pg.click('#runBtn')
            await pg.wait_for_function("document.getElementById('stTxt').textContent.startsWith('Listo en')||document.getElementById('stTxt').textContent.startsWith('Error')", timeout=300000)
            return await pg.evaluate("(()=>{const b=window.__ftir.state.base; return {st: document.getElementById('stTxt').textContent, x0: Array.from(b.X[0].slice(0,40)), n: b.X.length}})()")
        t = time.time(); r_rm = await base('remove'); t_rm = time.time() - t
        r_keep = await base('keep')
        d = max(abs(a - c) for a, c in zip(r_rm['x0'], r_keep['x0']))
        print('eliminar: %s en %.1f s | conservar: %s | diferencia máx. en 1800-900 (SNV): %.3e' % (r_rm['st'], t_rm, r_keep['st'], d))
        info = await pg.evaluate("window.__ftir.state.vapor ? {n: window.__ftir.state.vapor.model.n, ev: window.__ftir.state.vapor.model.comps.map(c=>c.ev)} : null"); print('modelo:', info)
        print('texto del bloque:', (await pg.evaluate("document.querySelector('[data-info=vapor]').textContent"))[:200])
        # 2) avisos de orden
        await pg.evaluate("a => window.__ftir.setBlocks([a[2], a[0], a[3]].map((b,i)=>({...b,id:950+i})))", BL('remove'))
        print('aviso con el vapor tras el recorte:', await pg.evaluate("window.__ftir.adviceList().filter(m=>m[1].includes('Vapor')).map(m=>m[0]+': '+m[1].slice(0,80))"))
        # 3) CSV de amplitudes
        await pg.evaluate("a => window.__ftir.setBlocks(a.map((x,i)=>({...x,id:970+i})))", BL('keep'))
        async with pg.expect_download() as dl: await pg.locator('[data-vcsv]').click()
        await (await dl.value).save_as('/tmp/vapor_amp.csv'); L = open('/tmp/vapor_amp.csv').read().splitlines(); print('CSV:', L[0], '| filas', len(L) - 1, '|', L[1])
        # 4) guardar ajustes con el bloque y recargarlos
        async with pg.expect_download() as dl: await pg.click('#cfgSave')
        await (await dl.value).save_as('/tmp/aj_vapor.json'); cfg = json.load(open('/tmp/aj_vapor.json')); print('ajustes guardan:', [(x['type'], x['params'].get('action')) for x in cfg['__blocks']][:2])
        await pg.evaluate("window.__ftir.setBlocks([])"); await pg.set_input_files('#cfgFile', '/tmp/aj_vapor.json'); await pg.wait_for_timeout(800)
        print('tras cargar:', await pg.evaluate("window.__ftir.state.blocks.map(b=>b.type+':'+(b.params.action||''))"))
        # 5) ajustes generados por el análisis (si están)
        if aj:
            for f in sorted(glob.glob(aj + '/ftir_ajustes_*.json')):
                await pg.set_input_files('#cfgFile', f); await pg.wait_for_timeout(800)
                st = await pg.evaluate("({b: window.__ftir.state.blocks.map(b=>b.type), n: window.__ftir.state.spectra.length && document.getElementById('stTxt').textContent})")
                print(os.path.basename(f), st['b'], '|', st['n'])
        print('ERRORES', errs)
        await b.close()
asyncio.run(main())
