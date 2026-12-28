// Núcleo de cálculo del dashboard FTIR: lectura JASCO, preprocesamiento, PCA, t-SNE, UMAP, diagnóstico.
import { SVD } from 'ml-matrix';
import { UMAP } from 'umap-js';

/* ---------- utilidades ---------- */
export function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export function gaussian(rng) {
  let u = 0, v = 0;
  while (u === 0) u = rng();
  while (v === 0) v = rng();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}
function num(v) {
  if (typeof v === 'number') return v;
  if (v === null || v === undefined) return NaN;
  const s = String(v).trim().replace(',', '.');
  if (!/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(s)) return NaN;
  return parseFloat(s);
}

/* ---------- lectura de una hoja JASCO ---------- */
export function parseSheetRows(rows) {
  let idx = -1;
  for (let i = 0; i < Math.min(rows.length, 60); i++) {
    if (rows[i] && String(rows[i][0]).trim().toUpperCase() === 'XYDATA') { idx = i; break; }
  }
  if (idx < 0) return null;
  const header = {};
  for (let i = 0; i < idx; i++) {
    const r = rows[i]; if (!r) continue;
    const k = String(r[0] ?? '').trim();
    if (k) header[k.toUpperCase()] = r[1] === undefined ? '' : String(r[1]).trim();
  }
  const xs = [], ys = [];
  let j = idx + 1;
  for (; j < rows.length; j++) {
    const r = rows[j]; if (!r) break;
    const x = num(r[0]), y = num(r[1]);
    if (Number.isNaN(x) || Number.isNaN(y)) break;
    xs.push(x); ys.push(y);
  }
  if (xs.length < 10) return null;
  const footer = {};
  for (; j < rows.length; j++) {
    const r = rows[j]; if (!r) continue;
    const k = String(r[0] ?? '').trim();
    if (k) footer[k] = r[1] === undefined ? '' : String(r[1]).trim();
  }
  return { x: Float64Array.from(xs), y: Float64Array.from(ys), header, footer };
}

export function jascoDate(h) {
  const d = (h && h.DATE) || '';
  let m = d.match(/^(\d{2})\/(\d{2})\/(\d{2})$/); // aa/mm/dd
  if (m) return `20${m[1]}-${m[2]}-${m[3]}`;
  m = d.match(/^(\d{4})[-/](\d{2})[-/](\d{2})$/);
  if (m) return `${m[1]}-${m[2]}-${m[3]}`;
  return d;
}

/* ---------- metadatos desde el nombre de la hoja ---------- */
export function parseName(sheet) {
  const s = String(sheet).toUpperCase().replace(/\s+/g, ' ').trim();
  const portaobjetos = s.includes('MIRRIR') ? 'MIRRIR' : (s.includes('NORMAL') ? 'NORMAL' : 'sin indicar');
  /* 1512 guarda cada espectro DOS veces, en versión ORIGINAL y CORREGIDA. Ocho de sus hojas escriben «ORIGINA;»:
     es un error de tipeo de la planilla, no una tercera versión. El resto de las planillas no lleva versión. */
  const version = /CORREG/.test(s) ? 'CORREGIDO' : (/ORIGINA/.test(s) ? 'ORIGINAL' : '');
  /* El sufijo de versión va DESPUÉS del número de réplica («ST 10E7 MIRRIR 1 CORREGIDO»): hay que quitarlo
     antes de buscar la réplica al final del nombre, o se perdería. */
  const b = s.replace(/\s*(CORREGIDO|ORIGINAL|ORIGINA;?)\s*$/, '').trim();
  let medio = '';
  if (/(^|[^A-Z])(BPW|BWP)(?![A-Z])/.test(b)) medio = 'BPW';
  else if (/(^|[^A-Z])(SF|SUERO)(?![A-Z])/.test(b)) medio = 'SF';
  else if (b.includes('JUGO')) medio = 'jugo';
  let tipo = 'otro';
  if (b.includes('BLANCO') || /^(BPW|BWP)\b/.test(b)) tipo = 'Blanco';
  else if (/^PO\b/.test(b)) tipo = 'Portaobjetos vacío';   /* UC CHRISTUS: portaobjetos sin depósito */
  else if (b.includes('JUGO')) tipo = 'Jugo de pollo';
  else if (b.startsWith('ENJUAGUE CON ST')) tipo = 'Enjuague inoculado con ST';
  else if (b.startsWith('ENJUAGUE')) tipo = 'Enjuague';
  else if (b.startsWith('STEC') || b.startsWith('MEZCLA')) tipo = 'Mezcla ST+EC';
  else if (/^ST\b/.test(b)) tipo = 'Salmonella (ST)';
  else if (/^EC\b/.test(b)) tipo = 'E. coli (EC)';
  else if (/^(PLUMAS|EVISCERADA|FR[IÍ]A)\b/.test(b))   /* 2212: lavados de carcasa */
    tipo = 'Lavado carcasa ' + (b[0] === 'P' ? 'con plumas' : b[0] === 'E' ? 'eviscerada' : 'fría') + (/\bFILTRAD[OA]\b/.test(b) ? ' (filtrado)' : '');
  let conc = '';
  const m = b.match(/10E(\d)(?:-(\d))?/);
  if (m) conc = m[2] ? `${m[1]}-${m[2]}` : m[1];
  let replica = '';
  const r = b.match(/[ _](\d+(?:\.\d+)?)$/) || b.match(/(\d+(?:\.\d+)?)$/);
  if (r) replica = r[1];
  return { tipo, concentracion: conc, portaobjetos, medio, replica, version };
}

/* ---------- eje común ---------- */
export function toCommonAxis(spectra) {
  const ref = spectra[0].x;
  const out = []; let resampled = 0;
  for (const s of spectra) {
    if (s.x.length === ref.length) {
      let ok = true;
      for (let i = 0; i < ref.length; i += 37) if (Math.abs(s.x[i] - ref[i]) > 1e-3) { ok = false; break; }
      if (ok) { out.push(s.y); continue; }
    }
    resampled++;
    const y = new Float64Array(ref.length);
    let k = 0;
    const asc = s.x[0] < s.x[s.x.length - 1];
    for (let i = 0; i < ref.length; i++) {
      const xv = ref[i];
      if (asc) {
        while (k < s.x.length - 2 && s.x[k + 1] < xv) k++;
        const t = (xv - s.x[k]) / (s.x[k + 1] - s.x[k]);
        y[i] = s.y[k] + t * (s.y[k + 1] - s.y[k]);
      } else {
        // eje descendente: búsqueda simple
        let kk = 0; while (kk < s.x.length - 2 && s.x[kk + 1] > xv) kk++;
        const t = (xv - s.x[kk]) / (s.x[kk + 1] - s.x[kk]);
        y[i] = s.y[kk] + t * (s.y[kk + 1] - s.y[kk]);
      }
    }
    out.push(y);
  }
  return { x: ref, Y: out, resampled };
}

