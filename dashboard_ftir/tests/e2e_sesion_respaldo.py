import asyncio, glob, os, json
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.environ.get('FTIR_DATA','datos')+'/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE,'..','..','inventario_datos','inventario_espectros_FTIR.csv'))
html = 'file://'+os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE,'..','dist','dashboard_ftir.html')))
S = "window.__ftir.state"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        # 1) almacenamiento bloqueado (como en una ventana aislada): la app debe seguir funcionando y avisar
        ctx = await b.new_context(viewport={'width':1500,'height':1000}, offline=True, accept_downloads=True)
        pg = await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("Object.defineProperty(window,'indexedDB',{get(){throw new DOMException('denied','SecurityError')}})")
        await pg.goto(html); await pg.wait_for_timeout(1500)
        print('versión en cabecera:', await pg.inner_text('h1'), '| fila Dimensiones:', await pg.locator('#dims').count() == 1)
        print('insignia (IDB bloqueado):', await pg.inner_text('#persistBadge'))
        await pg.set_input_files('#files', files); await pg.wait_for_function(S+".spectra.length>=600", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        await pg.select_option('#method','tsne'); await pg.select_option('#dims','3'); await pg.uncheck('#perpA'); await pg.fill('#perp','21'); await pg.uncheck('#qBlank')
        ref = await pg.evaluate("JSON.stringify(["+S+".spectra.length, Array.from("+S+".spectra[300].y.slice(0,5)), "+S+".spectra[300].tipo, "+S+".spectra[300].x[10]])")
        async with pg.expect_download() as d: await pg.click('#sessSave')
        dl = await d.value; path = os.path.join(os.environ.get('TMPDIR','/tmp'),'ftir_sesion_test.json'); await dl.save_as(path); print('archivo de sesión:', round(os.path.getsize(path)/1e6,1), 'MB')
        await ctx.close()
        # 2) otra ventana, sin datos: abrir la sesión restaura todo
        ctx2 = await b.new_context(viewport={'width':1500,'height':1000}, offline=True); pg2 = await ctx2.new_page(); errs2=[]
        pg2.on('pageerror', lambda e: errs2.append(str(e)))
        await pg2.goto(html); await pg2.wait_for_timeout(1500)
        print('ventana nueva, espectros antes:', await pg2.evaluate(S+".spectra.length"))
        await pg2.set_input_files('#sessFile', path); await pg2.wait_for_timeout(3500)
        got = await pg2.evaluate("JSON.stringify(["+S+".spectra.length, Array.from("+S+".spectra[300].y.slice(0,5)), "+S+".spectra[300].tipo, "+S+".spectra[300].x[10]])")
        print('datos idénticos tras abrir sesión:', got == ref); print('  ref:', ref[:160]); print('  got:', got[:160])
        print('ajustes:', await pg2.input_value('#method'), await pg2.input_value('#dims'), await pg2.input_value('#perp'), '| blancos desmarcados:', not await pg2.is_checked('#qBlank'))
        await pg2.select_option('#method','pca'); await pg2.click('#runBtn'); await pg2.wait_for_function("document.querySelector('#stTxt').textContent.startsWith('Listo')", timeout=120000)
        print('cálculo:', await pg2.inner_text('#stTxt'))
        print('insignia (con almacenamiento):', await pg2.inner_text('#persistBadge'))
        print('ERRORES', errs, errs2)
asyncio.run(main())
