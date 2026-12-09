import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA','datos')+'/*.xlsx'))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width':1500,'height':1000}, offline=True)
        pg = await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)+' | '+(e.stack or '')[:600])); pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.goto('file://'+os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE,'..','dist','dashboard_ftir.html'))))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        done = "document.querySelector('#stTxt').textContent.startsWith('Listo')"
        await pg.select_option('#method','pca'); await pg.select_option('#dims','3'); await pg.click('#runBtn'); await pg.wait_for_function(done, timeout=120000); await pg.wait_for_timeout(2000)
        await pg.mouse.move(700,500); await pg.mouse.down(); await pg.mouse.move(760,470,steps=6); await pg.mouse.up(); await pg.wait_for_timeout(500)
        cam="JSON.stringify(document.querySelector('#plot3d')._fullLayout.scene.camera.eye)"
        print('cámara tras rotar:', await pg.evaluate(cam))
        box = await pg.locator('#plot3d').bounding_box(); hit=None
        for y in range(int(box['y']+150), int(box['y']+box['height']-100), 12):
            for x in range(int(box['x']+150), int(box['x']+box['width']-200), 12):
                await pg.mouse.move(x,y)
                n = await pg.locator('#plot3d g.hovertext').count()
                if n: hit=(x,y); break
            if hit: break
        print('hover encontrado en', hit)
        if hit:
            await pg.evaluate("window.__evs=[];const d=document.querySelector('#plot3d');d.on('plotly_click',e=>window.__evs.push('CLICK c'+e.points[0].curveNumber+' cd'+e.points[0].customdata+' @'+Date.now()%100000));d.on('plotly_hover',e=>window.__evs.push('hover'))")
            got=None
            for dy in range(-8,9,2):
                for dx in range(-8,9,2):
                    await pg.mouse.move(hit[0]+dx, hit[1]+dy); await pg.mouse.down(); await pg.mouse.up(); await pg.wait_for_timeout(120)
                    if await pg.evaluate("window.__evs.some(e=>e!=='hover')"): got=(dx,dy); break
                if got: break
            print('clic efectivo con desplazamiento', got)
            print('cámara tras 1er clic:', await pg.evaluate(cam))
            print('eventos tras 1º:', [e for e in await pg.evaluate('window.__evs') if e!='hover'])
            print('pick:', await pg.inner_text('#pickInfo'), '| traza seleccionados:', await pg.evaluate("document.querySelector('#plot3d').data.some(t=>t.name==='seleccionados')"))
            await pg.wait_for_timeout(600)
            for k in range(4): await pg.mouse.move(hit[0]+got[0]-3+k, hit[1]+got[1]-2+k); await pg.wait_for_timeout(100)
            await pg.mouse.move(hit[0]+got[0], hit[1]+got[1]); await pg.wait_for_timeout(150); await pg.mouse.down(); await pg.mouse.up(); await pg.wait_for_timeout(800)
            print('eventos tras 2º:', [e for e in await pg.evaluate('window.__evs') if e!='hover'])
            print('segundo clic (quita):', await pg.inner_text('#pickInfo'))
            await pg.wait_for_timeout(600); await pg.mouse.move(hit[0]+got[0], hit[1]+got[1]); await pg.mouse.down(); await pg.mouse.up(); await pg.wait_for_timeout(800)
            if await pg.is_enabled('#btnExcl'): await pg.click('#btnExcl'); await pg.wait_for_timeout(600)
            print('excluidos:', await pg.evaluate("window.__ftir.state.excluded.size"), '| puntos 3D dibujados:', await pg.evaluate("document.querySelector('#plot3d').data.reduce((a,t)=>a+(t.name==='seleccionados'?0:t.x.length),0)"))
        print('ERRORES', errs[:5])
asyncio.run(main())