/* ---------- Savitzky–Golay (equivalente a scipy mode='interp') ---------- */
function solveSym(A, B) { // A (n×n), B (n×m) -> A^-1 B por Gauss-Jordan
  const n = A.length, m = B[0].length;
  const M = A.map((r, i) => [...r, ...B[i]]);
  for (let c = 0; c < n; c++) {
    let p = c; for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
    [M[c], M[p]] = [M[p], M[c]];
    const d = M[c][c];
    for (let k = c; k < n + m; k++) M[c][k] /= d;
    for (let r = 0; r < n; r++) if (r !== c) { const f = M[r][c]; if (f) for (let k = c; k < n + m; k++) M[r][k] -= f * M[c][k]; }
  }
  return M.map(r => r.slice(n));
}
const fact = n => (n <= 1 ? 1 : n * fact(n - 1));

export function savgolCoeffs(w, p) { // C = (AᵀA)⁻¹Aᵀ, (p+1)×w, t = -m..m
  const m = (w - 1) / 2;
  const A = []; for (let i = 0; i < w; i++) { const t = i - m; A.push(Array.from({ length: p + 1 }, (_, j) => Math.pow(t, j))); }
  const AtA = Array.from({ length: p + 1 }, (_, a) => Array.from({ length: p + 1 }, (_, b) => { let s = 0; for (let i = 0; i < w; i++) s += A[i][a] * A[i][b]; return s; }));
  const At = Array.from({ length: p + 1 }, (_, a) => A.map(r => r[a]));
  return solveSym(AtA, At);
}

export function savgol(y, w, p, d, h) {
  const n = y.length, m = (w - 1) / 2;
  if (w > n) throw new Error('Ventana SG mayor que el número de puntos');
  if (p >= w) throw new Error('El orden del polinomio debe ser menor que la ventana');
  const C = savgolCoeffs(w, p);
  const out = new Float64Array(n);
  const hd = Math.pow(h, d), fd = fact(d);
  // interior
  const ker = C[d].map(v => v * fd / hd);
  for (let i = m; i < n - m; i++) {
    let s = 0; for (let k = 0; k < w; k++) s += ker[k] * y[i - m + k];
    out[i] = s;
  }
  // bordes: ajuste polinómico sobre los primeros/últimos w puntos
  const edge = (start, positions) => {
    const c = new Array(p + 1).fill(0);
    for (let j = 0; j <= p; j++) { let s = 0; for (let k = 0; k < w; k++) s += C[j][k] * y[start + k]; c[j] = s; }
    for (const pos of positions) {
      const t = pos - start - m; let v = 0;
      for (let j = d; j <= p; j++) v += c[j] * (fact(j) / fact(j - d)) * Math.pow(t, j - d);
      out[pos] = v / hd;
    }
  };
  const left = []; for (let i = 0; i < m; i++) left.push(i);
  const right = []; for (let i = n - m; i < n; i++) right.push(i);
  edge(0, left); edge(n - w, right);
  return out;
}

/* ---------- línea base ---------- */
export function rubberBand(x, y) { // casco convexo inferior
  const n = x.length; const idx = [];
  for (let i = 0; i < n; i++) {
    while (idx.length >= 2) {
      const a = idx[idx.length - 2], b = idx[idx.length - 1];
      const cross = (x[b] - x[a]) * (y[i] - y[a]) - (y[b] - y[a]) * (x[i] - x[a]);
      if (cross <= 0) idx.pop(); else break;
    }
    idx.push(i);
  }
  const base = new Float64Array(n);
  for (let k = 0; k < idx.length - 1; k++) {
    const a = idx[k], b = idx[k + 1];
    for (let i = a; i <= b; i++) base[i] = y[a] + (y[b] - y[a]) * (x[i] - x[a]) / (x[b] - x[a]);
  }
  return base;
}

/* ---------- recorte ---------- */
export function parseRanges(str) {
  const out = [];
  for (const part of String(str).split(/[,;]+/)) {
    const m = part.trim().match(/^(-?\d+(?:\.\d+)?)\s*[-–a]\s*(-?\d+(?:\.\d+)?)$/);
    if (!m) { if (part.trim()) throw new Error(`Rango no válido: "${part.trim()}" (use 1800-900)`); continue; }
    const a = parseFloat(m[1]), b = parseFloat(m[2]);
    out.push([Math.min(a, b), Math.max(a, b)]);
  }
  if (!out.length) throw new Error('Indique al menos un rango, por ejemplo 1800-900');
  return out;
}
export function cropIndices(x, ranges) {
  const idx = [];
  for (let i = 0; i < x.length; i++) for (const [a, b] of ranges) if (x[i] >= a && x[i] <= b) { idx.push(i); break; }
  return idx;
}

/* ---------- normalización / scatter ---------- */
function polyBasis(x, order) {
  const mn = Math.min(...x), mx = Math.max(...x), c = (mx + mn) / 2, hw = (mx - mn) / 2 || 1;
  return Array.from({ length: order + 1 }, (_, j) => Array.from(x, v => Math.pow((v - c) / hw, j)));
}
function lstsq(cols, y) { // mínimos cuadrados con ecuaciones normales
  const k = cols.length, n = y.length;
  const AtA = Array.from({ length: k }, () => new Array(k).fill(0)); const Aty = new Array(k).fill(0);
  for (let a = 0; a < k; a++) {
    for (let b = a; b < k; b++) { let s = 0; for (let i = 0; i < n; i++) s += cols[a][i] * cols[b][i]; AtA[a][b] = AtA[b][a] = s; }
    let s = 0; for (let i = 0; i < n; i++) s += cols[a][i] * y[i]; Aty[a] = s;
  }
  return solveSym(AtA, Aty.map(v => [v])).map(r => r[0]);
}

