"""Planilla del 22-12-2026 («2212.xlsx», lavados de carcasa de pollo).
Comprueba que el dashboard la lee, le pone los metadatos del inventario incorporado, que el nombre de la hoja da los
mismos tipos que el inventario (planilla renombrada, sin ficha), que `muestra` y `filtrado` filtran y colorean de
verdad, y que la Guía de archivos muestra la ficha con sus avisos. Deja capturas en /tmp.
Variables: FTIR_DATA22 (carpeta con 2212.xlsx), FTIR_HTML, FTIR_CHROME."""
import asyncio, os, shutil, tempfile
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('FTIR_DATA22', 'datos_2212')
M22 = os.path.join(D, '2212.xlsx')
LAV = ['Lavado carcasa con plumas', 'Lavado carcasa eviscerada', 'Lavado carcasa fría']
TIPOS = {'Blanco': 2, **{t + f: 3 for t in LAV for f in ('', ' (filtrado)')}}
CUENTA = "k => { const c = {}; for (const s of window.__ftir.state.spectra) { const v = String(s[k] ?? ''); c[v] = (c[v] || 0) + 1; } return c; }"


async def abrir(b, archivo, errs):
    ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True); pg = await ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
    await pg.set_input_files('#files', [archivo])
    await pg.wait_for_function('window.__ftir.state.spectra.length===20', timeout=120000)
    await pg.wait_for_timeout(1500)
    return ctx, pg


async def main():
    if not os.path.exists(M22):
        raise SystemExit(f'falta {M22}: define FTIR_DATA22')
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        errs = []

        # --- renombrada no está en el inventario: el tipo sale solo del nombre de la hoja y debe ser el mismo ---
        otro = os.path.join(tempfile.mkdtemp(), 'lavados_renombrada.xlsx'); shutil.copy(M22, otro)
        ctx, pg = await abrir(b, otro, errs)
        assert await pg.evaluate("() => window.__ftir.state.spectra.every(s => !s._meta)")
        por_nombre = await pg.evaluate("() => Object.fromEntries(window.__ftir.state.spectra.map(s => [s.hoja, s.tipo]))")
        await ctx.close()

        # --- con su nombre: metadatos del inventario ---
        ctx, pg = await abrir(b, M22, errs)
        tipos = await pg.evaluate(CUENTA, 'tipo'); print('tipos:', tipos)
        assert tipos == TIPOS, tipos
        por_inv = await pg.evaluate("() => Object.fromEntries(window.__ftir.state.spectra.map(s => [s.hoja, s.tipo]))")
        assert por_nombre == por_inv, {h: (por_nombre.get(h), t) for h, t in por_inv.items() if por_nombre.get(h) != t}
        for col, esp in (('portaobjetos', {'MIRRIR': 20}), ('medio', {'BPW': 20}), ('concentracion', {'': 20}),
                         ('muestra', {'': 2, 'con plumas': 6, 'eviscerada': 6, 'fría': 6}), ('filtrado', {'': 2, 'no': 9, 'sí': 9})):
            c = await pg.evaluate(CUENTA, col); assert c == esp, (col, c)

        # --- filtros nuevos: aparecen y filtran ---
        filtros = await pg.inner_text('#filters')
        assert 'muestra (4)' in filtros and 'filtrado (3)' in filtros, filtros[:400]
        async def solo(col, val):
            await pg.evaluate("""([c, v]) => { const d = [...document.querySelectorAll('#filters details')]
                .find(d => d.querySelector('summary').textContent.startsWith(c + ' (')); d.open = true;
                if (v === null) d.querySelector('[data-a=all]').click();
                else [...d.querySelectorAll('.chk label')].find(l => l.querySelector('span').firstChild.textContent.trim() === v).querySelector('.solo').click(); }""", [col, val])
            return await pg.evaluate('window.__ftir.selected().map(s => s.hoja).sort()')
        hojas = await solo('filtrado', 'sí'); print('filtrado = sí:', hojas)
        assert len(hojas) == 9 and all('FILTRADO' in h for h in hojas), hojas
        hojas = await solo('muestra', 'fría')
        assert hojas == [f'FRIA FILTRADO {i}' for i in (1, 2, 3)], hojas
        await solo('muestra', None); assert len(await solo('filtrado', None)) == 20

        # --- «Color por»: categóricas y un color distinto por grupo en el gráfico ---
        await pg.click('#runBtn')
        await pg.wait_for_function('window.__ftir.state.result && !window.__ftir.state.running', timeout=120000)
        for col, esp in (('muestra', {'(vacío)', 'con plumas', 'eviscerada', 'fría'}), ('filtrado', {'(vacío)', 'no', 'sí'}), ('tipo', set(TIPOS))):
            assert not await pg.evaluate('c => window.__ftir.state.numeric.has(c)', col), col
            await pg.select_option('#colorBy', col); await pg.wait_for_timeout(500)
            tr = await pg.evaluate("() => document.getElementById('plot').data.filter(t => t.mode === 'markers' && t.showlegend !== false).map(t => [t.name, t.marker.color])")
            assert esp <= {n for n, _ in tr}, (col, tr)
            col_grupo = [c for n, c in tr if n in esp]; assert len(set(col_grupo)) == len(esp), (col, tr)
        await pg.screenshot(path='/tmp/grafico_2212.png')

        # --- Guía de archivos: ficha, avisos y color de sus filas ---
        await pg.click('.tab[data-p=p7]'); await pg.wait_for_timeout(400)
        badge = await pg.inner_text('#guia .gcard[data-f="2212"] .badge:last-child')
        assert '✔' in badge and '20/20' in badge, badge
        assert not await pg.evaluate("[...document.querySelectorAll('#guia h4')].some(h => h.textContent.includes('no están en la guía'))")
        texto = await pg.inner_text('#guia .gcard[data-f="2212"]')
        for frag in ('Lavados de carcasa', '32 acumulaciones', 'EVISCERADA 1', '1,30', 'bloque seguido', '13:44',
                     'sin recuento de Salmonella: es una medición preliminar', 'se asignó BPW como supuesto', 'es MirrIR según el laboratorio',
                     'las 3 mediciones de cada condición son del mismo depósito', 'cara recubierta', '1 espectro con absorbancia máxima > 1,2'):
            assert frag in texto, (frag, texto[:600])
        assert 'Planilla del 22/12' in await pg.inner_text('#guia')
        # el resumen junta los seis lavados en una columna, para que «Total» siga a la vista
        fila = await pg.evaluate("""() => { const t = document.querySelector('#guia table'), c = r => [...r.children].map(x => x.textContent);
            const h = c(t.rows[0]), f = c([...t.rows].find(r => r.cells[0].textContent === '2212')); return Object.fromEntries(h.map((k, i) => [k, f[i]]).filter(x => x[1])); }""")
        assert fila == {'Archivo': '2212', 'Fecha': '22/12/2026', 'Blanco': '2', 'Lavado carcasa': '18', 'Total': '20'}, fila
        assert await pg.evaluate("() => document.querySelector('#guia table').getBoundingClientRect().right <= innerWidth")
        borde = await pg.evaluate("() => [...document.querySelectorAll('#guia .gcard[data-f=\"2212\"] tr.t-L td:first-child')].map(t => getComputedStyle(t).borderLeftWidth)")
        assert borde == ['4px'] * 6, borde
        await pg.screenshot(path='/tmp/guia_2212_arriba.png')
        await pg.locator('#guia .gcard[data-f="2212"]').screenshot(path='/tmp/guia_2212.png')

        assert not errs, errs
        await ctx.close(); await b.close(); print('OK')

asyncio.run(main())
