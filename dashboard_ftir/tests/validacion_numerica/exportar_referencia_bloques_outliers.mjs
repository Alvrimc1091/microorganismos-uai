// Exporta resultados intermedios (binarios) para compararlos con scipy/scikit-learn.
// El script de Python que hizo la comparación no se incluye en este repositorio.
import * as XLSX from 'xlsx'; import fs from 'fs';
import { parseSheetRows, parseName, toCommonAxis, preprocessBlocks, pca, evaluateOutliers, rawQuality, lof, hotellingLimit, qLimit, autoParams } from '../../src/core.js';
const dir=(process.env.FTIR_DATA||'datos').replace(/\/?$/,'/'); const OUT=(process.env.FTIR_OUT||'/tmp').replace(/\/?$/,'/'); const out=[];
for (const f of fs.readdirSync(dir).filter(f=>f.endsWith('.xlsx'))) {
  const wb = XLSX.read(fs.readFileSync(dir+f), {type:'buffer'}); const stem=f.replace(/^[0-9a-f]{8}-/,'').replace(/\.xlsx$/,'');
  for (const name of wb.SheetNames) { const rows = XLSX.utils.sheet_to_json(wb.Sheets[name], {header:1, raw:true, defval:''}); const s = parseSheetRows(rows); if (!s) continue; out.push({archivo:stem, hoja:name, ...parseName(name), x:s.x, y:s.y}); }
}
const {x,Y}=toCommonAxis(out);
const W=(name,arr)=>fs.writeFileSync(`${OUT}${name}.bin`, Buffer.from(Float64Array.from(arr.flat? arr.flat():arr).buffer));
const dump=(k,r)=>{ const flat=new Float64Array(r.X.length*r.x.length); r.X.forEach((row,i)=>flat.set(row,i*r.x.length)); fs.writeFileSync(`${OUT}B_${k}.bin`,Buffer.from(flat.buffer)); fs.writeFileSync(`${OUT}Bx_${k}.bin`,Buffer.from(r.x.buffer)); fs.writeFileSync(`${OUT}Bi_${k}.json`, JSON.stringify(Array.from(r.idx))); };
const cases = {
 // SG después del recorte con dos tramos (derivada por tramo, bordes 'interp')
 e1:[{type:'crop',params:{mode:'keep',ranges:'1800-900, 3050-2800'}},{type:'sg',params:{window:9,poly:2,deriv:1}},{type:'norm',params:{method:'snv'}}],
 // modpoly orden 3 + MSC con exclusión de CO2
 e2:[{type:'crop',params:{mode:'keep',ranges:'1800-900'}},{type:'crop',params:{mode:'drop',ranges:'1500-1450'}},{type:'baseline',params:{method:'modpoly',order:3}},{type:'norm',params:{method:'msc'}}],
 // SG antes del recorte
 e3:[{type:'sg',params:{window:11,poly:3,deriv:2}},{type:'crop',params:{mode:'keep',ranges:'1800-900'}},{type:'norm',params:{method:'l2'}}],
};
for (const [k,b] of Object.entries(cases)) dump(k, preprocessBlocks(x,Y,b));
// outliers sobre e3 (2ª derivada + L2) — todos los criterios
const pp=preprocessBlocks(x,Y,cases.e3); const base={sel:out, X:pp.X, raw:rawQuality(x,Y)};
const crit={k:5,kAuto:false,alpha:0.01,autoscale:false,t2:true,q:true,lof:true,lofK:20,lofT:1.5,amax:true,amaxT:1.2,noise:true,noiseC:3.5,gDist:true,gCorr:true,gC:3.5,groupCols:['archivo','tipo','concentracion','portaobjetos','medio']};
const ids=out.map((_,i)=>i); const t=Date.now(); const R=evaluateOutliers(base, ids, crit); console.log('outliers ms',Date.now()-t);
const st=R.info.stats; const L=R.info.lof;
fs.writeFileSync(OUT+'o_t2.bin',Buffer.from(st.t2.buffer)); fs.writeFileSync(OUT+'o_q.bin',Buffer.from(st.q.buffer)); fs.writeFileSync(OUT+'o_lof.bin',Buffer.from(L.buffer));
fs.writeFileSync(OUT+'o_lim.json',JSON.stringify({t2lim:st.t2lim,qlim:st.qlim,k:st.k, counts:R.info.counts, skipped:R.info.skippedGroups, flagged:R.flags.filter(f=>f.reasons.length).length}));
fs.writeFileSync(OUT+'o_gz.bin',Buffer.from(R.info.pdist.buffer)); fs.writeFileSync(OUT+'o_gc.bin',Buffer.from(R.info.pcorr.buffer));
fs.writeFileSync(OUT+'o_amax.bin',Buffer.from(Float64Array.from(base.raw.amax).buffer)); fs.writeFileSync(OUT+'o_noise.bin',Buffer.from(Float64Array.from(base.raw.noise).buffer));
fs.writeFileSync(OUT+'o_groups.json',JSON.stringify(out.map(o=>[o.archivo,o.tipo,o.concentracion,o.portaobjetos,o.medio].join('|'))));
console.log(R.info.counts, R.info.limits, 'skipped groups', R.info.skippedGroups, autoParams(612,[.6,.2,.1,.05,.05]));