export function normalizeMatrix(X, x, opt) {
  const n = X.length, p = X[0].length;
  const out = X.map(r => Float64Array.from(r));
  const method = opt.method;
  if (method === 'none') return out;
  if (method === 'msc' || method === 'emsc') {
    const ref = new Float64Array(p);
    for (const r of X) for (let i = 0; i < p; i++) ref[i] += r[i] / n;
    const order = method === 'msc' ? 0 : (opt.emscOrder ?? 2);
    const poly = method === 'emsc' ? polyBasis(x, order).slice(1) : []; // sin el término constante (ya incluido)
    const ones = new Float64Array(p).fill(1);
    for (let s = 0; s < n; s++) {
      const cols = [ones, ref, ...poly];
      const c = lstsq(cols, X[s]);
      const b = c[1] || 1;
      for (let i = 0; i < p; i++) {
        let v = X[s][i] - c[0]; for (let q = 0; q < poly.length; q++) v -= c[2 + q] * poly[q][i];
        out[s][i] = v / b;
      }
    }
    return out;
  }
  for (let s = 0; s < n; s++) {
    const r = out[s];
    if (method === 'snv') {
      let mu = 0; for (let i = 0; i < p; i++) mu += r[i]; mu /= p;
      let v = 0; for (let i = 0; i < p; i++) v += (r[i] - mu) ** 2; const sd = Math.sqrt(v / (p - 1)) || 1;
      for (let i = 0; i < p; i++) r[i] = (r[i] - mu) / sd;
    } else if (method === 'l2') {
      let v = 0; for (let i = 0; i < p; i++) v += r[i] ** 2; const nm = Math.sqrt(v) || 1;
      for (let i = 0; i < p; i++) r[i] /= nm;
    } else if (method === 'area') {
      let a = 0; for (let i = 0; i < p; i++) a += Math.abs(r[i]); a = a || 1;
      for (let i = 0; i < p; i++) r[i] /= a;
    } else if (method === 'minmax') {
      let lo = Infinity, hi = -Infinity; for (let i = 0; i < p; i++) { lo = Math.min(lo, r[i]); hi = Math.max(hi, r[i]); }
      const d = hi - lo || 1; for (let i = 0; i < p; i++) r[i] = (r[i] - lo) / d;
    } else if (method === 'amide1') {
      let hi = -Infinity; for (let i = 0; i < p; i++) if (x[i] >= 1600 && x[i] <= 1700) hi = Math.max(hi, r[i]);
      if (!isFinite(hi) || hi === 0) hi = 1; for (let i = 0; i < p; i++) r[i] /= hi;
    }
  }
  return out;
}

/* ---------- tubería completa ---------- */
export function preprocess(xFull, YFull, opt) {
  // 1. SG (rango completo) -> 2. recorte -> 3. línea base -> 4. normalización
  const h = Math.abs((xFull[xFull.length - 1] - xFull[0]) / (xFull.length - 1));
  let Y = YFull;
  if (opt.sg && opt.sg.enabled) {
    Y = Y.map(y => savgol(y, opt.sg.window, opt.sg.poly, opt.sg.deriv, h));
  }
  const ranges = parseRanges(opt.ranges);
  const idx = cropIndices(xFull, ranges);
  if (idx.length < 10) throw new Error('El recorte deja menos de 10 puntos');
  const x = Float64Array.from(idx, i => xFull[i]);
  let X = Y.map(y => Float64Array.from(idx, i => y[i]));
  if (opt.baseline === 'rubber') {
    // por segmento contiguo del recorte
    X = X.map(r => {
      const out = new Float64Array(r.length); let a = 0;
      for (let i = 1; i <= r.length; i++) {
        if (i === r.length || idx[i] - idx[i - 1] > 1) {
          const xs = x.subarray(a, i), ys = r.subarray(a, i);
          const b = xs.length > 2 ? rubberBand(xs, ys) : new Float64Array(xs.length);
          for (let k = a; k < i; k++) out[k] = r[k] - b[k - a];
          a = i;
        }
      }
      return out;
    });
  } else if (opt.baseline === 'linear') {
    X = X.map(r => { const o = new Float64Array(r.length); const m = (r[r.length - 1] - r[0]) / (x[x.length - 1] - x[0]); for (let i = 0; i < r.length; i++) o[i] = r[i] - (r[0] + m * (x[i] - x[0])); return o; });
  } else if (opt.baseline === 'offset') {
    X = X.map(r => { let mn = Infinity; for (const v of r) if (v < mn) mn = v; return r.map(v => v - mn); });
  }
  X = normalizeMatrix(X, x, { method: opt.norm, emscOrder: opt.emscOrder });
  return { x, X, idx };
}

/* ---------- PCA ---------- */
export function pca(X, opt = {}) {
  const n = X.length, p = X[0].length;
  const mean = new Float64Array(p); for (const r of X) for (let i = 0; i < p; i++) mean[i] += r[i] / n;
  const sd = new Float64Array(p).fill(1);
  if (opt.autoscale) {
    for (let i = 0; i < p; i++) { let v = 0; for (const r of X) v += (r[i] - mean[i]) ** 2; sd[i] = Math.sqrt(v / (n - 1)) || 1; }
  }
  const Xc = X.map(r => Float64Array.from(r, (v, i) => (v - mean[i]) / sd[i]));
  const k = Math.min(n, p);
  const svd = new SVD(Xc.map(r => Array.from(r)), { computeLeftSingularVectors: true, computeRightSingularVectors: true, autoTranspose: true });
  const s = svd.diagonal; const U = svd.leftSingularVectors, V = svd.rightSingularVectors;
  const kk = Math.min(k, s.length);
  const scores = Array.from({ length: n }, (_, i) => Float64Array.from({ length: kk }, (_, j) => U.get(i, j) * s[j]));
  const loadings = Array.from({ length: kk }, (_, j) => Float64Array.from({ length: p }, (_, i) => V.get(i, j)));
  let tot = 0; for (let j = 0; j < s.length; j++) tot += s[j] ** 2;
  const evr = Array.from({ length: kk }, (_, j) => (tot > 0 ? s[j] ** 2 / tot : 0));
  // convención de signo reproducible: el mayor |carga| positivo
  for (let j = 0; j < kk; j++) {
    let mi = 0; for (let i = 1; i < p; i++) if (Math.abs(loadings[j][i]) > Math.abs(loadings[j][mi])) mi = i;
    if (loadings[j][mi] < 0) { for (let i = 0; i < p; i++) loadings[j][i] *= -1; for (let a = 0; a < n; a++) scores[a][j] *= -1; }
  }
  if (n < 5) { // pocos espectros: se completan con ceros hasta 3 componentes para poder graficar (la PCA con n < 5 es sólo descriptiva)
    for (let a = 0; a < n; a++) { const r = new Float64Array(Math.max(3, kk)); r.set(scores[a]); scores[a] = r; }
    while (loadings.length < 3) loadings.push(new Float64Array(p)); while (evr.length < 3) evr.push(0);
  }
  const rowSS = Float64Array.from(Xc, r => { let q = 0; for (let i = 0; i < p; i++) q += r[i] * r[i]; return q; });
  return { scores, loadings, evr, mean, sd, totalSS: tot, rowSS, n };
}

/* ---------- distancias ---------- */
export function sqDistMatrix(Z) {
  const n = Z.length, d = Z[0].length;
  const D = new Float64Array(n * n);
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
    let s = 0; for (let k = 0; k < d; k++) { const t = Z[i][k] - Z[j][k]; s += t * t; }
    D[i * n + j] = D[j * n + i] = s;
  }
  return D;
}

