import time, json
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
        url='file://'+os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE,'..','dist','dashboard_ftir.html')))
        await pg.goto(url)
        print('inicio sin datos:', await pg.inner_text('#persistInfo'))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        # ajustes
        await pg.select_option('#method','tsne'); await pg.select_option('#dims','3')
        await pg.uncheck('#perpA'); await pg.fill('#perp','17')
        await pg.uncheck('#qBlank')
        await pg.evaluate("window.__ftir.state.excluded.add(5); window.__ftir.state.excluded.add(9)")
        await pg.click('#applyOrder')
        await pg.evaluate("window.__ftir.setBlocks(window.__ftir.PRESETS.rbl2())")
        before = await pg.evaluate("JSON.stringify(window.__ftir.state.blocks.map(b=>b.type))")
        await pg.fill('#oAlpha','0.03')
        await pg.wait_for_timeout(3500)
        print('estado guardado:', await pg.inner_text('#persistInfo'))
        n_sel = await pg.evaluate("window.__ftir.state.spectra.length")
        await pg.reload(); await pg.wait_for_timeout(3500)
        S = "window.__ftir.state"
        print('espectros tras recargar:', await pg.evaluate(S+".spectra.length"), 'de', n_sel)
        print('x,y válidos:', await pg.evaluate(S+".spectra[0].x.length+' puntos; y0='+"+S+".spectra[0].y[0]"))
        print('metadatos conservados (tipo/portaobjetos):', await pg.evaluate(S+".spectra[100].tipo+' / '+"+S+".spectra[100].portaobjetos+' / '+"+S+".spectra[100].concentracion"))
        print('método/dims/perp:', await pg.input_value('#method'), await pg.input_value('#dims'), await pg.input_value('#perp'), 'auto perp:', await pg.is_checked('#perpA'))
        print('blancos desmarcados:', not await pg.is_checked('#qBlank'), '| excluidos:', await pg.evaluate(S+".excluded.size"))
        print('bloques iguales:', before == await pg.evaluate("JSON.stringify(window.__ftir.state.blocks.map(b=>b.type))"), '| alpha', await pg.input_value('#oAlpha'))
        print('estado:', await pg.inner_text('#stTxt'), '|', await pg.inner_text('#persistInfo'))
        # calcular tras recargar funciona
        await pg.select_option('#method','pca'); await pg.click('#runBtn'); await pg.wait_for_function("document.querySelector('#stTxt').textContent.startsWith('Listo')", timeout=120000)
        print('cálculo tras recargar:', await pg.inner_text('#stTxt'))
        # Vaciar borra lo guardado
        await pg.click('#resetBtn'); await pg.wait_for_timeout(1500); await pg.reload(); await pg.wait_for_timeout(2000)
        print('tras Vaciar+recargar, espectros:', await pg.evaluate(S+".spectra.length"))
        print('ERRORES', errs)
asyncio.run(main())
