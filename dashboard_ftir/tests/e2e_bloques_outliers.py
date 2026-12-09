import time, json
import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA','datos')+'/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE,'..','..','inventario_datos','inventario_espectros_FTIR.csv'))
async def status(pg): return await pg.inner_text('#stTxt')
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':1500,'height':1000}, offline=True, accept_downloads=True)
        pg = await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.goto('file://'+os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE,'..','dist','dashboard_ftir.html'))))
        print('bloques iniciales:', await pg.evaluate("window.__ftir.state.blocks.map(b=>b.type)"))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        print('auto note:', await pg.inner_text('#autoNote'))
        # 1) arrastrar el bloque 3 (normalización) por encima del 1 (SG) con drag&drop real
        h = pg.locator('.block .handle')
        before = await pg.evaluate("window.__ftir.state.blocks.map(b=>b.type)")
        await pg.locator('.block').nth(2).locator('.handle').hover(); await pg.mouse.down()
        await pg.locator('.block').nth(0).locator('.bh').hover()
        await pg.mouse.up()
        await pg.locator('.block').nth(2).locator('.handle').drag_to(pg.locator('.block').nth(0).locator('.bh'), target_position={'x':80,'y':2})
        after = await pg.evaluate("window.__ftir.state.blocks.map(b=>b.type)")
        print('orden antes/después del arrastre:', before, after)
        adv = await pg.evaluate("window.__ftir.adviceList().filter(m=>m[0]!=='info').map(m=>m[0]+': '+m[1])"); print('avisos con el orden alterado:\n  '+'\n  '.join(adv))
        await pg.screenshot(path='/tmp/v2_blocks_bad.png')
        await pg.click('#applyOrder'); print('tras aplicar orden:', await pg.evaluate("window.__ftir.state.blocks.map(b=>b.type)"))
        print('avisos:', await pg.evaluate("window.__ftir.adviceList().map(m=>m[0]+': '+m[1].slice(0,60))"))
        # 2) outliers: previsualizar con varios criterios
        for cid in ['cT2','cQ','cLOF','cGD','cGC','cAmax','cNoise']: await pg.check('#'+cid)
        await pg.click('#oPrevBtn'); await pg.wait_for_function("document.getElementById('oPreview').textContent.includes('de 612')", timeout=60000)
        print('preview:', await pg.inner_text('#oPreview')); await pg.wait_for_timeout(500); await pg.screenshot(path='/tmp/v2_out.png')
        # cambiar α y ver que se actualiza solo
        await pg.fill('#oAlpha','0.05'); await pg.wait_for_timeout(1500); print('preview α=0.05:', await pg.inner_text('#oPreview'))
        # 3) descartar y t-SNE con auto
        await pg.fill('#oAlpha','0.01')
        for cid in ['cT2','cQ','cLOF','cGD','cGC','cNoise']: await pg.uncheck('#'+cid)
        await pg.fill('#oAmax','1.0'); await pg.select_option('#oAction','drop'); await pg.select_option('#method','tsne')
        print('auto note tsne:', await pg.inner_text('#autoNote'))
        t=time.time(); await pg.click('#runBtn'); await pg.wait_for_function("document.getElementById('stTxt').textContent.startsWith('Listo en')||document.getElementById('stTxt').textContent.startsWith('Error')", timeout=300000)
        print('run', round(time.time()-t,1), await status(pg)); print((await pg.inner_text('#log')).splitlines()[-2:])
        print('valores auto:', {k: await pg.input_value('#'+k) for k in ['kpcs','perp','iters','lr']}, 'readOnly', await pg.evaluate("document.getElementById('perp').readOnly"))
        await pg.click('.tab[data-p=p1]'); await pg.wait_for_timeout(600); await pg.screenshot(path='/tmp/v2_tsne.png')
        # 4) manual: desmarcar auto en perplexity
        await pg.uncheck('#perpA'); await pg.uncheck('#lrA'); await pg.fill('#perp','12'); await pg.fill('#lr','300')
        await pg.click('#runBtn'); await pg.wait_for_function("document.getElementById('stTxt').textContent.startsWith('Listo en')", timeout=300000)
        print('manual:', {k: await pg.input_value('#'+k) for k in ['perp','lr']}, await status(pg)); print(await pg.evaluate("document.querySelector('#plot .gtitle')?.textContent")); await pg.screenshot(path='/tmp/v2_manual.png')
        # 5) guardar y recargar ajustes
        async with pg.expect_download() as d: await pg.click('#cfgSave')
        await (await d.value).save_as('/tmp/aj2.json'); cfg=json.load(open('/tmp/aj2.json')); print('cfg bloques', [b['type'] for b in cfg['__blocks']], 'oAlpha', cfg['oAlpha'], 'perpA', cfg['perpA'])
        print('ERRORES', errs)
        await b.close()
asyncio.run(main())
