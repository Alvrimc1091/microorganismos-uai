import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA','datos')+'/*.xlsx'))
html = 'file://'+os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE,'..','dist','dashboard_ftir.html')))
OUTLINE = "document.querySelectorAll('#plot .select-outline').length"
DIM = "(()=>{const d=document.querySelector('#plot');return d._fullData.filter(t=>t.selectedpoints&&t.selectedpoints.length).length})()"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        pg = await (await b.new_context(viewport={'width':1500,'height':1000}, offline=True)).new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(html)
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=600", timeout=120000)
        done = "document.querySelector('#stTxt').textContent.startsWith('Listo')"
        await pg.select_option('#method','pca'); await pg.click('#runBtn'); await pg.wait_for_function(done, timeout=120000)
        async def sel(modo):
            await pg.select_option('#dragMode', modo); await pg.wait_for_timeout(200)
            box = await pg.locator('#plot .nsewdrag').first.bounding_box()
            if modo == 'select':
                await pg.mouse.move(box['x']+box['width']*0.1, box['y']+box['height']*0.1); await pg.mouse.down()
                await pg.mouse.move(box['x']+box['width']*0.55, box['y']+box['height']*0.55, steps=8); await pg.mouse.up()
            else:
                cx, cy, r = box['x']+box['width']*0.4, box['y']+box['height']*0.4, 120
                import math
                await pg.mouse.move(cx+r, cy); await pg.mouse.down()
                for k in range(1, 13): await pg.mouse.move(cx+r*math.cos(k*math.pi/6), cy+r*math.sin(k*math.pi/6))
                await pg.mouse.up()
            await pg.wait_for_timeout(600)
        for modo in ['select', 'lasso']:
            for accion in ['#btnExcl', '#btnOnly', '#btnClear']:
                await sel(modo)
                antes = (await pg.evaluate(OUTLINE), await pg.evaluate(DIM), await pg.inner_text('#pickInfo'))
                if not await pg.is_enabled(accion): print(modo, accion, 'sin selección', antes); continue
                await pg.click(accion); await pg.wait_for_timeout(700)
                despues = (await pg.evaluate(OUTLINE), await pg.evaluate(DIM), await pg.inner_text('#pickInfo'))
                print(f'{modo:6} {accion:9} contorno/trazas con resaltado/info: {antes} -> {despues}')
                await pg.evaluate("window.__ftir.state.excluded.clear()"); await pg.click('#btnClear') if await pg.is_enabled('#btnClear') else None
                await pg.evaluate("document.querySelector('#autoRun')&&0")
        # recalcular también limpia
        await sel('select'); await pg.click('#btnExcl'); await pg.wait_for_timeout(500)
        await sel('select'); antes = await pg.evaluate(OUTLINE)
        await pg.click('#btnRecalc'); await pg.wait_for_function(done, timeout=120000); await pg.wait_for_timeout(600)
        print('recalcular: contorno', antes, '->', await pg.evaluate(OUTLINE), '| resaltado', await pg.evaluate(DIM))
        print('ERRORES', errs)
asyncio.run(main())