/* ---------- t-SNE exacto ---------- */
export class TSNE {
  constructor(Z, o) {
    this.n = Z.length; this.o = o; const n = this.n;
    const rng = mulberry32(o.seed ?? 42); this.rng = rng;
    const D = sqDistMatrix(Z);
    const perp = Math.min(o.perplexity, (n - 1) / 3);
    this.perp = perp;
    const P = new Float64Array(n * n); const target = Math.log(perp);
    for (let i = 0; i < n; i++) {
      let lo = -Infinity, hi = Infinity, beta = 1;
      // escala inicial razonable
      let md = 0, c = 0; for (let j = 0; j < n; j++) if (j !== i) { md += D[i * n + j]; c++; } beta = 1 / (md / c || 1);
      for (let it = 0; it < 80; it++) {
        let sum = 0, sdp = 0;
        for (let j = 0; j < n; j++) if (j !== i) { const v = Math.exp(-D[i * n + j] * beta); P[i * n + j] = v; sum += v; sdp += D[i * n + j] * v; }
        sum = sum || 1e-300;
        const H = Math.log(sum) + beta * sdp / sum;
        const diff = H - target;
        if (Math.abs(diff) < 1e-5) break;
        if (diff > 0) { lo = beta; beta = hi === Infinity ? beta * 2 : (beta + hi) / 2; } else { hi = beta; beta = lo === -Infinity ? beta / 2 : (beta + lo) / 2; }
      }
      let sum = 0; for (let j = 0; j < n; j++) if (j !== i) sum += P[i * n + j]; sum = sum || 1e-300;
      for (let j = 0; j < n; j++) P[i * n + j] = j === i ? 0 : P[i * n + j] / sum;
    }
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) { const v = Math.max((P[i * n + j] + P[j * n + i]) / (2 * n), 1e-12); P[i * n + j] = P[j * n + i] = v; }
    this.P = P;
    // inicialización
    const dm = this.dims = (o.dims === 3 ? 3 : 2);
    this.Y = new Float64Array(n * dm);
    if (o.init === 'pca' && Z[0].length >= dm) {
      const mu = []; const sd = [];
      for (let d = 0; d < dm; d++) { let m = 0; for (let i = 0; i < n; i++) m += Z[i][d]; m /= n; mu.push(m); let v = 0; for (let i = 0; i < n; i++) v += (Z[i][d] - m) ** 2; sd.push(Math.sqrt(v / n) || 1); }
      const s0 = sd[0];
      for (let i = 0; i < n; i++) for (let d = 0; d < dm; d++) this.Y[dm * i + d] = (Z[i][d] - mu[d]) / s0 * 1e-4;
    } else for (let i = 0; i < n * dm; i++) this.Y[i] = gaussian(rng) * 1e-4;
    this.vel = new Float64Array(n * dm); this.gain = new Float64Array(n * dm).fill(1);
    this.iter = 0; this.kl = NaN;
  }
  step(count) {
    const { n, P, o } = this; const Y = this.Y, vel = this.vel, gain = this.gain; const dm = this.dims;
    const num = new Float64Array(n * n); const grad = new Float64Array(n * dm);
    const total = o.iterations, exagIters = Math.min(o.exaggerationIters ?? 250, total);
    for (let c = 0; c < count && this.iter < total; c++, this.iter++) {
      const exag = this.iter < exagIters ? (o.exaggeration ?? 12) : 1;
      let Z = 0;
      for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
        let d2 = 1; for (let d = 0; d < dm; d++) { const t = Y[dm * i + d] - Y[dm * j + d]; d2 += t * t; }
        const v = 1 / d2; num[i * n + j] = num[j * n + i] = v; Z += 2 * v;
      }
      grad.fill(0);
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if (i !== j) {
        const q = num[i * n + j];
        const mult = (exag * P[i * n + j] - q / Z) * q;
        for (let d = 0; d < dm; d++) grad[dm * i + d] += 4 * mult * (Y[dm * i + d] - Y[dm * j + d]);
      }
      const mom = this.iter < exagIters ? 0.5 : 0.8;
      for (let k = 0; k < n * dm; k++) {
        gain[k] = (Math.sign(grad[k]) !== Math.sign(vel[k])) ? gain[k] + 0.2 : gain[k] * 0.8; if (gain[k] < 0.01) gain[k] = 0.01;
        vel[k] = mom * vel[k] - o.learningRate * gain[k] * grad[k]; Y[k] += vel[k];
      }
      for (let d = 0; d < dm; d++) { let m = 0; for (let i = 0; i < n; i++) m += Y[dm * i + d]; m /= n; for (let i = 0; i < n; i++) Y[dm * i + d] -= m; }
      if (this.iter === total - 1 || (this.iter % 50 === 49)) {
        let kl = 0; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if (i !== j) { const p = P[i * n + j], q = Math.max(num[i * n + j] / Z, 1e-12); kl += p * Math.log(p / q); }
        this.kl = kl;
      }
    }
    return this.iter >= total;
  }
  coords() { const out = [], dm = this.dims; for (let i = 0; i < this.n; i++) out.push(Array.from(this.Y.subarray(dm * i, dm * i + dm))); return out; }
}

/* ---------- UMAP ---------- */
export function distanceFn(name) {
  if (name === 'cosine') return (a, b) => { let d = 0, na = 0, nb = 0; for (let i = 0; i < a.length; i++) { d += a[i] * b[i]; na += a[i] * a[i]; nb += b[i] * b[i]; } return 1 - d / (Math.sqrt(na * nb) || 1); };
  if (name === 'correlation') return (a, b) => { const n = a.length; let ma = 0, mb = 0; for (let i = 0; i < n; i++) { ma += a[i]; mb += b[i]; } ma /= n; mb /= n; let d = 0, na = 0, nb = 0; for (let i = 0; i < n; i++) { const x = a[i] - ma, y = b[i] - mb; d += x * y; na += x * x; nb += y * y; } return 1 - d / (Math.sqrt(na * nb) || 1); };
  return (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) { const t = a[i] - b[i]; s += t * t; } return Math.sqrt(s); };
}
export async function runUMAP(Z, o, onProgress) {
  const n = Z.length;
  const umap = new UMAP({
    nComponents: o.dims === 3 ? 3 : 2, nNeighbors: Math.max(2, Math.min(o.neighbors, n - 1)), minDist: o.minDist,
    spread: o.spread ?? 1, nEpochs: o.epochs || undefined, random: mulberry32(o.seed ?? 42), distanceFn: distanceFn(o.metric),
  });
  const data = Z.map(r => Array.from(r));
  const emb = await umap.fitAsync(data, ep => { if (onProgress) onProgress(ep); });
  return emb;
}

