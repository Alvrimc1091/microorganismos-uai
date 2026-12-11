/* Pestaña «Guía de archivos»: ayuda memoria con lo que contiene cada planilla. Datos estáticos (guia_data.json, generado con
   tools/gen_guia.py desde el inventario por espectro) + comparación en vivo con lo que hay cargado. */
import GUIA from './guia_data.json';

const FECHA = f => { const [y, m, d] = f.split('-'); return `${d}/${m}/${y}`; };
const norm = a => String(a || '').toLowerCase().replace(/\.xlsx?$/, '').replace(/^[0-9a-f]{8}-/, '').trim();
const sup = c => c === '' ? '—' : `10<sup>${String(c).replace('-', '–')}</sup>`;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

/* Descripciones «en palabras» (de lo que se ha ido aclarando sobre cada planilla). */
const TXT = {
  '0810_': 'Primer día. <b>Salmonella (ST)</b> y <b>E. coli (EC)</b> puras en medio <b>SF</b>, en cinco concentraciones (10¹ a 10⁹, de 2 en 2 log) con 2 réplicas cada una; blancos de SF y de BPW; y 2 espectros de <b>jugo de pollo</b>. Todo sobre portaobjetos MirrIR, con 32 acumulaciones.',
  '1410': 'Solo <b>Salmonella</b> pura a 10⁵, 10⁷ y 10⁹, medida en <b>dos medios</b> (BPW y SF), 3 réplicas por condición, con 3 blancos de cada medio. MirrIR, 32 acumulaciones. Dos de los blancos están fechados el 08/10 y no el 14/10.',
  '1211': '<b>ST y EC puras en BPW</b> a 10³, 10⁴ y 10⁶ con 4 réplicas, sobre <b>los dos portaobjetos</b> (NORMAL y MirrIR), más 3 blancos de BPW por portaobjetos. Las hojas NORMAL no traen el portaobjetos escrito; se asumió NORMAL.',
  '1711': '<b>ST y EC puras en BPW</b> a 10⁴ y 10⁶ (6 réplicas, ambos portaobjetos); <b>mezclas ST+EC</b> (hojas «STEC») a 10⁴ y 10⁶ en <b>BPW y en SF</b> (2 réplicas); y blancos de BPW (6 por portaobjetos) y de SF (2 por portaobjetos). Es el único día con SF y BPW junto a los dos portaobjetos.',
  '1811': '<b>Primer enjuague de pollo</b> (sin inocular), a 10², 10⁴ y 10⁶, 4 réplicas, ambos portaobjetos, más blancos «BPW C». Aquí la concentración es el <b>recuento de flora total</b> del enjuague tras crecer en BPW; <b>no es Salmonella</b>.',
  '2411': '<b>EC</b> en exponentes pares (10², 10⁴, 10⁶, 10⁸) y <b>ST</b> en impares (10³, 10⁵, 10⁷, 10⁹), más <b>mezclas</b> 10²⁻³ y 10⁴⁻⁵ (3 réplicas), todo en BPW sobre ambos portaobjetos y con 8 blancos por portaobjetos. Hay entre 6 y 11 espectros por condición porque algunas hojas son <b>sub-mediciones</b> (x.1 y x.2).',
  '2511': '<b>ST y EC puras en BPW</b> a 10², 10³, 10⁴ y 10⁶ con <b>10 réplicas</b> cada una, sobre ambos portaobjetos, y 10 blancos por portaobjetos. Es el archivo más grande y el de mejor replicación.',
  '2711_M': '<b>Mezclas ST+EC</b> a 10⁴, 10⁶ y 10⁸ con 6 réplicas, sobre ambos portaobjetos, y 4 blancos de BPW por portaobjetos.',
  '2711_E_N': '<b>Enjuagues sobre portaobjetos NORMAL</b>: enjuague <b>sin inocular</b> (10⁷ y 10⁹ = recuento de flora total, no Salmonella) y enjuague <b>inoculado con ST</b> (10⁶ y 10⁸ = inóculo de Salmonella añadido), 4 réplicas cada uno, más 2 blancos de BPW.',
  '2711_E_M': 'Los <b>mismos enjuagues</b> que 2711_E_N (sin inocular a 10⁷ y 10⁹; inoculado con ST a 10⁶ y 10⁸; 4 réplicas) pero sobre portaobjetos <b>MirrIR</b>. No incluye blancos.'
};
const NOTA = {
  'portaobjetos normal inferido (sin etiqueta)': n => `${n} hojas sin portaobjetos escrito: se asumió NORMAL`,
  'números guardados como texto en el xlsx': n => `${n} hojas con números guardados como texto en el xlsx (el dashboard los convierte)`,
  'sub-medición (x.1, x.2)': n => `${n} hojas son sub-mediciones (x.1, x.2) de una misma condición`,
  'absorbancia >1.2 en 1800-900': n => `${n} espectro${n > 1 ? 's' : ''} con absorbancia máxima > 1,2 (posible pérdida de linealidad)`,
  'banda 1640 < 3x ruido': n => `${n} espectro con la banda de 1640 cm⁻¹ por debajo de 3× el ruido`,
  'medido el 08/10 (no el 14/10); 32 acumulaciones (resto 40)': null,
  'medido el 08/10 (no el 14/10)': n => `${n} blancos fueron medidos el 08/10, no el 14/10`,
  'blanco "BPW C" sin etiqueta de portaobjetos, asumido normal': n => `${n} blancos «BPW C» sin portaobjetos escrito: se asumió NORMAL`
};

