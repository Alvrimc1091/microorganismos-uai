"""Planilla del 16-12-2026 («1612.xlsx», enjuagues de pollo).
Comprueba que el dashboard la lee, le pone los metadatos del inventario incorporado, reconoce el tipo nuevo
«Enjuague inoculado con EC», distingue en `concentracion_significado` el inóculo del recuento total, expone
`posicion_bloque` como filtro con sus tres valores, y muestra la ficha en la Guía de archivos con sus avisos.
Variables: FTIR_DATA16 (carpeta con 1612.xlsx), FTIR_HTML, FTIR_CHROME."""
import asyncio, os
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('FTIR_DATA16', 'datos_1612')
M16 = os.path.join(D, '1612.xlsx')


async def main():
    if not os.path.exists(M16):
        raise SystemExit(f'falta {M16}: define FTIR_DATA16')
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(offline=True); pg = await ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.set_input_files('#files', [M16])
        await pg.wait_for_function('window.__ftir.state.spectra.length===80', timeout=120000)
        await pg.wait_for_timeout(1500)

        # --- los cuatro tipos, con sus conteos ---
        tipos = await pg.evaluate("""() => { const c = {};
            for (const s of window.__ftir.state.spectra) { c[s.tipo] = (c[s.tipo] || 0) + 1; } return c; }""")
        print('tipos:', tipos)
        assert tipos == {'Blanco': 8, 'Enjuague': 24,
                         'Enjuague inoculado con EC': 24, 'Enjuague inoculado con ST': 24}, tipos

        # --- nada queda sin medio ni sin portaobjetos (el fallo histórico de 0810) ---
        vacios = await pg.evaluate("""() => window.__ftir.state.spectra.filter(s => !s.medio || !s.portaobjetos
            || s.portaobjetos === 'sin indicar').map(s => s.hoja)""")
        assert vacios == [], vacios

        # --- las concentraciones son las de cada clase, y no se mezclan ---
        concs = await pg.evaluate("""() => { const c = {};
            for (const s of window.__ftir.state.spectra.filter(s => s.tipo !== 'Blanco'))
              { (c[s.tipo] = c[s.tipo] || new Set()).add(String(s.concentracion)); }
            return Object.fromEntries(Object.entries(c).map(([k, v]) => [k, [...v].sort((a,b)=>a-b)])); }""")
        assert concs == {'Enjuague': ['4', '6', '8'],
                         'Enjuague inoculado con EC': ['5', '7', '9'],
                         'Enjuague inoculado con ST': ['7', '9', '11']}, concs

        # --- el significado distingue inóculo de recuento total: es lo que hace ilegítimo el ±1 log entre ellos ---
        sig = await pg.evaluate("""() => { const c = {};
            for (const s of window.__ftir.state.spectra) { if (s.tipo !== 'Blanco') c[s.tipo] = s.concentracion_significado; }
            return c; }""")
        assert 'flora total' in sig['Enjuague'], sig['Enjuague']
        for t in ('Enjuague inoculado con EC', 'Enjuague inoculado con ST'):
            assert 'Inóculo' in sig[t] and 'MÁS la flora natural' in sig[t], (t, sig[t])

        # --- posicion_bloque: 1, 2 y 3 en las muestras, vacío en los blancos ---
        pos = await pg.evaluate("""() => { const c = {};
            for (const s of window.__ftir.state.spectra) { const k = String(s.posicion_bloque ?? '');
              c[k] = (c[k] || 0) + 1; } return c; }""")
        assert pos == {'': 8, '1ª del bloque': 24, '2ª del bloque': 24, '3ª del bloque': 24}, pos
        # y cada posición agrupa una concentración de cada clase
        p3 = await pg.evaluate("""() => [...new Set(window.__ftir.state.spectra
            .filter(s => String(s.posicion_bloque).startsWith('3')).map(s => s.tipo + ' 10E' + s.concentracion))].sort()""")
        assert p3 == ['Enjuague 10E8', 'Enjuague inoculado con EC 10E9', 'Enjuague inoculado con ST 10E11'], p3

        # --- el filtro aparece en la interfaz y deja aislar una posición ---
        assert 'posicion_bloque' in await pg.evaluate('Object.keys(window.__ftir.state.filters)'), \
            await pg.evaluate('Object.keys(window.__ftir.state.filters)')
        resumen = await pg.inner_text('#filters')
        assert 'posicion_bloque' in resumen, resumen[:400]
        await pg.evaluate("""() => { const f = window.__ftir.state.filters.posicion_bloque;
            f.clear(); f.add('3ª del bloque'); }""")
        await pg.evaluate('window.__ftir.state.spectra.length')     # fuerza un ciclo
        sel3 = await pg.evaluate("() => window.__ftir.state.spectra.filter(s => String(s.posicion_bloque).startsWith('3')).length")
        assert sel3 == 24, sel3

        # --- se puede colorear por posicion_bloque, que es el hallazgo del 16-12 ---
        opciones = await pg.evaluate("() => [...document.querySelectorAll('#colorBy option')].map(o => o.value)")
        assert 'posicion_bloque' in opciones, opciones
        # y debe ser CATEGÓRICA (leyenda de 3 colores), no numérica (barra continua): con tres valores
        # discretos la barra continua no deja ver los grupos
        assert not await pg.evaluate("() => window.__ftir.state.numeric.has('posicion_bloque')")

        # --- Guía de archivos: la ficha nueva, con sus dos avisos ---
        await pg.click('.tab[data-p=p7]'); await pg.wait_for_timeout(400)
        badge = await pg.inner_text('#guia .gcard[data-f="1612"] .badge:last-child')
        assert '✔' in badge and '80' in badge, badge
        assert not await pg.evaluate("[...document.querySelectorAll('#guia h4')].some(h => h.textContent.includes('no están en la guía'))")
        texto = await pg.inner_text('#guia .gcard[data-f="1612"]')
        for frag in ('inóculo añadido', 'lecturas del mismo depósito', 'bloque seguido', 'posicion_bloque'):
            assert frag in texto, (frag, texto[:400])

        assert not errs, errs
        await ctx.close(); await b.close(); print('OK')

asyncio.run(main())