/* ---------- diagnóstico: silhouette por variable ---------- */
export function silhouette(Z, labels) {
  const n = Z.length; const D = sqDistMatrix(Z);
  const cats = new Map(); labels.forEach((l, i) => { if (!cats.has(l)) cats.set(l, []); cats.get(l).push(i); });
  const valid = [...cats.entries()].filter(([, v]) => v.length >= 2);
  if (valid.length < 2) return null;
  const keep = new Set(valid.flatMap(([, v]) => v));
  let tot = 0, cnt = 0;
  for (const [lab, members] of valid) {
    for (const i of members) {
      let a = 0; for (const j of members) if (j !== i) a += Math.sqrt(D[i * n + j]); a /= (members.length - 1);
      let b = Infinity;
      for (const [lab2, m2] of valid) if (lab2 !== lab) { let s = 0; for (const j of m2) s += Math.sqrt(D[i * n + j]); b = Math.min(b, s / m2.length); }
      tot += (b - a) / Math.max(a, b); cnt++;
    }
  }
  return { value: tot / cnt, n: cnt, groups: valid.length, excluded: n - keep.size };
}


/* =====================================================================
   MOTOR DE BLOQUES (orden libre)
   Bloques: crop {mode:'keep'|'drop', ranges} · sg {window,poly,deriv} ·
            baseline {method:'linear'|'rubber'|'offset'|'modpoly', order} ·
            norm {method, order}
   ===================================================================== */
export function segmentsOf(orig) {
  const segs = []; let a = 0;
  for (let i = 1; i <= orig.length; i++) if (i === orig.length || orig[i] - orig[i - 1] > 1) { segs.push([a, i]); a = i; }
  return segs;
}
function medianSpacing(x, a, b) {
  const d = []; for (let i = a + 1; i < b; i++) d.push(Math.abs(x[i] - x[i - 1]));
  d.sort((u, v) => u - v); return d.length ? d[d.length >> 1] : 1;
}
export function modpoly(x, y, order, maxIter = 100, tol = 1e-3) {
  const basis = polyBasis(x, order); const n = x.length;
  let yy = Float64Array.from(y), fit = new Float64Array(n);
  for (let it = 0; it < maxIter; it++) {
    const c = lstsq(basis, yy); const nf = new Float64Array(n);
    for (let j = 0; j <= order; j++) for (let i = 0; i < n; i++) nf[i] += c[j] * basis[j][i];
    let num = 0, den = 0; for (let i = 0; i < n; i++) { num += (nf[i] - fit[i]) ** 2; den += fit[i] ** 2; }
    fit = nf;
    for (let i = 0; i < n; i++) if (yy[i] > fit[i]) yy[i] = fit[i];
    if (it > 0 && Math.sqrt(num / (den || 1)) < tol) break;
  }
  return fit;
}
function baselineSeg(x, y, p) {
  const n = y.length;
  if (p.method === 'linear') { const m = (y[n - 1] - y[0]) / (x[n - 1] - x[0]); return Float64Array.from(y, (v, i) => v - (y[0] + m * (x[i] - x[0]))); }
  if (p.method === 'offset') { let mn = Infinity; for (const v of y) if (v < mn) mn = v; return Float64Array.from(y, v => v - mn); }
  if (p.method === 'rubber') { const b = n > 2 ? rubberBand(x, y) : new Float64Array(n); return Float64Array.from(y, (v, i) => v - b[i]); }
  if (p.method === 'modpoly') { const b = modpoly(x, y, p.order ?? 3); return Float64Array.from(y, (v, i) => v - b[i]); }
  return Float64Array.from(y);
}
export function preprocessBlocks(xFull, YFull, blocks, ctx) {
  let x = Float64Array.from(xFull);
  let X = YFull.map(y => Float64Array.from(y));
  let orig = Int32Array.from({ length: x.length }, (_, i) => i);
  for (const b of blocks) {
    if (b.enabled === false) continue; const p = b.params || {};
    if (b.type === 'crop') {
      const ranges = parseRanges(p.ranges);
      const keep = [];
      for (let i = 0; i < x.length; i++) {
        const inR = ranges.some(([a, c]) => x[i] >= a && x[i] <= c);
        if ((p.mode === 'drop') ? !inR : inR) keep.push(i);
      }
      if (keep.length < 10) throw new Error('El recorte deja menos de 10 puntos');
      x = Float64Array.from(keep, i => x[i]); orig = Int32Array.from(keep, i => orig[i]);
      X = X.map(r => Float64Array.from(keep, i => r[i]));
    } else if (b.type === 'sg') {
      const segs = segmentsOf(orig);
      for (const [a, c] of segs) if (c - a < p.window) throw new Error(`Savitzky–Golay: un tramo contiguo tiene ${c - a} puntos, menos que la ventana (${p.window}). Reduzca la ventana o aplique SG antes del recorte.`);
      X = X.map(r => {
        const out = new Float64Array(r.length);
        for (const [a, c] of segs) out.set(savgol(r.subarray(a, c), p.window, p.poly, p.deriv, medianSpacing(x, a, c)), a);
        return out;
      });
    } else if (b.type === 'baseline') {
      const segs = segmentsOf(orig);
      X = X.map(r => {
        const out = new Float64Array(r.length);
        for (const [a, c] of segs) out.set(baselineSeg(x.subarray(a, c), r.subarray(a, c), p), a);
        return out;
      });
    } else if (b.type === 'norm') {
      X = normalizeMatrix(X, x, { method: p.method, emscOrder: p.order ?? 2 });
    } else if (b.type === 'vapor') {
      if (p.action === 'keep') continue;
      if (x.length !== xFull.length) throw new Error('El bloque de vapor de agua debe ir antes del recorte espectral.');
      if (!ctx || !ctx.vapor) throw new Error('Vapor de agua: falta el modelo (se aprende de los espectros cargados).');
      if (ctx.vapor.N !== x.length) throw new Error('Vapor de agua: los espectros seleccionados no comparten el eje de los que se usaron para aprenderlo.');
      X = X.map(r => vaporApply(r, ctx.vapor).y);
    }
  }
  return { x, X, idx: orig, segs: segmentsOf(orig) };
}

/* =====================================================================
   VAPOR DE AGUA (corrección retroactiva, sin etiquetas)
   El vapor deja una estructura rotacional fina y estrecha (líneas de ~2–4 cm⁻¹) sobre 1900–1300 y 3900–3500 cm⁻¹, que un
   suavizado SG(11,3) casi no toca. Se separa en tres pasos:
   1) pasa-altos hp = y − SG(11,3)(y) de todos los espectros cargados;
   2) por banda, el primer vector singular (sin centrar) de hp es la «carga» ℓ; la amplitud de cada espectro es a = hp·ℓ;
   3) el espectro de vapor v se obtiene invirtiendo el pasa-altos: v = D⁺ℓ (pseudoinversa truncada, rcond 3e-2, v puede
      ocupar ±40 cm⁻¹ fuera de la banda), de modo que D v = ℓ y v no contiene parte suave (no toca las bandas de la muestra).
   Corregido: y − Σ a_k v_k. No usa etiquetas. Réplica de la versión en Python validada contra scipy/numpy.
   ===================================================================== */
