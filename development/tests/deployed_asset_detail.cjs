const fs=require('node:fs'),crypto=require('node:crypto');
const {chromium}=require('C:/Users/YASH/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{const b=await chromium.launch({headless:true,executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe',args:['--enable-unsafe-swiftshader']});
try{const p=await b.newPage();const out=[];for(const root of ['https://ms-metastability.c-users-yash-desktop-project-copy-7.workers.dev/mitsukeru/','https://metastability.tech/mitsukeru/','https://mitsukeru.metastability.tech/']){
 await p.goto(root+'#home');for(const name of ['workbench-layout.js','workbench.js','repair.css']){
 const result=await p.evaluate(async name=>{const r=await fetch(name+'?release=20261109-representation',{cache:'reload'});const body=await r.text();return {status:r.status,body,cache:r.headers.get('cache-control'),etag:r.headers.get('etag'),age:r.headers.get('age'),contentType:r.headers.get('content-type'),responseUrl:r.url,documentUrl:location.href,base:document.baseURI};},name);
 const expected=fs.readFileSync('app/web/'+name,'utf8');
 out.push({root,name,status:result.status,matches:result.body===expected,representation:result.body.includes('dock-representation'),cache:result.cache,etag:result.etag,age:result.age,diagnostic:{type:result.contentType,url:result.responseUrl,documentUrl:result.documentUrl,base:result.base,snippet:result.body.slice(0,200)},sha:crypto.createHash('sha256').update(result.body).digest('hex')});
 } }
 console.log(JSON.stringify(out));fs.writeFileSync('tests/results/deployed-asset-query-check.json',JSON.stringify(out,null,2));
}finally{await b.close();}})().catch(e=>{console.error(e);process.exitCode=1;});