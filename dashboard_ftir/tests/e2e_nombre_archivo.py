"""Emparejamiento del nombre de planilla: 0810.xlsx y 0810_.xlsx reciben los mismos metadatos del inventario incorporado, la ficha
de la Guía muestra ✔, no aparece como archivo desconocido y «Dejar solo este archivo» lo selecciona.
Variables: FTIR_DATA, FTIR_HTML, FTIR_CHROME."""
import asyncio, glob, os, shutil, tempfile
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('FTIR_DATA', 'datos'); src = glob.glob(D + '/0810*.xlsx')[0]; otro = glob.glob(D + '/1410*.xlsx')[0]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        for nombre in ('0810.xlsx', '0810_.xlsx'):
            f = os.path.join(tempfile.mkdtemp(), nombre); shutil.copy(src, f)
            ctx = await b.new_context(offline=True); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
            await pg.set_input_files('#files', [f, otro]); await pg.wait_for_function('window.__ftir.state.spectra.length===50', timeout=120000); await pg.wait_for_timeout(1500)
            r = await pg.evaluate("() => { const c = {}; for (const s of window.__ftir.state.spectra.filter(s => /^0810/.test(s.archivo))) { const k = s.medio + '|' + s.portaobjetos; c[k] = (c[k] || 0) + 1; } return c; }")
            print(nombre, r); assert r == {'SF|MIRRIR': 22, 'BPW|MIRRIR': 2, 'jugo|MIRRIR': 2}, r
            await pg.click('.tab[data-p=p7]')
            badge = await pg.inner_text('#guia .gcard[data-f="0810_"] .badge'); assert '✔' in badge, badge
            assert not await pg.evaluate("[...document.querySelectorAll('#guia h4')].some(h => h.textContent.includes('no están en la guía'))")
            await pg.click('#guia .gcard[data-f="0810_"] .gonly'); await pg.wait_for_timeout(500)
            n = await pg.evaluate('window.__ftir.selected().length'); assert n == 26, n
            assert not errs, errs; await ctx.close()
        await b.close(); print('OK')

asyncio.run(main())