export const VAPOR_BANDS = [[1300, 1900], [3500, 3900]];
const VAPOR_MARGIN = 40, VAPOR_RCOND = 3e-2, VAPOR_W = 11, VAPOR_P = 3;
export function highpass(y) { const s = savgol(y, VAPOR_W, VAPOR_P, 0, 1); const o = new Float64Array(y.length); for (let i = 0; i < y.length; i++) o[i] = y[i] - s[i]; return o; }
function svdJacobi(cols, maxSweeps = 60, tol = 1e-12) { // SVD de una cara (Hestenes): A = U Σ Vᵀ; cols = columnas de A
  const c = cols.length, A = cols.map(v => Float64Array.from(v));
  const V = Array.from({ length: c }, (_, j) => { const e = new Float64Array(c); e[j] = 1; return e; });
  for (let sw = 0; sw < maxSweeps; sw++) {
    let rot = 0;
    for (let p = 0; p < c - 1; p++) for (let q = p + 1; q < c; q++) {
      const Ap = A[p], Aq = A[q]; let al = 0, be = 0, ga = 0;
      for (let i = 0; i < Ap.length; i++) { al += Ap[i] * Ap[i]; be += Aq[i] * Aq[i]; ga += Ap[i] * Aq[i]; }
      if (Math.abs(ga) <= tol * Math.sqrt(al * be)) continue;
      rot++;
      const z = (be - al) / (2 * ga), t = (z >= 0 ? 1 : -1) / (Math.abs(z) + Math.sqrt(1 + z * z)), cs = 1 / Math.sqrt(1 + t * t), sn = cs * t;
      for (let i = 0; i < Ap.length; i++) { const a = Ap[i], b = Aq[i]; Ap[i] = cs * a - sn * b; Aq[i] = sn * a + cs * b; }
      const Vp = V[p], Vq = V[q];
      for (let i = 0; i < c; i++) { const a = Vp[i], b = Vq[i]; Vp[i] = cs * a - sn * b; Vq[i] = sn * a + cs * b; }
    }
    if (!rot) break;
  }
  return { A, V, s: A.map(a => Math.sqrt(a.reduce((u, v) => u + v * v, 0))) };
}
let _vk = null; // núcleo (pseudoinversa del pasa-altos) por eje y banda; depende sólo del eje, no de los datos
function vaporKernel(x) {
  const key = x.length + '|' + x[0] + '|' + x[x.length - 1];
  if (_vk && _vk.key === key) return _vk;
  const N = x.length, bands = [];
  for (const [a, b] of VAPOR_BANDS) {
    const rows = [], cols = [];
    for (let i = 0; i < N; i++) { if (x[i] >= a && x[i] <= b) rows.push(i); if (x[i] >= a - VAPOR_MARGIN && x[i] <= b + VAPOR_MARGIN) cols.push(i); }
    if (rows.length < 40) { bands.push(null); continue; }
    const Dcols = cols.map(j => { const e = new Float64Array(N); e[j] = 1; const h = highpass(e); const c = new Float64Array(rows.length); for (let r = 0; r < rows.length; r++) c[r] = h[rows[r]]; return c; });
    const sv = svdJacobi(Dcols); let smax = 0; for (const v of sv.s) if (v > smax) smax = v;
    bands.push({ band: [a, b], rows: Int32Array.from(rows), cols: Int32Array.from(cols), sv, smax });
  }
  _vk = { key, bands }; return _vk;
}
export function vaporFit(x, Ys) { // Ys: espectros (Float64Array) sobre el eje común x
  const N = x.length, ker = vaporKernel(x), H = Ys.map(highpass), comps = [];
  for (const k of ker.bands) {
    if (!k) continue;
    const m = k.rows.length, n = H.length;
    const hb = H.map(h => { const o = new Float64Array(m); for (let j = 0; j < m; j++) o[j] = h[k.rows[j]]; return o; });
    let tot = 0; let l = new Float64Array(m);
    for (const r of hb) for (let j = 0; j < m; j++) { l[j] += r[j] * r[j]; tot += r[j] * r[j]; }
    let nl = Math.sqrt(l.reduce((u, v) => u + v, 0)); for (let j = 0; j < m; j++) l[j] = Math.sqrt(l[j]) / nl;
    let lam = 0;
    for (let it = 0; it < 2000; it++) {
      const w = hb.map(r => { let s = 0; for (let j = 0; j < m; j++) s += r[j] * l[j]; return s; });
      const nx = new Float64Array(m); for (let i = 0; i < n; i++) { const r = hb[i], wi = w[i]; for (let j = 0; j < m; j++) nx[j] += r[j] * wi; }
      let nn = 0; for (let j = 0; j < m; j++) nn += nx[j] * nx[j]; nn = Math.sqrt(nn); if (!nn) break;
      let dot = 0; for (let j = 0; j < m; j++) { nx[j] /= nn; dot += nx[j] * l[j]; }
      lam = nn; l = nx; if (1 - Math.abs(dot) < 1e-13) break;
    }
    // v = V Σ⁺ Uᵀ ℓ con corte rcond·σmax:  Σ_j (A_j·ℓ)/σ_j² · V_j
    const vext = new Float64Array(k.cols.length), cut = VAPOR_RCOND * k.smax;
    for (let j = 0; j < k.cols.length; j++) {
      const sj = k.sv.s[j]; if (!(sj > cut)) continue;
      let d = 0; const Aj = k.sv.A[j]; for (let i = 0; i < m; i++) d += Aj[i] * l[i];
      const f = d / (sj * sj), Vj = k.sv.V[j]; for (let i = 0; i < vext.length; i++) vext[i] += f * Vj[i];
    }
    const v = new Float64Array(N); for (let i = 0; i < k.cols.length; i++) v[k.cols[i]] = vext[i];
    comps.push({ band: k.band, rows: k.rows, l, v, ev: lam / tot });
  }
  const amps = comps.map(c => H.map(h => { let a = 0; for (let j = 0; j < c.rows.length; j++) a += h[c.rows[j]] * c.l[j]; return a; }));
  return { comps, n: Ys.length, N, amps, key: vaporKernel(x).key };
}
export function vaporApply(y, model) { // devuelve {y: corregido, a: amplitudes por banda}
  const h = highpass(y), out = Float64Array.from(y), a = [];
  for (const c of model.comps) { let s = 0; for (let j = 0; j < c.rows.length; j++) s += h[c.rows[j]] * c.l[j]; a.push(s); for (let i = 0; i < out.length; i++) out[i] -= s * c.v[i]; }
  return { y: out, a };
}

/* =====================================================================
   PARÁMETROS AUTOMÁTICOS (reglas simples y documentadas)
   ===================================================================== */