function tablaArchivo(a) {
  const g = new Map();
  for (const [tipo, medio, slide, conc, n] of a.filas) {
    const k = [tipo, medio, slide].join('|'); if (!g.has(k)) g.set(k, { tipo, medio, slide, c: [] }); g.get(k).c.push({ conc, n });
  }
  let h = '<table class="gtab"><thead><tr><th>Tipo</th><th>Medio</th><th>Portaobjetos</th><th>Concentración (UFC/mL)</th><th>Réplicas</th><th>Espectros</th></tr></thead><tbody>';
  for (const r of g.values()) {
    const ns = r.c.map(x => x.n), mn = Math.min(...ns), mx = Math.max(...ns), tot = ns.reduce((p, q) => p + q, 0);
    const tip = GUIA.significado[r.tipo] ? ` title="${esc(GUIA.significado[r.tipo])}"` : '';
    h += `<tr class="t-${r.tipo.startsWith('Enjuague') ? 'enj' : r.tipo[0]}"><td${tip}>${esc(r.tipo)}</td><td>${esc(r.medio)}</td><td>${esc(r.slide)}</td><td${tip}>${r.c.map(x => sup(x.conc)).join(' · ')}</td><td>${mn === mx ? mn : mn + '–' + mx}</td><td>${tot}</td></tr>`;
  }
  return h + '</tbody></table>';
}

function matriz() {
  const tipos = [...new Set(GUIA.archivos.flatMap(a => a.filas.map(f => f[0])))];
  let h = '<table class="gtab"><thead><tr><th>Archivo</th><th>Fecha</th>' + tipos.map(t => `<th>${esc(t)}</th>`).join('') + '<th>Total</th></tr></thead><tbody>';
  const tot = Object.fromEntries(tipos.map(t => [t, 0]));
  for (const a of GUIA.archivos) {
    h += `<tr><td><b>${esc(a.archivo)}</b></td><td>${FECHA(a.fecha)}</td>` + tipos.map(t => { const n = a.filas.filter(f => f[0] === t).reduce((p, f) => p + f[4], 0); tot[t] += n; return `<td>${n || ''}</td>`; }).join('') + `<td><b>${a.n}</b></td></tr>`;
  }
  return h + `<tr><td><b>Total</b></td><td></td>` + tipos.map(t => `<td><b>${tot[t]}</b></td>`).join('') + `<td><b>${GUIA.total}</b></td></tr></tbody></table>`;
}

