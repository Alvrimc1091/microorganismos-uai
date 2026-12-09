import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA','datos')+'/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE,'..','..','inventario_datos','inventario_espectros_FTIR.csv'))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width':1500,'height':1000}, offline=True, accept_downloads=True)
        pg = await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.goto('file://'+os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE,'..','dist','dashboard_ftir.html'))))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        st = lambda: pg.inner_text('#stTxt')
        done = "document.querySelector('#stTxt').textContent.startsWith('Listo')"
        print('gl3d cargado al inicio:', await pg.evaluate("!!document.querySelector('#plot3d .gl-container')"))
        # PCA 2D -> 3D (sólo re-render)
        await pg.select_option('#method','pca'); await pg.click('#runBtn'); await pg.wait_for_function(done, timeout=120000)
        await pg.select_option('#dims','3'); await pg.wait_for_timeout(2500)
        print('PCA 3D: plot3d visible', await pg.is_visible('#plot3d'), '| plot oculto', not await pg.is_visible('#plot'), '| trazas', await pg.evaluate("document.querySelector('#plot3d').data.map(t=>t.type+':'+t.x.length+':'+(t.z||[]).length).join(' ')"))
        print('título:', (await pg.evaluate("document.querySelector('#plot3d').layout.title.text")).split('<br>')[0])
        print('banner PCA:', await pg.is_visible('#stale'))
        await pg.screenshot(path='/tmp/v3_pca3d.png')
        # clic en punto 3D para seleccionar
        box = await pg.locator('#plot3d').bounding_box()
        hit = None
        for fx in [0.4,0.45,0.5,0.55,0.6]:
            for fy in [0.4,0.5,0.6]:
                await pg.mouse.move(box['x']+box['width']*fx, box['y']+box['height']*fy); await pg.wait_for_timeout(120)
                if await pg.locator('#plot3d .hoverlayer .hovertext').count(): hit=(fx,fy); break
            if hit: break
        print('punto 3D bajo el cursor:', hit)
        if hit:
            await pg.mouse.click(box['x']+box['width']*hit[0], box['y']+box['height']*hit[1]); await pg.wait_for_timeout(600)
            print('selección 3D:', await pg.inner_text('#pickInfo'), '| botón excluir', await pg.is_enabled('#btnExcl'))
            await pg.click('#btnExcl'); await pg.wait_for_timeout(600)
            print('tras excluir:', await st(), '| excluidos', await pg.evaluate("window.__ftir.state.excluded.size"))
        # t-SNE 3D
        await pg.click('#exclAll') if await pg.is_visible('#exclAll') else None
        await pg.select_option('#method','tsne'); await pg.click('#runBtn'); await pg.wait_for_function(done, timeout=300000)
        print('t-SNE 3D:', await st(), '| dims resultado', await pg.evaluate("window.__ftir.state.result.dims+' coords '+window.__ftir.state.result.coords[0].length"))
        await pg.screenshot(path='/tmp/v3_tsne3d.png')
        # pasar a 2D: debe avisar y recalcular
        await pg.select_option('#dims','2'); await pg.wait_for_timeout(300)
        print('aviso al cambiar a 2D:', await pg.is_visible('#stale'), (await pg.inner_text('#staleTxt'))[:90])
        await pg.click('#btnRecalc'); await pg.wait_for_function(done, timeout=300000); await pg.wait_for_timeout(500)
        print('t-SNE 2D:', await st(), '| plot visible', await pg.is_visible('#plot'), '| 3D oculto', not await pg.is_visible('#plot3d'), '| coords', await pg.evaluate("window.__ftir.state.result.coords[0].length"))
        # UMAP 3D
        await pg.select_option('#method','umap'); await pg.select_option('#dims','3'); await pg.click('#runBtn'); await pg.wait_for_function(done, timeout=300000)
        print('UMAP 3D:', await st(), '| coords', await pg.evaluate("window.__ftir.state.result.coords[0].length"))
        await pg.screenshot(path='/tmp/v3_umap3d.png')
        # exportar CSV con dim3
        async with pg.expect_download() as d: await pg.click('text=Exportar CSV')
        dl = await d.value; path = await dl.path(); head = open(path).readline(); print('CSV dim3:', 'dim3' in head)
        print('ERRORES', errs[:5])
asyncio.run(main())
