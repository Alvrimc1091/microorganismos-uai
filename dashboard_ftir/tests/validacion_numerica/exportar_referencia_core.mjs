// Exporta resultados intermedios (binarios) para compararlos con scipy/scikit-learn.
// El script de Python que hizo la comparación no se incluye en este repositorio.
import * as XLSX from 'xlsx';
import fs from 'fs';
import { parseSheetRows, parseName, toCommonAxis, preprocess, pca, jascoDate } from '../../src/core.js';
const dir=(process.env.FTIR_DATA||'datos').replace(/\/?$/,'/'); const OUT=(process.env.FTIR_OUT||'/tmp').replace(/\/?$/,'/');
const out=[];
for (const f of fs.readdirSync(dir).filter(f=>f.endsWith('.xlsx'))) {
  const wb = XLSX.read(fs.readFileSync(dir+f), {type:'buffer'});
  const stem=f.replace(/^[0-9a-f]{8}-/,'').replace(/\.xlsx$/,'');
  for (const name of wb.SheetNames) {
    const rows = XLSX.utils.sheet_to_json(wb.Sheets[name], {header:1, raw:true, defval:''});
    const s = parseSheetRows(rows); if (!s) continue;
    out.push({archivo:stem, hoja:name, ...parseName(name), fecha:jascoDate(s.header), x:s.x, y:s.y, acc:s.footer.Accumulation});
  }
}
console.log('espectros', out.length);
fs.writeFileSync(OUT+'meta_js.json', JSON.stringify(out.map(({x,y,...m})=>m)));
const {x,Y,resampled}=toCommonAxis(out); console.log('resampled',resampled, x.length);
// guardar matriz cruda para comparar con python
const Yf=new Float64Array(out.length*x.length); Y.forEach((r,i)=>Yf.set(r,i*x.length));
fs.writeFileSync(OUT+'Yraw.bin', Buffer.from(Yf.buffer)); fs.writeFileSync(OUT+'x.bin', Buffer.from(x.buffer));
const cfgs = {
 a:{ranges:'1800-900', sg:{enabled:true,window:11,poly:3,deriv:2}, baseline:'none', norm:'snv'},
 b:{ranges:'1800-900', sg:{enabled:false}, baseline:'rubber', norm:'msc'},
 c:{ranges:'1800-900, 3050-2800', sg:{enabled:true,window:9,poly:2,deriv:1}, baseline:'linear', norm:'l2'},
 d:{ranges:'1800-900', sg:{enabled:false}, baseline:'none', norm:'emsc', emscOrder:2},
};
let t=Date.now();
for (const [k,c] of Object.entries(cfgs)) {
  const r=preprocess(x,Y,c); const flat=new Float64Array(r.X.length*r.x.length); r.X.forEach((row,i)=>flat.set(row,i*r.x.length));
  fs.writeFileSync(`${OUT}X_${k}.bin`, Buffer.from(flat.buffer)); fs.writeFileSync(`${OUT}x_${k}.bin`, Buffer.from(r.x.buffer));
}
console.log('preproc ms', Date.now()-t);
t=Date.now(); const r=preprocess(x,Y,cfgs.a); const P=pca(r.X); console.log('pca ms',Date.now()-t, P.evr.slice(0,5));
const sc=new Float64Array(P.scores.length*3); P.scores.forEach((row,i)=>{sc[i*3]=row[0];sc[i*3+1]=row[1];sc[i*3+2]=row[2]});
fs.writeFileSync(OUT+'pca_a.bin', Buffer.from(sc.buffer));