export function autoParams(n, evr) {
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  let kpcs = 30, kWhy = 'no hay PCA todavía: 30 por defecto';
  if (evr && evr.length) {
    let c = 0, k = evr.length; for (let j = 0; j < evr.length; j++) { c += evr[j]; if (c >= 0.99) { k = j + 1; break; } }
    kpcs = clamp(k, 10, Math.min(50, evr.length)); kWhy = `componentes que acumulan 99 % de la varianza (${k}), acotado a 10–50`;
  }
  let perp = n <= 600 ? clamp(Math.round(n / 20), 5, 30) : Math.round(30 + n / 100);
  perp = Math.max(2, Math.min(perp, Math.floor((n - 1) / 3)));
  return {
    kpcs, perp, lr: Math.max(200, Math.round(n / 12)), iters: n > 3000 ? 1500 : 1000, nn: clamp(Math.round(0.7 * Math.sqrt(n)), 5, Math.max(5, Math.min(50, n - 1))),
    why: {
      kpcs: kWhy,
      perp: n <= 600 ? `n/20 acotado a 5–30 (n = ${n})` : `30 + n/100 (n = ${n}), según Kobak y Berens 2019`,
      lr: `máx(200, n/12), n = ${n}`, iters: n > 3000 ? '1500 por n > 3000' : '1000 (n ≤ 3000)', nn: `0,7·√n acotado a 5–50 (n = ${n})`,
    },
  };
}

/* =====================================================================
   OUTLIERS
   ===================================================================== */
function median(a) { const b = Array.from(a).sort((u, v) => u - v); const m = b.length >> 1; return b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2; }
export function normQuantile(p) { // Acklam
  const a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00];
  const b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01];
  const c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00];
  const d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00];
  const pl = 0.02425; let q, r;
  if (p < pl) { q = Math.sqrt(-2 * Math.log(p)); return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
  if (p > 1 - pl) { q = Math.sqrt(-2 * Math.log(1 - p)); return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
  q = p - 0.5; r = q * q;
  return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
}
function lgamma(z) {
  const g = 7, c = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059, 12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
  if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - lgamma(1 - z);
  z -= 1; let x = c[0]; for (let i = 1; i < g + 2; i++) x += c[i] / (z + i);
  const t = z + g + 0.5; return 0.5 * Math.log(2 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
}
function betacf(a, b, x) {
  const MAXIT = 300, EPS = 3e-14, FPMIN = 1e-300; const qab = a + b, qap = a + 1, qam = a - 1;
  let c = 1, d = 1 - qab * x / qap; if (Math.abs(d) < FPMIN) d = FPMIN; d = 1 / d; let h = d;
  for (let m = 1; m <= MAXIT; m++) {
    const m2 = 2 * m; let aa = m * (b - m) * x / ((qam + m2) * (a + m2));
    d = 1 + aa * d; if (Math.abs(d) < FPMIN) d = FPMIN; c = 1 + aa / c; if (Math.abs(c) < FPMIN) c = FPMIN; d = 1 / d; h *= d * c;
    aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
    d = 1 + aa * d; if (Math.abs(d) < FPMIN) d = FPMIN; c = 1 + aa / c; if (Math.abs(c) < FPMIN) c = FPMIN; d = 1 / d;
    const del = d * c; h *= del; if (Math.abs(del - 1) < EPS) break;
  }
  return h;
}
export function betaInc(a, b, x) { // I_x(a,b)
  if (x <= 0) return 0; if (x >= 1) return 1;
  const bt = Math.exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * Math.log(x) + b * Math.log(1 - x));
  return x < (a + 1) / (a + b + 2) ? bt * betacf(a, b, x) / a : 1 - bt * betacf(b, a, 1 - x) / b;
}
export function betaInv(a, b, p) { let lo = 0, hi = 1; for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (betaInc(a, b, m) < p) lo = m; else hi = m; } return (lo + hi) / 2; }
export function hotellingLimit(n, k, alpha) { // Tracy et al.: T² de entrenamiento ~ (n-1)²/n · Beta(k/2, (n-k-1)/2)
  if (n - k - 1 <= 0) return Infinity;
  return (n - 1) ** 2 / n * betaInv(k / 2, (n - k - 1) / 2, 1 - alpha);
}
export function qLimit(lambdaResid, alpha) { // Jackson–Mudholkar
  let t1 = 0, t2 = 0, t3 = 0; for (const l of lambdaResid) { t1 += l; t2 += l * l; t3 += l * l * l; }
  if (t1 <= 0 || t2 <= 0) return Infinity;
  const h0 = 1 - 2 * t1 * t3 / (3 * t2 * t2); const z = normQuantile(1 - alpha);
  return t1 * Math.pow(z * Math.sqrt(2 * t2 * h0 * h0) / t1 + 1 + t2 * h0 * (h0 - 1) / (t1 * t1), 1 / h0);
}
export function pcaOutlierStats(P, k, alpha) {
  const n = P.n; const kk = Math.min(k, P.evr.length);
  const lam = P.evr.map(e => e * P.totalSS / (n - 1));
  const t2 = new Float64Array(n), q = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    let s = 0, ss = 0; for (let j = 0; j < kk; j++) { const t = P.scores[i][j]; s += t * t / lam[j]; ss += t * t; }
    t2[i] = s; q[i] = Math.max(0, P.rowSS[i] - ss);
  }
  return { t2, q, t2lim: hotellingLimit(n, kk, alpha), qlim: qLimit(lam.slice(kk), alpha), k: kk };
}
export function lof(Z, k) {
  const n = Z.length; k = Math.max(1, Math.min(k, n - 1)); const D = sqDistMatrix(Z);
  const nb = [], kd = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const idx = []; for (let j = 0; j < n; j++) if (j !== i) idx.push(j);
    idx.sort((a, b) => D[i * n + a] - D[i * n + b]); nb.push(idx.slice(0, k)); kd[i] = Math.sqrt(D[i * n + idx[k - 1]]);
  }
  const lrd = new Float64Array(n);
  for (let i = 0; i < n; i++) { let s = 0; for (const o of nb[i]) s += Math.max(kd[o], Math.sqrt(D[i * n + o])); lrd[i] = 1 / ((s / k) || 1e-300); }
  return Float64Array.from({ length: n }, (_, i) => { let s = 0; for (const o of nb[i]) s += lrd[o]; return s / k / lrd[i]; });
}
export function modZ(vals) { // z modificado (Iglewicz–Hoaglin); si MAD = 0 usa la desviación media
  const med = median(vals); const dev = Array.from(vals, v => Math.abs(v - med)); const mad = median(dev);
  if (mad > 0) return Float64Array.from(vals, v => 0.6745 * (v - med) / mad);
  const mean = dev.reduce((a, b) => a + b, 0) / dev.length;
  return Float64Array.from(vals, v => mean > 0 ? (v - med) / (1.253314 * mean) : 0);
}
export function rawQuality(xFull, YFull) { // absorbancia máx. 1800–900 y ruido 2000–2200 (cruda)
  const i1 = [], i2 = [];
  xFull.forEach((v, i) => { if (v >= 900 && v <= 1800) i1.push(i); if (v >= 2000 && v <= 2200) i2.push(i); });
  const amax = YFull.map(y => { let m = -Infinity; for (const i of i1) if (y[i] > m) m = y[i]; return m; });
  const noise = YFull.map(y => {
    const xs = i2.map(i => xFull[i]), ys = i2.map(i => y[i]); const n = xs.length; if (n < 5) return NaN;
    const mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n; let sxx = 0, sxy = 0;
    for (let i = 0; i < n; i++) { sxx += (xs[i] - mx) ** 2; sxy += (xs[i] - mx) * (ys[i] - my); }
    const b = sxy / sxx; let r = 0; for (let i = 0; i < n; i++) r += (ys[i] - my - b * (xs[i] - mx)) ** 2; return Math.sqrt(r / (n - 2));
  });
  return { amax, noise };
}
export function spectrumQuality(x, y) { // calidad de un espectro crudo: A máx 1800–900, ruido 2000–2200 y SNR de amida I
  const { amax, noise } = rawQuality(x, [y]);
  let hi = -Infinity, lo = Infinity;
  for (let i = 0; i < x.length; i++) {
    const v = x[i], a = y[i]; if (!isFinite(a)) continue;
    if (v >= 1600 && v <= 1700 && a > hi) hi = a;
    if (v >= 900 && v <= 1800 && a < lo) lo = a;
  }
  const nz = noise[0], h = hi - lo;
  return { amax: amax[0], noise: nz, snr: (isFinite(h) && nz > 0) ? h / nz : NaN };
}
const groupKey = (s, cols) => cols.map(c => String(s[c] ?? '')).join(' | ');

