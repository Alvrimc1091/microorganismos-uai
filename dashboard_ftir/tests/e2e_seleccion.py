import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA','datos')+'/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE,'..','..','inventario_datos','inventario_espectros_FTIR.csv'))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':1500,'height':1000}, offline=True)
        pg = await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.goto('file://'+os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE,'..','dist','dashboard_ftir.html'))).replace('_v2','')) 
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        st = lambda: pg.inner_text('#stTxt')
        print('inicio:', await st())
        await pg.select_option('#method','pca'); await pg.click('#runBtn'); await pg.wait_for_function("document.querySelector('#stTxt').textContent.startsWith('Listo')", timeout=120000)
        print('PCA:', await st())
        n_plot = lambda: pg.evaluate("Plotly_n()") 
        cnt = "[...document.querySelector('#plot').data].reduce((a,t)=>a+t.x.length,0)"
        print('puntos dibujados', await pg.evaluate(cnt))
        # 1) desmarcar blancos
        await pg.uncheck('#qBlank'); await pg.wait_for_timeout(300)
        print('sin blancos:', await st(), '| dibujados', await pg.evaluate(cnt), '| banner:', await pg.is_visible('#stale'), await pg.inner_text('#staleTxt'))
        print('checkbox tipo=Blanco sincronizado:', await pg.evaluate("window.__ftir.state.fcb.tipo['Blanco'].checked"))
        await pg.click('#btnRecalc'); await pg.wait_for_function("document.querySelector('#stTxt').textContent.startsWith('Listo')"); 
        print('recalculado:', await st(), '| banner:', await pg.is_visible('#stale'), '| dibujados', await pg.evaluate(cnt))
        await pg.check('#qBlank'); await pg.wait_for_timeout(300); print('con blancos de nuevo, banner:', await pg.is_visible('#stale'))
        # 2) solo una concentración (botón solo) y Todos
        solo = pg.locator('#filters details').nth(3).locator('.solo').nth(2)
        await solo.click(); await pg.wait_for_timeout(300)
        print('solo 1 valor de concentracion:', await st())
        await pg.locator('#filters details').nth(3).locator('button[data-a=all]').click(); await pg.wait_for_timeout(200); print('Todos:', await st())
        await pg.locator('#filters details').nth(3).locator('button[data-a=none]').click(); await pg.wait_for_timeout(200); print('Ninguno:', await st())
        await pg.locator('#filters details').nth(3).locator('button[data-a=all]').click()
        # 3) selección con lazo/caja sobre el gráfico
        await pg.select_option('#dragMode','select'); await pg.wait_for_timeout(200)
        box = await pg.locator('#plot .nsewdrag').first.bounding_box()
        await pg.mouse.move(box['x']+box['width']*0.1, box['y']+box['height']*0.1); await pg.mouse.down()
        await pg.mouse.move(box['x']+box['width']*0.5, box['y']+box['height']*0.5, steps=8); await pg.mouse.up(); await pg.wait_for_timeout(500)
        print('selección:', await pg.inner_text('#pickInfo'), '| botón habilitado:', await pg.is_enabled('#btnExcl'))
        npick = await pg.evaluate("window.__ftir.state.pick.length")
        await pg.click('#btnExcl'); await pg.wait_for_timeout(500)
        print('tras excluir:', await st(), '| excluidos:', await pg.evaluate("window.__ftir.state.excluded.size"), '| dibujados', await pg.evaluate(cnt), '| lista visible', await pg.is_visible('#exclBox'))
        # 4) auto-recalcular
        await pg.check('#autoRun'); await pg.wait_for_function("document.querySelector('#stTxt').textContent.startsWith('Listo')", timeout=60000)
        print('auto-recalculo:', await st(), '| banner:', await pg.is_visible('#stale'))
        # 5) restaurar y t-SNE tras selección
        await pg.click('#exclAll'); await pg.wait_for_function("document.querySelector('#stTxt').textContent.startsWith('Listo')", timeout=60000); await pg.wait_for_timeout(500)
        print('restaurado:', await st(), '| excluidos', await pg.evaluate("window.__ftir.state.excluded.size"))
        await pg.uncheck('#autoRun')
        await pg.select_option('#method','tsne'); await pg.uncheck('#qBlank'); await pg.click('#runBtn'); await pg.wait_for_function("document.querySelector('#stTxt').textContent.startsWith('Listo')", timeout=180000)
        print('t-SNE sin blancos:', await st())
        await pg.screenshot(path='/tmp/v2_sel.png')
        # cfg guardado
        cfg = await pg.evaluate("(()=>{const s=window.__ftir.state;return {f:Object.fromEntries(Object.entries(s.filters).map(([c,v])=>[c,v.size]))}})()"); print(cfg)
        print('ERRORES', errs)
asyncio.run(main())
