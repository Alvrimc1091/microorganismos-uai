/* Pestaña «Guía de archivos»: ayuda memoria con lo que contiene cada planilla. Datos estáticos (guia_data.json, generado con
   tools/gen_guia.py desde el inventario por espectro) + comparación en vivo con lo que hay cargado. */
import GUIA from './guia_data.json';

const FECHA = f => { const [y, m, d] = f.split('-'); return `${d}/${m}/${y}`; };
/* Nombre de archivo comparable: sin extensión, sin prefijo de subida y sin «_» final (el inventario dice 0810_ y la planilla puede llamarse 0810.xlsx). */
export const norm = a => String(a || '').toLowerCase().replace(/\.xlsx?$/, '').replace(/^[0-9a-f]{8}-/, '').trim().replace(/_+$/, '');
const sup = c => c === '' ? '—' : `10<sup>${String(c).replace('-', '–')}</sup>`;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

/* Descripciones «en palabras» (de lo que se ha ido aclarando sobre cada planilla). */
const TXT = {
  '0810_': 'Primer día. <b>Duplicados de Salmonella (ST) y E. coli (EC)</b> en las concentraciones indicadas (10¹, 10³, 10⁵, 10⁷ y 10⁹), <b>resuspendidos en suero salino (SF)</b>. Además se midieron <b>blancos</b> de suero salino y de agua peptonada (BPW) y 2 espectros de «<b>jugo de pollo</b>». 32 acumulaciones.',
  '1410': 'Solo <b>Salmonella</b> pura a 10⁵, 10⁷ y 10⁹, medida en <b>dos medios</b> (BPW y SF), 3 réplicas por condición, con 3 blancos de cada medio. MirrIR, 32 acumulaciones. Dos de los blancos están fechados el 08/10 y no el 14/10.',
  '1211': '<b>ST y EC puras en BPW</b> a 10³, 10⁴ y 10⁶ con 4 réplicas, sobre <b>los dos portaobjetos</b> (NORMAL y MirrIR), más 3 blancos de BPW por portaobjetos. Las hojas NORMAL no traen el portaobjetos escrito; se asumió NORMAL.',
  '1711': '<b>ST y EC puras en BPW</b> a 10⁴ y 10⁶ (6 réplicas, ambos portaobjetos); <b>mezclas ST+EC</b> (hojas «STEC») a 10⁴ y 10⁶ en <b>BPW y en SF</b> (2 réplicas); y blancos de BPW (6 por portaobjetos) y de SF (2 por portaobjetos). Es el único día con SF y BPW junto a los dos portaobjetos.',
  '1811': '<b>Primer enjuague de pollo</b> (sin inocular), a 10², 10⁴ y 10⁶, 4 réplicas, ambos portaobjetos, más blancos «BPW C». Aquí la concentración es el <b>recuento de flora total</b> del enjuague tras crecer en BPW; <b>no es Salmonella</b>.',
  '2411': '<b>EC</b> en exponentes pares (10², 10⁴, 10⁶, 10⁸) y <b>ST</b> en impares (10³, 10⁵, 10⁷, 10⁹), más <b>mezclas</b> 10²⁻³ y 10⁴⁻⁵ (3 réplicas), todo en BPW sobre ambos portaobjetos y con 8 blancos por portaobjetos. Hay entre 6 y 11 espectros por condición porque algunas hojas son <b>sub-mediciones</b> (x.1 y x.2).',
  '2511': '<b>ST y EC puras en BPW</b> a 10², 10³, 10⁴ y 10⁶ con <b>10 réplicas</b> cada una, sobre ambos portaobjetos, y 10 blancos por portaobjetos. Es el archivo más grande y el de mejor replicación.',
  '2711_M': '<b>Mezclas ST+EC</b> a 10⁴, 10⁶ y 10⁸ con 6 réplicas, sobre ambos portaobjetos, y 4 blancos de BPW por portaobjetos.',
  '2711_E_N': '<b>Enjuagues sobre portaobjetos NORMAL</b>: enjuague <b>sin inocular</b> (10⁷ y 10⁹ = recuento de flora total, no Salmonella) y enjuague <b>inoculado con ST</b> (10⁶ y 10⁸ = inóculo de Salmonella añadido), 4 réplicas cada uno, más 2 blancos de BPW.',
  'uc christus_1512': '<b>Sesión de UC CHRISTUS</b>, con un <b>protocolo distinto del resto del proyecto</b>: la muestra se trata con <b>etanol y agua</b>. Tres condiciones con 3 réplicas sobre cada portaobjetos: <b>ST tratada</b>, su <b>blanco de BPW tratado</b> y el <b>portaobjetos vacío</b> (PO) como control del sustrato. La <b>concentración es desconocida</b> (el usuario supone &gt; 10⁹ UFC/mL) y las hojas no escriben el medio: se asignó BPW porque su blanco es BPW tratado. 32 acumulaciones. <b>No comparar con las demás fechas</b>: son preparaciones distintas.',
  '1512': '<b>ST y EC en BPW</b> a 10⁶ y 10⁷, 4 réplicas, sobre ambos portaobjetos, más 4 blancos de BPW por portaobjetos. Cada espectro está guardado <b>dos veces</b>: en versión <b>ORIGINAL</b> y <b>CORREGIDA</b>. Por eso las 80 hojas son 40 mediciones: el filtro <code>version</code> arranca con <b>solo ORIGINAL</b> marcado, para no duplicar cada punto del gráfico. 32 acumulaciones.',
  '2711_E_M': 'Los <b>mismos enjuagues</b> que 2711_E_N (sin inocular a 10⁷ y 10⁹; inoculado con ST a 10⁶ y 10⁸; 4 réplicas) pero sobre portaobjetos <b>MirrIR</b>. No incluye blancos.',
  '1612': '<b>Enjuagues de pollo</b> en tres variantes sobre ambos portaobjetos, 4 lecturas cada una: <b>sin inocular</b> (10⁴, 10⁶, 10⁸ = recuento de flora natural total), <b>inoculado con E. coli</b> (10⁵, 10⁷, 10⁹) e <b>inoculado con Salmonella</b> (10⁷, 10⁹, 10¹¹); en las dos inoculadas el número es el <b>inóculo añadido</b>, no el recuento total. Más 4 blancos de BPW por portaobjetos. 32 acumulaciones. <b>Dos avisos importantes</b>: las 4 hojas numeradas son <b>lecturas del mismo depósito</b>, no preparaciones independientes; y cada clase se midió <b>en un bloque seguido</b>, así que clase, hora y posición en el bloque van juntas. El filtro <code>posicion_bloque</code> deja ver el efecto: colorea por él y los grupos aparecen, colorea por <code>tipo</code> y no.',
  '2212': '<b>Lavados de carcasa de pollo</b>, tres muestras: <b>PLUMAS</b> = carcasa con plumas, <b>EVISCERADA</b> = carcasa eviscerada y <b>FRIA</b> = carcasa fría. Cada una se midió <b>sin filtrar y filtrada</b>, 3 mediciones por condición, más 2 blancos de BPW. Todo sobre MirrIR, 32 acumulaciones. <b>Dos avisos</b>: <code>EVISCERADA 1</code> es <b>anómala</b> (absorbancia máxima 1,30; las otras dos, 0,30 y 0,32), aunque es del mismo depósito y se midió en MirrIR por la cara recubierta; y cada condición se midió <b>en un bloque seguido</b>, entre las 13:44 y las 14:16, así que muestra, filtrado y hora van juntos. Los filtros <code>muestra</code> y <code>filtrado</code> separan las condiciones.'
};
const NOTA = {
  'portaobjetos normal inferido (sin etiqueta)': n => `${n} hojas sin portaobjetos escrito: se asumió NORMAL`,
  'números guardados como texto en el xlsx': n => `${n} hojas con números guardados como texto en el xlsx (el dashboard los convierte)`,
  'sub-medición (x.1, x.2)': n => `${n} hojas son sub-mediciones (x.1, x.2) de una misma condición`,
  'absorbancia >1.2 en 1800-900': n => `${n} espectro${n > 1 ? 's' : ''} con absorbancia máxima > 1,2 (posible pérdida de linealidad)`,
  'banda 1640 < 3x ruido': n => `${n} espectro con la banda de 1640 cm⁻¹ por debajo de 3× el ruido`,
  'medido el 08/10 (no el 14/10); 32 acumulaciones (resto 40)': null,
  'medido el 08/10 (no el 14/10)': n => `${n} blancos fueron medidos el 08/10, no el 14/10`,
  'blanco "BPW C" sin etiqueta de portaobjetos, asumido normal': n => `${n} blancos «BPW C» sin portaobjetos escrito: se asumió NORMAL`,
  'protocolo distinto del resto del proyecto, no comparar con las otras fechas': n => `protocolo propio (etanol y agua): no comparar estos ${n} espectros con las otras fechas`,
  'medio no escrito en la hoja, asignado BPW como supuesto': n => `${n} hojas sin medio escrito: se asignó BPW como supuesto (el blanco de la sesión es BPW tratado)`,
  'portaobjetos vacío, sin depósito: control del sustrato, no pasó por el tratamiento': n => `${n} espectros son el portaobjetos vacío: control del sustrato, no pasó por el tratamiento`,
  'cada espectro está dos veces, en versión ORIGINAL y CORREGIDA': n => `${n} hojas = ${n / 2} mediciones: cada una está en versión ORIGINAL y CORREGIDA (el filtro «version» deja solo ORIGINAL)`,
  'portaobjetos no escrito en la hoja: MIRRIR según el laboratorio': n => `${n} hojas sin portaobjetos escrito: es MirrIR según el laboratorio`,
  'líquido del lavado no informado: medio BPW asignado como supuesto, porque el blanco de la sesión es BPW': n => `${n} hojas sin el líquido del lavado informado: se asignó BPW como supuesto (el blanco de la sesión es BPW)`,
  'las 3 mediciones son del mismo depósito: cuentan como una sola preparación': () => 'las 3 mediciones de cada condición son del mismo depósito: cuentan como una sola preparación',
  'sin recuento de Salmonella: es una medición preliminar': () => 'sin recuento de Salmonella: es una medición preliminar',
  'sesión UC CHRISTUS: muestra tratada con etanol y agua': null,
  'planilla del 15-12-2026': null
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

/* Los seis tipos de lavado de 2212 van juntos en el resumen y en la leyenda (con seis columnas la tabla no cabe); la ficha los detalla. */
const corto = t => t.startsWith('Lavado carcasa') ? 'Lavado carcasa' : t;
function matriz() {
  const tipos = [...new Set(GUIA.archivos.flatMap(a => a.filas.map(f => corto(f[0]))))];
  let h = '<table class="gtab"><thead><tr><th>Archivo</th><th>Fecha</th>' + tipos.map(t => `<th>${esc(t)}</th>`).join('') + '<th>Total</th></tr></thead><tbody>';
  const tot = Object.fromEntries(tipos.map(t => [t, 0]));
  for (const a of GUIA.archivos) {
    h += `<tr><td><b>${esc(a.archivo)}</b></td><td>${FECHA(a.fecha)}</td>` + tipos.map(t => { const n = a.filas.filter(f => corto(f[0]) === t).reduce((p, f) => p + f[4], 0); tot[t] += n; return `<td>${n || ''}</td>`; }).join('') + `<td><b>${a.n}</b></td></tr>`;
  }
  return h + `<tr><td><b>Total</b></td><td></td>` + tipos.map(t => `<td><b>${tot[t]}</b></td>`).join('') + `<td><b>${GUIA.total}</b></td></tr></tbody></table>`;
}

const LEYENDA = `
<details open><summary>Cómo leer los nombres</summary><ul class="gul">
<li><b>Archivo</b>: <code>DDMM</code> = día y mes de 2026 (<code>2411</code> = 24/11). Sufijos: <code>_M</code> mezclas; <code>_E_N</code> / <code>_E_M</code> enjuagues sobre portaobjetos NORMAL / MirrIR.</li>
<li><b>Hoja</b> (= un espectro): <code>ST 10E4 NORMAL 3</code> = Salmonella, concentración 10⁴, portaobjetos NORMAL, réplica 3. <code>BLANCO BPW MIRRIR 1</code> = blanco de BPW. <code>STEC</code> = mezcla; <code>ENJUAGUE CON ST</code> = enjuague inoculado. «BWP» es un error de tipeo de BPW. <code>10E2-3</code> = ambas concentraciones de la mezcla.</li>
<li><b>Portaobjetos</b>: NORMAL o MirrIR. <b>Medio</b>: BPW o SF (jugo = jugo de pollo directo).</li>
<li><b>Planillas del 15/12</b>: <code>PO MIRRIR 1</code> = <b>portaobjetos vacío</b> (control del sustrato, sin depósito), solo en la sesión de UC CHRISTUS. En <code>1512</code> el sufijo <code>ORIGINAL</code> / <code>CORREGIDO</code> es la <b>versión</b> del mismo espectro, no una réplica distinta (ocho hojas escriben «ORIGINA;», es un error de tipeo de la planilla).</li>
<li><b>Planilla del 16/12</b>: <code>EN ST 10E9 MIRRIR 2</code> = enjuague inoculado con Salmonella, inóculo 10⁹, MirrIR, <b>lectura</b> 2 del mismo depósito. <code>ENJUAGUE</code> sin prefijo = sin inocular. La columna <code>posicion_bloque</code> (1, 2 o 3) dice si esa medición fue la primera, la segunda o la tercera dentro del bloque de su clase; las de <b>posición 3</b> salieron al nivel del blanco de BPW y están dominadas por la película de medio.</li>
<li><b>Planilla del 22/12</b>: <code>EVISCERADA FILTRADO 2</code> = lavado de carcasa eviscerada, filtrado, <b>medición</b> 2. Sin la palabra <code>FILTRADO</code> = sin filtrar. La hoja no escribe portaobjetos ni concentración.</li>
<li><b>Qué significa la concentración según el tipo</b> (pasa el cursor por la tabla de cada archivo):<ul>${[...new Map(Object.entries(GUIA.significado).map(([t, s]) => [corto(t), s]))].map(([t, s]) => `<li><b>${esc(t)}</b>: ${esc(s)}</li>`).join('')}<li><b>Blanco</b> y <b>Jugo de pollo</b>: sin concentración.</li></ul></li>
<li><b>Instrumento</b>: JASCO FT/IR-4600, ATR PRO ONE; 32 acumulaciones el 08/10 y 14/10, 40 desde el 12/11; ganancia Auto (4) salvo algunos espectros con Auto (8).</li>
</ul></details>
<details open><summary>Reglas de comparación (tus criterios)</summary><ul class="gul">
<li>No mezclar tipos de portaobjetos (MirrIR con NORMAL) ni medios de cultivo (BPW con SF).</li>
<li>Comparar concentraciones solo dentro de ±1 log.</li>
<li>Primero definir patrones dentro de una misma fecha y recién después cruzar fechas.</li>
<li>No mezclar protocolos: la sesión de <b>UC CHRISTUS</b> (etanol y agua) no se compara con las demás fechas. El filtro <code>tratamiento</code> las separa.</li>
<li>La regla de ±1 log <b>no se puede aplicar entre un enjuague sin inocular y uno inoculado</b>: en el primero el número es flora total y en el segundo es el inóculo añadido. Son cantidades distintas.</li>
<li>En <code>1612</code>, antes de leer cualquier agrupamiento, mira <code>posicion_bloque</code>: ahí los grupos siguen al orden de medición y no a la clase.</li>
</ul></details>`;

export function renderGuia(spectra, onlyFile) {
  const box = document.getElementById('guia'); if (!box) return;
  const cnt = new Map(); for (const s of spectra || []) { const k = norm(s.archivo); cnt.set(k, (cnt.get(k) || 0) + 1); }
  const hay = cnt.size > 0;
  let h = `<div class="note">Ayuda memoria de las ${GUIA.archivos.length} planillas (${GUIA.total} espectros). ${hay ? 'La insignia de cada ficha compara lo esperado con lo que tienes cargado. Los metadatos de estas fichas (medio, portaobjetos, concentración…) se aplican automáticamente a los espectros que coinciden.' : 'Aún no hay archivos cargados: carga las planillas para ver la comparación.'}</div>`;
  h += LEYENDA + '<h4 class="gh">Resumen: espectros por archivo y tipo</h4>' + matriz() + '<h4 class="gh">Ficha por archivo</h4><div class="gcards">';
  for (const a of GUIA.archivos) {
    const k = norm(a.archivo), got = cnt.get(k) || 0;
    const badge = !hay ? '' : got === a.n ? `<span class="badge ok">✔ ${got}/${a.n} cargados</span>` : got === 0 ? '<span class="badge warn">no cargado</span>' : `<span class="badge warn">${got}/${a.n} cargados</span>`;
    const fechas = a.fechas.length > 1 ? `${FECHA(a.fecha)} (y 08/10)` : FECHA(a.fecha);
    const avisos = Object.entries(a.notas).filter(([f]) => !f.startsWith('32 acumulaciones') && NOTA[f]).map(([f, n]) => `<li>${esc(NOTA[f](n))}</li>`).join('');
    h += `<div class="gcard" data-f="${esc(a.archivo)}"><div class="ghead"><b>${esc(a.archivo)}</b><span>${fechas}</span><span>${a.n} espectros</span><span>${a.acum.join('/')} acumulaciones</span>${(a.tratamiento || []).filter(t => t && t !== 'sin tratamiento').map(t => `<span class="badge warn meta" title="Protocolo distinto: no comparar con las otras fechas">${esc(t)}</span>`).join('')}${(a.versiones || []).length ? `<span class="badge warn meta" title="Cada espectro está dos veces; por defecto solo se muestra ORIGINAL">2 versiones: ${a.versiones.map(esc).join(' / ')}</span>` : ''}${badge}</div>
      <p>${TXT[a.archivo]}</p>${tablaArchivo(a)}${avisos ? `<ul class="gul gwarn">${avisos}</ul>` : ''}
      <div class="row"><button class="mini gonly" data-f="${esc(a.archivo)}" ${hay && got ? '' : 'disabled'} title="Deja marcado solo este archivo en los filtros y vuelve al gráfico">Dejar solo este archivo en el gráfico</button><span class="hint">Hojas de ejemplo: ${a.hojas_ej.map(esc).join(' … ')}</span></div></div>`;
  }
  h += '</div>';
  const conocidos = new Set(GUIA.archivos.map(a => norm(a.archivo)));
  const extra = new Map();
  for (const sp of spectra || []) { const k = norm(sp.archivo); if (conocidos.has(k)) continue; const e = extra.get(k) || { n: 0, f: new Set(), t: new Map() }; e.n++; e.f.add(sp.fecha); e.t.set(sp.tipo, (e.t.get(sp.tipo) || 0) + 1); extra.set(k, e); }
  if (extra.size) {
    h += '<h4 class="gh">Archivos cargados que no están en la guía</h4><div class="note">Estos archivos no tienen ficha ni metadatos del inventario: su medio, portaobjetos y concentración salen solo del nombre de cada hoja.</div><table class="gtab"><thead><tr><th>Archivo</th><th>Fecha(s)</th><th>Espectros</th><th>Tipos según el nombre de la hoja</th></tr></thead><tbody>';
    for (const [k, e] of extra) h += `<tr><td><b>${esc(k)}</b></td><td>${[...e.f].filter(Boolean).sort().map(f => /^\d{4}-/.test(f) ? FECHA(f) : esc(f)).join(', ')}</td><td>${e.n}</td><td>${[...e.t].map(([t, n]) => `${esc(t)} (${n})`).join(', ')}</td></tr>`;
    h += '</tbody></table>';
  }
  box.innerHTML = h;
  box.querySelectorAll('.gonly').forEach(b => b.addEventListener('click', () => onlyFile && onlyFile(b.dataset.f)));
}
export const GUIA_DATA = GUIA;
