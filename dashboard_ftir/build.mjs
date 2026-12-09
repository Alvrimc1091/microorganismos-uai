import { build } from 'esbuild';
import fs from 'fs';
const r = await build({ entryPoints:['src/main.js'], bundle:true, minify:true, format:'iife', write:false, target:'es2019', define:{'process.env.NODE_ENV':'"production"'} });
const app = r.outputFiles[0].text.replace(/<\/script>/gi,'<\\/script>');
const plotly = fs.readFileSync('node_modules/plotly.js-basic-dist-min/plotly-basic.min.js','utf8').replace(/<\/script>/gi,'<\\/script>');
const gl3d = fs.readFileSync('node_modules/plotly.js-gl3d-dist-min/plotly-gl3d.min.js','utf8').replace(/<\/script>/gi,'<\\/script>');
const xlsx = fs.readFileSync('node_modules/xlsx/dist/xlsx.mini.min.js','utf8').replace(/<\/script>/gi,'<\\/script>');
const VERSION = 'v' + JSON.parse(fs.readFileSync('package.json','utf8')).version;
let html = fs.readFileSync('src/template.html','utf8').split('/*VERSION*/').join(VERSION);
// reemplazo con funciones para evitar patrones $& en el contenido
html = html.replace('/*PLOTLY*/', () => plotly).replace('/*PLOTLY3D*/', () => gl3d).replace('/*XLSX*/', () => xlsx).replace('/*APP*/', () => app);
fs.writeFileSync('dashboard_ftir.html', html);
console.log('ok', (html.length/1e6).toFixed(2),'MB');
