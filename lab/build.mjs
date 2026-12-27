// Build a standalone paired motion viewer. All scene assets and logs are embedded.
import {createRequire} from 'node:module';
import path from 'node:path';
import fs from 'node:fs';
import {gzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
process.chdir(fileURLToPath(new URL('.',import.meta.url)));
const deps=path.resolve(process.env.VIEWER_MODULES||'node_modules');
const require=createRequire(path.join(deps,'_resolve.cjs'));
const {build}=require('esbuild');
const read=f=>fs.readFileSync(f,'utf8');
const digest=b=>createHash('sha256').update(b).digest('hex');
const gz=b=>gzipSync(b,{level:8}).toString('base64');
const raw='../film/raw/', models=path.resolve(process.env.MODELS||'models');
const catalog=JSON.parse(read(raw+'index.json'));
const chunks={},scenes={};
for(const task of ['peg','tool','poke']){
  const pair=['uniform','calibrated'].map(m=>JSON.parse(read(raw+task+'-win-'+m+'.json')));
  if(pair[0].row.seed!==pair[1].row.seed || JSON.stringify(pair[0].series[0])!==JSON.stringify(pair[1].series[0]))throw Error('Different initial states');
  const trial=catalog.find(c=>c.name===task+'-win-calibrated').trial;
  const bytes=fs.readFileSync(path.join(models,task+'.glb'));
  if(bytes.readUInt32LE(0)!==0x46546c67||bytes.readUInt32LE(8)!==bytes.length)throw Error('Bad GLB');
  const tail=20+bytes.readUInt32LE(12);
  const doc=JSON.parse(bytes.subarray(20,tail).toString('utf8')),prefix=bytes.subarray(0,tail+8);
  const check=Buffer.alloc(bytes.length);
  prefix.copy(check);
  const refs=[];
  for(const view of doc.bufferViews){
    const at=prefix.length+(view.byteOffset||0),v=bytes.subarray(at,at+view.byteLength);
    const id=digest(v);
    if(!(id in chunks))chunks[id]=gz(v);
    v.copy(check,at);refs.push([at,id]);
  }
  if(!check.equals(bytes))throw Error('GLB padding discrepancy');
  scenes[task]={trace:gz(JSON.stringify(pair)),trial,refs,head:gz(prefix),sha256:digest(bytes)};
}
const data={scenes,chunks,stats:gz(read('viewer.json')),history:gz(read('history.json'))};
const packed=await build({entryPoints:['app.js'],nodePaths:[deps],write:false,bundle:true,platform:'browser',
        format:'iife',target:'es2021',minify:true,legalComments:'inline'});
const js=packed.outputFiles[0].text.replace(/<\/script/gi,'<\\/script');
const html=read('template.html').replace('/*PACKED*/',()=>JSON.stringify(data)).replace('/*BUNDLE*/',()=>js)
           .replace('/*LICENSES*/',()=>read('NOTICE.txt').replaceAll('&','&amp;').replaceAll('<','&lt;'));
fs.writeFileSync('../Lab.html',html);
console.log('bytes',Buffer.byteLength(html),Object.keys(chunks).length,'unique GLB chunks',digest(html));
