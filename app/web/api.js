export const escapeHTML=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let recoveryHandler=null,recovery=null;
let sessionReady;
function hosted(){
 return typeof location!=='undefined'&&!['localhost','127.0.0.1','::1'].includes(location.hostname);
}
async function ensureSession(signal){
 if(!hosted())return;
 if(signal?.aborted)throw new DOMException('Aborted','AbortError');
 if(!sessionReady){
  sessionReady=fetch('/api/session',{cache:'no-store'}).then(async response=>{
   if(!response.ok)throw Error('The research session could not be opened. Reload and try again.');
   const data=await response.json();
   if(data.ready!==true)throw Error('The research session response could not be verified.');
  }).catch(error=>{sessionReady=null;throw error;});
 }
 await sessionReady;
 if(signal?.aborted)throw new DOMException('Aborted','AbortError');
}
export function configureEngineRecovery(handler){recoveryHandler=handler;}
function announce(state){if(typeof window!=='undefined')window.dispatchEvent(new CustomEvent('mitsukeru:engine-recovery',{detail:{state}}));}
function recover(signal){
 if(signal?.aborted)return Promise.reject(new DOMException('Aborted','AbortError'));
 if(!recoveryHandler)return Promise.reject(new Error('The Onco engine is asleep. Reopen the workbench to reconnect.'));
 if(!recovery||recovery.controller.signal.aborted){
  const item={controller:new AbortController(),users:0,promise:null};recovery=item;announce('connecting');
  item.promise=Promise.resolve().then(()=>recoveryHandler(item.controller.signal)).finally(()=>{if(recovery===item){recovery=null;announce('finished');}});
 }
 const item=recovery;item.users++;
 return new Promise((resolve,reject)=>{
  let settled=false;
  const finish=(fn,value)=>{if(settled)return;settled=true;signal?.removeEventListener('abort',onAbort);item.users--;if(item.users===0&&signal?.aborted&&!item.controller.signal.aborted)item.controller.abort();fn(value);};
  const onAbort=()=>finish(reject,new DOMException('Aborted','AbortError'));
  signal?.addEventListener('abort',onAbort,{once:true});
  item.promise.then(value=>finish(resolve,value),error=>finish(reject,error));
  if(signal?.aborted)onAbort();
 });
}
function recoveryEligible(path,body){
 if(typeof location==='undefined'||['localhost','127.0.0.1','::1'].includes(location.hostname))return false;
 if(typeof path!=='string'||path.startsWith('/api/engine/'))return false;
 if(body!==undefined)return path.startsWith('/api/');
 return /^\/api\/(?:jobs\/|targets(?:\/|$)|studies(?:\/|$)|docking\/references(?:\?|$))/.test(path);
}
export async function api(path,body,signal){
 if(!path.startsWith('/api/engine/'))await ensureSession(signal);
 const options=body===undefined?{signal}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal};
 for(let attempt=0;attempt<2;attempt++){
  const response=await fetch(path,options);let data;
  try{data=await response.json();}catch(error){if(error.name==='AbortError')throw error;throw Error('The service could not be reached. Please try again.');}
  if(response.ok)return data;
  if(attempt===0&&response.status===503&&data?.code==='ENGINE_ASLEEP'&&recoveryEligible(path,body)){await recover(signal);continue;}
  throw Error(data.error||'The operation could not be completed.');
 }
 throw Error('The operation could not be completed.');
}
export function node(tag,text,className){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;}
export function download(text,name,type='application/json'){const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);}