const LEYENDA = `
<details open><summary>Cómo leer los nombres</summary><ul class="gul">
<li><b>Archivo</b>: <code>DDMM</code> = día y mes de 2026 (<code>2411</code> = 24/11). Sufijos: <code>_M</code> mezclas; <code>_E_N</code> / <code>_E_M</code> enjuagues sobre portaobjetos NORMAL / MirrIR.</li>
<li><b>Hoja</b> (= un espectro): <code>ST 10E4 NORMAL 3</code> = Salmonella, concentración 10⁴, portaobjetos NORMAL, réplica 3. <code>BLANCO BPW MIRRIR 1</code> = blanco de BPW. <code>STEC</code> = mezcla; <code>ENJUAGUE CON ST</code> = enjuague inoculado. «BWP» es un error de tipeo de BPW. <code>10E2-3</code> = ambas concentraciones de la mezcla.</li>
<li><b>Portaobjetos</b>: NORMAL o MirrIR. <b>Medio</b>: BPW o SF (jugo = jugo de pollo directo).</li>
<li><b>Qué significa la concentración según el tipo</b> (pasa el cursor por la tabla de cada archivo):<ul>${Object.entries(GUIA.significado).map(([t, s]) => `<li><b>${esc(t)}</b>: ${esc(s)}</li>`).join('')}<li><b>Blanco</b> y <b>Jugo de pollo</b>: sin concentración.</li></ul></li>
<li><b>Instrumento</b>: JASCO FT/IR-4600, ATR PRO ONE; 32 acumulaciones el 08/10 y 14/10, 40 desde el 12/11; ganancia Auto (4) salvo algunos espectros con Auto (8).</li>
</ul></details>
<details open><summary>Reglas de comparación (tus criterios)</summary><ul class="gul">
<li>No mezclar tipos de portaobjetos (MirrIR con NORMAL) ni medios de cultivo (BPW con SF).</li>
<li>Comparar concentraciones solo dentro de ±1 log.</li>
<li>Primero definir patrones dentro de una misma fecha y recién después cruzar fechas.</li>
</ul></details>`;

export function renderGuia(spectra, onlyFile) {
  const box = document.getElementById('guia'); if (!box) return;
  const cnt = new Map(); for (const s of spectra || []) { const k = norm(s.archivo); cnt.set(k, (cnt.get(k) || 0) + 1); }
  const hay = cnt.size > 0;
  let h = `<div class="note">Ayuda memoria de las ${GUIA.archivos.length} planillas (${GUIA.total} espectros). ${hay ? 'La insignia de cada ficha compara lo esperado con lo que tienes cargado.' : 'Aún no hay archivos cargados: carga las planillas para ver la comparación.'}</div>`;
  h += LEYENDA + '<h4 class="gh">Resumen: espectros por archivo y tipo</h4>' + matriz() + '<h4 class="gh">Ficha por archivo</h4><div class="gcards">';
  for (const a of GUIA.archivos) {
    const k = norm(a.archivo), got = cnt.get(k) || 0;
    const badge = !hay ? '' : got === a.n ? `<span class="badge ok">✔ ${got}/${a.n} cargados</span>` : got === 0 ? '<span class="badge warn">no cargado</span>' : `<span class="badge warn">${got}/${a.n} cargados</span>`;
    const fechas = a.fechas.length > 1 ? `${FECHA(a.fecha)} (y 08/10)` : FECHA(a.fecha);
    const avisos = Object.entries(a.notas).filter(([f]) => !f.startsWith('32 acumulaciones') && NOTA[f]).map(([f, n]) => `<li>${esc(NOTA[f](n))}</li>`).join('');
    h += `<div class="gcard" data-f="${esc(a.archivo)}"><div class="ghead"><b>${esc(a.archivo)}</b><span>${fechas}</span><span>${a.n} espectros</span><span>${a.acum.join('/')} acumulaciones</span>${badge}</div>
      <p>${TXT[a.archivo]}</p>${tablaArchivo(a)}${avisos ? `<ul class="gul gwarn">${avisos}</ul>` : ''}
      <div class="row"><button class="mini gonly" data-f="${esc(a.archivo)}" ${hay && got ? '' : 'disabled'} title="Deja marcado solo este archivo en los filtros y vuelve al gráfico">Dejar solo este archivo en el gráfico</button><span class="hint">Hojas de ejemplo: ${a.hojas_ej.map(esc).join(' … ')}</span></div></div>`;
  }
  box.innerHTML = h + '</div>';
  box.querySelectorAll('.gonly').forEach(b => b.addEventListener('click', () => onlyFile && onlyFile(b.dataset.f)));
}
export const GUIA_DATA = GUIA;
