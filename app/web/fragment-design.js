import {api, node} from './api.js';
function designFailure(job) {
 if (job.status==='cancelled') return 'Design cancelled. No partial result was published.';
 if (job.status==='memory_pressure'||job.status==='memory_exceeded'||/memory headroom|ResourceUnavailable/i.test(job.error||'')) {
  return 'The engine did not have enough free memory for this design. Close unused applications if running locally, or try the hosted workbench.';
 }
 return 'The design calculation did not finish. Review the inputs and submit again.';
}
const ACTIVE=new Set(['queued','preparing','running','validating','cancelling']);
export function initFragmentDesign(signal,getStudy=()=>null,onPreview=async()=>{},{activity=()=>{},onTransfer=()=>{},requirePocket=false}={}) {
 const form=document.getElementById('fragment-design-form'),output=document.getElementById('fragment-design-output'),submit=form.querySelector('[type=submit]'),clear=document.getElementById('design-clear');
 let studyId=null,activeId=null,terminalId=null,loading=false,context=null,cancelButton=null;
 function busy(value){clear.disabled=value;submit.disabled=value||(requirePocket&&!getStudy()?.context?.pocket);if(!value)activity('design');output.toggleAttribute('data-busy',value);output.setAttribute('aria-busy',String(value));}
 function progress(job){
  activity('design','Pocket design',job.stage||'Generating and placing molecules',job);
  output.replaceChildren(node('p',job.stage?.startsWith('Design ')?job.stage.replaceAll('_',' '):job.status==='queued'?'Waiting to design molecules…':'Generating and placing molecules in the saved pocket…'));
  output.setAttribute('aria-live','polite');cancelButton=node('button','Cancel design','button button-small button-outline');cancelButton.type='button';
  cancelButton.disabled=job.status==='cancelling';cancelButton.onclick=async()=>{cancelButton.disabled=true;try{await api('/api/jobs/'+activeId+'/cancel',{},signal);await poll();}catch(error){if(error.name!=='AbortError')output.append(node('p',error.message));}};output.append(cancelButton);
 }
 function sameContext(){const s=getStudy();return !context||s?.id===context.id&&s.revision===context.revision;}
 function render(data){
  busy(false);output.replaceChildren();const rows=[];
  if(data.pocket_design)output.append(node('p','Molecules placed in the saved pocket and screened for geometry and steric clashes. Binding remains to be assessed.','inspection-note'));
  let fitOnly;
  if(data.pocket_design){const label=node('label',undefined,'inspection-note');fitOnly=node('input');fitOnly.type='checkbox';label.append(fitOnly,document.createTextNode(' Show geometry fits only'));output.append(label);const c=data.pocket_design.counts;output.append(node('p',c.accepted+' geometry fits · '+c.rejected+' rejected · '+c.unsupported+' unsupported'));}
  for(const candidate of data.candidates){
   const label=node('label',undefined,'molecule-row'),check=node('input');check.type='checkbox';check.checked=!candidate.pocket_pose||candidate.pocket_pose.status==='accepted';
   const text=candidate.smiles+' · '+candidate.molecular_weight_Da.toFixed(1)+' Da · '+candidate.rule_of_five_violations+' rule-of-five flags'+(candidate.pains_alerts.length?' · '+candidate.pains_alerts.join(', '):'')+(candidate.pocket_pose?' · geometry: '+candidate.pocket_pose.status:'');label.append(check,node('span',text));rows.push([check,candidate,label]);output.append(label);
   if(candidate.pocket_pose?.sdf){const preview=node('button','Preview in pocket','button button-small button-outline');preview.type='button';preview.onclick=async()=>{if(!sameContext()){output.append(node('p','The saved study changed. Return to the original context or generate designs for this pocket.'));return;}try{await onPreview(candidate,context);}catch(error){if(error.name!=='AbortError')output.append(node('p',error.message));}};label.append(preview);}
   const contacts=candidate.pocket_pose?.residue_contacts?.filter(r=>r.within_contact_cutoff)||[];
   if(contacts.length)label.append(node('small','Residue contacts: '+contacts.map(r=>r.residue_name+' '+r.author_chain_id+':'+r.author_residue_number+(r.insertion_code||'')+' ('+r.minimum_distance_angstrom.toFixed(1)+' Å)').join(', ')));
  }
  if(fitOnly)fitOnly.onchange=()=>{for(const[,candidate,label]of rows)label.hidden=fitOnly.checked&&candidate.pocket_pose?.status!=='accepted';};
  const transfer=node('button','Use selected designs','button button-small');transfer.type='button';transfer.onclick=()=>{if(!sameContext()){output.append(node('p','The saved study changed. Generate designs for the current pocket before importing.'));return;}const input=document.getElementById('candidate-input'),source=document.getElementById('candidate-source'),products=rows.filter(([check])=>check.checked).map(([,candidate])=>candidate.name+'\t'+candidate.smiles);if(!products.length)return;input.value=[...(input.value.trimEnd()?[input.value.trimEnd()]:[]),...products].join('\n');if(!source.value.trim())source.value=data.pocket_design?'Pocket-guided fragment design':'One-site fragment assembly';onTransfer();input.focus();};output.append(transfer,node('p',data.scope,'inspection-note'));
 }
 async function poll(){
  if(!activeId||activeId===terminalId||loading||signal.aborted)return;
  loading=true;const id=activeId;
  try{const job=await api('/api/jobs/'+id,undefined,signal);if(signal.aborted||id!==activeId)return;if(context&&!sameContext()){terminalId=id;busy(false);output.replaceChildren(node('p','The saved study changed. Open the original study context to review this calculation.'));return;}if(ACTIVE.has(job.status)){busy(true);progress(job);return;}terminalId=id;busy(false);if(job.status==='complete'&&job.receipt&&!job.integrity_error){render(job.receipt.result.result);const record=node('a','Download design calculation');record.href='/api/jobs/'+id+'/receipt';record.download='mitsukeru-pocket-design.json';output.append(record);}else output.replaceChildren(node('p',designFailure(job)));}
  catch(error){if(error.name!=='AbortError'){output.replaceChildren(node('p',error.message));busy(false);}}
  finally{loading=false;}
 }
 function sync(){const study=getStudy();if(studyId===study?.id){submit.disabled=!!activeId&&activeId!==terminalId||(requirePocket&&!study?.context?.pocket);return;}studyId=study?.id||null;activeId=study?.history?.filter(e=>e.kind==='pocket_design_submitted').at(-1)?.payload.job_id||null;terminalId=null;context=study?{id:study.id,revision:study.revision,target:study.context.target,structure_id:study.context.structure_id}:null;output.replaceChildren();busy(!!activeId);}
 form.onsubmit=async event=>{
  event.preventDefault();if(submit.disabled||(requirePocket&&!getStudy()?.context?.pocket))return;busy(true);activity('design','Pocket design','Submitting scaffold and fragments');output.replaceChildren(node('p','Preparing designs…'));
  let submissionContext=null;
  try{const study=getStudy(),payload={scaffold:form.elements.scaffold.value.trim(),fragments:form.elements.fragments.value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean)};studyId=study?.id||null;context=study?.context?.pocket?{id:study.id,revision:study.revision,target:study.context.target,structure_id:study.context.structure_id}:null;
   if(context){submissionContext=context;const job=await api('/api/studies/'+study.id+'/design',{revision:study.revision,...payload},signal);if(signal.aborted||context!==submissionContext||!sameContext()){if(context===submissionContext){busy(false);output.replaceChildren();}return;}activeId=job.id;terminalId=null;progress(job);await poll();}
   else{activeId=null;terminalId=null;const originalId=study?.id||null,originalRevision=study?.revision??null;const data=await api('/api/design/fragments',payload,signal);const current=getStudy();if(signal.aborted||originalId!==(current?.id||null)||originalRevision!==(current?.revision??null)){busy(false);return;}render(data);}
  }catch(error){if(submissionContext&&(context!==submissionContext||!sameContext())){if(context===submissionContext){busy(false);output.replaceChildren();}return;}busy(false);if(error.name!=='AbortError')output.replaceChildren(node('p',error.message));}
 };
 clear.onclick=()=>{form.reset();activeId=null;terminalId=null;output.replaceChildren();busy(false);};
 return {sync,poll};
}


