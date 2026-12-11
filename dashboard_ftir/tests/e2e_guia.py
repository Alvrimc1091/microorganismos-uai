"""Pestaña «Guía de archivos»: 10 fichas y resumen con total 612 sin datos cargados; con las planillas cargadas cada ficha
muestra ✔ n/n; los conteos de la guía coinciden con el inventario real (filtro por archivo); «Dejar solo este archivo»
filtra y vuelve a Clusters. Variables: FTIR_DATA, FTIR_META, FTIR_HTML, FTIR_CHROME."""
import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA', 'datos') + '/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv'))
EXP = {'0810_': 26, '1410': 24, '1211': 54, '1711': 80, '1811': 32, '2411': 138, '2511': 180, '2711_M': 44, '2711_E_N': 18, '2711_E_M': 16}


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.click('.tab[data-p=p7]')
        cards = await pg.evaluate("[...document.querySelectorAll('#guia .gcard')].map(c => [c.dataset.f, c.querySelector('.ghead').textContent])")
        print('fichas sin datos:', len(cards)); assert [c[0] for c in cards] == list(EXP)
        tot = await pg.evaluate("[...document.querySelectorAll('#guia table')][0].querySelector('tbody tr:last-child td:last-child').textContent")
        print('total resumen:', tot); assert tot == '612'
        assert await pg.evaluate("document.querySelectorAll('#guia .badge').length") == 0
        assert await pg.evaluate("[...document.querySelectorAll('#guia .gonly')].every(b => b.disabled)")
        # cada ficha: suma de la tabla = n declarado
        bad = await pg.evaluate("""() => [...document.querySelectorAll('#guia .gcard')].map(c => {
            const n = parseInt(c.querySelectorAll('.ghead span')[1].textContent);
            const s = [...c.querySelectorAll('tbody tr')].reduce((p, r) => p + +r.lastElementChild.textContent, 0); return [c.dataset.f, n, s]; }).filter(x => x[1] !== x[2])""")
        assert not bad, bad
        await pg.screenshot(path='/tmp/guia_vacia.png')
        # con datos
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        bad = await pg.evaluate("[...document.querySelectorAll('#guia .gcard')].map(c => [c.dataset.f, c.querySelector('.badge') && c.querySelector('.badge').textContent]).filter(x => !x[1] || !x[1].includes('✔'))")
        print('fichas sin ✔:', bad); assert not bad
        # los conteos por tipo/portaobjetos/medio de la guía coinciden con lo cargado (metadatos)
        mism = await pg.evaluate("""() => { const S = window.__ftir.state.spectra, out = [];
            for (const c of document.querySelectorAll('#guia .gcard')) { const f = c.dataset.f.toLowerCase();
              const n = S.filter(s => String(s.archivo).toLowerCase().replace(/\\.xlsx?$/, '').replace(/^[0-9a-f]{8}-/, '') === f).length;
              const tab = [...c.querySelectorAll('tbody tr')].reduce((p, r) => p + +r.lastElementChild.textContent, 0); if (n !== tab) out.push([f, n, tab]); } return out; }""")
        assert not mism, mism
        # filtro por archivo
        await pg.click('#guia .gcard[data-f="2411"] .gonly'); await pg.wait_for_timeout(500)
        sel = await pg.evaluate("window.__ftir.selected().length"); print('seleccionados tras «solo 2411»:', sel); assert sel == 138
        on = await pg.evaluate("document.querySelector('.tab.on').dataset.p"); assert on == 'p1', on
        await pg.click('.tab[data-p=p7]'); await pg.screenshot(path='/tmp/guia_cargada.png', full_page=False)
        assert not [e for e in errs if 'accounts.google' not in e and '403' not in e], errs
        print('OK'); await b.close()

asyncio.run(main())
