import { parseSheetRows, parseName, jascoDate, toCommonAxis, preprocessBlocks, vaporFit, parseRanges, pca, TSNE, runUMAP, silhouette, autoParams, evaluateOutliers, rawQuality, spectrumQuality } from './core.js';
import { renderGuia, norm as normArch } from './guia.js';
import INV from './inventario_csv.json';

const $ = id => document.getElementById(id);
const Plotly = window.Plotly, XLSX = window.XLSX;
const state = {
  spectra: [], cols: [], numeric: new Set(), filters: {}, excluded: new Set(), pick: [], fcb: {}, runSig: null, result: null, running: false, stop: false,
  blocks: [], base: null, vapor: null, groupCols: new Set(['archivo', 'tipo', 'concentracion', 'portaobjetos', 'medio']), lastOut: null,
};
const BASE_COLS = ['archivo', 'fecha', 'tipo', 'concentracion', 'portaobjetos', 'medio', 'replica', 'version'];
const FORCE_CAT = new Set(['replica', 'concentracion', 'conc_log10_nominal']);
const ALIAS = { conc_log10_nominal: 'concentracion', conc: 'concentracion', slide: 'portaobjetos', fecha_medicion: 'fecha' };
const OKABE = ['#0072B2', '#D55E00', '#009E73', '#CC79A7', '#E69F00', '#56B4E9', '#A68A00', '#555555'];
const EXTRA = ['#8c564b', '#7f7f7f', '#17becf', '#bcbd22', '#aec7e8', '#ffbb78', '#98df8a', '#c5b0d5', '#9467bd', '#e377c2', '#2ca02c', '#d62728'];
const SYMBOLS = ['circle', 'square', 'diamond', 'triangle-up', 'x', 'cross', 'star', 'hexagon', 'triangle-down', 'pentagon'];
const VIRIDIS = ['#440154', '#472d7b', '#3b528b', '#2c728e', '#21918c', '#28ae80', '#5ec962', '#addc30', '#fde725'];

function log(msg, warn) {
  const d = document.createElement('div'); if (warn) d.className = 'w'; d.textContent = msg;
  $('log').appendChild(d); $('log').scrollTop = 1e9;
}
function status(t) { $('stTxt').textContent = t; }
const tick = () => new Promise(r => setTimeout(r, 0));

/* Los botones Calcular/Detener existen dos veces (panel 5 y barra sobre el gráfico): se mantienen sincronizados. */
function setRun(runDis, stopDis = true) {
  $('runBtn').disabled = $('runBtn2').disabled = runDis;
  $('stopBtn').disabled = $('stopBtn2').disabled = stopDis;
}

/* ---------- guía de archivos (ayuda memoria) ---------- */

function guiaOnly(arch) {
  if (!state.filters.archivo) return;
  for (const [w] of uniqueVals('archivo')) setFilter('archivo', w, normArch(w) === normArch(arch), true);
  onSelChange(); document.querySelector('.tab[data-p=p1]').click();
}
function guiaRefresh() { renderGuia(state.spectra, guiaOnly); }

/* ---------- carga de archivos ---------- */
async function loadFiles(fileList) {
  const files = [...fileList].filter(f => /\.xlsx?$/i.test(f.name));
  if (!files.length) { log('No hay archivos .xlsx en la selección.', true); return; }
  setRun(true);
  for (const f of files) {
    const stem = f.name.replace(/^[0-9a-f]{8}-/i, '').replace(/\.xlsx?$/i, '');
    status(`Leyendo ${f.name}…`); await tick();
    try {
      const buf = await f.arrayBuffer();
      const wb = XLSX.read(buf, { type: 'array' });
      let ok = 0, skipped = 0;
      for (const name of wb.SheetNames) {
        const rows = XLSX.utils.sheet_to_json(wb.Sheets[name], { header: 1, raw: true, defval: '' });
        const s = parseSheetRows(rows);
        if (!s) { skipped++; continue; }
        const meta = parseName(name);
        state.spectra.push({ archivo: stem, hoja: name, fecha: jascoDate(s.header), ...meta, acumulaciones: s.footer.Accumulation || '', x: s.x, y: s.y, __i: state.spectra.length, _res: s.footer.Resolution || '' });
        ok++;
      }
      log(`${f.name}: ${ok} espectros` + (skipped ? ` (${skipped} hojas sin datos omitidas)` : ''));
    } catch (e) { log(`${f.name}: error al leer (${e.message})`, true); }
    await tick();
  }
  afterDataChange();
}

function afterDataChange() {
  applyInventory();
  state.cols = [...BASE_COLS, 'acumulaciones'];
  for (const s of state.spectra) for (const k of Object.keys(s)) if (!['x', 'y', 'hoja'].includes(k) && !k.startsWith('_') && !state.cols.includes(k)) state.cols.push(k);
  detectNumeric();
  addQualityCols();
  fillSelectors(); buildFilters(); buildGroupCols(); state.base = null; refreshAdvice(); refreshAuto();
  guiaRefresh();
  const n = state.spectra.length;
  setRun(n < 1); $('oPrevBtn').disabled = n < 5;
  status(n ? `${n} espectros cargados.` : 'Sin datos.');
  const ax = new Set(state.spectra.map(s => s.x.length + ':' + s.x[0].toFixed(2)));
  if (ax.size > 1) log('Aviso: los espectros no comparten el mismo eje; se interpolarán al del primero.', true);
  if (n) updateTable();
  saveDataSoon();
}

/* columnas numéricas de calidad (calculadas del espectro crudo; no pisan columnas del CSV) */
const QCOLS = ['Q_Amax', 'Q_ruido', 'Q_SNR_amida1'];
function addQualityCols() {
  if (!state.spectra.length) return;
  for (const s of state.spectra) {
    const q = spectrumQuality(s.x, s.y);
    s.Q_Amax = q.amax; s.Q_ruido = q.noise; s.Q_SNR_amida1 = q.snr;
  }
  for (const c of QCOLS) { if (!state.cols.includes(c)) state.cols.push(c); state.numeric.add(c); }
}

function detectNumeric() {
  state.numeric = new Set();
  for (const c of state.cols) {
    if (FORCE_CAT.has(c) || c === 'archivo' || c === 'fecha') continue;
    const vals = state.spectra.map(s => s[c]).filter(v => v !== '' && v !== undefined && v !== null);
    if (vals.length < 3) continue;
    if (vals.filter(v => typeof v === 'number' || (/^-?\d+(\.\d+)?$/.test(String(v)))).length / vals.length >= 0.9) {
      state.numeric.add(c);
      state.spectra.forEach(s => { if (s[c] !== '' && s[c] !== undefined) s[c] = Number(s[c]); });
    }
  }
}

/* ---------- metadatos CSV ---------- */
function parseCSV(text) {
  const first = text.split(/\r?\n/)[0] || '';
  const sep = (first.match(/;/g) || []).length > (first.match(/,/g) || []).length ? ';' : ',';
  const rows = []; let row = [], cur = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += ch; }
    else if (ch === '"') q = true;
    else if (ch === sep) { row.push(cur); cur = ''; }
    else if (ch === '\n') { row.push(cur); rows.push(row); row = []; cur = ''; }
    else if (ch !== '\r') cur += ch;
  }
  if (cur || row.length) { row.push(cur); rows.push(row); }
  return rows.filter(r => r.length > 1 || (r[0] || '').trim());
}
const keyOf = (a, h) => normArch(a) + '|' + String(h).toLowerCase().replace(/\s+/g, ' ').trim();

/* Une las filas de un CSV de metadatos (archivo + hoja + columnas) a los espectros `pool`; marca `_meta` (quién los puso). */
function mergeMeta(rows, pool, tag) {
  const head = rows[0].map(h => h.trim());
  const ia = head.findIndex(h => h.toLowerCase() === 'archivo'), ih = head.findIndex(h => h.toLowerCase() === 'hoja');
  if (ia < 0 || ih < 0) return -1;
  const idx = new Map(pool.map(s => [keyOf(s.archivo, s.hoja), s]));
  let matched = 0;
  for (const r of rows.slice(1)) {
    const s = idx.get(keyOf(r[ia], r[ih])); if (!s) continue; matched++; s._meta = tag;
    head.forEach((h, j) => {
      if (j === ia || j === ih || !h) return;
      const name = ALIAS[h.toLowerCase()] || h;
      s[name] = (r[j] ?? '').trim();
    });
  }
  return matched;
}
async function loadMeta(file) {
  const rows = parseCSV(await file.text());
  if (rows.length < 2) { log('CSV vacío.', true); return; }
  const matched = mergeMeta(rows, state.spectra, 'csv');
  if (matched < 0) { log('El CSV necesita las columnas "archivo" y "hoja".', true); return; }
  log(`Metadatos: ${matched} de ${state.spectra.length} espectros emparejados (${rows.length - 1} filas en el CSV).`, matched < state.spectra.length);
  afterDataChange();
}
/* Inventario incorporado en el dashboard (el mismo CSV de inventario_datos/): se aplica solo a los espectros que aún no tienen
   metadatos de ningún CSV, de modo que medio, portaobjetos, concentración, etc. coincidan con la «Guía de archivos» sin tener que
   cargar el CSV a mano. Un CSV cargado por el usuario siempre tiene prioridad (marca _meta = 'csv'). */
let invRows = null;
function applyInventory() {
  const pend = state.spectra.filter(s => !s._meta && !('concentracion_significado' in s) && !('grupo_enjuague' in s) && !('A_max_1800_900' in s));
  if (!pend.length) return;
  if (!invRows) invRows = parseCSV(INV.csv);
  const n = mergeMeta(invRows, pend, 'inv');
  if (n > 0) log(`Metadatos del inventario incorporado: ${n} de ${state.spectra.length} espectros (medio, portaobjetos, concentración, etc.). Si cargas tu propio CSV, este lo reemplaza.`);
}

/* ---------- selectores y filtros ---------- */
function fillSelectors() {
  const opts = (none) => (none ? '<option value="">(ninguno)</option>' : '') + state.cols.map(c => `<option value="${c}">${c}${state.numeric.has(c) ? ' (num.)' : ''}</option>`).join('');
  const keep = {}; for (const id of ['colorBy', 'color2', 'symBy']) keep[id] = $(id).value;
  $('colorBy').innerHTML = opts(false); $('color2').innerHTML = opts(true); $('symBy').innerHTML = opts(true);
  $('colorBy').value = state.cols.includes(keep.colorBy) ? keep.colorBy : 'tipo';
  $('color2').value = keep.color2 || ''; $('symBy').value = keep.symBy || '';
}
function uniqueVals(col) {
  const set = new Map(); for (const s of state.spectra) { const v = s[col] === undefined ? '' : String(s[col]); set.set(v, (set.get(v) || 0) + 1); }
  return [...set.entries()].sort((a, b) => sortKey(a[0]).localeCompare(sortKey(b[0]), undefined, { numeric: true }));
}
function sortKey(v) { const m = String(v).match(/^\d+(\.\d+)?/); return m ? m[0].padStart(8, '0') + v : String(v); }
/* `posicion_bloque` (1, 2 o 3) sólo existe en la planilla 1612: es el lugar que ocupó cada medición dentro del
   bloque seguido de su clase. Se filtra porque ahí los espectros se agrupan por esa variable y no por la clase
   (silueta +0,48 contra -0,03); el resto de los archivos la dejan vacía.
   `muestra` y `filtrado` sólo existen en 2212 (lavados de carcasa); vacías en sus blancos y en el resto. */
const FILTER_COLS = ['tipo', 'portaobjetos', 'medio', 'tratamiento', 'concentracion', 'version', 'archivo', 'fecha', 'grupo_enjuague', 'posicion_bloque', 'muestra', 'filtrado'];
/* Valores que arrancan DESMARCADOS. 1512 trae cada espectro dos veces (ORIGINAL y CORREGIDO): si entran ambos,
   cada punto del gráfico aparece duplicado y el PCA se calcula sobre pares casi idénticos. Por defecto se deja
   ORIGINAL; marcar CORREGIDO a mano es un clic, y el aviso de la Guía lo explica. */
