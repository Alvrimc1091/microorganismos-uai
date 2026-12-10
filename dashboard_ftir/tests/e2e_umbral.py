"""Límites de absorbancia (A máx): mínimo y máximo: 0 no descarta nada; el recuento coincide con Q_Amax; exención de blancos;
el histograma se dibuja y un clic en una barra fija el umbral; el cálculo (PCA) usa solo los espectros que pasan.
Variables: FTIR_DATA, FTIR_META, FTIR_HTML, FTIR_CHROME."""
import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA', 'datos') + '/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv'))
DONE = "(()=>{const t=document.getElementById('stTxt').textContent; return t.startsWith('Listo')||t.startsWith('Error')||t.startsWith('Seleccione')})()"


async def setthr(pg, v):
    await pg.fill('#aMin', str(v)); await pg.dispatch_event('#aMin', 'input'); await pg.wait_for_timeout(200)


async def setmax(pg, v):
    await pg.fill('#aMax', str(v)); await pg.dispatch_event('#aMax', 'input'); await pg.wait_for_timeout(200)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        N = await pg.evaluate("window.__ftir.state.spectra.length"); sel0 = await pg.evaluate("window.__ftir.selected().length")
        print('espectros', N, '| seleccionados con umbral 0:', sel0); assert sel0 == N
        assert await pg.evaluate("document.getElementById('aMin').classList.contains('cfg')")      # se guarda con los ajustes
        info0 = await pg.inner_text('#aMinInfo'); print('info (0):', info0[:90]); assert 'Sin límites' in info0
        A = await pg.evaluate("window.__ftir.state.spectra.map(s => [s.Q_Amax, s.tipo === 'Blanco'])")
        for thr, exento in ((0.03, True), (0.2, True), (0.4, False)):
            if not exento: await pg.uncheck('#aMinBl')
            else: await pg.check('#aMinBl')
            await setthr(pg, thr)
            exp = sum(1 for a, bl in A if not ((a < thr) and not (exento and bl)))
            got = await pg.evaluate("window.__ftir.selected().length"); info = await pg.inner_text('#aMinInfo')
            print(f'umbral {thr} (blancos exentos: {exento}): esperados {exp}, obtenidos {got} | {info[:110]}')
            assert got == exp and exp < N and f'se descartan {N - exp} de {N}' in info
            assert await pg.evaluate(f"window.__ftir.selected().every(s => s.Q_Amax >= {thr} || ({str(exento).lower()} && s.tipo === 'Blanco'))")
        await pg.check('#aMinBl')
        n_bars = await pg.evaluate("document.querySelectorAll('#aHist .barlayer .point').length"); print('barras del histograma:', n_bars); assert n_bars >= 20
        await setthr(pg, 0)
        # clic en una barra: fija el umbral en su borde izquierdo
        ys = await pg.evaluate("document.getElementById('aHist').data[0].y"); xs = await pg.evaluate("document.getElementById('aHist').data[0].x")
        k = max(range(len(ys)), key=lambda i: ys[i] if xs[i] > 0.15 else -1)       # barra más alta con A máx > 0,15
        box = await pg.locator('#aHist .barlayer .point').nth(k).bounding_box()
        await pg.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] - 2); await pg.wait_for_timeout(200)
        await pg.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] - 2); await pg.wait_for_timeout(300)
        v = float(await pg.input_value('#aMin')); want = round(xs[k] - 0.01, 2)
        print(f'clic en la barra {k} (A máx {xs[k]:.2f}, {ys[k]} espectros): umbral', v, '(esperado', want, ')'); assert abs(v - want) < 1e-9
        # el cálculo usa solo los que pasan el umbral
        await setthr(pg, 0.06); n_sel = await pg.evaluate("window.__ftir.selected().length")
        await pg.select_option('#method', 'pca'); await pg.click('#runBtn'); await pg.wait_for_function(DONE, timeout=180000)
        st = await pg.inner_text('#stTxt'); nR = await pg.evaluate("window.__ftir.state.result.sel.length"); mn = await pg.evaluate("Math.min(...window.__ftir.state.result.sel.filter(s => s.tipo !== 'Blanco').map(s => s.Q_Amax))")
        print('estado:', st[:70], '| espectros en el cálculo', nR, '(esperados', n_sel, ') | A máx mínima (sin blancos)', round(mn, 4))
        assert st.startswith('Listo') and nR == n_sel and mn >= 0.06
        # ---- máximo (tope): descarta A > máximo; con y sin exención de blancos; banda mínimo-máximo; clic en modo «máximo»
        await setthr(pg, 0)
        assert await pg.evaluate("window.__ftir.selected().length") == N and 'Sin límites' in await pg.inner_text('#aMinInfo')
        assert await pg.evaluate("document.getElementById('aMax').classList.contains('cfg')")
        for cap, exento in ((0.3, True), (0.1, True), (0.5, False)):
            if not exento: await pg.uncheck('#aMinBl')
            else: await pg.check('#aMinBl')
            await setmax(pg, cap)
            exp = sum(1 for a, bl in A if not ((a > cap) and not (exento and bl)))
            got = await pg.evaluate("window.__ftir.selected().length"); info = await pg.inner_text('#aMinInfo')
            print(f'máximo {cap} (blancos exentos: {exento}): esperados {exp}, obtenidos {got} | {info[:100]}')
            assert got == exp and exp < N and f'se descartan {N - exp} de {N}' in info and f'A máx ≤ {cap}' in info
            assert await pg.evaluate(f"window.__ftir.selected().every(s => !(s.Q_Amax > {cap}) || ({str(exento).lower()} && s.tipo === 'Blanco'))")
        await pg.check('#aMinBl')
        # banda: mínimo y máximo a la vez
        await setthr(pg, 0.05); await setmax(pg, 0.3)
        exp = sum(1 for a, bl in A if not (a < 0.05 or a > 0.3) or bl); got = await pg.evaluate("window.__ftir.selected().length"); info = await pg.inner_text('#aMinInfo')
        nlo = sum(1 for a, bl in A if a < 0.05 and not bl); nhi = sum(1 for a, bl in A if a > 0.3 and not bl)
        print('banda 0,05–0,3:', got, 'esperados', exp, '|', info[:130]); assert got == exp and f'{nlo} bajo el mínimo, {nhi} sobre el máximo' in info
        # mínimo > máximo: no queda ningún espectro que no sea blanco
        await setthr(pg, 0.5); await setmax(pg, 0.1); info = await pg.inner_text('#aMinInfo'); assert 'mayor que el máximo' in info
        assert await pg.evaluate("window.__ftir.selected().every(s => s.tipo === 'Blanco')")
        await setthr(pg, 0); await setmax(pg, 0.6)
        # clic en una barra en modo «máximo»: fija el borde derecho y conserva la barra
        await pg.select_option('#aClick', 'max'); await setmax(pg, 0)
        k = max(range(len(ys)), key=lambda i: ys[i] if xs[i] > 0.15 else -1)
        box = await pg.locator('#aHist .barlayer .point').nth(k).bounding_box()
        await pg.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] - 2); await pg.wait_for_timeout(200)
        await pg.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] - 2); await pg.wait_for_timeout(300)
        v = float(await pg.input_value('#aMax')); want = round(xs[k] + 0.01, 2)
        print(f'clic (modo máximo) en la barra {k}: tope', v, '(esperado', want, ')'); assert abs(v - want) < 1e-9 and float(await pg.input_value('#aMin')) == 0
        # el cálculo usa solo los que pasan el tope
        n_sel = await pg.evaluate("window.__ftir.selected().length")
        await pg.click('#runBtn'); await pg.wait_for_function(DONE, timeout=180000)
        nR = await pg.evaluate("window.__ftir.state.result.sel.length"); mx = await pg.evaluate("Math.max(...window.__ftir.state.result.sel.filter(s => s.tipo !== 'Blanco').map(s => s.Q_Amax))")
        print('cálculo con tope:', nR, 'esperados', n_sel, '| A máx máxima (sin blancos)', round(mx, 4)); assert nR == n_sel and mx <= v + 1e-9
        print('ERRORES', errs[:3]); assert not errs
        await b.close()
asyncio.run(main())
