// Compara la corrección de vapor de core.js con la referencia en Python (ftir_vapor.py).
// Uso: FTIR_REF_VAPOR=<carpeta con x.bin, Y.bin, Yc.bin, ref.json> node tests/validacion_numerica/validar_vapor.mjs
// (la carpeta de referencia la genera exportar_referencia_vapor.py; los binarios son Float64 little-endian)
import fs from 'fs';
import { vaporFit, vaporApply } from '../../src/core.js';
const dir = process.env.FTIR_REF_VAPOR || '/tmp/ref_vapor';
const f64 = f => { const b = fs.readFileSync(dir + '/' + f); return new Float64Array(b.buffer, b.byteOffset, b.byteLength / 8); };
const ref = JSON.parse(fs.readFileSync(dir + '/ref.json', 'utf8'));
const x = f64('x.bin'), Yb = f64('Y.bin'), Ycb = f64('Yc.bin');
const Y = Array.from({ length: ref.n }, (_, i) => Yb.subarray(i * ref.N, (i + 1) * ref.N));
let t = Date.now(); const model = vaporFit(x, Y); const t1 = (Date.now() - t) / 1000;
const cos = (a, b) => { let s = 0, u = 0, v = 0; for (let i = 0; i < a.length; i++) { s += a[i] * b[i]; u += a[i] * a[i]; v += b[i] * b[i]; } return s / Math.sqrt(u * v); };
console.log(`ajuste ${t1.toFixed(1)} s con ${ref.n} espectros; bandas: ${model.comps.map(c => c.band.join('-')).join(', ')}`);
ref.comps.forEach((rc, k) => {
  const c = model.comps[k];
  console.log(`banda ${ref.bands[k]}: cos(l)=${cos(c.l, rc.l).toFixed(12)} cos(v)=${cos(c.v, rc.v).toFixed(12)} ev JS=${c.ev.toFixed(6)} ref=${rc.ev.toFixed(6)}`);
});
let md = 0, ma = 0; const ra = ref.amps;
for (let i = 0; i < ref.n; i++) {
  const r = vaporApply(Y[i], model); const yc = Ycb.subarray(i * ref.N, (i + 1) * ref.N);
  for (let j = 0; j < ref.N; j++) md = Math.max(md, Math.abs(r.y[j] - yc[j]));
  r.a.forEach((a, k) => { ma = Math.max(ma, Math.abs(Math.abs(a) - Math.abs(ra[k][i]))); }); // el signo de ℓ es arbitrario: se compara |a|
}
console.log(`max |y_JS − y_Python| = ${md.toExponential(2)} (absorbancia máx. de los datos ≈ ${Yb.reduce((m, v) => Math.max(m, Math.abs(v)), 0).toFixed(2)}); max dif. de amplitudes = ${ma.toExponential(2)}`);
