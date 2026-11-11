import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import worker from '../deployment/cloudflare/edge.mjs';
import frontendRelease from '../deployment/cloudflare/frontend-release.mjs';

const env={MITSUKERU_SESSION_KEY:'isolated-session-regression-key'};
const url='https://example.test/api/session';
const first=await worker.fetch(new Request(url),env);
assert.equal(first.status,200);
assert.equal(first.headers.get('Cache-Control'),'no-store');
const header=first.headers.get('Set-Cookie');
assert.match(header,/HttpOnly; Secure; SameSite=Lax/);
const cookie=header.split(';')[0];
const second=await worker.fetch(new Request(url,{headers:{Cookie:cookie}}),env);
assert.equal(second.headers.get('Set-Cookie'),null);
assert.deepEqual(await second.json(),{ready:true});
const post=await worker.fetch(new Request(url,{method:'POST',headers:{Origin:'https://example.test'}}),env);
assert.equal(post.status,405);
const cross=await worker.fetch(new Request(url,{headers:{'Sec-Fetch-Site':'cross-site'}}),env);
assert.equal(cross.status,403);
const forged=await worker.fetch(new Request(url,{headers:{Cookie:cookie.slice(0,-1)+(cookie.endsWith('0')?'1':'0')}}),env);
assert.notEqual(forged.headers.get('Set-Cookie')?.split(';')[0],cookie);

globalThis.location={hostname:'example.test'};
let sessions=0,actions=0;
globalThis.fetch=async(path,options)=>{
 if(path==='/api/session'){
  sessions++;
  await new Promise(resolve=>setTimeout(resolve,30));
  return Response.json({ready:true});
 }
 actions++;
 return Response.json({path,method:options.method||'GET'});
};
const source=await readFile(new URL('../app/web/api.js',import.meta.url),'utf8');
const {api}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const calls=await Promise.all([api('/api/benchmarks/variants'),api('/api/targets'),api('/api/variants/evaluate',{target:'PTEN',mutants:['R130Q']})]);
assert.equal(sessions,1);
assert.equal(actions,3);
assert.equal(calls[2].method,'POST');
console.log(JSON.stringify({sessionCookie:true,reuse:true,forgeryRejected:true,crossOriginRejected:true,concurrentBootstrapRequests:sessions,researchRequests:actions}));

const entryEnv={...env,ASSETS:{fetch:async()=>new Response('original-company-assets')}};
for(const origin of ['https://metastability.tech/mitsukeru/','https://mitsukeru.metastability.tech/']){
 const page=await worker.fetch(new Request(origin),entryEnv);
 assert.match(await page.text(),new RegExp(frontendRelease.script));
 assert.equal(page.headers.get('Cache-Control'),'no-cache');
 const script=await worker.fetch(new Request(origin+frontendRelease.script),entryEnv);
 assert.match(await script.text(),/dock-representation/);
 assert.equal(script.headers.get('X-Mitsukeru-Release'),frontendRelease.script);
 const head=await worker.fetch(new Request(origin+frontendRelease.script,{method:'HEAD'}),entryEnv);
 assert.equal(await head.text(),'');
}
assert.equal(await (await worker.fetch(new Request('https://metastability.tech/'),entryEnv)).text(),'original-company-assets');
assert.equal((await worker.fetch(new Request('https://metastability.tech/mitsukeru'),entryEnv)).status,308);
console.log('Release-bound product entry and original company landing routing passed.');
