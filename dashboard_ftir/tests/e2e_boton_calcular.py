"""Botón Calcular/Detener duplicado en la barra sobre el gráfico (pestaña Clusters): se habilita con los datos, lanza el
cálculo igual que el del panel 5, ambos pares de botones quedan sincronizados (durante y después del cálculo) y Detener
de la barra interrumpe. Variables: FTIR_DATA, FTIR_META, FTIR_HTML, FTIR_CHROME."""
import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA', 'datos') + '/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv'))
DONE = "(()=>{const t=document.getElementById('stTxt').textContent; return t.startsWith('Listo')||t.startsWith('Error')||t.startsWith('Seleccione')||t.startsWith('Detenido')||t.includes('etenid')})()"
ST = "() => ['runBtn','runBtn2','stopBtn','stopBtn2'].map(i => document.getElementById(i).disabled)"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        s0 = await pg.evaluate(ST); print('sin datos:', s0)
        assert s0 == [True, True, True, True]
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        s1 = await pg.evaluate(ST); print('con datos:', s1)
        assert s1 == [False, False, True, True]
        # visible junto al gráfico (dentro de la barra del gráfico, en pantalla sin desplazar el panel izquierdo)
        box = await pg.evaluate("() => { const r = document.getElementById('runBtn2').getBoundingClientRect(); const d = document.getElementById('dragMode').getBoundingClientRect(); const pl = document.getElementById('plot') ? document.getElementById('plot').getBoundingClientRect() : null; return {rb: [r.x, r.y, r.width, r.height], dm: [d.x, d.y], vis: r.width > 0 && r.y >= 0 && r.y < innerHeight, pl: pl && [pl.x, pl.y]}; }")
        print('posición:', box); assert box['vis']
        # clic en el botón de la barra -> calcula
        await pg.select_option('#method', 'pca'); await pg.select_option('#dims', '2')
        await pg.click('#runBtn2')
        await pg.wait_for_function(DONE, timeout=180000)
        t = await pg.evaluate("document.getElementById('stTxt').textContent"); print('estado:', t[:120])
        assert t.startswith('Listo'), t
        n = await pg.evaluate("window.__ftir.state.result && window.__ftir.state.result.secs !== undefined")
        assert n
        s2 = await pg.evaluate(ST); print('tras calcular:', s2); assert s2 == [False, False, True, True]
        # durante el cálculo ambos pares cambian a la vez (t-SNE tarda más) y Detener de la barra interrumpe
        await pg.select_option('#method', 'tsne')
        await pg.click('#runBtn2'); await pg.wait_for_timeout(150)
        s3 = await pg.evaluate(ST); print('durante:', s3)
        if s3[2] is False:   # aún corriendo
            assert s3 == [True, True, False, False]
            await pg.click('#stopBtn2'); await pg.wait_for_function(DONE, timeout=120000)
        else:
            print('(el cálculo terminó antes de poder probar Detener)')
        s4 = await pg.evaluate(ST); print('al final:', s4); assert s4 == [False, False, True, True]
        # el botón del panel 5 sigue funcionando
        await pg.select_option('#method', 'pca'); await pg.click('#runBtn')
        await pg.wait_for_function(DONE, timeout=180000)
        t = await pg.evaluate("document.getElementById('stTxt').textContent"); assert t.startswith('Listo'), t
        await pg.screenshot(path='/tmp/boton_calcular.png')
        assert not [e for e in errs if 'accounts.google' not in e and '403' not in e], errs
        print('OK')
        await b.close()

asyncio.run(main())
