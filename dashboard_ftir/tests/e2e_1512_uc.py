"""Planillas del 15-12-2026: «uc christus_1512.xlsx» y «1512.xlsx».
Comprueba que el dashboard las lee, les pone los metadatos del inventario incorporado, reconoce el tipo
«Portaobjetos vacío», no deja nada en medio «(vacío)», separa las versiones ORIGINAL/CORREGIDO dejando solo
ORIGINAL marcada, y muestra las dos fichas nuevas en la Guía de archivos.
Variables: FTIR_DATA15 (carpeta con las dos planillas), FTIR_HTML, FTIR_CHROME."""
import asyncio, os
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('FTIR_DATA15', 'datos_1512')
UC, M15 = os.path.join(D, 'uc christus_1512.xlsx'), os.path.join(D, '1512.xlsx')


async def main():
    for f in (UC, M15):
        if not os.path.exists(f): raise SystemExit(f'falta {f}: define FTIR_DATA15')
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(offline=True); pg = await ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.set_input_files('#files', [UC, M15])
        await pg.wait_for_function('window.__ftir.state.spectra.length===98', timeout=120000)
        await pg.wait_for_timeout(1500)

        # --- UC CHRISTUS: tipos, portaobjetos y medio ---
        uc = await pg.evaluate("""() => { const c = {};
            for (const s of window.__ftir.state.spectra.filter(s => /christus/i.test(s.archivo)))
              { const k = s.tipo + '|' + s.portaobjetos + '|' + s.medio; c[k] = (c[k] || 0) + 1; } return c; }""")
        print('UC:', uc)
        assert uc == {'Blanco|MIRRIR|BPW': 3, 'Blanco|NORMAL|BPW': 3,
                      'Portaobjetos vacío|MIRRIR|no aplica': 3, 'Portaobjetos vacío|NORMAL|no aplica': 3,
                      'Salmonella (ST)|MIRRIR|BPW': 3, 'Salmonella (ST)|NORMAL|BPW': 3}, uc
        # el tratamiento distingue UC del resto, para que no se mezclen protocolos
        trat = await pg.evaluate("""() => { const c = {}; for (const s of window.__ftir.state.spectra)
            { const k = String(s.tratamiento || ''); c[k] = (c[k] || 0) + 1; } return c; }""")
        assert trat == {'UC CHRISTUS (etanol y agua)': 18, 'sin tratamiento': 80}, trat

        # --- ningún espectro queda con medio o portaobjetos vacío (el fallo histórico de 0810) ---
        vacios = await pg.evaluate("""() => window.__ftir.state.spectra.filter(s => !s.medio || !s.portaobjetos
            || s.portaobjetos === 'sin indicar').map(s => s.archivo + ' | ' + s.hoja)""")
        assert vacios == [], vacios

        # --- 1512: versión y réplica ---
        v = await pg.evaluate("""() => { const c = {}; for (const s of window.__ftir.state.spectra.filter(s => s.archivo === '1512'))
            { const k = String(s.version); c[k] = (c[k] || 0) + 1; } return c; }""")
        assert v == {'ORIGINAL': 40, 'CORREGIDO': 40}, v
        # las ocho hojas que dicen «ORIGINA;» son un error de tipeo, no una tercera versión
        reps = await pg.evaluate("""() => [...new Set(window.__ftir.state.spectra
            .filter(s => s.archivo === '1512').map(s => String(s.replica)))].sort()""")
        assert reps == ['1.0', '2.0', '3.0', '4.0'], reps   # el inventario guarda la réplica como decimal

        # --- el filtro «version» arranca con solo ORIGINAL marcada: nada duplicado por defecto ---
        sel = await pg.evaluate('window.__ftir.selected().length')
        assert sel == 58, sel                      # 18 de UC + 40 ORIGINAL de 1512
        marcado = await pg.evaluate("() => [...window.__ftir.state.filters.version]")
        assert sorted(marcado) == ['', 'ORIGINAL'], marcado

        # --- Guía de archivos: las dos fichas nuevas, con su aviso ---
        await pg.click('.tab[data-p=p7]'); await pg.wait_for_timeout(400)
        for arch, n in (('uc christus_1512', 18), ('1512', 80)):
            badge = await pg.inner_text(f'#guia .gcard[data-f="{arch}"] .badge:last-child')
            assert '✔' in badge and str(n) in badge, (arch, badge)
        assert not await pg.evaluate("[...document.querySelectorAll('#guia h4')].some(h => h.textContent.includes('no están en la guía'))")
        texto_uc = await pg.inner_text('#guia .gcard[data-f="uc christus_1512"]')
        assert 'etanol' in texto_uc and 'Portaobjetos vacío' in texto_uc, texto_uc[:300]
        texto_15 = await pg.inner_text('#guia .gcard[data-f="1512"]')
        assert 'ORIGINAL' in texto_15 and 'CORREGIDA' in texto_15, texto_15[:300]

        # --- «Dejar solo este archivo» sigue funcionando con un nombre con espacios ---
        await pg.click('#guia .gcard[data-f="uc christus_1512"] .gonly'); await pg.wait_for_timeout(500)
        n = await pg.evaluate('window.__ftir.selected().length'); assert n == 18, n

        assert not errs, errs
        await ctx.close(); await b.close(); print('OK')

asyncio.run(main())