/* base: {sel, X, raw}; ids: subconjunto (índices en base); crit: criterios; P opcional (PCA ya calculada sobre ids) */
export function evaluateOutliers(base, ids, crit, P) {
  const m = ids.length; const Xs = ids.map(i => base.X[i]);
  P = P && P.n === m ? P : pca(Xs, { autoscale: crit.autoscale });
  let k = crit.kAuto ? (() => { let c = 0; for (let j = 0; j < P.evr.length; j++) { c += P.evr[j]; if (c >= 0.95) return Math.max(2, Math.min(15, j + 1)); } return 15; })() : crit.k;
  k = Math.max(1, Math.min(k, P.evr.length - 1));
  const out = Array.from({ length: m }, () => ({ reasons: [], vals: {} })); const info = { k, limits: {}, counts: {}, skippedGroups: 0 };
  const flag = (i, name, text) => { out[i].reasons.push(name); out[i].vals[name] = text; info.counts[name] = (info.counts[name] || 0) + 1; };
  const Z = P.scores.map(r => r.subarray(0, k));
  const st = pcaOutlierStats(P, k, crit.alpha); info.stats = st; info.limits.t2 = st.t2lim; info.limits.q = st.qlim;
  if (crit.t2) for (let i = 0; i < m; i++) if (st.t2[i] > st.t2lim) flag(i, 'T²', `${st.t2[i].toFixed(1)} > ${st.t2lim.toFixed(1)}`);
  if (crit.q) for (let i = 0; i < m; i++) if (st.q[i] > st.qlim) flag(i, 'Q', `${st.q[i].toExponential(2)} > ${st.qlim.toExponential(2)}`);
  if (crit.lof && m > 5) {
    const L = lof(Z, Math.min(crit.lofK, m - 1)); info.lof = L;
    for (let i = 0; i < m; i++) if (L[i] > crit.lofT) flag(i, 'LOF', `${L[i].toFixed(2)} > ${crit.lofT}`);
  }
  if (crit.amax) for (let q = 0; q < m; q++) { const a = base.raw.amax[ids[q]]; if (a > crit.amaxT) flag(q, 'A máx', `${a.toFixed(2)} > ${crit.amaxT}`); }
  if (crit.noise) {
    const nz = ids.map(i => base.raw.noise[i]); const z = modZ(nz.map(v => (isFinite(v) ? v : 0)));
    for (let i = 0; i < m; i++) if (z[i] > crit.noiseC) flag(i, 'Ruido', `z ${z[i].toFixed(1)} > ${crit.noiseC}`);
  }
  if (crit.gDist || crit.gCorr || crit.forceGroup) {
    const groups = new Map(); ids.forEach((id, q) => { const g = groupKey(base.sel[id], crit.groupCols); if (!groups.has(g)) groups.set(g, []); groups.get(g).push(q); });
    const pdist = new Float64Array(m).fill(NaN), pcorr = new Float64Array(m).fill(NaN); info.gz = new Float64Array(m).fill(NaN);
    for (const [, mem] of groups) {
      if (mem.length < (crit.gMin || 4)) { info.skippedGroups++; continue; }
      const dist = [], cor = [];
      const dim = Z[0].length; const med = new Float64Array(dim); for (let j = 0; j < dim; j++) med[j] = median(mem.map(q => Z[q][j]));
      const p = Xs[0].length; const sp = new Float64Array(p); for (let j = 0; j < p; j++) sp[j] = median(mem.map(q => Xs[q][j]));
      for (const q of mem) {
        let d = 0; for (let j = 0; j < dim; j++) d += (Z[q][j] - med[j]) ** 2; dist.push(Math.sqrt(d));
        let ma = 0, mb = 0; for (let j = 0; j < p; j++) { ma += Xs[q][j]; mb += sp[j]; } ma /= p; mb /= p;
        let sab = 0, saa = 0, sbb = 0; for (let j = 0; j < p; j++) { const a = Xs[q][j] - ma, b = sp[j] - mb; sab += a * b; saa += a * a; sbb += b * b; }
        cor.push(1 - sab / (Math.sqrt(saa * sbb) || 1));
      }
      const zd = modZ(dist), zc = modZ(cor);
      mem.forEach((q, a) => { pdist[q] = zd[a]; pcorr[q] = zc[a]; info.gz[q] = Math.max(zd[a], zc[a]); });
    }
    info.pdist = pdist; info.pcorr = pcorr;
    for (let i = 0; i < m; i++) {
      if (crit.gDist && pdist[i] > crit.gC) flag(i, 'Grupo: distancia', `z ${pdist[i].toFixed(1)} > ${crit.gC}`);
      if (crit.gCorr && pcorr[i] > crit.gC) flag(i, 'Grupo: correlación', `z ${pcorr[i].toFixed(1)} > ${crit.gC}`);
    }
  }
  return { flags: out, info, P };
}
