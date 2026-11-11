import {referenceLigands} from './reference-ligands.js';
import {workbenchActivity} from './workbench-activity.js';
import {ensureHostedEngine} from './engine-control.js';
import {structureContacts} from './structure-contacts.js';
import{candidateEvidence}from'./candidate-evidence.js';
import{initFragmentDesign}from'./fragment-design.js';
import{dockingPanel}from'./docking-panel.js';
import{api,node as n,escapeHTML as e,download}from'./api.js';import{MolecularScene,ContactGraph}from'./molecular-scene.js';
let disposeCurrent=()=>{};export function disposeWorkbench(){disposeCurrent();disposeCurrent=()=>{};}
export {workbench} from './workbench-layout.js';
export async function initWorkbench({toast,initialTab}){const $=id=>document.getElementById(id);let alive=true,targets=[],target=null,study=null,geometry=null,pockets=[],selectedPocket=null,selection=new Set(),measureSelection=[],currentResidue=null,runId=null,result=null,polling=false,terminalRun=null,loadedRun=null,screenElapsed=null,tab='structure',engineReady=false,epoch=0,generation=0,pendingContext=false,engineStartedStudy=false,creatingStudy=null,creatingGeneration=-1,actionBusy=false,contextQueue=Promise.resolve(),contextPending=0;const abort=new AbortController(),signal=abort.signal;const activity=workbenchActivity(signal);let scene=new MolecularScene($('protein-scene'),id=>selectResidue(id,false)),graph=new ContactGraph($('contact-graph'),id=>selectResidue(id,true));
 const viewer=$('protein-viewer');
 const sceneHome=viewer.parentElement;
 const sceneAnchor=viewer.nextElementSibling;
 function moveScene(name){
  const home=name==='docking'?$('docking-scene-slot'):sceneHome;
  if(viewer.parentElement!==home){
   if(home===sceneHome)home.insertBefore(viewer,sceneAnchor);
   else home.append(viewer);
  }
  if(name==='docking'||name==='structure')requestAnimationFrame(()=>{if(alive)scene.resize();});
 }

 const error=err=>{if(!alive||err.name==='AbortError')return;$('workspace-error').textContent=err.message||String(err);$('workspace-error').hidden=false;};const clearError=()=>{$('workspace-error').hidden=true;};function setTab(name){tab=name;moveScene(name);for(const button of document.querySelectorAll('[data-tab]')){const selected=button.dataset.tab===name;button.setAttribute('aria-selected',String(selected));button.tabIndex=selected?0:-1;}for(const name2 of ['structure','candidates','design','docking','hit','results'])$(name2+'-tab').hidden=name2!==name;if(name==='docking'&&engineReady)docking.loadReferences();graph.draw();if(name==='structure')requestAnimationFrame(()=>{if(alive)scene.resize();});}
 function openPockets(){setTab('structure');setInspector('pockets');$('pocket-select').focus();}
 function setInspector(name){for(const button of document.querySelectorAll('[data-inspector]'))button.setAttribute('aria-selected',String(button.dataset.inspector===name));for(const part of ['residues','pockets','contacts'])$(part+'-inspector').hidden=part!==name;graph.draw();}
 function variant(){return $('variant').value==='custom'?$('custom-variant').value.trim():$('variant').value;}
 function currentStructure(){return target?.structures.find(s=>s.id===$('structure').value);}
 function usesPresetDockingSite(){
  const structure = currentStructure();
  const reference = docking.referenceFor(target?.symbol, structure?.id);
  return reference ? Boolean(reference.fixed_search_box) : Boolean(structure?.receptor_state);
 }
 function syncPocketControl(){
  const preset = usesPresetDockingSite();
  const savedCavity = study?.context.pocket?.structure_id === $('structure').value;
  const button = $('use-pocket');
  button.hidden = preset && !savedCavity;
  button.disabled = preset ? !savedCavity : !selectedPocket;
  button.textContent = preset ? 'Clear saved cavity' : 'Use this pocket';
  const count = pockets.length ? pockets.length + ' computed cavities' : 'No cavity data is available for this structure.';
  $('pocket-status').textContent = preset
   ? count + ' · Inspect cavities here. Docking uses the preset site.'
   : count;
 }
 function label(r){return r.residue_name+' '+(r.author_chain_id||'_')+':'+r.author_residue_number+(r.insertion_code||'');}
 async function savedStudies(){
  const navigation=generation;
  const data=await api('/api/studies',undefined,signal);
  if(!alive||navigation!==generation)return;
  const control=$('study-open');
  control.replaceChildren(new Option('Choose a saved study',''));
  const symbols=[...new Set(data.studies.map(item=>item.context.target))].sort();
  for(const symbol of symbols){
   const group=document.createElement('optgroup');
   group.label=symbol;
   for(const saved of data.studies.filter(item=>item.context.target===symbol)){
    const context=saved.context;
    const when=new Date(saved.updated*1000).toLocaleString();
    const label=saved.name+' · '+context.variant+' · '+context.structure_id+
     (context.pocket?' / pocket '+context.pocket.id:'')+' · '+saved.candidate_count+' molecules · '+when;
    group.append(new Option(label,saved.id));
   }
   control.append(group);
  }
  if(study)control.value=study.id;
 }
 function renderTargets(){$('mobile-target').replaceChildren();for(const t of targets){const option=n('option',t.symbol+' · '+t.accession);option.value=t.symbol;$('mobile-target').append(option);}$('mobile-target').value=target?.symbol||'';const box=$('target-list');box.replaceChildren();for(const t of targets){const b=n('button',undefined,'campaign-link'+(t.symbol===target?.symbol?' active':''));b.dataset.target=t.symbol;b.append(n('span',t.symbol),n('small',t.accession));b.onclick=()=>startTarget(t);box.append(b);}}
 function formContext(){const existing=study?.context;$('target-title').textContent=target.symbol+(existing?.variant&&existing.variant!=='WT'?' · '+existing.variant:'');$('target-subtitle').textContent=target.name;$('context-label').textContent='Oncology / '+target.accession;$('study-name').value=study?.name||target.symbol+' study';$('study-name').readOnly=!!study;$('variant').replaceChildren();for(const v of target.variants){const o=n('option',v.label);o.value=v.id;$('variant').append(o);}const custom=n('option','Custom substitution');custom.value='custom';$('variant').append(custom);$('structure').replaceChildren();for(const s of target.structures){const o=n('option',s.kind==='rcsb_experimental'?'PDB '+s.id+' · '+(s.receptor_state?.label ?? 'experimental'):'AlphaFold · full-length prediction');o.value=s.id;$('structure').append(o);}if(existing){if(target.variants.some(v=>v.id===existing.variant))$('variant').value=existing.variant;else{$('variant').value='custom';$('custom-variant').value=existing.variant;}$('structure').value=existing.structure_id;}else{$('structure').value=((initialTab==='docking'&&!engineStartedStudy?target.structures.find(s=>s.kind==='rcsb_experimental'&&(!s.receptor_state||s.receptor_state.variant==='WT')):null)||target.structures.find(s=>s.kind==='alphafold_predicted')||target.structures[0]).id;$('custom-variant').value='';}$('custom-variant-wrap').hidden=$('variant').value!=='custom';$('save-study').textContent=study?'Study saved':'Save study';$('export-study').disabled=!study;renderTargets();renderLibraries();renderCandidates();scope();}
 function scope(){const row=target.variants.find(v=>v.id===variant());$('prediction-scope').textContent=row?.binding_classifier_row?'Binding classification is available for '+row.binding_classifier_row+'. '+(row.affinity_model_row?'A separate exact-Kd estimate is also available.':'Exact-affinity estimation is not yet supported for this state.')+' Probability is withheld without adequate calibration or domain support.':row?.affinity_model_row?'Biochemical Kd estimates and empirical uncertainty are available for '+row.affinity_model_row+'. '+(row.calibrated_affinity_probability?'Hit probability is withheld outside the calibrated domain.':'Calibrated hit probability is withheld for limited support.'):row?.model_row?'Chemical profiles and experimental binding scores are available for '+row.model_row+'. Scores are not measured affinity or calibrated probabilities.':'Chemical profiles are available. This target/variant does not currently have a binding model.';}
 async function startTarget(t){engineStartedStudy=true;generation++;pendingContext=false;activity('hit');$('only-hits').checked=false;clearError();target=t;study=null;selection.clear();runId=null;result=null;loadedRun=null;terminalRun=null;$('study-open').value='';$('save-state').textContent='';$('run-status').textContent='';$('run-status').removeAttribute('data-busy');$('cancel-run').hidden=true;screenElapsed=null;setTab('structure');setInspector('residues');formContext();renderResults();await loadStructure();}
 async function loadStructure(){$('hide-docked-pose').hidden=true;scene.invalidate?.();$('structure-coverage').textContent='Loading structure coverage…';$('toggle-waters').hidden=true;$('toggle-waters').setAttribute('aria-pressed','false');$('toggle-waters').textContent='Show waters';const own=++epoch;const t=target.symbol,id=$('structure').value;activity('structure','Structure','Loading '+id+' and pocket geometry');selectedPocket=null;pockets=[];docking.sync();currentResidue=null;measureSelection=[];$('pocket-select').disabled=true;$('measurement-text').textContent='Select residues to inspect them.';$('structure-loading').hidden=false;$('structure-loading').textContent='Loading '+id+'…';$('residue-list').replaceChildren();$('selected-residue').replaceChildren(n('p','Select a residue to inspect its chemistry.'));$('pocket-metrics').replaceChildren();$('pocket-residues').replaceChildren();$('contact-layers').replaceChildren();$('use-pocket').disabled=true;try{const [g,p]=await Promise.all([api('/api/targets/'+t+'/structures/'+id+'/geometry',undefined,signal),api('/api/targets/'+t+'/structures/'+id+'/pockets',undefined,signal),docking.loadReferences()]);if(!alive||own!==epoch)return;geometry=g;pockets=p.pockets||[];docking.sync();structureContacts($('contact-layers'),g,graph,ids=>scene.select(ids,true),id=>selectResidue(id,true));$('pocket-select').disabled=false;const structure=currentStructure();const count=g.counts.polymer_ca_residues;const mapped=new Set(g.residues.filter(r=>r.ca_xyz&&r.canonical_position).map(r=>r.canonical_position)).size;const predicted=structure.kind==='alphafold_predicted';$('structure-coverage').textContent=predicted?'Full-length AlphaFold prediction · '+count+' coordinate residues':('Experimental construct · '+count+' observed protein residues'+(mapped?' · '+mapped+' of '+target.length+' canonical positions mapped':''));$('full-length-reference').hidden=predicted||!target.structures.some(s=>s.kind==='alphafold_predicted');$('dock-view-caption').textContent=t+' · '+id+' · '+count+' protein residues · drag to rotate';$('structure-caption').textContent=t+' · '+id+' · '+(structure.kind==='rcsb_experimental'?'Experimental RCSB':'AlphaFold prediction')+' · '+g.counts.polymer_ca_residues+' coordinate residues';$('source-description').replaceChildren(n('p',(structure.kind==='alphafold_predicted'?'Predicted AlphaFold reference. pLDDT describes prediction confidence; it does not measure binding.':'Experimental RCSB structure. The construct may be partial or contain substitutions. Canonical residue mapping is shown only where verified.')+' Changing the study variant does not remodel these coordinates.'));const source=n('a',structure.kind==='rcsb_experimental'?'View RCSB deposition ↗':'View AlphaFold record ↗');source.href=structure.kind==='rcsb_experimental'?'https://www.rcsb.org/structure/'+encodeURIComponent(id):'https://alphafold.ebi.ac.uk/entry/'+encodeURIComponent(target.accession);source.target='_blank';source.rel='noopener noreferrer';$('source-description').append(source);if(structure.verified_mapping?.residue_mapping_status==='unresolved_construct_alignment')$('source-description').append(n('p','This experimental construct has unresolved residue alignment. Use the separately verified predicted reference for canonical sequence context.'));const coordinateSource=n('a','Open source coordinate file');coordinateSource.href=structure.source_url;coordinateSource.target='_blank';coordinateSource.rel='noopener';$('source-description').append(coordinateSource);$('download-structure').href='/api/targets/'+t+'/structures/'+id;$('download-structure').download=t+'-'+id+'.pdb';$('pocket-select').replaceChildren(n('option','Choose a pocket'));$('pocket-select').firstChild.value='';for(const p of pockets){const option=n('option','Pocket '+p.id+' · '+p.volume.value.toFixed(0)+' Å³'+(docking.referenceFor(t,id)?.qualified_pocket_ids?.includes(p.id)?' · supports docking':''));option.value=p.id;$('pocket-select').append(option);}syncPocketControl();const confidence=document.querySelector('[data-style="confidence"]');confidence.disabled=structure.kind!=='alphafold_predicted';confidence.title=confidence.disabled?'pLDDT is available on predicted structures.':'';renderResidues();graph.set(geometry);$('contact-summary').textContent=g.graph.nodes.length+' Cα residues · '+g.graph.edges.length+' proximity contacts';const loaded=await scene.load(t,id,g,signal);if(!alive||own!==epoch||!loaded)return;activity('structure');$('toggle-waters').hidden=!scene.hasWaters();$('structure-loading').hidden=true;for(const b of document.querySelectorAll('[data-style]'))b.setAttribute('aria-pressed',String(b.dataset.style==='cartoon'));$('dock-representation').value='cartoon';$('surface-legend').textContent='';if(study?.context.pocket&&study.context.pocket.structure_id===id){$('pocket-select').value=study.context.pocket.id;await selectPocket();}}catch(err){if(alive&&own===epoch){activity('structure');$('structure-loading').textContent='The structure could not be opened. Choose another reference or try again.';error(err);}}}
 function renderResidues(){if(!geometry)return;const query=$('residue-search').value.trim().toLowerCase();const residues=geometry.residues.filter(r=>r.ca_xyz);const list=$('residue-list');list.replaceChildren();const sequence=$('observed-sequence');sequence.replaceChildren();for(const r of residues){const button=n('button',r.one_letter||'?',r.id===currentResidue?'selected':'');button.dataset.residue=r.id;button.title=label(r)+(r.canonical_position?' · canonical '+r.canonical_position:'');button.onclick=()=>selectResidue(r.id,true);sequence.append(button);if(!query||label(r).toLowerCase().includes(query)){const b=n('button',label(r),'residue-link'+(r.id===currentResidue?' selected':''));b.dataset.residueId=r.id;b.onclick=()=>selectResidue(r.id,true);list.append(b);}}}
 function selectResidue(id,focus=true){if(!geometry)return;const r=geometry.residues.find(r=>r.id===id);if(!r)return;currentResidue=id;if(r.ca_xyz&&!measureSelection.includes(id))measureSelection.push(id);if(measureSelection.length>3)measureSelection.shift();const box=$('selected-residue');box.replaceChildren(n('h3',label(r)));const dl=n('dl',undefined,'residue-facts');for(const [k,v] of [['Canonical position',r.canonical_position??'Unresolved'],...(r.canonical_residue?[['Canonical residue',r.canonical_residue],['Coordinate residue',r.one_letter||'Unknown'],['Construct difference',r.construct_substitution==null?'Unknown':r.construct_substitution?'Yes':'No']]:[]),['Hydropathy',r.hydropathy==null?'Unavailable':r.hydropathy.toFixed(1)],['Cα / Å',r.ca_xyz?.map(x=>x.toFixed(2)).join(', ')||'Missing'],...(r.plddt!=null?[['pLDDT',r.plddt.toFixed(1)]]:[])]){dl.append(n('dt',k),n('dd',String(v)));}box.append(dl);scene.select([id],focus);graph.select(id);for(const button of document.querySelectorAll('[data-residue]'))button.classList.toggle('selected',button.dataset.residue===id);for(const button of document.querySelectorAll('[data-residue-id]'))button.classList.toggle('selected',button.dataset.residueId===id);const seq=document.querySelector('[data-residue="'+CSS.escape(id)+'"]');if(seq){const strip=seq.parentElement;strip.scrollTo({left:Math.max(0,seq.offsetLeft-strip.offsetLeft-strip.clientWidth/2),behavior:'smooth'});}$('measurement-text').textContent=measureSelection.map(id=>label(geometry.residues.find(r=>r.id===id))).join(' → ');const edges=geometry.graph.edges.filter(e=>e.source===id||e.target===id);$('contact-neighbours').replaceChildren(n('h3',edges.length+' neighbouring residues'));for(const edge of edges){const neighbour=geometry.residues.find(r=>r.id===(edge.source===id?edge.target:edge.source));const b=n('button',label(neighbour)+' · '+edge.distance_angstrom.toFixed(2)+' Å','residue-link');b.onclick=()=>selectResidue(neighbour.id,true);$('contact-neighbours').append(b);}window.mitsukeruView.selectedResidue=id;}
 async function selectPocket(){const own=epoch;const id=Number($('pocket-select').value);selectedPocket=pockets.find(p=>p.id===id)||null;$('pocket-metrics').replaceChildren();$('pocket-residues').replaceChildren();syncPocketControl();try{if(!selectedPocket){await scene.pocket(target.symbol,$('structure').value,null);graph.set(geometry);return;}const p=selectedPocket,dl=n('dl',undefined,'residue-facts');for(const [k,v]of[['Volume',p.volume.value.toFixed(1)+' Å³'],['Cavity span',p.alpha_sphere_center_maximum_pairwise_distance.value.toFixed(2)+' Å'],['Solvent-path depth',p.solvent_path_depth?.depth_angstrom!=null?'~'+p.solvent_path_depth.depth_angstrom.toFixed(1)+' Å':'Unresolved'],['Contact residues',p.contact_residues.length],['Hydrophobic fraction',(100*p.residue_composition.hydrophobic_fraction).toFixed(1)+'%'],['Charged fraction',(100*p.residue_composition.charged_fraction).toFixed(1)+'%']])dl.append(n('dt',k),n('dd',String(v)));$('pocket-metrics').append(dl);for(const r of p.contact_residues){const match=geometry.residues.find(x=>x.author_chain_id===r.author_chain&&String(x.author_residue_number)===String(r.author_residue_number)&&(x.insertion_code||'')===(r.insertion_code||'')&&x.residue_name===r.residue_name);const b=n('button',r.residue_name+' '+r.author_chain+':'+r.author_residue_number,'residue-link');b.disabled=!match;b.onclick=()=>selectResidue(match.id,true);$('pocket-residues').append(b);}const ids=await scene.pocket(target.symbol,$('structure').value,p);if(!alive||own!==epoch)return;graph.set(geometry,ids);window.mitsukeruView.pocketId=p.id;}catch(err){error(err);}}
 function renderCandidates(){const candidates=study?.candidates||[];$('candidate-count').textContent=candidates.length?'· '+candidates.length:'';$('candidate-list').replaceChildren();for(const c of candidates){const row=n('label',undefined,'molecule-row');const check=n('input');check.type='checkbox';check.checked=selection.has(c.id);check.dataset.candidate=c.id;check.onchange=()=>{if(check.checked)selection.add(c.id);else selection.delete(c.id);renderSelection();};const text=n('span',c.name);text.append(n('small',c.smiles));row.append(check,text);$('candidate-list').append(row);}if(!candidates.length)$('candidate-list').append(n('p','Your study has no molecules yet. Import a set above.','empty-candidates'));renderSelection();}
 const fragments=initFragmentDesign(signal,()=>study,async(candidate,context)=>{if(target?.symbol!==context.target||$('structure').value!==context.structure_id)throw Error('Open the design reference structure first.');setTab('structure');await scene.showPose(candidate.pocket_pose.sdf.split('$$$$')[0],'Generated ligand geometry');if(alive&&scene.poseRef)$('hide-docked-pose').hidden=false;},{activity,onTransfer:()=>setTab('candidates'),requirePocket:true});
 const evidence=candidateEvidence({getStudy:()=>study,getSelection:()=>selection,signal,activity});
 const docking=dockingPanel({
  getStudy:()=>study,getContext:()=>({target:target?.symbol,structure_id:$('structure').value,variant:variant()}),getSelection:()=>selection,
  getPockets:()=>pockets,isVisible:()=>tab==='docking',
  chooseReceptor:async id=>{
   clearError();
   $('structure').value=id;
   await applyStructure();
  },
  choosePocket:async id=>{
   clearError();
   const navigation=generation, reference=$('structure').value;
   if(!pockets.some(pocket=>pocket.id===id))return;
   await ensureStudy();
   if(!alive||navigation!==generation||$('structure').value!==reference)return;
   await syncContext(id);
   $('pocket-select').value=String(id);
   await selectPocket();
  },
  clearPose:async()=>{
   await scene.clearPose();
   if(alive)$('hide-docked-pose').hidden=true;
  },
  canSubmit:()=>!!study&&
   study.context.structure_id===$('structure').value&&
   study.context.variant===variant()&&!pendingContext&&!actionBusy,
  refreshStudy:async id=>{const fresh=await api('/api/studies/'+id,undefined,signal);
   if(alive&&study?.id===id&&fresh.revision===study.revision)study=fresh;},
  showPose:async(data,pose)=>{
   if(target?.symbol!==data.target)throw Error('Open the original study to inspect this pose.');
   if($('structure').value!==data.structure_id)
    throw Error('Select '+data.structure_id+' in Structure & pockets to view this saved pose.');
   if(!$('structure-loading').hidden)throw Error('Wait for the pose reference to finish loading.');
   setTab('docking');
   await scene.showPose(pose.molfile);
   if(alive&&scene.poseRef)$('hide-docked-pose').hidden=false;
  },signal,reportError:error,activity
 });
 function renderSelection(){syncLibrary();syncPocketControl();fragments.sync();docking.sync();evidence.sync();const pocket=study?.context.pocket;$('design-site').textContent=pocket?'Saved pocket '+pocket.id+' · '+study.context.structure_id:'Choose and save a cavity before generating.';$('hit-selected').textContent=selection.size+' selected for screening';$('hit-endpoint').textContent=target?.symbol==='ESR1'?'For ESR1 WT, use the functional antagonist screen below.':'The binding screen reports the supported assay endpoint, affinity where available and any withheld calls.';$('selection-count').textContent=selection.size+' selected';$('evaluate').disabled=!selection.size||pendingContext||actionBusy||target?.symbol==='ESR1';$('import-molecules').disabled=actionBusy;$('save-study').disabled=actionBusy;$('select-all').checked=!!study?.candidates.length&&selection.size===study.candidates.length;}
 async function ensureStudy(){if(study)return;if(creatingStudy&&creatingGeneration===generation)return creatingStudy;const navigation=generation;creatingGeneration=navigation;const body={name:$('study-name').value.trim()||target.symbol+' study',target:target.symbol,variant:variant(),structure_id:$('structure').value};const task=(async()=>{const created=await api('/api/studies',body,signal);if(!alive||navigation!==generation)throw new DOMException('Study navigation changed','AbortError');study=created;$('study-name').readOnly=true;$('save-study').textContent='Study saved';$('export-study').disabled=false;await savedStudies();if(alive&&navigation===generation)localStorage.setItem('mitsukeru:last-study',study.id);})();creatingStudy=task;try{return await task;}finally{if(creatingStudy===task)creatingStudy=null;}}
 async function syncContext(pocket){if(!study)return;const navigation=generation,studyId=study.id,intent={variant:variant(),structure_id:$('structure').value,...(pocket!==undefined?{pocket_id:pocket}:{})};contextPending++;pendingContext=true;renderSelection();const task=contextQueue.catch(()=>{}).then(async()=>{if(!alive||navigation!==generation||study?.id!==studyId)throw new DOMException('Study navigation changed','AbortError');const saved=await api('/api/studies/'+studyId+'/context',{revision:study.revision,...intent},signal);if(!alive||navigation!==generation||study?.id!==studyId)throw new DOMException('Study navigation changed','AbortError');study=saved;$('save-state').textContent='Study saved';$('target-title').textContent=target.symbol+(study.context.variant!=='WT'?' · '+study.context.variant:'');resetScreen();});contextQueue=task;try{await task;}finally{contextPending--;if(navigation===generation){pendingContext=contextPending>0;renderSelection();}}}
 async function openStudy(id){const navigation=++generation;pendingContext=false;activity('hit');$('only-hits').checked=false;clearError();const s=await api('/api/studies/'+id,undefined,signal);if(!alive||navigation!==generation)return;study=s;target=targets.find(t=>t.symbol===s.context.target);selection=new Set(s.candidates.map(c=>c.id));result=null;loadedRun=null;terminalRun=null;screenElapsed=null;const last=s.history.filter(e=>e.kind==='evaluation_submitted').at(-1);resetScreen(last?.payload.job_id||null);formContext();await loadStructure();await poll();localStorage.setItem('mitsukeru:last-study',id);}
 function renderScreenHistory(){
  const control=$('screen-history');
  const events=(study?.history||[]).filter(e=>e.kind==='evaluation_submitted').reverse();
  control.replaceChildren(new Option('Select a saved screen',''),...events.map(({at,payload})=>new Option(
   (payload.context?.target||'Binding screen')+' · '+(payload.candidate_ids?.length||0)+' molecules · '+new Date(at*1000).toLocaleString(),payload.job_id)));
  control.value=runId||'';
  const active=Boolean(runId&&terminalRun!==runId);
  control.disabled=active||!events.length;
  $('clear-screen').disabled=active||!runId;
 }
 function resetScreen(id=null){
  runId=id;
  result=loadedRun=terminalRun=screenElapsed=null;
  $('run-status').removeAttribute('data-busy');
  $('run-status').textContent=id?'Opening saved screen…':'';
  $('cancel-run').hidden=true;
  $('only-hits').checked=false;
  activity('hit');
  renderResults();
 }
 function renderResults(){
  renderScreenHistory();
  const show=!!result;
  $('results-content').hidden=!show;
  $('results-empty').hidden=show||!!runId;
  $('download-results').hidden=!show;
  const body=$('comparison-body');
  body.replaceChildren();
  if(!show){
   $('results-context').textContent='Evaluate a candidate set to compare results.';
   return;
  }
  const {target,variant,structure_id,pocket}=result.context;
  $('results-context').textContent=[target,variant,structure_id,pocket?'Pocket '+pocket.id:null,
   screenElapsed!==null?'Compute '+screenElapsed.toFixed(screenElapsed<1?2:1)+' s':null].filter(Boolean).join(' · ');
  const hits=result.candidates.filter(c=>c.binding_classifier?.predicted_binding_hit===true);
  const withheldCalls=result.candidates.filter(c=>c.binding_classifier?.predicted_binding_hit==null).length;
  const withheldProbabilities=result.candidates.filter(c=>c.binding_classifier?.probability==null).length;
  $('hit-summary').textContent=hits.length+' predicted '+(hits.length===1?'hit':'hits')+' · '+withheldCalls+
   ' binding calls withheld · '+withheldProbabilities+' probabilities withheld · '+result.candidates.length+' screened';
  for(const c of ($('only-hits').checked?hits:result.candidates)){
   const row=n('tr');
   row.dataset.result=c.id;
   const a=c.affinity,d=c.descriptors,b=c.binding_classifier;
   const name=n('td',c.name);
   const details=n('details');
   details.append(n('summary','Molecule details'),n('p',a?.reason||a?.scope||'No qualified affinity model'),
    n('p','pKd interval '+(a?.pKd_interval?.map(v=>v.toFixed(2)).join(' – ')||'withheld')+
     ' · Kd '+(a?.Kd_nM!=null?a.Kd_nM.toPrecision(3)+' nM':'unavailable')));
   if(d)details.append(n('p','MW '+d.molecular_weight_Da.toFixed(2)+' Da · logP '+d.logP.toFixed(2)+
    ' · TPSA '+d.TPSA_A2.toFixed(2)+' Å² · QED '+d.QED.toFixed(3)));
   details.append(n('p','Binding training overlap '+(b?.training_compound?'present':'not recorded for this molecule')+
    ' · affinity training overlap '+(a?.training_compound?'present':'not recorded for this molecule')));
   name.append(details);
   row.append(name,n('td',b?.predicted_binding_hit==null?'Withheld':b.predicted_binding_hit?'Predicted hit':'Predicted non-hit'),
    n('td',b?.probability!=null?(100*b.probability).toFixed(1)+'%':'Withheld'),
    n('td',a?.pKd!=null?a.pKd.toFixed(2):'Unavailable'));
   const cell=n('td'),select=n('select');
   select.setAttribute('aria-label','Decision for '+c.name);
   select.append(new Option('Choose…',''),new Option('Shortlist','shortlist'),new Option('Review','review'),new Option('Discard','discard'));
   const decision=study?.history.filter(e=>e.kind==='decision'&&e.payload.job_id===runId&&e.payload.candidate_id===c.id).at(-1);
   select.value=decision?.payload.decision||'';
   select.onchange=async()=>{
    if(!select.value)return;
    const original=study.id, job=runId;
    try{
     const updated=await api('/api/studies/'+original+'/decisions',{job_id:job,candidate_id:c.id,decision:select.value,notes:$('decision-notes').value},signal);
     if(alive&&study?.id===original&&runId===job){study=updated;toast('Research decision saved.');}
    }catch(err){error(err);}
   };
   cell.append(select);
   row.append(cell);
   body.append(row);
  }
  renderSpecificity();
  $('download-record').href='/api/jobs/'+runId+'/receipt';
  $('download-record').download='mitsukeru-research-record.json';
 }
 $('clear-screen').onclick=()=>{resetScreen();$('run-status').textContent='Result view cleared. Saved records are in Screening history.';};
 $('screen-history').onchange=()=>{const id=$('screen-history').value;if(id){resetScreen(id);poll();}else renderScreenHistory();};
 function renderSpecificity(){const box=$('specificity-panel');box.replaceChildren(n('h3','Cross-target comparison'),n('p','Separate assay models; this comparison does not establish biological selectivity. Missing targets remain unknown.'));for(const c of result.candidates){if(!c.specificity?.panel?.length)continue;const details=n('details'),summary=n('summary',c.name);details.append(summary);const list=n('div',undefined,'target-comparison');for(const p of c.specificity.panel){list.append(n('span',p.target+': '+(p.pKd==null?'Unavailable':p.pKd.toFixed(2)+' pKd')+(p.status==='out_of_domain'?' · outside domain':'')));}details.append(list);box.append(details);}loadEvidence();}
 async function loadEvidence(){const box=$('affinity-evidence');if(!box||box.dataset.loaded)return;try{const report=await api('/api/benchmarks/affinity',undefined,signal);if(!alive||!box.isConnected)return;box.dataset.loaded='true';box.append(n('p','Scaffold-held-out public Kd benchmark · '+report.pooled.n+' supported test pairs · balanced accuracy '+(100*report.pooled.balanced_accuracy).toFixed(1)+'% · RMSE '+report.pooled.RMSE_pKd.toFixed(2)+' pKd. Small target-specific samples limit conclusions.'));const canvas=n('canvas');canvas.width=580;canvas.height=330;canvas.setAttribute('aria-label','Measured versus predicted held-out pKd, with equality line');canvas.className='benchmark-plot';api('/api/benchmarks/binding',undefined,signal).then(binding=>{if(box.isConnected)box.prepend(n('p','Interval-aware binding classifier: '+binding.n+' scaffold-held-out pairs, '+(100*binding.balanced_accuracy).toFixed(1)+'% balanced accuracy. Exact and logically certain censored Kd labels are used for classification; bound values are not treated as exact affinities. This remains below the 85% goal.'));}).catch(()=>{});box.append(canvas);const ctx=canvas.getContext('2d'),points=report.predictions;const min=Math.floor(Math.min(...points.flatMap(p=>[p.measured_pKd,p.predicted_pKd])))-.5,max=Math.ceil(Math.max(...points.flatMap(p=>[p.measured_pKd,p.predicted_pKd])))+.5;const xx=v=>55+(v-min)/(max-min)*485,yy=v=>280-(v-min)/(max-min)*250;ctx.fillStyle='#f5f8fb';ctx.fillRect(0,0,580,330);ctx.strokeStyle='#849cb1';ctx.beginPath();ctx.moveTo(55,30);ctx.lineTo(55,280);ctx.lineTo(540,280);ctx.stroke();ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(xx(min),yy(min));ctx.lineTo(xx(max),yy(max));ctx.stroke();ctx.setLineDash([]);ctx.font='12px Manrope';ctx.fillStyle='#244c69';for(let k=Math.ceil(min);k<=max;k++){ctx.fillText(k,xx(k)-4,299);ctx.fillText(k,31,yy(k)+4);}ctx.fillText('Measured pKd',240,321);ctx.save();ctx.translate(15,205);ctx.rotate(-Math.PI/2);ctx.fillText('Predicted pKd',0,0);ctx.restore();for(const p of points){ctx.beginPath();ctx.fillStyle='#276ba0';ctx.arc(xx(p.measured_pKd),yy(p.predicted_pKd),4,0,Math.PI*2);ctx.fill();}canvas.onmousemove=ev=>{const r=canvas.getBoundingClientRect(),x=(ev.clientX-r.left)*canvas.width/r.width,y=(ev.clientY-r.top)*canvas.height/r.height;const p=points.find(p=>Math.hypot(xx(p.measured_pKd)-x,yy(p.predicted_pKd)-y)<8);canvas.title=p?p.model_row+' · measured '+p.measured_pKd.toFixed(2)+' · predicted '+p.predicted_pKd.toFixed(2):'Held-out scaffold examples';};const link=n('a','Download benchmark');link.href='/api/benchmarks/affinity';link.download='mitsukeru-affinity-benchmark.json';box.append(link);}catch(err){if(err.name!=='AbortError')box.textContent='Model evidence could not load.';}}
 async function poll(){if(!runId||runId===terminalRun||polling||!alive)return;polling=true;const id=runId;try{const job=await api('/api/jobs/'+id,undefined,signal);if(!alive||id!==runId)return;activity('hit','Binding screen',job.stage||job.status,job);$('run-status').toggleAttribute('data-busy',['queued','preparing','running','validating','cancelling'].includes(job.status));$('run-status').textContent=job.status==='complete'?'Evaluation complete.':job.status==='queued'?'Waiting for the current calculation…':['running','preparing','validating'].includes(job.status)?'Evaluating molecules…':job.status==='cancelling'?'Stopping calculation…':job.status==='cancelled'?'Calculation cancelled.':job.status==='failed'?'The calculation could not finish. Check your molecule set and try again.':job.status==='interrupted'?'The local service stopped before the calculation finished. You can evaluate the set again.':'Calculation stopped.';$('cancel-run').hidden=!['queued','running','preparing','validating'].includes(job.status);if(!['queued','preparing','running','validating','cancelling'].includes(job.status)||job.integrity_error)terminalRun=id;
 if(job.receipt&&loadedRun!==id&&!job.integrity_error){
  result=job.receipt.result.result;
  loadedRun=id;
  screenElapsed=Number.isFinite(job.receipt.resource_usage?.wall_seconds)?job.receipt.resource_usage.wall_seconds:null;
  renderResults();
 }
 renderScreenHistory();if(job.integrity_error)throw Error('This saved result could not be verified. Re-evaluate the molecule set.');}catch(err){error(err);}finally{polling=false;}}
 const studyTabs=[...document.querySelectorAll('[data-tab]')];
 for(const [index,button] of studyTabs.entries()){
  button.onclick=()=>{
   setTab(button.dataset.tab);
   if(button.getBoundingClientRect().top<95)button.closest('.workbench-tabs').scrollIntoView({block:'start'});
  };
  button.onkeydown=event=>{
   const next={ArrowLeft:(index+studyTabs.length-1)%studyTabs.length,ArrowRight:(index+1)%studyTabs.length,Home:0,End:studyTabs.length-1}[event.key];
   if(next===undefined)return;
   event.preventDefault();
   studyTabs[next].focus();
   setTab(studyTabs[next].dataset.tab);
  };
 }for(const b of document.querySelectorAll('[data-inspector]'))b.onclick=()=>setInspector(b.dataset.inspector);for(const b of document.querySelectorAll('[data-style]'))b.onclick=async()=>{try{const own=epoch;if(b.dataset.style==='electrostatics'){const t=target.symbol,id=$('structure').value;const meta=await api('/api/targets/'+t+'/structures/'+id+'/electrostatics',undefined,signal);if(!alive||own!==epoch)return;if(meta.status!=='complete')throw Error('Electrostatic charge preparation is unavailable for this reference.');await scene.electrostatics(t,id,meta);if(!alive||own!==epoch)return;$('surface-legend').textContent='APBS · −5 to +5 kBT/e · red negative / blue positive · pH 7.4 · 0.15 M';let note=$('electrostatic-preparation-note');if(!note){note=n('p');note.id='electrostatic-preparation-note';$('source-description').append(note);}const prep=meta.preparation;note.textContent='Electrostatic preparation: '+prep.input_residue_count+' standard protein residues, '+prep.parameterized_atom_count+' charge-assigned atoms; '+prep.excluded_residues.length+' excluded residue records. Missing backbone and nonstandard residues, ligands and waters are excluded; construct termini and repaired side chains affect the modeled field.';}else await scene.style(b.dataset.style);if(!alive||own!==epoch)return;for(const x of document.querySelectorAll('[data-style]'))x.setAttribute('aria-pressed',String(x===b));if(b.dataset.style!=='electrostatics')$('surface-legend').textContent=b.dataset.style==='hydropathy'?'Kyte–Doolittle hydropathy · not electrostatics':b.dataset.style==='confidence'?'pLDDT prediction confidence':b.dataset.style==='surface'?'Molecular surface':'';}catch(err){error(err);}};
 $('mobile-target').onchange=()=>startTarget(targets.find(t=>t.symbol===$('mobile-target').value));
 $('hide-docked-pose').onclick=async()=>{try{await scene.clearPose();if(alive)$('hide-docked-pose').hidden=true;}catch(err){error(err);}};
 $('full-length-reference').onclick=()=>{const reference=target?.structures.find(s=>s.kind==='alphafold_predicted');if(reference){$('structure').value=reference.id;$('structure').dispatchEvent(new Event('change'));}};
 $('toggle-waters').onclick=async()=>{const button=$('toggle-waters'),own=epoch;const visible=button.getAttribute('aria-pressed')!=='true';try{await scene.setWaters(visible);if(alive&&own===epoch){button.setAttribute('aria-pressed',String(visible));button.textContent=visible?'Hide waters':'Show waters';}}catch(err){error(err);}};
 $('open-structure-docking').onclick=$('open-candidate-docking').onclick=()=>{setTab('docking');document.querySelector('[data-tab="docking"]').focus();};
 $('dock-pick-site').onclick=()=>{setTab('structure');if(docking.referenceFor(target?.symbol,$('structure').value)){setInspector('pockets');$('pocket-select').focus();}else $('structure').focus();};
 $('open-structure-design').onclick=$('open-candidate-design').onclick=()=>setTab('design');
 $('open-candidate-hit').onclick=()=>setTab('hit');
 $('hit-select-candidates').onclick=()=>setTab('candidates');
 $('design-pick-pocket').onclick=openPockets;
 $('only-hits').onchange=renderResults;
 const designForm=$('fragment-design-form');
 const scaffolds={phenyl:'c1ccc([*:1])cc1',pyridyl:'c1cc([*:1])ncc1'};
 const fragmentSets={starter:'[*:1]C\n[*:1]OC',alkyl:'[*:1]C\n[*:1]CC\n[*:1]C(C)C',oxygen:'[*:1]O\n[*:1]OC\n[*:1]OCC'};
 $('design-scaffold').onchange=()=>{designForm.elements.scaffold.value=scaffolds[$('design-scaffold').value]||'';};
 $('design-fragments').onchange=()=>{designForm.elements.fragments.value=fragmentSets[$('design-fragments').value]||'';};
 designForm.elements.scaffold.oninput=()=>{$('design-scaffold').value='';};
 designForm.elements.fragments.oninput=()=>{$('design-fragments').value='';};
 $('dock-add-molecule').onclick=()=>{setTab('candidates');$('candidate-input').focus();};
 function libraryEntry(control){
  return referenceLigands.find(entry=>entry.target===target?.symbol&&entry.ccd===$(control).value);
 }
 function renderLibraries(){
  const entries=referenceLigands.filter(entry=>entry.target===target?.symbol);
  for(const id of ['reference-ligand','dock-library']){
   const control=$(id),previous=control.value;
   control.replaceChildren(new Option('Choose a deposited ligand',''),
    ...entries.map(entry=>new Option(entry.name+' · '+entry.pdb,entry.ccd)));
   control.value=entries.some(entry=>entry.ccd===previous)?previous:'';
  }
  syncLibrary();
 }
 function syncLibrary(){
  const entry=libraryEntry('reference-ligand');
  $('import-reference').disabled=actionBusy||!entry;
  $('dock-import-reference').disabled=actionBusy||!libraryEntry('dock-library');
  const source=$('reference-ligand-source');
  source.replaceChildren();
  if(entry){
   const link=n('a','RCSB '+entry.pdb+' · ligand '+entry.ccd+' ↗');
   link.href=entry.source;link.target='_blank';link.rel='noopener noreferrer';
   source.append(link);
  }
 }
 for(const [control,button] of [['reference-ligand','import-reference'],['dock-library','dock-import-reference']]){
  $(control).onchange=syncLibrary;
  $(button).onclick=async()=>{
   const entry=libraryEntry(control);
   if(!entry)return;
   const imported=await importMolecules(entry.name+'\t'+entry.smiles,'RCSB '+entry.pdb+' · CCD '+entry.ccd);
   if(imported&&control==='dock-library'){
    const candidate=imported.study.candidates.find(c=>c.smiles===entry.smiles||c.name===entry.name);
    if(candidate)docking.selectMolecule(candidate.id);
   }
  };
 }
 $('dock-representation').onchange=()=>{
  const style=$('dock-representation').value;
  document.querySelector('[data-style="'+CSS.escape(style)+'"]').click();
 };
 $('dock-fit-view').onclick=()=>scene.reset();
 $('dock-protein-only').onclick=async()=>{
  try{await scene.clearPose();if(alive)$('hide-docked-pose').hidden=true;}catch(err){error(err);}
 };
 $('fit-structure').onclick=()=>scene.reset();$('viewer-tools').onclick=()=>scene.tools();$('save-image').onclick=()=>scene.image();$('residue-search').oninput=renderResidues;$('pocket-select').onchange=selectPocket;
 $('use-pocket').onclick=async()=>{
  clearError();
  const selected = selectedPocket, own = epoch, preset = usesPresetDockingSite();
  if (preset ? study?.context.pocket?.structure_id !== $('structure').value : !selected) return;
  try {
   await ensureStudy();
   if (!alive || own !== epoch) throw new DOMException('Structure navigation changed','AbortError');
   await syncContext(preset ? null : selected.id);
   toast(preset ? 'Saved cavity cleared. Docking uses the preset site.' : 'Pocket '+selected.id+' saved to this study.');
  } catch(err){error(err);}
 };
 for(const [button,kind,count]of[['measure-distance','distance',2],['measure-angle','angle',3]])$(button).onclick=async()=>{if(measureSelection.length<count){$('measurement-text').textContent='Select '+count+' distinct residues first.';return;}try{const own=epoch;const data=await api('/api/targets/'+target.symbol+'/structures/'+$('structure').value+'/measure',{kind,residue_ids:measureSelection.slice(-count)},signal);if(!alive||own!==epoch)return;$('measurement-text').textContent=(kind==='distance'?'Cα distance: ':'Cα angle: ')+data.value.toFixed(2)+(kind==='distance'?' Å':'°');window.mitsukeruView.measurement=data;}catch(err){error(err);}};
 $('clear-measurement').onclick=()=>{measureSelection=[];$('measurement-text').textContent='Select residues to inspect them.';};$('new-study').onclick=()=>{
  $('candidate-input').value='';
  $('candidate-source').value='';
  $('candidate-file').value='';
  $('fragment-design-form').reset();
  $('decision-notes').value='';
  startTarget(target);
 };$('study-open').onchange=()=>{if($('study-open').value)openStudy($('study-open').value).catch(error);};$('save-study').onclick=()=>ensureStudy().then(()=>toast('Study saved.')).catch(error);$('variant').onchange=async()=>{$('custom-variant-wrap').hidden=$('variant').value!=='custom';scope();if($('variant').value!=='custom')try{if(currentStructure()?.receptor_state && currentStructure().receptor_state.variant!==variant()){$('structure').value=target.structures.find(s=>!s.receptor_state).id;await syncContext(null);await loadStructure();}else await syncContext();}catch(err){error(err);}};$('custom-variant').onchange=async()=>{scope();try{await syncContext();}catch(err){error(err);}};$('structure').onchange=()=>applyStructure().catch(error);
 async function applyStructure(){
  const reference=currentStructure();
  const state=reference?.receptor_state;
  if(state){$('variant').value=state.variant;$('custom-variant-wrap').hidden=true;scope();}
  const navigation=generation;
  await syncContext(null);
  if(alive&&navigation===generation&&currentStructure()===reference)await loadStructure();
 }
 $('candidate-file').onchange=async()=>{const file=$('candidate-file').files[0];if(!file)return;if(file.size>200000){error(Error('Use a molecule file under 200 KB. Import larger libraries in batches.'));return;}$('candidate-input').value=await file.text();if(!$('candidate-source').value)$('candidate-source').value=file.name;};async function importMolecules(text,source){
  if(actionBusy||!target)return;
  actionBusy=true;
  renderSelection();
  clearError();
  try{
   await ensureStudy();
   const navigation=generation,studyId=study.id;
   const response=await api('/api/studies/'+studyId+'/candidates',{revision:study.revision,text,source},signal);
   if(!alive||navigation!==generation||study?.id!==studyId)return;
   study=response.study;
   selection=new Set(study.candidates.map(c=>c.id));
   renderCandidates();
   toast(response.added+' molecules added'+(response.duplicates_merged?' · duplicates merged':'')+'.');
   return response;
  }catch(err){error(err);}
  finally{actionBusy=false;if(alive)renderSelection();}
 }
 $('import-molecules').onclick=async()=>{
  const field=$('candidate-input'),text=field.value;
  if(await importMolecules(text,$('candidate-source').value.trim()||'Researcher import')&&field.value===text)field.value='';
 };
 $('select-all').onchange=()=>{selection=$('select-all').checked?new Set(study?.candidates.map(c=>c.id)):new Set();renderCandidates();};$('evaluate').onclick=async()=>{if(actionBusy)return;actionBusy=true;clearError();renderSelection();try{if(pendingContext)throw Error('The study context is still saving. Try again in a moment.');if(variant()!==study.context.variant||$('structure').value!==study.context.structure_id)await syncContext();const navigation=generation,studyId=study.id;activity('hit','Binding screen','Submitting selected molecules');const job=await api('/api/studies/'+study.id+'/evaluate',{revision:study.revision,candidate_ids:[...selection]},signal);if(!alive||navigation!==generation||study?.id!==studyId)return;resetScreen(job.id);setTab('results');activity('hit','Binding screen',job.stage||job.status,job);await poll();const refreshed=await api('/api/studies/'+studyId,undefined,signal);if(alive&&navigation===generation&&study?.id===studyId){study=refreshed;renderScreenHistory();}}catch(err){activity('hit');error(err);}finally{actionBusy=false;renderSelection();}};$('cancel-run').onclick=()=>api('/api/jobs/'+runId+'/cancel',{},signal).then(poll).catch(error);$('go-candidates').onclick=()=>setTab('candidates');$('sort-score').onclick=()=>{if(result){result.candidates.sort((a,b)=>(b.affinity?.pKd??-Infinity)-(a.affinity?.pKd??-Infinity));renderResults();}};$('download-results').onclick=()=>{if(result)download(JSON.stringify(result,null,2),'mitsukeru-candidate-comparison.json');};$('export-study').onclick=async()=>{try{const data=await api('/api/studies/'+study.id+'/export',undefined,signal);download(JSON.stringify(data,null,2),study.name.replace(/[^a-z0-9]/gi,'-')+'.json');}catch(err){error(err);}};
 const recoveryNotice=event=>{const box=$('engine-recovery-status');if(!box)return;const busy=event.detail?.state==='connecting';box.hidden=!busy;box.toggleAttribute('data-busy',busy);box.setAttribute('aria-busy',String(busy));box.textContent=busy?'Reconnecting Onco engine…':'';};window.addEventListener('mitsukeru:engine-recovery',recoveryNotice);
 setTab(['structure','candidates','design','docking','hit','results'].includes(initialTab)?initialTab:'structure');window.mitsukeruView={selectResidue:(id)=>selectResidue(id,true),getGeometry:()=>geometry,getPockets:()=>pockets,isVisible:()=>tab==='docking',getScene:()=>scene};const timer=setInterval(()=>{poll();docking.poll();fragments.poll();},1800);disposeCurrent=()=>{alive=false;epoch++;window.removeEventListener('mitsukeru:engine-recovery',recoveryNotice);abort.abort();clearInterval(timer);scene.dispose();graph.dispose();delete window.mitsukeruView;};try{activity('engine','Onco Engine','Connecting to compute');await ensureHostedEngine({signal,onProgress:message=>{if(alive){$('structure-loading').textContent=message;activity('engine','Onco Engine',message);}}});if(!alive)return;activity('engine');engineReady=true;targets=(await api('/api/targets',undefined,signal)).targets;if(!alive)return;for(const t of targets)for(const s of t.structures)s.id=s.id||t.accession+'-AF';target=targets[0];formContext();await savedStudies();await loadStructure();}catch(err){activity('engine');if(alive){for(const id of ['mobile-target','variant','structure']){const control=$(id);control.replaceChildren(new Option('Engine unavailable',''));control.disabled=true;}const loading=$('structure-loading');loading.textContent='Structure access will return when the research engine is connected.';loading.dataset.idle='true';}error(err);if(alive&&err.name!=='AbortError'){const retry=n('button','Retry connection','button button-small button-outline');retry.type='button';retry.onclick=()=>location.reload();$('workspace-error').append(document.createTextNode(' '),retry);}}
}