const FILTER_OFF = { version: v => v === 'CORREGIDO' };
function buildFilters() {
  const box = $('filters'); box.innerHTML = ''; state.filters = {}; state.fcb = {};
  for (const col of FILTER_COLS) {
    if (!state.cols.includes(col)) continue;
    const vals = uniqueVals(col);
    if (vals.length < 2 && col !== 'tipo') continue;
    const off = FILTER_OFF[col];
    state.filters[col] = new Set(vals.map(v => v[0]).filter(v => !(off && off(v)))); state.fcb[col] = {};
    const d = document.createElement('details'); if (col === 'tipo' || col === 'concentracion') d.open = true;
    d.innerHTML = `<summary>${col} (${vals.length})</summary><div class="ftools"><button class="mini" data-a="all">Todos</button><button class="mini" data-a="none">Ninguno</button><button class="mini" data-a="inv">Invertir</button></div><div class="chk"></div>`;
    d.querySelector('.ftools').addEventListener('click', e => {
      const a = e.target.dataset && e.target.dataset.a; if (!a) return;
      for (const [v] of vals) setFilter(col, v, a === 'all' ? true : a === 'none' ? false : !state.filters[col].has(v), true);
      onSelChange();
    });
    const c = d.querySelector('.chk');
    for (const [v, n] of vals) {
      const l = document.createElement('label'); l.innerHTML = `<input type="checkbox" ${state.filters[col].has(v) ? 'checked' : ''}><span>${v === '' ? '(vacío)' : v} <small style="color:var(--mute)">${n}</small><a class="solo" title="Dejar solo este valor">solo</a></span>`;
      const inp = l.querySelector('input'); state.fcb[col][v] = inp;
      inp.addEventListener('change', e => { setFilter(col, v, e.target.checked, true); onSelChange(); });
      l.querySelector('.solo').addEventListener('click', e => { e.preventDefault(); e.stopPropagation(); for (const [w] of vals) setFilter(col, w, w === v, true); onSelChange(); });
      c.appendChild(l);
    }
    box.appendChild(d);
  }
  syncBlank(); onSelChange(true);
}
function setFilter(col, v, on, silent) {
  const set = state.filters[col]; if (!set) return;
  on ? set.add(v) : set.delete(v);
  if (state.fcb[col] && state.fcb[col][v]) state.fcb[col][v].checked = on;
  if (col === 'tipo' && v === 'Blanco') syncBlank();
}
function syncBlank() {
  const has = state.filters.tipo && state.fcb.tipo && state.fcb.tipo['Blanco'];
  $('qBlank').disabled = !has; $('qBlank').checked = has ? state.filters.tipo.has('Blanco') : false;
}
/* límites de absorbancia (A máx = Q_Amax): descarta A < mínimo y A > máximo (los blancos pueden quedar exentos) */
function aMinValue() { const v = parseFloat($('aMin').value); return isFinite(v) && v > 0 ? v : 0; }
function aMaxValue() { const v = parseFloat($('aMax').value); return isFinite(v) && v > 0 ? v : 0; }     // 0 = sin tope
function passAmin(s, lo, hi) {
  if (!(lo > 0) && !(hi > 0)) return true;
  if ($('aMinBl').checked && s.tipo === 'Blanco') return true;
  const a = s.Q_Amax; if (!isFinite(a)) return true;       // sin dato (NaN) no se descarta
  if (lo > 0 && a < lo) return false;
  if (hi > 0 && a > hi) return false;
  return true;
}
function passFilters(s) { return !state.excluded.has(s.__i) && Object.entries(state.filters).every(([c, set]) => set.has(s[c] === undefined ? '' : String(s[c]))); }
function selected() {
  const lo = aMinValue(), hi = aMaxValue();
  return state.spectra.filter(s => passFilters(s) && passAmin(s, lo, hi));
}
const AH = { max: 1.2, w: 0.02 };
const aLimTxt = () => { const lo = aMinValue(), hi = aMaxValue(); return lo && hi ? `${lo} ≤ A máx ≤ ${hi}` : lo ? `A máx ≥ ${lo}` : `A máx ≤ ${hi}`; };
function renderAmin() {
  const lo = aMinValue(), hi = aMaxValue(); const info = $('aMinInfo'), div = $('aHist'), on = lo > 0 || hi > 0;
  if (!state.spectra.length) { info.textContent = on ? `Límites ${aLimTxt()} (sin datos cargados).` : 'Sin límites de absorbancia.'; if (div.data) Plotly.purge('aHist'); return; }
  const pool = state.spectra.filter(passFilters); const nb = Math.round(AH.max / AH.w); const cnt = new Array(nb).fill(0);
  for (const s of pool) { const a = s.Q_Amax; if (!isFinite(a)) continue; cnt[Math.max(0, Math.min(nb - 1, Math.floor(a / AH.w)))]++; }
  if (on) {
    const drop = pool.filter(s => !passAmin(s, lo, hi)); const by = {}; for (const s of drop) by[s.tipo ?? ''] = (by[s.tipo ?? ''] || 0) + 1;
    const txt = Object.entries(by).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k || '(sin tipo)'} ${v}`).join(', ');
    const nLo = lo ? drop.filter(s => s.Q_Amax < lo).length : 0, nHi = hi ? drop.filter(s => s.Q_Amax > hi).length : 0;
    const det = lo && hi ? `${nLo} bajo el mínimo, ${nHi} sobre el máximo; ` : '';
    info.textContent = `Con ${aLimTxt()}: se descartan ${drop.length} de ${pool.length} espectros${drop.length ? ' (' + det + txt + ')' : ''}.${lo && hi && lo > hi ? ' El mínimo es mayor que el máximo: no queda ningún espectro.' : ''}`;
  } else info.textContent = `Sin límites de absorbancia. A máx de los ${pool.length} espectros que pasan los demás filtros: mediana ${(() => { const v = pool.map(s => s.Q_Amax).filter(isFinite).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)].toFixed(3) : '–'; })()}.`;
  const xs = cnt.map((_, i) => +(i * AH.w + AH.w / 2).toFixed(4));
  const colors = xs.map(x => ((lo && x + AH.w / 2 <= lo + 1e-9) || (hi && x - AH.w / 2 >= hi - 1e-9)) ? '#c9ccd1' : '#1f6feb');
  const line = v => ({ type: 'line', x0: v, x1: v, yref: 'paper', y0: 0, y1: 1, line: { color: '#c0392b', width: 1.5 } });
  const lay = { height: 96, margin: { l: 28, r: 6, t: 4, b: 24 }, bargap: 0.05, showlegend: false, xaxis: { title: { text: 'A máx (1800–900 cm⁻¹)', font: { size: 10 }, standoff: 2 }, range: [0, AH.max], tickfont: { size: 9 } }, yaxis: { tickfont: { size: 9 }, automargin: true },
    shapes: [lo ? line(lo) : null, hi ? line(hi) : null].filter(Boolean), paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)' };
  Plotly.react('aHist', [{ type: 'bar', x: xs, y: cnt, width: AH.w * 0.95, marker: { color: colors }, hovertemplate: 'A máx %{x:.2f}: %{y} espectros<extra></extra>' }], lay, { displayModeBar: false, responsive: true });
  if (!div.__bound) {
    div.__bound = true;
    div.on('plotly_click', ev => {
      const p = ev.points && ev.points[0]; if (!p) return;
      if ($('aClick').value === 'max') $('aMax').value = Math.round((p.x + AH.w / 2) * 100) / 100;       // borde derecho: la barra pulsada se conserva
      else $('aMin').value = Math.max(0, Math.round((p.x - AH.w / 2) * 100) / 100);                      // borde izquierdo
      onSelChange();
    });
  }
}
function selSig(list) { return (list || selected()).map(s => s.__i).join(','); }
function updateCount() {
  if (state.spectra.length) status(`${selected().length} de ${state.spectra.length} espectros seleccionados${state.excluded.size ? ` (${state.excluded.size} excluidos a mano)` : ''}${aMinValue() || aMaxValue() ? ` (${aLimTxt()})` : ''}.`);
  renderAmin(); refreshAuto();
}
let selT = null, autoT = null;
function onSelChange(initial) {
  updateCount(); renderExcl(); updateStale();
  if (initial) return;
  if (state.result) render();            // oculta al instante los puntos quitados
  clearTimeout(selT);
  selT = setTimeout(() => { if (state.lastOut && anyCrit(readCrit()) && selected().length >= 5) previewOutliers(true); }, 500);
}
function updateStale() {
  const el = $('stale'); if (!state.result || state.runSig === null) { el.style.display = 'none'; return; }
  const cur = selSig(); const R0 = state.result;
  const dimStale = R0.method !== 'pca' && (R0.dims || 2) !== (parseInt($('dims').value, 10) === 3 ? 3 : 2);
  if (cur === state.runSig && !dimStale) { el.style.display = 'none'; return; }
  const n = selected().length, m = state.runSig ? state.runSig.split(',').length : 0;
  $('staleTxt').textContent = (dimStale ? `Cambiaste a ${$('dims').value} dimensiones: ${R0.method === 'tsne' ? 't-SNE' : 'UMAP'} hay que recalcularlo (el gráfico actual sigue en ${R0.dims || 2}D). ` : '')
    + (cur !== state.runSig ? `La selección cambió: ahora ${n} espectros (el cálculo usó ${m}). Los puntos quitados ya no se dibujan, pero las posiciones no se han recalculado.` : '');
  el.style.display = '';
  if ($('autoRun').checked && !state.running) { clearTimeout(autoT); autoT = setTimeout(() => { if (!state.running && selected().length >= 5) run(); }, 800); }
}
function renderExcl() {
  const box = $('exclBox'); const n = state.excluded.size;
  if (!n) { box.style.display = 'none'; box.innerHTML = ''; return; }
  const items = [...state.excluded].slice(0, 200).map(i => state.spectra[i]).filter(Boolean);
  box.style.display = '';
  box.innerHTML = `<b>${n}</b> espectros excluidos a mano <button class="mini" id="exclAll">Restaurar todos</button><details><summary>ver lista</summary><div class="chk" style="max-height:140px">${items.map(s => `<label><span>${s.hoja} <small style="color:var(--mute)">${s.archivo}</small><a class="solo" data-i="${s.__i}">restaurar</a></span></label>`).join('')}${n > 200 ? '<div class="hint">…y más</div>' : ''}</div></details>`;
  $('exclAll').onclick = () => { state.excluded.clear(); onSelChange(); };
  box.querySelectorAll('a[data-i]').forEach(a => a.onclick = () => { state.excluded.delete(+a.dataset.i); onSelChange(); });
}
function setPick(ids) {
  state.pick = ids;
  $('pickInfo').textContent = ids.length ? `${ids.length} puntos seleccionados.` : (state.result && dimsOf(state.result) === 3 ? 'En 3D: clic sobre un punto para añadirlo a la selección; «Quitar selección» la vacía.' : 'Sin puntos seleccionados.');
  for (const id of ['btnExcl', 'btnOnly', 'btnClear']) $(id).disabled = !ids.length;
}

/* ---------- bloques de preprocesamiento ---------- */
const DEFS = {
  crop: { title: 'Recorte espectral', def: () => ({ mode: 'keep', ranges: '1800-900' }) },
  sg: { title: 'Savitzky–Golay', def: () => ({ window: 11, poly: 3, deriv: 2 }) },
  baseline: { title: 'Línea base', def: () => ({ method: 'rubber', order: 3 }) },
  norm: { title: 'Normalización / dispersión', def: () => ({ method: 'snv', order: 2 }) },
  vapor: { title: 'Vapor de agua', def: () => ({ action: 'remove' }) },
};
let bid = 1;
const mk = (type, params) => ({ id: bid++, type, enabled: true, params: Object.assign(DEFS[type].def(), params || {}) });
const PRESETS = {
  d2snv: () => [mk('sg', { window: 11, poly: 3, deriv: 2 }), mk('crop'), mk('norm', { method: 'snv' })],
  d2l2: () => [mk('sg', { window: 11, poly: 3, deriv: 2 }), mk('crop'), mk('norm', { method: 'l2' })],
  snv: () => [mk('crop'), mk('norm', { method: 'snv' })],
  rbl2: () => [mk('crop'), mk('baseline', { method: 'rubber' }), mk('norm', { method: 'l2' })],
  msc: () => [mk('crop'), mk('norm', { method: 'msc' })],
  raw: () => [mk('crop')],
};
const NORM_OPTS = [['snv', 'SNV'], ['l2', 'vectorial L2 (sin centrar)'], ['msc', 'MSC'], ['emsc', 'EMSC (polinomio)'], ['area', 'área'], ['amide1', 'pico de amida I (1700–1600)'], ['minmax', 'min–max']];
const BASE_OPTS = [['rubber', 'rubber band'], ['modpoly', 'polinomio iterativo (modpoly)'], ['linear', 'lineal (extremos)'], ['offset', 'restar mínimo']];
const spacing = () => (state.spectra.length ? Math.abs(state.spectra[0].x[1] - state.spectra[0].x[0]) : 1.928);
const resolution = () => { const r = state.spectra.length ? parseFloat(state.spectra[0]._res) : NaN; return isFinite(r) ? r : 8; };
const opt = (arr, v) => arr.map(([k, t]) => `<option value="${k}"${k === v ? ' selected' : ''}>${t}</option>`).join('');

function blockBody(b) {
  const p = b.params;
  if (b.type === 'crop') return `<label><span>modo</span><select data-k="mode"><option value="keep"${p.mode === 'keep' ? ' selected' : ''}>conservar</option><option value="drop"${p.mode === 'drop' ? ' selected' : ''}>excluir</option></select></label>
    <label><span>rangos (cm⁻¹)</span><input type="text" data-k="ranges" value="${p.ranges}"></label><div class="hint">Ej.: 1800-900, 3050-2800. Para excluir CO₂: modo excluir, 2400-2250.</div>`;
  if (b.type === 'sg') return `<label><span>ventana (puntos, impar)</span><input type="number" data-k="window" value="${p.window}" min="5" step="2"></label>
    <label><span>orden del polinomio</span><input type="number" data-k="poly" value="${p.poly}" min="1" max="6"></label>
    <label><span>derivada</span><select data-k="deriv"><option value="0"${p.deriv == 0 ? ' selected' : ''}>0 (suavizado)</option><option value="1"${p.deriv == 1 ? ' selected' : ''}>1ª</option><option value="2"${p.deriv == 2 ? ' selected' : ''}>2ª</option></select></label><div class="hint" data-info="sg"></div>`;
  if (b.type === 'vapor') return `<label><span>vapor de agua</span><select data-k="action"><option value="remove"${p.action !== 'keep' ? ' selected' : ''}>eliminar</option><option value="keep"${p.action === 'keep' ? ' selected' : ''}>conservar (no tocar)</option></select></label>
    <div class="hint" data-info="vapor"></div><button class="mini" data-vcsv title="Amplitud de vapor de cada espectro, sin cambiar nada">Descargar amplitudes (.csv)</button>`;
  if (b.type === 'baseline') return `<label><span>método</span><select data-k="method">${opt(BASE_OPTS, p.method)}</select></label><label data-only="modpoly"><span>orden del polinomio</span><input type="number" data-k="order" value="${p.order}" min="1" max="6"></label>`;
  return `<label><span>método</span><select data-k="method">${opt(NORM_OPTS, p.method)}</select></label><label data-only="emsc"><span>orden EMSC</span><input type="number" data-k="order" value="${p.order}" min="0" max="4"></label>`;
}
function syncBlock(card, b) {
  card.querySelectorAll('[data-only]').forEach(l => { l.style.display = l.dataset.only === b.params.method ? '' : 'none'; });
  const iv = card.querySelector('[data-info=vapor]'); if (iv) iv.innerHTML = vaporInfo(b);
  const inf = card.querySelector('[data-info=sg]');
  if (inf) { const w = b.params.window; inf.textContent = `ventana = ${(w * spacing()).toFixed(0)} cm⁻¹ (paso ${spacing().toFixed(2)} cm⁻¹; resolución del equipo ${resolution()} cm⁻¹)`; }
}
function moveBlock(from, to) {
  if (from === to || from + 1 === to) return;
  const [b] = state.blocks.splice(from, 1); state.blocks.splice(to > from ? to - 1 : to, 0, b); renderBlocks();
}
function renderBlocks() {
  const box = $('blocks'); box.innerHTML = '';
  state.blocks.forEach((b, i) => {
    const c = document.createElement('div'); c.className = 'block' + (b.enabled ? '' : ' dis'); c.dataset.i = i;
    c.innerHTML = `<div class="bh"><span class="handle" title="Arrastrar para reordenar">⠿</span><input type="checkbox" ${b.enabled ? 'checked' : ''} title="Activar/desactivar"><span class="t">${i + 1}. ${DEFS[b.type].title}</span><button class="ib up" title="Subir">▲</button><button class="ib dn" title="Bajar">▼</button><button class="ib rm" title="Quitar">✕</button></div>${blockBody(b)}`;
    syncBlock(c, b);
    c.querySelector('input[type=checkbox]').addEventListener('change', e => { b.enabled = e.target.checked; c.classList.toggle('dis', !b.enabled); refreshAdvice(); });
    const bv = c.querySelector('[data-vcsv]'); if (bv) bv.addEventListener('click', () => { try { vaporCsv(); } catch (e) { log('Vapor: ' + e.message, true); } });
    c.querySelector('.up').addEventListener('click', () => moveBlock(i, i - 1));
    c.querySelector('.dn').addEventListener('click', () => moveBlock(i, i + 2));
    c.querySelector('.rm').addEventListener('click', () => { state.blocks.splice(i, 1); renderBlocks(); });
    c.querySelectorAll('[data-k]').forEach(el => el.addEventListener('input', () => {
      const k = el.dataset.k; b.params[k] = (el.type === 'number' || el.tagName === 'SELECT' && ['deriv'].includes(k)) ? parseFloat(el.value) : el.value;
      syncBlock(c, b); refreshAdvice();
    }));
    const h = c.querySelector('.handle');
    h.addEventListener('mousedown', () => { c.draggable = true; });
    c.addEventListener('dragstart', e => { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(i)); c.classList.add('dragging'); state.dragFrom = i; });
    c.addEventListener('dragend', () => { c.draggable = false; c.classList.remove('dragging'); document.querySelectorAll('.block').forEach(x => x.classList.remove('over-top', 'over-bot')); });
    c.addEventListener('dragover', e => { if (state.dragFrom === undefined) return; e.preventDefault(); const r = c.getBoundingClientRect(); const after = e.clientY > r.top + r.height / 2; c.classList.toggle('over-bot', after); c.classList.toggle('over-top', !after); });
    c.addEventListener('dragleave', () => c.classList.remove('over-top', 'over-bot'));
    c.addEventListener('drop', e => {
      e.preventDefault(); const r = c.getBoundingClientRect(); const after = e.clientY > r.top + r.height / 2; const from = state.dragFrom; state.dragFrom = undefined;
      if (from !== undefined) moveBlock(from, i + (after ? 1 : 0));
    });
    box.appendChild(c);
  });
  refreshAdvice();
}
function setBlocks(list) { state.blocks = list; renderBlocks(); }
$('preset').addEventListener('change', e => { const f = PRESETS[e.target.value]; if (f) setBlocks(f()); e.target.value = ''; });
$('addBlock').addEventListener('change', e => { if (e.target.value) { state.blocks.push(mk(e.target.value)); renderBlocks(); } e.target.value = ''; });
$('clearBlocks').addEventListener('click', () => setBlocks([]));
const RANK = b => (b.type === 'vapor' ? 0 : b.type === 'sg' ? 1 : b.type === 'crop' ? 2 : b.type === 'baseline' ? 3 : (['msc', 'emsc'].includes(b.params.method) ? 4 : 5));
$('applyOrder').addEventListener('click', () => { state.blocks = state.blocks.map((b, i) => [b, i]).sort((u, v) => RANK(u[0]) - RANK(v[0]) || u[1] - v[1]).map(x => x[0]); renderBlocks(); });

/* ---------- recomendaciones sobre el orden ---------- */
const REC_STATIC = `<div class="info"><b>Orden recomendado</b>: ① Savitzky–Golay (suavizado o derivada) sobre el espectro completo → ② recorte (huella 1800–900 cm⁻¹; excluir bandas de CO₂ si hace falta) → ③ línea base (solo si <i>no</i> derivas) → ④ MSC/EMSC (opcional, solo sin derivar) → ⑤ normalización (SNV o vectorial). El centrado (y el autoescalado opcional) lo hace la PCA.<br>
<b>Por qué</b>: la derivada ya elimina offset (1ª) y pendiente (2ª), así que corregir la línea base después no aporta; la convención es derivar y luego normalizar (Lasch 2012; Baker 2014). La normalización por amida I solo vale sobre absorbancia, no sobre espectros derivados. En ATR hay poca dispersión de luz, por eso MSC/EMSC suelen ser prescindibles (Solheim 2022). Normalizar después de recortar evita que bandas que luego descartas (CO₂, O–H) pesen en la escala.<br>
<i>Son guías, no una receta única: elige la cadena por la reproducibilidad entre réplicas y por validación, no por costumbre.</i></div>`;
function adviceList() {
  const bs = state.blocks.filter(b => b.enabled !== false), msgs = [], add = (l, t) => msgs.push([l, t]);
  const sp = spacing(), res = resolution();
  if (!bs.length) add('warn', 'Sin bloques: se usa el espectro completo sin tratar (incluye el CO₂ cerca de 2350 cm⁻¹, vapor de agua y la banda O–H). Añade al menos un Recorte.');
  const derivI = bs.findIndex(b => b.type === 'sg' && b.params.deriv >= 1);
  const cropI = bs.findIndex(b => b.type === 'crop' && b.params.mode !== 'drop');
  const normI = bs.map((b, i) => (b.type === 'norm' ? i : -1)).filter(i => i >= 0);
  if (bs.length && cropI < 0) add('warn', 'No hay un recorte «conservar»: la PCA verá bandas sin interés químico (CO₂, vapor, O–H). Suele convenir 1800–900 cm⁻¹.');
  if (bs.length && !normI.length) add('warn', 'Sin normalización: la intensidad depende de cuánta muestra quedó en la película; PC1 puede reflejar cantidad y no composición.');
  bs.forEach((b, i) => {
    const p = b.params;
    if (b.type === 'vapor') {
      if (bs.slice(0, i).some(x => x.type === 'crop')) add('err', 'Vapor de agua después del recorte: el modelo usa 1900–1300 y 3900–3500 cm⁻¹; ponga el bloque antes del recorte.');
      else if (bs.slice(0, i).some(x => ['sg', 'baseline', 'norm'].includes(x.type))) add('warn', 'Vapor de agua después de suavizar, corregir línea base o normalizar: el modelo se ajustó a la absorbancia cruda; ponga este bloque primero.');
      else if (p.action === 'keep') add('info', 'Vapor de agua: conservado (sin cambios). El bloque sirve para dejar la opción visible y descargar las amplitudes.');
      else add('info', 'Vapor de agua: se elimina la estructura fina de vapor aprendida de todos los espectros cargados. No cambia 1200–900 ni 3050–2800 cm⁻¹ (fuera de las bandas de vapor).');
    }
    if (b.type === 'sg') {
      if (p.window % 2 === 0) add('err', `SG: la ventana (${p.window}) debe ser impar.`);
      if (p.poly >= p.window) add('err', 'SG: el orden del polinomio debe ser menor que la ventana.');
      if (p.deriv >= 1 && p.poly <= p.deriv) add('err', `SG: con derivada ${p.deriv} el polinomio debe ser de orden mayor que ${p.deriv} (use ${p.deriv + 1} o más).`);
      const span = p.window * sp;
      if (span > 40) add('warn', `SG: la ventana abarca ${span.toFixed(0)} cm⁻¹; con bandas de bacterias de ~20–40 cm⁻¹ de ancho puede ensancharlas y deformarlas.`);
      else if (span < res && p.deriv >= 1) add('warn', `SG: la ventana (${span.toFixed(0)} cm⁻¹) es menor que la resolución (${res} cm⁻¹); la derivada amplifica ruido sin ganar detalle real.`);
      else add('info', `SG: ventana de ${span.toFixed(0)} cm⁻¹ frente a una resolución de ${res} cm⁻¹. Es razonable comparar 2–3 ventanas.`);
      if (cropI >= 0 && cropI < i) add('info', `SG después del recorte: en los bordes de cada tramo (≈${Math.floor(p.window / 2)} puntos, ${(Math.floor(p.window / 2) * sp).toFixed(0)} cm⁻¹) la derivada usa un ajuste asimétrico y es menos fiable. Mejor aplicar SG antes del recorte, o recortar algo más ancho.`);
    }
    if (b.type === 'baseline') {
      if (derivI >= 0 && derivI < i) add('warn', 'Línea base después de derivar: no tiene sentido; la derivada ya quitó offset y pendiente, y un casco convexo sobre una derivada no es una línea base.');
      if (normI.some(n => n < i)) add('warn', 'Línea base después de normalizar: la normalización ya escaló el fondo junto con la señal. Corrige la línea base antes.');
      if (derivI >= 0 && derivI > i) add('info', 'Línea base y derivada juntas son parcialmente redundantes: compara con y sin línea base.');
    }
    if (b.type === 'norm') {
      const m = p.method;
      if (derivI >= 0 && derivI > i) add('warn', `Normalización (${m.toUpperCase()}) antes de derivar: la convención es derivar y luego normalizar (Lasch 2012; Baker 2014).`);
      if (m === 'amide1' && derivI >= 0 && derivI < i) add('err', 'La normalización por amida I no es válida sobre espectros derivados (cambian de signo y el pico deja de ser un máximo).');
      if (m === 'amide1') { const k = bs.slice(0, i).filter(x => x.type === 'crop' && x.params.mode !== 'drop'); if (k.length) { try { const ok = k.every(x => parseRanges(x.params.ranges).some(([a, c]) => a <= 1600 && c >= 1700)); if (!ok) add('warn', 'Amida I: el recorte previo no incluye 1700–1600 cm⁻¹.'); } catch (e) { } } }
      if (['msc', 'emsc'].includes(m) && derivI >= 0 && derivI < i) add('warn', `${m.toUpperCase()} sobre espectros derivados no es lo habitual: se aplica a absorbancia, antes de derivar.`);
      if (cropI >= 0 && cropI > i) add('warn', 'Normalizas antes de recortar: la escala se calcula con regiones que luego descartas.');
    }
    if (b.type === 'crop' && p.mode === 'drop') { try { parseRanges(p.ranges); } catch (e) { add('err', e.message); } }
    if (b.type === 'crop' && p.mode !== 'drop') { try { parseRanges(p.ranges); } catch (e) { add('err', e.message); } }
  });
  if (normI.length > 1) add('warn', `Hay ${normI.length} bloques de normalización/dispersión: suelen ser redundantes (p. ej. SNV tras MSC). Deja uno salvo que tengas una razón.`);
  if (bs.length && !msgs.some(m => m[0] !== 'info')) add('ok', 'El orden es coherente con lo habitual.');
  return msgs;
}
function refreshAdvice() {
  const icon = { ok: '✔', warn: '⚠', err: '✖', info: 'ℹ' };
  $('adviceBox').innerHTML = REC_STATIC + '<div style="margin-top:6px"><b>Revisión de tu cadena</b></div>' + adviceList().map(([l, t]) => `<div class="${l}">${icon[l]} ${t}</div>`).join('');
}

function validateBlocks() {
  const errs = adviceList().filter(m => m[0] === 'err');
  if (errs.length) throw new Error(errs[0][1]);
}
function pipelineText(blocks) {
  const parts = blocks.filter(b => b.enabled !== false).map(b => {
    const p = b.params;
    if (b.type === 'sg') return `SG(${p.window},${p.poly},d${p.deriv})`;
    if (b.type === 'crop') return (p.mode === 'drop' ? 'excluir ' : 'recorte ') + p.ranges;
    if (b.type === 'baseline') return 'base ' + p.method + (p.method === 'modpoly' ? p.order : '');
    if (b.type === 'vapor') return p.action === 'keep' ? 'vapor conservado' : 'sin vapor';
    return p.method.toUpperCase() + (p.method === 'emsc' ? p.order : '');
  });
  return parts.length ? parts.join(' → ') : 'sin preprocesar';
}

/* ---------- parámetros automáticos ---------- */
const AUTO = ['kpcs', 'perp', 'iters', 'lr', 'nn'];
function refreshAuto(nOverride, evr) {
  const n = nOverride || Math.max(5, selected().length || state.spectra.length || 5);
  const ev = evr || (state.base && state.base.P ? state.base.P.evr : null);
  const a = autoParams(n, ev); const m = $('method').value; const notes = [];
  for (const id of AUTO) {
    const on = $(id + 'A').checked; $(id).readOnly = on; $(id).classList.toggle('autoOn', on);
    if (on) { $(id).value = a[id]; const rel = m === 'tsne' ? ['kpcs', 'perp', 'lr', 'iters'] : m === 'umap' ? ['kpcs', 'nn'] : []; if (rel.includes(id)) notes.push(`${id === 'kpcs' ? 'componentes' : id === 'nn' ? 'n_neighbors' : id === 'perp' ? 'perplexity' : id === 'lr' ? 'learning rate' : 'iteraciones'} = ${a[id]} (${a.why[id]})`); }
  }
  $('autoNote').textContent = notes.length ? 'Automático: ' + notes.join('; ') + '. Desmarca «auto» para fijarlo a mano.' : (m === 'pca' ? '' : 'Todos los parámetros están en modo manual.');
}
AUTO.forEach(id => $(id + 'A').addEventListener('change', () => refreshAuto()));

/* ---------- outliers ---------- */
function buildGroupCols() {
  const box = $('groupCols'); box.innerHTML = '';
  for (const c of state.cols.filter(c => !state.numeric.has(c) && !['acumulaciones'].includes(c))) {
    const l = document.createElement('label'); l.innerHTML = `<input type="checkbox" ${state.groupCols.has(c) ? 'checked' : ''}><span>${c}</span>`;
    l.querySelector('input').addEventListener('change', e => { e.target.checked ? state.groupCols.add(c) : state.groupCols.delete(c); scheduleReeval(); });
    box.appendChild(l);
  }
}
function readCrit() {
  return {
    t2: $('cT2').checked, q: $('cQ').checked, lof: $('cLOF').checked, gDist: $('cGD').checked, gCorr: $('cGC').checked, amax: $('cAmax').checked, noise: $('cNoise').checked,
    alpha: parseFloat($('oAlpha').value), kAuto: $('oKA').checked, k: parseInt($('oK').value, 10), lofK: parseInt($('oLofK').value, 10), lofT: parseFloat($('oLofT').value),
    gC: parseFloat($('oGC').value), gMin: parseInt($('oGMin').value, 10) || 4, amaxT: parseFloat($('oAmax').value), noiseC: parseFloat($('oNoiseC').value), groupCols: [...state.groupCols], autoscale: $('autoscale').checked, forceGroup: true,
  };
}
const anyCrit = c => c.t2 || c.q || c.lof || c.gDist || c.gCorr || c.amax || c.noise;
function vaporSig() { const n = state.spectra.length; if (!n) return ''; const m = Math.floor(state.spectra[0].y.length / 2); let c = 0; for (const s of state.spectra) c += s.y[m]; return n + '|' + state.spectra[0].__i + '|' + state.spectra[n - 1].__i + '|' + c.toPrecision(12); }
function vaporModel(force) { // se aprende de TODOS los espectros cargados (sin etiquetas), no sólo de la selección: la corrección no depende del filtro
  const need = force || state.blocks.some(b => b.enabled !== false && b.type === 'vapor' && b.params.action !== 'keep');
  if (!need || !state.spectra.length) return null;
  const sig = vaporSig(); if (state.vapor && state.vapor.sig === sig) return state.vapor.model;
  log('Aprendiendo el vapor de agua de los ' + state.spectra.length + ' espectros cargados (unos segundos, sólo una vez)…', true);
  const ca = toCommonAxis(state.spectra); const model = vaporFit(ca.x, ca.Y);
  state.vapor = { sig, model, x: ca.x }; document.querySelectorAll('[data-info=vapor]').forEach(e => { e.innerHTML = vaporInfo(); });
  return model;
}
function vaporInfo() {
  if (!state.vapor) return 'Se aprende de todos los espectros cargados al calcular, sin usar etiquetas: línea rotacional fina sobre 1900–1300 y 3900–3500 cm⁻¹, separada de las bandas de la muestra. Va antes del recorte.';
  const m = state.vapor.model, a = m.amps[0].map(Math.abs).sort((u, v) => u - v), q = f => a[Math.min(a.length - 1, Math.floor(f * a.length))];
  return `Aprendido de ${m.n} espectros (varianza del primer componente: ${m.comps.map(c => (100 * c.ev).toFixed(1) + ' %').join(' / ')}). Amplitud en 1900–1300 cm⁻¹: mediana ${q(0.5).toExponential(1)}, percentil 95 ${q(0.95).toExponential(1)}, máx. ${q(1).toExponential(1)} (absorbancia).`;
}
function vaporCsv() {
  const m = vaporModel(true); if (!m) return;
  const lines = ['archivo,hoja,tipo,portaobjetos,medio,' + m.comps.map(c => `amp_vapor_${c.band[0]}_${c.band[1]}`).join(',')];
  state.spectra.forEach((s, i) => lines.push([s.archivo, s.hoja, s.tipo, s.portaobjetos, s.medio, ...m.amps.map(a => a[i].toPrecision(6))].map(v => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')));
  download('ftir_vapor_amplitudes.csv', lines.join('\n'), 'text/csv');
}
function getBase(sel) {
  const key = JSON.stringify(state.blocks.filter(b => b.enabled !== false).map(b => [b.type, b.params])) + '|' + $('autoscale').checked + '|' + sel.map(s => s.__i).join(',');
  if (state.base && state.base.key === key) return state.base;
  validateBlocks();
  const ca = toCommonAxis(sel); if (ca.resampled) log(`${ca.resampled} espectros se interpolaron al eje común.`, true);
  const pp = preprocessBlocks(ca.x, ca.Y, state.blocks, { vapor: vaporModel() }); const P = pca(pp.X, { autoscale: $('autoscale').checked });
  state.base = { key, sel, ca, pp, P, X: pp.X, raw: rawQuality(ca.x, ca.Y), n: sel.length };
  return state.base;
}
let reevalT = null;
function scheduleReeval() { clearTimeout(reevalT); reevalT = setTimeout(() => { if (state.lastOut && state.base && state.lastOut.baseKey === state.base.key) previewOutliers(true); }, 350); }
['cT2', 'cQ', 'oAlpha', 'oKA', 'oK', 'cLOF', 'oLofK', 'oLofT', 'cGD', 'cGC', 'oGC', 'oGMin', 'cAmax', 'oAmax', 'cNoise', 'oNoiseC'].forEach(id => $(id).addEventListener('input', scheduleReeval));
$('oKA').addEventListener('change', () => { $('oK').readOnly = $('oKA').checked; $('oK').classList.toggle('autoOn', $('oKA').checked); });
$('oK').readOnly = true; $('oK').classList.add('autoOn');
$('sessSave').addEventListener('click', saveSession);
$('sessLoad').addEventListener('click', () => $('sessFile').click());
$('sessFile').addEventListener('change', e => { if (e.target.files[0]) loadSession(e.target.files[0]); e.target.value = ''; });
$('btnExcl').addEventListener('click', () => excludePick(false));
$('btnOnly').addEventListener('click', () => excludePick(true));
$('btnClear').addEventListener('click', () => { setPick([]); if (state.result) render(); });
$('dims').addEventListener('change', () => { if (state.result) render(); updateStale(); });
$('pcz').addEventListener('change', () => { if (state.result) render(); });
$('btnRecalc').addEventListener('click', () => { if (!state.running) run(); });
$('dragMode').addEventListener('change', () => { if ($('plot').data) Plotly.relayout('plot', { dragmode: $('dragMode').value }); });
$('qBlank').addEventListener('change', e => { setFilter('tipo', 'Blanco', e.target.checked, true); onSelChange(); });
$('aMin').addEventListener('input', () => onSelChange()); $('aMax').addEventListener('input', () => onSelChange()); $('aMinBl').addEventListener('change', () => onSelChange());
$('autoRun').addEventListener('change', updateStale);


async function previewOutliers(quiet) {
  const sel = selected(); if (sel.length < 5) { status('Seleccione al menos 5 espectros.'); return; }
  try {
    if (!quiet) { status('Calculando outliers…'); await tick(); }
    const base = getBase(sel); const crit = readCrit(); const ids = sel.map((_, i) => i);
    const R = evaluateOutliers(base, ids, crit, base.P);
    state.lastOut = { R, base, baseKey: base.key, crit, dropped: [], action: 'preview' };
    renderOutliers();
    const flagged = R.flags.filter(f => f.reasons.length).length;
    $('oPreview').textContent = anyCrit(crit) ? `${flagged} de ${sel.length} espectros marcados · ` + Object.entries(R.info.counts).map(([k, v]) => `${k}: ${v}`).join(' · ') : 'Activa al menos un criterio.';
    if (!quiet) status(`Outliers: ${flagged} de ${sel.length} marcados con los criterios actuales.`);
  } catch (e) { status('Error: ' + e.message); log('Error: ' + e.message, true); }
}
$('oPrevBtn').addEventListener('click', async () => { await previewOutliers(false); document.querySelector('.tab[data-p=p6]').click(); });

function renderOutliers() {
  const L = state.lastOut; if (!L) return; const { R, base, crit, dropped } = L; const sel = base.sel; const info = R.info;
  const droppedSet = new Map(dropped.map(d => [d.id, d]));
  const isF = i => R.flags[i].reasons.length > 0 || droppedSet.has(i);
  const hov = i => `${sel[i].hoja}<br>${sel[i].tipo} · conc ${sel[i].concentracion} · ${sel[i].portaobjetos}` + (R.flags[i].reasons.length ? '<br>' + R.flags[i].reasons.map(r => `${r}: ${R.flags[i].vals[r]}`).join('<br>') : '');
  const ok = [], bad = []; sel.forEach((_, i) => (isF(i) ? bad : ok).push(i));
  const st = info.stats; const tr = [];
  const mkT = (ids, name, color, symbol) => ({ x: ids.map(i => Math.max(st.t2[i], 1e-3)), y: ids.map(i => Math.max(st.q[i], 1e-8)), mode: 'markers', type: 'scatter', name, text: ids.map(hov), hoverinfo: 'text', marker: { color, symbol, size: symbol === 'x' ? 9 : 6, opacity: 0.8 } });
  tr.push(mkT(ok, 'normales', '#98a2b3', 'circle'), mkT(bad, 'marcados', '#d92d20', 'x'));
  const l1 = Object.assign(layoutBase(`T² frente a Q (global, k = ${info.k}, α = ${crit.alpha})`), {
    xaxis: { title: 'T² de Hotelling', type: 'log' }, yaxis: { title: 'Q (residuo)', type: 'log' },
    shapes: [{ type: 'line', x0: info.limits.t2, x1: info.limits.t2, yref: 'paper', y0: 0, y1: 1, line: { color: '#b54708', dash: 'dash' } }, { type: 'line', y0: info.limits.q, y1: info.limits.q, xref: 'paper', x0: 0, x1: 1, line: { color: '#b54708', dash: 'dash' } }],
  });
  Plotly.react('oPlot1', tr, l1, plotConfig);
  const gz = info.gz; const gi = []; sel.forEach((_, i) => { if (gz && !isNaN(gz[i])) gi.push(i); });
  const g2 = [{ x: gi.filter(i => !isF(i)), y: gi.filter(i => !isF(i)).map(i => Math.max(gz[i], 0.1)), mode: 'markers', type: 'scatter', name: 'normales', marker: { color: '#98a2b3', size: 5 }, text: gi.filter(i => !isF(i)).map(hov), hoverinfo: 'text' },
    { x: gi.filter(isF), y: gi.filter(isF).map(i => Math.max(gz[i], 0.1)), mode: 'markers', type: 'scatter', name: 'marcados', marker: { color: '#d92d20', symbol: 'x', size: 8 }, text: gi.filter(isF).map(hov), hoverinfo: 'text' }];
  Plotly.react('oPlot2', g2, Object.assign(layoutBase(`Desviación respecto a la mediana del grupo (z modificado, máx. de distancia y forma) · ${info.skippedGroups} grupos con menos de ${crit.gMin} espectros no evaluados`), {
    xaxis: { title: 'espectro (orden de carga)' }, yaxis: { title: 'z modificado (escala log, mínimo 0,1)', type: 'log' }, shapes: [{ type: 'line', xref: 'paper', x0: 0, x1: 1, y0: crit.gC, y1: crit.gC, line: { color: '#b54708', dash: 'dash' } }] }), plotConfig);
  if ($('oKA').checked) $('oK').value = info.k;
  const flagged = sel.map((s, i) => [s, i]).filter(([, i]) => isF(i));
  const nT2 = info.counts['T²'] || 0, nQ = info.counts['Q'] || 0;
  const expected = (crit.t2 || crit.q) ? `<br><small>Si todos los espectros vinieran de una sola población gaussiana, T² y Q marcarían alrededor de ${(crit.alpha * sel.length).toFixed(0)} cada uno (α · n); se observan ${crit.t2 ? 'T² ' + nT2 : ''}${crit.t2 && crit.q ? ' y ' : ''}${crit.q ? 'Q ' + nQ : ''}. Un exceso grande indica varias poblaciones (clases distintas) y no necesariamente espectros defectuosos: baja α, o usa los criterios por grupo.</small>` : '';
  $('oSummary').innerHTML = `<b>${flagged.length}</b> de ${sel.length} espectros marcados. Límites: T² = ${isFinite(info.limits.t2) ? info.limits.t2.toFixed(2) : '–'}, Q = ${isFinite(info.limits.q) ? info.limits.q.toExponential(2) : '–'} (k = ${info.k} componentes).${expected}`
    + (L.action === 'drop' ? ` Descartados antes de agrupar: <b>${dropped.length}</b>.` : L.action === 'mark' ? ' Solo marcados: siguen en el gráfico con una cruz roja.' : ' Vista previa: no se ha descartado nada.');
  $('oTable').innerHTML = flagged.length ? `<table><tr><th>hoja</th><th>archivo</th><th>tipo</th><th>conc.</th><th>portaobjetos</th><th>criterios</th><th>detalle</th><th>estado</th></tr>${flagged.map(([s, i]) => {
    const f = R.flags[i]; const d = droppedSet.get(i); const reasons = f.reasons.length ? f.reasons : (d ? d.reasons : []); const vals = f.reasons.length ? f.vals : (d ? d.vals : {});
    return `<tr><td>${s.hoja}</td><td>${s.archivo}</td><td>${s.tipo}</td><td>${s.concentracion}</td><td>${s.portaobjetos}</td><td>${reasons.join(', ')}</td><td>${reasons.map(r => vals[r]).join('; ')}</td><td>${d ? 'descartado' : (L.action === 'mark' ? 'marcado' : 'vista previa')}</td></tr>`; }).join('')}</table>` : '<div class="hint">Ningún espectro cumple los criterios activos.</div>';
}

/* ---------- cálculo ---------- */
async function run() {
  if (state.running) return;
  const sel0 = selected(); const sig0 = selSig(sel0);
  if (sel0.length < 1) { status('Seleccione al menos 1 espectro.'); return; }
  state.running = true; state.stop = false; setRun(true, false);
  const prog = $('prog'); prog.style.display = ''; prog.value = 0;
  const t0 = performance.now();
  try {
    status('Preprocesando y calculando PCA…'); await tick();
    const base = getBase(sel0); const blocks = JSON.parse(JSON.stringify(state.blocks));
    // ---- outliers ----
    const crit = readCrit(); const action = $('oAction').value; const nAll = base.n; const allIds = sel0.map((_, i) => i);
    let ids = allIds, dropped = [], marks = null;
    const small = sel0.length < 5; // con menos de 5 espectros no se evalúan outliers ni se descarta nada: se grafican todos
    const plotR = small ? { flags: allIds.map(() => ({ reasons: [], vals: {} })), info: { counts: {}, limits: {}, skippedGroups: 0 }, P: base.P } : evaluateOutliers(base, allIds, crit, base.P);
    if (small) log(`Hay ${sel0.length} espectros (menos de 5): se grafican todos, sin evaluar outliers; la PCA es sólo descriptiva${$('method').value !== 'pca' ? ' y se usa en lugar de ' + $('method').value.toUpperCase() : ''}.`, true);
    if (!small && action !== 'off' && anyCrit(crit)) {
      status('Evaluando outliers…'); await tick();
      if (action === 'mark') marks = plotR.flags;
      else {
        const maxIt = parseInt($('oIter').value, 10) || 1;
        for (let it = 0; it < maxIt; it++) {
          const R = it === 0 ? plotR : evaluateOutliers(base, ids, crit, ids.length === nAll ? base.P : undefined);
          const keep = []; let any = false;
          R.flags.forEach((f, q) => { if (f.reasons.length) { any = true; dropped.push({ id: ids[q], reasons: f.reasons, vals: f.vals, it: it + 1 }); } else keep.push(ids[q]); });
          if (!any) break; ids = keep; if (ids.length < 5) break; await tick();
        }
        if (dropped.length > 0.3 * nAll || ids.length < 5) {
          log(`Los criterios descartarían ${dropped.length} de ${nAll} espectros (más del 30 %); no se descartó nada. Revisa los criterios en la pestaña Outliers.`, true);
          ids = allIds; dropped = [];
        }
      }
    }
    state.lastOut = { R: plotR, base, baseKey: base.key, crit, dropped, action };
    if (!small) renderOutliers();
    const sel = ids.map(i => base.sel[i]);
    const P = ids.length === nAll ? base.P : pca(ids.map(i => base.X[i]), { autoscale: $('autoscale').checked });
    const pp = ids.length === nAll ? base.pp : { x: base.pp.x, X: ids.map(i => base.X[i]), idx: base.pp.idx, segs: base.pp.segs };
    if (dropped.length) log(`Outliers descartados: ${dropped.length} (${[...new Set(dropped.flatMap(d => d.reasons))].join(', ')}). Quedan ${sel.length} espectros.`);
    // ---- parámetros automáticos con el n final ----
    refreshAuto(sel.length, P.evr);
    const method = small ? 'pca' : $('method').value;
    const kreq = parseInt($('kpcs').value, 10);
    const k = kreq > 0 ? Math.min(kreq, P.scores[0].length) : 0;
    const Z = k > 0 ? P.scores.map(r => r.subarray(0, k)) : pp.X.map(r => Float64Array.from(r, (v, i) => v - P.mean[i]));
    let coords = null, info = '';
    const marksSel = marks;
    if (method === 'pca') {
      info = 'PCA';
    } else if (method === 'tsne') {
      const to = { perplexity: parseFloat($('perp').value), iterations: parseInt($('iters').value, 10), learningRate: parseFloat($('lr').value), dims: parseInt($('dims').value, 10), exaggeration: parseFloat($('exag').value), init: $('init').value, seed: parseInt($('seed').value, 10) };
      if (to.perplexity >= sel.length / 3) log(`Perplexity ${to.perplexity} es alta para ${sel.length} puntos; se limitará a ${((sel.length - 1) / 3).toFixed(1)}.`, true);
      status('Preparando t-SNE…'); await tick();
      const ts = new TSNE(Z, to);
      while (!state.stop) {
        const done = ts.step(25); prog.value = ts.iter / to.iterations;
        status(`t-SNE: iteración ${ts.iter}/${to.iterations}` + (isNaN(ts.kl) ? '' : ` · KL ${ts.kl.toFixed(3)}`));
        if (ts.iter % 100 === 0 || done) { state.result = { sel, opts: blocks, P, pp, coords: ts.coords(), method, dims: to.dims, info: 'parcial', marks: marksSel }; render(true); }
        await tick(); if (done) break;
      }
      coords = ts.coords();
      info = `t-SNE · perplexity ${ts.perp.toFixed(1)}, lr ${to.learningRate}, ${ts.iter} iter., KL ${ts.kl.toFixed(3)}, init ${to.init}${state.stop ? ' (detenido)' : ''}`;
    } else {
      const uo = { dims: parseInt($('dims').value, 10), neighbors: parseInt($('nn').value, 10), minDist: parseFloat($('md').value), metric: $('metric').value, epochs: parseInt($('epochs').value, 10), seed: parseInt($('seed').value, 10) };
      status('UMAP: construyendo grafo…'); await tick();
      const emb = await runUMAP(Z, uo, ep => { prog.value = Math.min(1, ep / (uo.epochs || (sel.length <= 10000 ? 500 : 200))); status(`UMAP: época ${ep}`); return !state.stop; });
      coords = emb;
      info = `UMAP · n_neighbors ${uo.neighbors}, min_dist ${uo.minDist}, ${uo.metric}`;
    }
    const sil = {};
    for (const c of state.cols) {
      if (state.numeric.has(c) || c === 'acumulaciones') continue;
      sil[c] = silhouette(Z, sel.map(s => String(s[c] ?? '')));
    }
    state.result = { sel, opts: blocks, P, pp, coords, method, dims: parseInt($('dims').value, 10) === 3 ? 3 : 2, info, Z, k, sil, marks: marksSel, dropped: dropped.length, secs: (performance.now() - t0) / 1000 };
    fillPCSelectors(P); state.runSig = sig0;
    render(); renderSpectra(); renderPCA(); renderDiag(); updateTable();
    $('oPreview').textContent = `${plotR.flags.filter(f => f.reasons.length).length} de ${nAll} marcados · ` + (Object.entries(plotR.info.counts).map(([k, v]) => `${k}: ${v}`).join(' · ') || 'sin criterios activos');
    status(`Listo en ${state.result.secs.toFixed(1)} s · ${sel.length} espectros${dropped.length ? ` (${dropped.length} descartados)` : ''} · ${pipelineText(blocks)}`);
  } catch (e) { console.error(e); status('Error: ' + e.message); log('Error: ' + e.message, true); }
  state.running = false; setRun(false, true); prog.style.display = 'none';
  updateStale();
}

function fillPCSelectors(P) {
  const kk = Math.min(P.evr.length, 20);
  const html = Array.from({ length: kk }, (_, j) => `<option value="${j}">PC${j + 1} (${(P.evr[j] * 100).toFixed(1)} %)</option>`).join('');
  const px = $('pcx').value, py = $('pcy').value, pz = $('pcz').value;
  $('pcx').innerHTML = html; $('pcy').innerHTML = html; $('pcz').innerHTML = html; $('loadPC').innerHTML = html;
  $('pcx').value = px || '0'; $('pcy').value = py || '1'; $('pcz').value = pz || '2';
}

/* ---------- gráficos ---------- */
function colorLabels(sel) {
  const c1 = $('colorBy').value, c2 = $('color2').value;
  return sel.map(s => c2 ? `${s[c1]} × ${s[c2]}` : String(s[c1] ?? ''));
}
function paletteFor(cats, ordinal) {
  const m = {};
  if (ordinal && cats.length > 2) {
    cats.forEach((c, i) => { const t = i / (cats.length - 1) * (VIRIDIS.length - 1); m[c] = VIRIDIS[Math.min(VIRIDIS.length - 1, Math.round(t))]; });
  } else {
    const pal = OKABE.concat(EXTRA); cats.forEach((c, i) => { m[c] = pal[i % pal.length]; });
  }
  return m;
}
const layoutBase = (title) => ({
  title: { text: title, font: { size: 12 }, x: 0.01 }, margin: { l: 55, r: 15, t: 40, b: 45 }, paper_bgcolor: '#fff', plot_bgcolor: '#fff',
  legend: { font: { size: 11 } }, hovermode: 'closest', font: { family: 'system-ui,Segoe UI,Arial', size: 12 },
});
const plotConfig = { responsive: true, displaylogo: false, toImageButtonOptions: { format: 'png', scale: 3, filename: 'ftir_clusters' } };


/* ---------- elipses por grupo (2D) ---------- */
const hexRgba = (h, a) => { const s = h.replace('#', ''); const v = s.length === 3 ? s.split('').map(c => c + c).join('') : s; return `rgba(${parseInt(v.slice(0, 2), 16)},${parseInt(v.slice(2, 4), 16)},${parseInt(v.slice(4, 6), 16)},${a})`; };
// contorno (centro, ejes, ángulo) -> puntos del polígono
function ellipsePath(cx, cy, a, b, th, n = 72) {
  const xs = [], ys = [], c = Math.cos(th), s = Math.sin(th), f = 1 / Math.cos(Math.PI / n);   // vértices sobre la elipse ampliada: el polígono contiene a la elipse exacta
  for (let k = 0; k <= n; k++) { const t = 2 * Math.PI * k / n, u = f * a * Math.cos(t), v = f * b * Math.sin(t); xs.push(cx + u * c - v * s); ys.push(cy + u * s + v * c); }
  return { x: xs, y: ys };
}
// elipse de confianza normal: p = 0.683 / 0.95 (chi² con 2 g.l.: k = -2 ln(1-p))
function confEllipse(P, p) {
  const n = P.length; if (n < 3) return null;
  let mx = 0, my = 0; for (const q of P) { mx += q[0]; my += q[1]; } mx /= n; my /= n;
  let sxx = 0, syy = 0, sxy = 0; for (const q of P) { const dx = q[0] - mx, dy = q[1] - my; sxx += dx * dx; syy += dy * dy; sxy += dx * dy; }
  sxx /= n - 1; syy /= n - 1; sxy /= n - 1;
  const tr = sxx + syy, det = sxx * syy - sxy * sxy, d = Math.sqrt(Math.max(0, tr * tr / 4 - det));
  const l1 = tr / 2 + d, l2 = tr / 2 - d; if (!(l2 > 1e-12 * Math.max(1, l1))) return null;      // puntos alineados: no hay elipse
  const k = -2 * Math.log(1 - p), th = 0.5 * Math.atan2(2 * sxy, sxx - syy);
  return ellipsePath(mx, my, Math.sqrt(k * l1), Math.sqrt(k * l2), th);
}
// elipse de área mínima que contiene todos los puntos (Khachiyan)
function mveeEllipse(P) {
  const n = P.length; if (n < 3) return null; const dd = 2;
  let u = new Array(n).fill(1 / n), step = 1, it = 0;
  const inv3 = M => { const [a, b, c, d, e, f, g, h, i] = M; const A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g, det = a * A + b * B + c * C; if (Math.abs(det) < 1e-14) return null;
    return [A / det, -(b * i - c * h) / det, (b * f - c * e) / det, B / det, (a * i - c * g) / det, -(a * f - c * d) / det, C / det, -(a * h - b * g) / det, (a * e - b * d) / det]; };
  while (step > 1e-6 && it++ < 3000) {
    const M = new Array(9).fill(0);
    for (let j = 0; j < n; j++) { const q = [P[j][0], P[j][1], 1], w = u[j]; for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) M[r * 3 + c] += w * q[r] * q[c]; }
    const Mi = inv3(M); if (!Mi) return null;
    let jm = 0, mm = -1;
    for (let j = 0; j < n; j++) { const q = [P[j][0], P[j][1], 1]; let s = 0; for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) s += q[r] * Mi[r * 3 + c] * q[c]; if (s > mm) { mm = s; jm = j; } }
    step = (mm - dd - 1) / ((dd + 1) * (mm - 1)); if (!(step > 0)) break;
    u = u.map(w => w * (1 - step)); u[jm] += step;
  }
  let cx = 0, cy = 0; for (let j = 0; j < n; j++) { cx += u[j] * P[j][0]; cy += u[j] * P[j][1]; }
  let sxx = 0, syy = 0, sxy = 0; for (let j = 0; j < n; j++) { const dx = P[j][0] - cx, dy = P[j][1] - cy; sxx += u[j] * dx * dx; syy += u[j] * dy * dy; sxy += u[j] * dx * dy; }
  // A = inv(S)/2 -> semiejes = sqrt(2 * autovalores de S)
  const tr = sxx + syy, det = sxx * syy - sxy * sxy, d = Math.sqrt(Math.max(0, tr * tr / 4 - det));
  const l1 = tr / 2 + d, l2 = tr / 2 - d; if (!(l2 > 1e-12 * Math.max(1, l1))) return null;
  // Khachiyan converge despacio: se ajusta la escala para garantizar que ningún punto quede fuera
  let md = 0; for (let j = 0; j < n; j++) { const dx = P[j][0] - cx, dy = P[j][1] - cy; md = Math.max(md, (syy * dx * dx - 2 * sxy * dx * dy + sxx * dy * dy) / det); }
  const sc = Math.sqrt(Math.max(1, md / dd));
  return ellipsePath(cx, cy, sc * Math.sqrt(2 * l1), sc * Math.sqrt(2 * l2), 0.5 * Math.atan2(2 * sxy, sxx - syy));
}
function groupEllipse(P, mode) { return mode === 'mvee' ? mveeEllipse(P) : confEllipse(P, mode === 'c68' ? 0.6827 : 0.95); }

const SYM3 = { circle: 'circle', square: 'square', diamond: 'diamond', 'triangle-up': 'diamond-open', x: 'x', cross: 'cross', star: 'square-open', hexagon: 'circle-open', 'triangle-down': 'diamond-open', pentagon: 'square-open', 'x-thin-open': 'x' };
const dimsOf = R => R.method === 'pca' ? (parseInt($('dims').value, 10) === 3 ? 3 : 2) : (R.dims === 3 ? 3 : 2);
let P3 = null;
function load3d() {
  if (P3) return P3;
  const keep = window.Plotly; const s = document.createElement('script'); s.textContent = $('gl3dsrc').textContent; document.head.appendChild(s);
  P3 = window.Plotly; window.Plotly = keep; return P3;
}
function render(partial, keepPick) {
  const R = state.result; if (!R) return;
  const { coords, method } = R; let sel = R.sel;
  const D3 = dimsOf(R) === 3;
  let xs, ys, zs = null, xl, yl, zl;
  if (method === 'pca') {
    const a = parseInt($('pcx').value || '0', 10), b = parseInt($('pcy').value || '1', 10), c3 = parseInt($('pcz').value || '2', 10);
    const lab = j => `PC${j + 1} (${(R.P.evr[j] * 100).toFixed(1)} %)`;
    xs = R.P.scores.map(r => r[a]); ys = R.P.scores.map(r => r[b]); xl = lab(a); yl = lab(b);
    if (D3) { zs = R.P.scores.map(r => r[c3]); zl = lab(c3); }
  } else { xs = coords.map(c => c[0]); ys = coords.map(c => c[1]); xl = method.toUpperCase() + '-1'; yl = method.toUpperCase() + '-2'; if (D3) { zs = coords.map(c => c[2]); zl = method.toUpperCase() + '-3'; } }
  const cur = new Set(selected().map(s => s.__i)); const vis = []; R.sel.forEach((s, i) => { if (cur.has(s.__i)) vis.push(i); });
  const marksV = R.marks ? vis.map(i => R.marks[i]) : null; const hidden = R.sel.length - vis.length;
  if (hidden) { xs = vis.map(i => xs[i]); ys = vis.map(i => ys[i]); if (zs) zs = vis.map(i => zs[i]); sel = vis.map(i => R.sel[i]); }
  const cBy = $('colorBy').value, sBy = $('symBy').value;
  const size = +$('msize').value, op = +$('mop').value;
  const hover = sel.map(s => `${s.archivo} · ${s.hoja}<br>tipo: ${s.tipo} · conc: ${s.concentracion} · ${s.portaobjetos} · ${s.medio} · réplica ${s.replica}`);
  const traces = [];
  if (state.numeric.has(cBy) && !$('color2').value) {
    const vals = sel.map(s => (s[cBy] === '' || s[cBy] === undefined ? null : s[cBy]));
    const fin = vals.filter(v => v !== null); const cmin = Math.min(...fin), cmax = Math.max(...fin);
    const symLabs = sBy ? sel.map(s => String(s[sBy] ?? '')) : sel.map(() => '');
    const symCats = [...new Set(symLabs)].sort();
    symCats.forEach((sc, k) => {
      const ids = []; symLabs.forEach((l, i) => { if (l === sc) ids.push(i); });
      traces.push({ x: ids.map(i => xs[i]), y: ids.map(i => ys[i]), mode: 'markers', type: 'scatter', text: ids.map(i => hover[i]), hoverinfo: 'text', customdata: ids.map(i => sel[i].__i),
        name: sBy ? sc : cBy, showlegend: !!sBy,
        marker: { size, opacity: op, color: ids.map(i => vals[i]), cmin, cmax, colorscale: 'Viridis', showscale: k === 0, colorbar: { title: cBy, thickness: 12 }, symbol: SYMBOLS[k % SYMBOLS.length], line: { width: 0.5, color: '#fff' } } });
    });
  } else {
    const labs = colorLabels(sel); const cats = [...new Set(labs)].sort((a, b) => sortKey(a).localeCompare(sortKey(b), undefined, { numeric: true }));
    const pal = paletteFor(cats, ['concentracion', 'replica'].includes(cBy) && !$('color2').value);
    const symLabs = sBy ? sel.map(s => String(s[sBy] ?? '')) : sel.map(() => '');
    const symCats = [...new Set(symLabs)].sort(); const sym = {}; symCats.forEach((c, i) => sym[c] = SYMBOLS[i % SYMBOLS.length]);
    if ($('ell').checked && !D3) {
      for (const c of cats) {
        const P = []; labs.forEach((l, i) => { if (l === c) P.push([xs[i], ys[i]]); });
        const path = groupEllipse(P, $('ellMode').value); if (!path) continue;
        traces.push({ x: path.x, y: path.y, type: 'scatter', mode: 'lines', fill: 'toself', fillcolor: hexRgba(pal[c], +$('ellOp').value), line: { color: hexRgba(pal[c], 0.55), width: 1 },
          hoverinfo: 'skip', showlegend: false, legendgroup: c, name: 'elipse ' + c, cliponaxis: true });
      }
    }
    for (const c of cats) for (const sc of symCats) {
      const ids = []; labs.forEach((l, i) => { if (l === c && symLabs[i] === sc) ids.push(i); });
      if (!ids.length) continue;
      traces.push({ x: ids.map(i => xs[i]), y: ids.map(i => ys[i]), mode: 'markers', type: 'scatter', name: (c === '' ? '(vacío)' : c) + (sBy ? ` · ${sc}` : ''),
        text: ids.map(i => hover[i]), hoverinfo: 'text', legendgroup: c, customdata: ids.map(i => sel[i].__i),
        marker: { size, opacity: op, color: pal[c], symbol: sym[sc], line: { width: 0.6, color: '#fff' } } });
    }
  }
  if (marksV) {
    const ids = []; marksV.forEach((f, i) => { if (f.reasons.length) ids.push(i); });
    if (ids.length) traces.push({ x: ids.map(i => xs[i]), y: ids.map(i => ys[i]), mode: 'markers', type: 'scatter', name: 'outlier (marcado)', text: ids.map(i => hover[i] + '<br>' + marksV[i].reasons.join(', ')), hoverinfo: 'text', customdata: ids.map(i => sel[i].__i), marker: { symbol: 'x-thin-open', size: size + 8, color: '#d92d20', line: { width: 2, color: '#d92d20' } } });
  }
  const infoTxt = method === 'pca' ? `PCA · ${xl}, ${yl}${D3 ? ', ' + zl : ''}` : R.info;
  const title = `${infoTxt} · ${sel.length} espectros${hidden ? ' (sin recalcular)' : ''}${R.dropped ? ` (${R.dropped} outliers descartados)` : ''}<br><sup>${pipelineText(R.opts)}</sup>`;
  const lay = Object.assign(layoutBase(title), { xaxis: { title: xl, zeroline: false }, yaxis: { title: yl, zeroline: false } });
  if (state.numeric.has(cBy) && !$('color2').value && sBy) lay.legend = { x: 1.12, font: { size: 11 } };
  if (method !== 'pca') { lay.xaxis.showticklabels = false; lay.yaxis.showticklabels = false; }
  const show3 = D3; $('plot').style.display = show3 ? 'none' : ''; $('plot3d').style.display = show3 ? '' : 'none';
  $('dragMode').style.display = show3 ? 'none' : '';
  if (!show3) {
    if (!keepPick) state.selRev = (state.selRev || 0) + 1;   // nueva revisión = Plotly olvida el contorno del lazo/caja y el resaltado
    lay.dragmode = $('dragMode').value; lay.uirevision = R.secs; lay.selectionrevision = state.selRev;
    Plotly.react('plot', traces, lay, plotConfig);
    hookPlot(); if (!keepPick) setPick([]);
    return;
  }
  // ---- 3D: scatter3d (Plotly con WebGL, cargado la primera vez que se usa)
  const zById = new Map(); sel.forEach((s, i) => zById.set(s.__i, zs[i]));
  for (const t of traces) {
    t.type = 'scatter3d'; t.z = t.customdata.map(id => zById.get(id));
    t.marker.symbol = SYM3[t.marker.symbol] || 'circle'; t.marker.size = Math.max(2, Math.round(t.marker.size * 0.6));
    if (t.marker.line) t.marker.line = { width: 0.5, color: t.marker.symbol === 'x' ? t.marker.color : '#fff' };
  }
  const pk = new Set(state.pick);
  if (pk.size) { const ids = []; sel.forEach((s, i) => { if (pk.has(s.__i)) ids.push(i); });
    traces.push({ type: 'scatter3d', mode: 'markers', x: ids.map(i => xs[i]), y: ids.map(i => ys[i]), z: ids.map(i => zs[i]), name: 'seleccionados', hoverinfo: 'skip', customdata: ids.map(i => sel[i].__i), marker: { symbol: 'circle-open', size: size + 4, color: '#111', line: { width: 3, color: '#111' }, opacity: 1 } }); }
  const ax = (t) => ({ title: { text: t }, zeroline: false, showticklabels: method === 'pca', backgroundcolor: '#fafafa' });
  const l3 = { title: lay.title, margin: { l: 0, r: 0, t: 50, b: 0 }, paper_bgcolor: '#fff', legend: lay.legend || { font: { size: 11 } }, hovermode: 'closest', font: lay.font,
    scene: { xaxis: ax(xl), yaxis: ax(yl), zaxis: ax(zl), aspectmode: 'cube' }, uirevision: R.secs };
  const PL3 = load3d();
  PL3.react('plot3d', traces, l3, plotConfig);
  hookPlot3(PL3); if (!keepPick) setPick([]);
  PL3.Plots.resize($('plot3d'));
}

function renderSpectra() {
  const R = state.result; if (!R) return;
  const { sel, pp } = R; const x = pp.x, idx = pp.idx;
  const labs = colorLabels(sel); const cats = [...new Set(labs)].sort((a, b) => sortKey(a).localeCompare(sortKey(b), undefined, { numeric: true }));
  const pal = paletteFor(cats, ['concentracion'].includes($('colorBy').value) && !$('color2').value);
  const mode = $('specMode').value;
  const xsAll = []; // con huecos
  for (let i = 0; i < x.length; i++) { if (i > 0 && idx[i] - idx[i - 1] > 1) xsAll.push(null); xsAll.push(x[i]); }
  const withGaps = arr => { const o = []; for (let i = 0; i < arr.length; i++) { if (i > 0 && idx[i] - idx[i - 1] > 1) o.push(null); o.push(arr[i]); } return o; };
  const traces = [];
  for (const c of cats) {
    const ids = []; labs.forEach((l, i) => { if (l === c) ids.push(i); });
    if (mode === 'mean') {
      const m = new Float64Array(x.length); for (const i of ids) for (let j = 0; j < x.length; j++) m[j] += pp.X[i][j] / ids.length;
      traces.push({ x: xsAll, y: withGaps(m), type: 'scatter', mode: 'lines', name: `${c} (n=${ids.length})`, line: { color: pal[c], width: 1.8 } });
    } else {
      const X = [], Yv = [];
      for (const i of ids) { X.push(...xsAll, null); Yv.push(...withGaps(pp.X[i]), null); }
      traces.push({ x: X, y: Yv, type: 'scattergl', mode: 'lines', name: `${c} (n=${ids.length})`, line: { color: pal[c], width: 0.8 }, opacity: 0.55, hoverinfo: 'name' });
    }
  }
  const lay = Object.assign(layoutBase(`Espectros preprocesados<br><sup>${pipelineText(R.opts)}</sup>`), { xaxis: { title: 'número de onda (cm⁻¹)', autorange: 'reversed' }, yaxis: { title: 'señal preprocesada' } });
  Plotly.react('spec', traces, lay, Object.assign({}, plotConfig, { toImageButtonOptions: { format: 'png', scale: 3, filename: 'ftir_espectros' } }));
}

function renderPCA() {
  const R = state.result; if (!R) return;
  const n = Math.min(15, R.P.evr.length);
  const cum = []; R.P.evr.slice(0, n).reduce((a, v, i) => (cum[i] = a + v, a + v), 0);
  Plotly.react('scree', [
    { x: Array.from({ length: n }, (_, i) => 'PC' + (i + 1)), y: R.P.evr.slice(0, n).map(v => v * 100), type: 'bar', name: 'varianza %', marker: { color: '#1f6feb' } },
    { x: Array.from({ length: n }, (_, i) => 'PC' + (i + 1)), y: cum.map(v => v * 100), type: 'scatter', mode: 'lines+markers', name: 'acumulada %', line: { color: '#d55e00' } },
  ], Object.assign(layoutBase('Varianza explicada'), { yaxis: { title: '%', range: [0, 100] } }), plotConfig);
  renderLoad();
}
function renderLoad() {
  const R = state.result; if (!R) return;
  const j = parseInt($('loadPC').value || '0', 10); const x = R.pp.x, idx = R.pp.idx;
  const xs = [], ys = []; for (let i = 0; i < x.length; i++) { if (i > 0 && idx[i] - idx[i - 1] > 1) { xs.push(null); ys.push(null); } xs.push(x[i]); ys.push(R.P.loadings[j][i]); }
  Plotly.react('load', [{ x: xs, y: ys, type: 'scatter', mode: 'lines', line: { color: '#1f6feb' }, name: 'carga' }],
    Object.assign(layoutBase(`Cargas de PC${j + 1}`), { xaxis: { title: 'número de onda (cm⁻¹)', autorange: 'reversed' }, yaxis: { title: 'carga' } }), plotConfig);
}

function renderDiag() {
  const R = state.result; if (!R) return;
  const rows = Object.entries(R.sil).filter(([, v]) => v).sort((a, b) => b[1].value - a[1].value);
  const html = `<div class="note"><b>Silhouette por variable</b>, calculada en el espacio de ${R.k > 0 ? R.k + ' componentes principales' : 'todo el espectro'} (no en el gráfico 2D).
  Va de −1 a 1: valores altos indican que esa variable agrupa bien los espectros. Un valor alto de <i>archivo</i> o <i>fecha</i> sugiere que los datos se organizan por día de medición,
  y no por la variable biológica. Es una guía exploratoria: no usa validación cruzada y las variables están correlacionadas entre sí (cada día tiene concentraciones distintas).</div>
  <table><tr><th>variable</th><th>silhouette medio</th><th>grupos</th><th>espectros usados</th><th>excluidos (grupos de 1)</th></tr>
  ${rows.map(([c, v]) => `<tr><td>${c}</td><td>${v.value.toFixed(3)}</td><td>${v.groups}</td><td>${v.n}</td><td>${v.excluded}</td></tr>`).join('')}</table>
  <p class="hint">Preprocesamiento: ${pipelineText(R.opts)} · ${R.sel.length} espectros · ${R.info}</p>`;
  $('diag').innerHTML = html;
}

function updateTable() {
  const rows = (state.result ? state.result.sel : selected()).slice(0, 1500);
  const cols = state.cols;
  $('tbl').innerHTML = `<div class="hint">${rows.length} filas${rows.length === 1500 ? ' (se muestran las primeras 1500)' : ''}</div><div style="overflow:auto;max-height:calc(100vh - 230px)"><table><tr><th>hoja</th>${cols.map(c => `<th>${c}</th>`).join('')}</tr>${rows.map(s => `<tr><td>${s.hoja}</td>${cols.map(c => `<td>${s[c] ?? ''}</td>`).join('')}</tr>`).join('')}</table></div>`;
}

/* ---------- exportar / ajustes ---------- */
function download(name, text, type) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }
function exportCSV() {
  const R = state.result; if (!R) { status('Calcula primero.'); return; }
  const cols = state.cols; const esc = v => { v = v ?? ''; v = String(v); return /[",\n;]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
  const npc = Math.min(5, R.P.scores[0].length);
  const d3 = dimsOf(R) === 3;
  const head = ['hoja', ...cols, 'dim1', 'dim2', ...(d3 ? ['dim3'] : []), ...Array.from({ length: npc }, (_, i) => 'PC' + (i + 1))];
  const lines = [head.join(',')];
  R.sel.forEach((s, i) => {
    const c = R.method === 'pca' ? [R.P.scores[i][0], R.P.scores[i][1], R.P.scores[i][2]] : R.coords[i];
    lines.push([s.hoja, ...cols.map(k => s[k]), c[0], c[1], ...(d3 ? [c[2]] : []), ...Array.from({ length: npc }, (_, j) => R.P.scores[i][j])].map(esc).join(','));
  });
  download('ftir_embedding.csv', lines.join('\n'), 'text/csv');
}
function collectCfg() {
  const o = {}; document.querySelectorAll('.cfg').forEach(e => { o[e.id] = e.type === 'checkbox' ? e.checked : e.value; });
  o.__blocks = state.blocks; o.__groupCols = [...state.groupCols];
  o.__filters = Object.fromEntries(Object.entries(state.filters).map(([c, s]) => [c, [...s]]));
  o.__excluded = [...state.excluded].map(i => state.spectra[i]).filter(Boolean).map(s => s.archivo + '||' + s.hoja);
  return o;
}
function saveCfg() { download('ftir_ajustes.json', JSON.stringify(collectCfg(), null, 1), 'application/json'); }
function setVal(id, v) {
  const e = $(id); if (!e) return;
  if (e.type === 'checkbox') { e.checked = !!v; e.dispatchEvent(new Event('change')); }
  else if (e.tagName === 'SELECT') { if ([...e.options].some(op => op.value === String(v))) e.value = String(v); }
  else e.value = v;
}
function applyCfg(o, quiet) {
  for (const [k, v] of Object.entries(o)) if (!k.startsWith('__') && $(k)) setVal(k, v);
  if (o.__blocks) setBlocks(o.__blocks.map(b => ({ ...b, id: bid++ })));
  if (o.__groupCols) { state.groupCols = new Set(o.__groupCols); buildGroupCols(); }
  if (o.__filters) for (const [c, vs] of Object.entries(o.__filters)) if (state.filters[c]) for (const v of Object.keys(state.fcb[c])) setFilter(c, v, vs.includes(v), true);
  if (o.__excluded) { const keys = new Set(o.__excluded); state.excluded = new Set(state.spectra.filter(s => keys.has(s.archivo + '||' + s.hoja)).map(s => s.__i)); }
  if (o.__filters || o.__excluded) onSelChange(true);
  $('oK').readOnly = $('oKA').checked; toggleBoxes(); refreshAuto(); if (!quiet) log('Ajustes cargados.');
}
async function loadCfg(f) { applyCfg(JSON.parse(await f.text())); }
function toggleBoxes() { const m = $('method').value; $('tsneBox').style.display = m === 'tsne' ? '' : 'none'; $('umapBox').style.display = m === 'umap' ? '' : 'none'; refreshAuto(); }


let hooked = false;
function hookPlot() {
  if (hooked) return; hooked = true;
  const pl = $('plot');
  pl.on('plotly_selected', ev => {
    const ids = new Set(); if (ev && ev.points) for (const p of ev.points) if (p.customdata !== undefined) ids.add(p.customdata);
    setPick([...ids]);
  });
  pl.on('plotly_deselect', () => setPick([]));
}
let hooked3 = false, lastClick3 = 0;
function hookPlot3(PL3) {
  if (hooked3) return; hooked3 = true;
  $('plot3d').on('plotly_click', ev => {
    if (!ev || !ev.points || !ev.points.length) return;
    const now = Date.now(); if (now - lastClick3 < 350) return; lastClick3 = now;   // un clic físico puede emitir varios eventos
    const p = ev.points[0]; let id = p.customdata;
    if (id === undefined) { const t = $('plot3d').data[p.curveNumber]; id = t && t.customdata ? t.customdata[p.pointNumber] : undefined; }
    if (id === undefined) return;
    const s = new Set(state.pick); s.has(id) ? s.delete(id) : s.add(id);
    setPick([...s]);
    setTimeout(() => render(false, true), 0);   // fuera del manejador de WebGL para evitar re-entradas
  });
}
function excludePick(onlyKeep) {
  const pick = new Set(state.pick); if (!pick.size) return;
  if (onlyKeep) { for (const s of selected()) if (!pick.has(s.__i)) state.excluded.add(s.__i); }
  else for (const i of pick) state.excluded.add(i);
  state.pick = []; onSelChange();
}


/* ---------- almacenamiento en el navegador (IndexedDB) ---------- */
const idb = () => new Promise((res, rej) => { const r = indexedDB.open('ftir_dash', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
async function idbSet(k, v) { const db = await idb(); return new Promise((res, rej) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').put(v, k); tx.oncomplete = () => { db.close(); res(); }; tx.onerror = tx.onabort = () => rej(tx.error); }); }
async function idbGet(k) { const db = await idb(); return new Promise((res, rej) => { const q = db.transaction('kv').objectStore('kv').get(k); q.onsuccess = () => { db.close(); res(q.result); }; q.onerror = () => rej(q.error); }); }
async function idbDel(k) { const db = await idb(); return new Promise((res, rej) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').delete(k); tx.oncomplete = () => { db.close(); res(); }; tx.onerror = () => rej(tx.error); }); }
const hasIDB = () => { try { return !!window.indexedDB; } catch (e) { return false; } };
let restoring = false, saveDataT = null, lastCfgSnap = '', persistOK = hasIDB();
function setPersist(text, ok) {
  $('persistInfo').textContent = text; const b = $('persistBadge');
  b.textContent = (ok === true ? '✔ ' : ok === false ? '⚠ ' : '') + text; b.className = 'badge' + (ok === true ? ' ok' : ok === false ? ' warn' : '');
}
const NOSTORE = 'Este navegador o ventana no permite guardar datos: usa «Guardar sesión (.json)» para no perderlos al recargar.';
function saveDataSoon() {
  if (restoring || !persistOK) return;
  clearTimeout(saveDataT);
  saveDataT = setTimeout(async () => {
    try {
      if (!state.spectra.length) { await idbDel('data'); setPersist('Guardado automático activo (sin datos)', true); return; }
      const sp = state.spectra.map(s => ({ ...s, x: Float64Array.from(s.x), y: Float64Array.from(s.y) }));
      await idbSet('data', { v: 1, saved: Date.now(), spectra: sp });
      setPersist(`${sp.length} espectros guardados en este navegador`, true);
    } catch (e) { persistOK = false; setPersist(NOSTORE, false); log('No se pudo guardar en el navegador: ' + e.message, true); }
  }, 400);
}
async function restoreSaved() {
  if (persistOK) { try { (await idb()).close(); } catch (e) { persistOK = false; } }
  if (!persistOK) { setPersist(NOSTORE, false); return; }
  try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist(); } catch (e) { /* opcional */ }
  setPersist('Guardado automático activo (sin datos guardados)', true);
  try {
    const d = await idbGet('data');
    if (d && d.spectra && d.spectra.length) {
      restoring = true;
      state.spectra = d.spectra.map((s, i) => ({ ...s, x: Array.from(s.x), y: Array.from(s.y), __i: i }));
      afterDataChange(); restoring = false;
      const when = new Date(d.saved).toLocaleString();
      log(`Datos restaurados desde este navegador: ${state.spectra.length} espectros (guardados el ${when}).`);
      setPersist(`${state.spectra.length} espectros restaurados (guardados el ${when})`, true);
    }
    const c = await idbGet('cfg'); if (c) { applyCfg(JSON.parse(c), true); lastCfgSnap = c; }
  } catch (e) { restoring = false; persistOK = false; setPersist(NOSTORE, false); log('No se pudieron restaurar los datos guardados: ' + e.message, true); }
  setInterval(async () => {          // guarda los ajustes cuando cambian
    try { const snap = JSON.stringify(collectCfg()); if (snap !== lastCfgSnap) { await idbSet('cfg', snap); lastCfgSnap = snap; } } catch (e) { /* sin almacenamiento */ }
  }, 1500);
}

/* ---------- sesión en archivo (respaldo / otro equipo) ---------- */
function f64ToB64(arr) { const u8 = new Uint8Array(Float64Array.from(arr).buffer); let s = ''; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); }
function b64ToF64(b) { const s = atob(b); const u8 = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u8[i] = s.charCodeAt(i); return Array.from(new Float64Array(u8.buffer)); }
function saveSession() {
  if (!state.spectra.length) { status('No hay datos que guardar.'); return; }
  const axes = [], axKey = new Map();
  const spectra = state.spectra.map(s => {
    const k = s.x.length + ':' + s.x[0] + ':' + s.x[s.x.length - 1]; if (!axKey.has(k)) { axKey.set(k, axes.length); axes.push(f64ToB64(s.x)); }
    const { x, y, ...meta } = s; return { ...meta, axis: axKey.get(k), y: f64ToB64(y) };
  });
  download('ftir_sesion.json', JSON.stringify({ kind: 'ftir-session', v: 1, saved: Date.now(), axes, spectra, cfg: collectCfg() }), 'application/json');
  log(`Sesión guardada: ${spectra.length} espectros.`);
}
async function loadSession(file) {
  try {
    const o = JSON.parse(await file.text()); if (o.kind !== 'ftir-session') throw new Error('no es un archivo de sesión');
    const axes = o.axes.map(b64ToF64);
    state.spectra = o.spectra.map((s, i) => { const { axis, y, ...meta } = s; return { ...meta, x: axes[axis].slice(), y: b64ToF64(y), __i: i }; });
    state.excluded = new Set(); state.result = null; state.base = null; state.lastOut = null; state.runSig = null; $('stale').style.display = 'none';
    afterDataChange(); if (o.cfg) applyCfg(o.cfg, true);
    log(`Sesión abierta: ${state.spectra.length} espectros (guardada el ${new Date(o.saved).toLocaleString()}).`);
  } catch (e) { log('No se pudo abrir la sesión: ' + e.message, true); }
}

/* ---------- eventos ---------- */
const drop = $('drop');
drop.addEventListener('click', () => $('files').click());
$('files').addEventListener('change', e => { loadFiles(e.target.files); e.target.value = ''; });
['dragover', 'dragenter'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => { if (e.dataTransfer.files.length) loadFiles(e.dataTransfer.files); });
document.body.addEventListener('dragover', e => e.preventDefault()); document.body.addEventListener('drop', e => { if (!drop.contains(e.target) && e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) { e.preventDefault(); loadFiles(e.dataTransfer.files); } });
$('metaBtn').addEventListener('click', () => $('metaFile').click());
$('metaFile').addEventListener('change', e => { if (e.target.files[0]) loadMeta(e.target.files[0]); e.target.value = ''; });
$('resetBtn').addEventListener('click', () => { idbDel('data').catch(() => {}); if (persistOK) setPersist('Guardado automático activo (sin datos)', true); state.spectra = []; state.excluded.clear(); state.runSig = null; $('stale').style.display = 'none'; state.result = null; state.base = null; state.lastOut = null; $('log').innerHTML = ''; afterDataChange(); ['plot', 'spec', 'scree', 'load', 'oPlot1', 'oPlot2'].forEach(i => Plotly.purge(i)); if (P3) P3.purge('plot3d'); $('plot').style.display = ''; $('plot3d').style.display = 'none'; $('diag').textContent = 'Calcula primero.'; $('tbl').textContent = 'Sin datos.'; });
$('runBtn').addEventListener('click', run);
$('runBtn2').addEventListener('click', () => { if (!$('runBtn2').disabled) run(); });
$('stopBtn').addEventListener('click', () => { state.stop = true; });
$('stopBtn2').addEventListener('click', () => { state.stop = true; });
$('method').addEventListener('change', toggleBoxes);
for (const id of ['colorBy', 'color2', 'symBy', 'msize', 'mop', 'pcx', 'pcy', 'ell', 'ellMode', 'ellOp']) $(id).addEventListener('input', () => { render(); if (['colorBy', 'color2'].includes(id)) renderSpectra(); });
$('specMode').addEventListener('input', renderSpectra);
$('loadPC').addEventListener('input', renderLoad);
$('csvOut').addEventListener('click', exportCSV);
$('cfgSave').addEventListener('click', saveCfg);
$('cfgLoad').addEventListener('click', () => $('cfgFile').click());
$('cfgFile').addEventListener('change', e => { if (e.target.files[0]) loadCfg(e.target.files[0]); e.target.value = ''; });
document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => {
  document.querySelectorAll('.tab').forEach(x => x.classList.toggle('on', x === t));
  document.querySelectorAll('.pane').forEach(p => p.classList.toggle('on', p.id === t.dataset.p));
  setTimeout(() => { ['plot', 'spec', 'scree', 'load', 'oPlot1', 'oPlot2'].forEach(i => { const e = $(i); if (e && e.data) Plotly.Plots.resize(e); }); if (P3 && $('plot3d').data) P3.Plots.resize($('plot3d')); }, 30);
}));
state.blocks = PRESETS.d2snv(); renderBlocks(); toggleBoxes(); fillSelectors(); refreshAuto(); guiaRefresh();
restoreSaved();
window.__ftir = { state, selected, groupEllipse, run, loadFiles, loadMeta, setBlocks, PRESETS, adviceList, previewOutliers, vaporModel }; // para pruebas
