import assert from 'node:assert/strict';
import {activityPulse,engineControl,previewConnection} from '../deployment/cloudflare/daytona-control.mjs';
const env={DAYTONA_CONTROL_KEY:'private-control-test',DAYTONA_SANDBOX_ID:'configured-sandbox-only',DAYTONA_ORGANIZATION_ID:'company-test',ENGINE_ORIGIN:'https://4338-configured-sandbox-only.example'};
let state='stopped';let gpu=0;let conflict=false;const calls=[];
globalThis.fetch=async(url,options)=>{
 const path=String(url);calls.push({url:path,options});
 if(path.endsWith('/start')){
  if(conflict){state='starting';return new Response(null,{status:409});}
  return Response.json({state:'starting'});
 }
 if(path.endsWith('/preview-url'))return Response.json({url:env.ENGINE_ORIGIN,token:'private-preview-test'});
 if(path.endsWith('/api/health'))return Response.json({status:'available'});
 if(path.endsWith('/last-activity'))return new Response(null,{status:204});
 return Response.json({state,gpu});
};
const request=path=>new Request('https://metastability.tech'+path,{method:path.endsWith('start')?'POST':'GET'});
let result=await engineControl(request('/api/engine/start'),env);assert.equal(result.status,202);assert.equal(calls.at(-1).url,'https://app.daytona.io/api/sandbox/configured-sandbox-only/start');assert.equal(calls.at(-1).options.method,'POST');
state='started';const count=calls.length;result=await engineControl(request('/api/engine/start'),env);assert.equal((await result.json()).ready,true);assert.ok(calls.slice(count).every(call=>!call.url.endsWith('/start')));
gpu=1;assert.equal((await engineControl(request('/api/engine/start'),env)).status,409);gpu=0;
const preview=await previewConnection(env);assert.equal(preview.token,'private-preview-test');assert.ok(!JSON.stringify(await (await engineControl(request('/api/engine/status'),env)).json()).includes('private'));
await assert.rejects(()=>engineControl(request('/api/engine/start'),{}));
state='stopped';
await assert.rejects(()=>previewConnection(env),{code:'ENGINE_ASLEEP'});
assert.ok(!calls.at(-1).url.endsWith('/preview-url'));
conflict=true;
assert.deepEqual(await (await engineControl(request('/api/engine/start'),env)).json(),{state:'starting',ready:false,retry_after_seconds:3});
env.MITSUKERU_ENGINE_KEY='server-only-activity-key';
const pulse=key=>new Request('https://metastability.tech/api/engine/activity',{method:'POST',headers:{'X-Mitsukeru-Engine-Key':key}});
const before=calls.length;
assert.equal((await activityPulse(pulse('invalid'),env)).status,403);
assert.equal(calls.length,before);
assert.equal((await activityPulse(pulse(env.MITSUKERU_ENGINE_KEY),env)).status,200);
assert.equal(calls.at(-1).url,'https://app.daytona.io/api/sandbox/configured-sandbox-only/last-activity');
console.log(JSON.stringify({status:'pass',scope:'fixed-sandbox wake, conflict recovery, sleeping preflight, readiness, private preview, authenticated activity'}));
