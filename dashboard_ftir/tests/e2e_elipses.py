"""Elipses por grupo de color (2D): una elipse semitransparente por grupo con >= 3 puntos, dibujada ANTES de los puntos
(debajo), con el color del grupo y relleno claro; 'todos los puntos' contiene todos los puntos; la de 95 % normal cubre ~95 %
de una nube gaussiana sintética; se apaga al desmarcar; no se dibuja en 3D.
Variables: FTIR_DATA, FTIR_META, FTIR_HTML, FTIR_CHROME."""
import asyncio, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
files = sorted(glob.glob(os.environ.get('FTIR_DATA', 'datos') + '/*.xlsx'))
meta = os.environ.get('FTIR_META', os.path.join(HERE, '..', '..', 'inventario_datos', 'inventario_espectros_FTIR.csv'))
DONE = "(()=>{const t=document.getElementById('stTxt').textContent; return t.startsWith('Listo')||t.startsWith('Error')||t.startsWith('Seleccione')})()"
INSIDE = """([poly, pts]) => { // punto dentro de polígono (ray casting)
  const inside = (x, y) => { let c = false; for (let i = 0, j = poly.x.length - 1; i < poly.x.length; j = i++) {
    const xi = poly.x[i], yi = poly.y[i], xj = poly.x[j], yj = poly.y[j]; if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) c = !c; } return c; };
  return pts.filter(p => inside(p[0], p[1])).length; }"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('FTIR_CHROME') or None, args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, offline=True)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.abspath(os.environ.get('FTIR_HTML', os.path.join(HERE, '..', 'dist', 'dashboard_ftir.html'))))
        await pg.set_input_files('#files', files); await pg.wait_for_function("window.__ftir.state.spectra.length>=612", timeout=120000)
        await pg.set_input_files('#metaFile', meta); await pg.wait_for_timeout(1500)
        # --- unidad: elipses sobre nubes sintéticas
        r = await pg.evaluate("""() => { let s = 12345; const rnd = () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296;
          const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
          const inside = (poly, x, y) => { let c = false; for (let i = 0, j = poly.x.length - 1; i < poly.x.length; j = i++) { const xi = poly.x[i], yi = poly.y[i], xj = poly.x[j], yj = poly.y[j]; if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) c = !c; } return c; };
          const make = n => { const P = []; for (let i = 0; i < n; i++) { const a = 3 * gauss(), b = gauss(); P.push([2 + a * Math.cos(0.6) - b * Math.sin(0.6), -1 + a * Math.sin(0.6) + b * Math.cos(0.6)]); } return P; };
          const big = make(20000), out = {};
          for (const m of ['c68', 'c95']) { const E = window.__ftir.groupEllipse(big, m); out[m] = big.filter(q => inside(E, q[0], q[1])).length / big.length; }
          const small = make(12); const M = window.__ftir.groupEllipse(small, 'mvee'); out.mvee_all = small.every(q => inside(M, q[0], q[1]));
          const area = E => { let a = 0; for (let i = 0; i < E.x.length - 1; i++) a += E.x[i] * E.y[i + 1] - E.x[i + 1] * E.y[i]; return Math.abs(a) / 2; };
          out.area_mvee_vs_95 = area(M) / area(window.__ftir.groupEllipse(small, 'c95'));
          out.few = window.__ftir.groupEllipse([[0, 0], [1, 1]], 'c95'); out.collinear = window.__ftir.groupEllipse([[0, 0], [1, 1], [2, 2], [3, 3]], 'c95'); return out; }""")
        print('sintético:', r)
        assert abs(r['c68'] - 0.683) < 0.02 and abs(r['c95'] - 0.95) < 0.01 and r['mvee_all'] and r['few'] is None and r['collinear'] is None
        # --- integración: PCA de los enjuagues, 2D
        await pg.select_option('#method', 'pca'); await pg.select_option('#dims', '2')
        # solo enjuagues: tipo
        await pg.evaluate("""() => { const st = window.__ftir.state; const keep = new Set(['Enjuague', 'Enjuague inoculado con ST']); for (const s of st.spectra) if (!keep.has(s.tipo)) st.excluded.add(s.__i); }""")
        await pg.click('#runBtn'); await pg.wait_for_function(DONE, timeout=180000)
        n0 = await pg.evaluate("document.getElementById('plot').data.length")
        assert not await pg.evaluate("document.getElementById('plot').data.some(t => t.fill === 'toself')")        # apagadas por defecto
        await pg.check('#ell'); await pg.wait_for_timeout(500)
        info = await pg.evaluate("""() => { const d = document.getElementById('plot').data; const el = d.filter(t => t.fill === 'toself'); const mk = d.filter(t => t.mode === 'markers');
          const firstMarker = d.findIndex(t => t.mode === 'markers'); const lastEll = d.map(t => t.fill === 'toself').lastIndexOf(true);
          return { nEll: el.length, nMk: mk.length, below: lastEll < firstMarker, fills: el.map(t => t.fillcolor), skip: el.every(t => t.hoverinfo === 'skip' && t.showlegend === false),
                   groups: el.map(t => t.legendgroup), mkGroups: [...new Set(mk.map(t => t.legendgroup))] }; }""")
        print('elipses:', info['nEll'], 'grupos con puntos:', len(info['mkGroups']), '| debajo de los puntos:', info['below'], '| relleno:', info['fills'][:2])
        assert info['nEll'] >= 2 and info['below'] and info['skip'] and all(f.startswith('rgba(') and f.endswith(',0.14)') for f in info['fills'])
        # 'todos los puntos': cada grupo con elipse queda contenido
        await pg.select_option('#ellMode', 'mvee'); await pg.wait_for_timeout(500)
        res = await pg.evaluate("""(INS) => { const f = eval(INS); const d = document.getElementById('plot').data; const out = [];
          for (const e of d.filter(t => t.fill === 'toself')) { const pts = []; for (const t of d) if (t.mode === 'markers' && t.legendgroup === e.legendgroup) t.x.forEach((x, i) => pts.push([x, t.y[i]]));
            out.push([e.legendgroup, pts.length, f([e, pts])]); } return out; }""", INSIDE)
        print('mvee (grupo, n, dentro):', res); assert all(n == k for _, n, k in res)
        # 95 % y opacidad
        await pg.select_option('#ellMode', 'c95'); await pg.fill('#ellOp', '0.3'); await pg.dispatch_event('#ellOp', 'input'); await pg.wait_for_timeout(300)
        assert await pg.evaluate("document.getElementById('plot').data.filter(t => t.fill === 'toself').every(t => t.fillcolor.endsWith(',0.3)'))")
        # 3D: sin elipses y sin errores
        await pg.select_option('#dims', '3'); await pg.click('#runBtn'); await pg.wait_for_function(DONE, timeout=180000); await pg.wait_for_timeout(800)
        n3 = await pg.evaluate("(document.getElementById('plot3d').data || []).filter(t => t.fill === 'toself').length"); print('elipses en 3D:', n3); assert n3 == 0
        await pg.select_option('#dims', '2'); await pg.click('#runBtn'); await pg.wait_for_function(DONE, timeout=180000)
        await pg.uncheck('#ell'); await pg.wait_for_timeout(400)
        assert not await pg.evaluate("document.getElementById('plot').data.some(t => t.fill === 'toself')")
        await pg.screenshot(path=os.environ.get('FTIR_SHOT', '/tmp/elipses_off.png'))
        await pg.check('#ell'); await pg.wait_for_timeout(500); await pg.screenshot(path=os.environ.get('FTIR_SHOT2', '/tmp/elipses_on.png'))
        print('ERRORES', errs[:3]); assert not errs
        await b.close()
asyncio.run(main())
