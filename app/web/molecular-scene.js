import{api}from'./api.js';
export class MolecularScene{
 constructor(element,onSelect,onUnmapped){this.element=element;this.onSelect=onSelect;this.onUnmapped=onUnmapped;this.epoch=0;this.closed=false;this.queue=Promise.resolve();this.representations=[];this.pocketRef=null;this.ready=this.initialize();}
 async initialize(){if(!window.molstar)throw Error('The molecular viewer could not load. Reopen the workbench.');this.viewer=await molstar.Viewer.create(this.element.id,{layoutIsExpanded:false,layoutShowControls:false,layoutShowRemoteState:false,layoutShowSequence:false,layoutShowLog:false,layoutShowLeftPanel:false,viewportShowExpand:true,viewportShowSelectionMode:true,viewportShowAnimation:false,extensions:[]});if(this.closed){this.viewer.plugin.dispose();return;}this.resizeObserver=new ResizeObserver(()=>this.resize());this.resizeObserver.observe(this.element);this.resize();this.subscription=this.viewer.plugin.behaviors.interaction.click.subscribe(event=>{if(this.loading||this.closed)return;const loci=event.current?.loci;if(loci?.kind!=='element-loci'||!loci.elements?.length)return;try{const entry=loci.elements[0];if(!this.base?.cell.obj?.data.models.includes(entry.unit.model))return;const idx=entry.indices;let first;if(typeof idx==='number'){const a=new Float64Array([idx]);first=new Int32Array(a.buffer)[0];}else first=idx[0];const atom=entry.unit.elements[first];const h=entry.unit.model.atomicHierarchy,ri=h.residueAtomSegments.index[atom],ci=h.chainAtomSegments.index[atom];const chain=h.chains.auth_asym_id.value(ci),number=h.residues.auth_seq_id.value(ri),ins=h.residues.pdbx_PDB_ins_code.value(ri)||'',name=h.atoms.label_comp_id.value(atom);const residue=this.geometry?.residues.find(r=>r.author_chain_id===chain&&r.author_residue_number===number&&(r.insertion_code||'')===ins&&r.residue_name===name);if(residue)this.onSelect?.(residue.id,false);else this.onUnmapped?.({chain,number,insertion:ins,name,atom:h.atoms.auth_atom_id?.value(atom)||h.atoms.label_atom_id.value(atom)});}catch{}});}
 resize(){if(this.closed||!this.viewer)return;const box=this.element.getBoundingClientRect();if(box.width<1||box.height<1)return;this.viewer.plugin.handleResize();this.viewer.plugin.canvas3d?.requestDraw(true);}
 async drawn(){this.resize();const c=this.viewer?.plugin.canvas3d;if(!c)return;c.commit(true);c.notifyDidDraw=true;await new Promise(resolve=>{let timer,sub;const done=()=>{clearTimeout(timer);sub?.unsubscribe();resolve();};sub=c.didDraw.subscribe(done);timer=setTimeout(done,3000);c.requestDraw(true);});}
 invalidate(){this.loading=true;return ++this.epoch;}
 current(epoch){return !this.closed&&epoch===this.epoch;}
 async discard(ref){const plugin=this.viewer?.plugin;if(ref&&plugin?.state.data.cells.has(ref))await plugin.build().delete(ref).commit();}
 async load(target,structure,geometry,signal){const epoch=this.invalidate();const response=await fetch('/api/targets/'+target+'/structures/'+structure,{signal});if(!this.current(epoch))return false;if(!response.ok)throw Error('The structure source is unavailable. Choose another reference.');const raw=await response.text();if(!this.current(epoch))return false;this.queue=this.queue.catch(()=>{}).then(async()=>{await this.ready;if(!this.current(epoch))return;await this.viewer.plugin.clear();if(!this.current(epoch))return;this.pocketRef=null;this.electroRef=null;this.poseRef=null;this.hiddenReferenceLigands=[];this.representations=[];this.base=null;await this.viewer.loadStructureFromData(raw,'pdb',false);if(!this.current(epoch)){await this.viewer.plugin.clear();return;}this.base=this.viewer.plugin.managers.structure.hierarchy.current.structures[0];this.geometry=geometry;this.applyWaterVisibility(false);await this.drawn();});await this.queue;if(!this.current(epoch))return false;this.loading=false;return true;}
 loci(ids){const base=this.base?.cell.obj?.data;if(!base)return null;const selected=this.geometry.residues.filter(r=>ids.includes(r.id));const elements=[];for(const unit of base.units){const h=unit.model?.atomicHierarchy;if(!h)continue;const indices=[];for(let i=0;i<unit.elements.length;i++){const atom=unit.elements[i],ri=h.residueAtomSegments.index[atom],ci=h.chainAtomSegments.index[atom];const chain=h.chains.auth_asym_id.value(ci),number=h.residues.auth_seq_id.value(ri),ins=h.residues.pdbx_PDB_ins_code.value(ri)||'',name=h.atoms.label_comp_id.value(atom);if(selected.some(r=>r.author_chain_id===chain&&r.author_residue_number===number&&(r.insertion_code||'')===ins&&r.residue_name===name))indices.push(i);}if(indices.length)elements.push({unit,indices:Int32Array.from(indices)});}return elements.length?{kind:'element-loci',structure:base,elements}:null;}
 select(ids,focus=true){if(this.loading||this.closed)return;const loci=this.loci(ids);if(!loci)return;this.viewer.plugin.managers.interactivity.lociSelects.selectOnly({loci});if(focus)this.viewer.plugin.managers.camera.focusLoci(loci);}
 async style(name){const epoch=this.epoch;this.queue=this.queue.catch(()=>{}).then(async()=>{if(this.closed||epoch!==this.epoch)return;await this.applyStyle(name);});return this.queue;}
 async applyStyle(name,epoch=this.epoch){await this.ready;if(!this.base||this.loading||!this.current(epoch))return;const plugin=this.viewer.plugin;const c=this.base.components.find(c=>String(c.cell.obj?.label).toLowerCase().includes('polymer'))||this.base.components[0];if(!c)return;for(const ref of this.representations){await this.discard(ref);if(!this.current(epoch))return;}this.representations=[];if(name==='cartoon')return;if(name==='confidence'&&this.geometry.structure_kind!=='alphafold_predicted')throw Error('pLDDT is available only for predicted references.');const representation=await plugin.builders.structure.representation.addRepresentation(c.cell,name==='chains'?{type:'cartoon',color:'chain-id'}:name==='sticks'?{type:'ball-and-stick',color:'element-symbol'}:{type:'molecular-surface',typeParams:{alpha:name==='surface'?.45:.8,resolution:1.5},color:name==='hydropathy'?'hydrophobicity':name==='confidence'?'uncertainty':'chain-id'});if(!this.current(epoch)){await this.discard(representation.ref);return;}this.representations.push(representation.ref);await this.drawn();}
 async electrostatics(target,structure,metadata){const epoch=this.epoch;this.queue=this.queue.catch(()=>{}).then(async()=>{await this.ready;if(this.loading||!this.current(epoch))return;const plugin=this.viewer.plugin;await this.applyStyle('cartoon',epoch);if(!this.current(epoch))return;await this.discard(this.electroRef);if(!this.current(epoch))return;this.electroRef=null;const raw=await plugin.builders.data.download({url:'/api/targets/'+target+'/structures/'+structure+'/electrostatics/potential.dx',isBinary:false});if(!this.current(epoch)){await this.discard(raw.ref);return;}const provider=plugin.dataFormats.get('dx');if(!provider)throw Error('Electrostatic volume reader is unavailable.');const parsed=await provider.parse(plugin,raw);if(!this.current(epoch)){await this.discard(raw.ref);return;}const volume=parsed.volume||parsed.volumes?.[0];if(!volume)throw Error('Electrostatic field did not contain a readable volume.');const c=this.base.components.find(c=>String(c.cell.obj?.label).toLowerCase().includes('polymer'))||this.base.components[0];const representation=await plugin.builders.structure.representation.addRepresentation(c.cell,{type:'molecular-surface',typeParams:{alpha:1,resolution:1.5},color:'external-volume',colorParams:{volume:{ref:volume.ref},coloring:{name:'absolute-value',params:{domain:{name:'custom',params:metadata.display_domain},list:{kind:'interpolate',colors:[0xb2182b,0xffffff,0x2166ac]}}},defaultColor:0x888888}});if(!this.current(epoch)){await this.discard(representation.ref);await this.discard(raw.ref);return;}this.electroRef=raw.ref;this.representations.push(representation.ref);const cell=plugin.state.data.cells.get(representation.ref);if(cell?.obj?.data?.repr){plugin.canvas3d.add(cell.obj.data.repr);plugin.canvas3d.commit(true);plugin.canvas3d.requestDraw();plugin.canvas3d.tick(performance.now(),{isSynchronous:true});}await this.drawn();});return this.queue;}
 async pocket(target,structure,pocket){const epoch=this.epoch;this.queue=this.queue.catch(()=>{}).then(async()=>{if(this.loading||!this.current(epoch))return;return this.applyPocket(target,structure,pocket,epoch);});return this.queue;}
 async applyPocket(target,structure,pocket,epoch=this.epoch){await this.ready;if(this.loading||!this.current(epoch))return;const plugin=this.viewer.plugin;await this.discard(this.pocketRef);if(!this.current(epoch))return;this.pocketRef=null;if(!pocket)return;const data=await plugin.builders.data.download({url:'/api/targets/'+target+'/structures/'+structure+'/pockets/'+pocket.id+'/spheres',isBinary:false});if(!this.current(epoch)){await this.discard(data.ref);return;}const trajectory=await plugin.builders.structure.parseTrajectory(data,'pdb');if(!this.current(epoch)){await this.discard(data.ref);return;}const model=await plugin.builders.structure.createModel(trajectory);if(!this.current(epoch)){await this.discard(data.ref);return;}const structureNode=await plugin.builders.structure.createStructure(model);if(!this.current(epoch)){await this.discard(data.ref);return;}const all=await plugin.builders.structure.tryCreateComponentStatic(structureNode,'all');if(!this.current(epoch)){await this.discard(data.ref);return;}await plugin.builders.structure.representation.addRepresentation(all,{type:'spacefill',typeParams:{alpha:.55},color:'uniform',colorParams:{value:0xb04a56},size:'uniform',sizeParams:{value:.55}});if(!this.current(epoch)){await this.discard(data.ref);return;}this.pocketRef=data.ref;const ids=pocket.contact_residues.map(p=>this.geometry.residues.find(r=>r.author_chain_id===p.author_chain&&String(r.author_residue_number)===String(p.author_residue_number)&&(r.insertion_code||'')===(p.insertion_code||'')&&r.residue_name===p.residue_name)?.id).filter(Boolean);this.select(ids,true);await this.drawn();return ids;}
 waterComponents(){return (this.base?.components||[]).filter(component=>/water/i.test(component.cell.obj?.label||''));}
 hasWaters(){return this.waterComponents().length>0;}
 applyWaterVisibility(visible){
  const manager=this.viewer.plugin.managers.structure.component;
  for(const water of this.waterComponents()){
   if(Boolean(water.cell.state.isHidden)===visible)manager.toggleVisibility([water]);
  }
 }
 setWaters(visible){
  const epoch=this.epoch;
  this.queue=this.queue.catch(()=>{}).then(async()=>{
   if(!this.current(epoch)||this.loading)return;
   this.applyWaterVisibility(visible);
   await this.drawn();
  });
  return this.queue;
 }
 reset(){this.viewer?.plugin.managers.camera.reset();}
 tools(){if(this.viewer){this.showTools=!this.showTools;this.viewer.plugin.layout.setProps({showControls:this.showTools});}}
 image(){return this.viewer?.plugin.helpers.viewportScreenshot?.download();}
 async showPose(molfile,label='Docked ligand'){
  const epoch=this.epoch;
  this.queue=this.queue.catch(()=>{}).then(async()=>{
   await this.ready;
   if(this.loading||!this.current(epoch))return;
   const plugin=this.viewer.plugin;
   await this.discard(this.poseRef);
   this.poseRef=null;
   if(!this.current(epoch))return;
   const data=await plugin.builders.data.rawData({data:molfile,label});
   try{
    if(!this.current(epoch))return;
    const trajectory=await plugin.builders.structure.parseTrajectory(data,'mol');
    if(!this.current(epoch))return;
    const model=await plugin.builders.structure.createModel(trajectory);
    if(!this.current(epoch))return;
    const structure=await plugin.builders.structure.createStructure(model);
    if(!this.current(epoch))return;
    const component=await plugin.builders.structure.tryCreateComponentStatic(structure,'all');
    if(!this.current(epoch)||!component)return;
    await plugin.builders.structure.representation.addRepresentation(component,{type:'ball-and-stick',color:'element-symbol'});
    if(!this.current(epoch))return;
    this.poseRef=data.ref;
    this.hiddenReferenceLigands ??= [];
    for(const reference of this.base?.components||[]){
     if(/ligand/i.test(reference.cell.obj?.label||'')&&!reference.cell.state.isHidden){
      plugin.managers.structure.component.toggleVisibility([reference]);
      this.hiddenReferenceLigands.push(reference);
     }
    }
    await this.drawn();
   }finally{if(this.poseRef!==data.ref)await this.discard(data.ref);}
  });
  return this.queue;
 }
 clearPose(){
  const epoch=this.epoch;
  this.queue=this.queue.catch(()=>{}).then(async()=>{
   if(this.loading||!this.current(epoch))return;
   await this.discard(this.poseRef);
   if(!this.current(epoch))return;
   this.poseRef=null;
   for(const reference of this.hiddenReferenceLigands||[]){
    if(reference.cell.state.isHidden)this.viewer.plugin.managers.structure.component.toggleVisibility([reference]);
   }
   this.hiddenReferenceLigands=[];
   await this.drawn();
  });
  return this.queue;
 }
 dispose(){this.closed=true;this.epoch++;this.resizeObserver?.disconnect();this.subscription?.unsubscribe();this.queue.finally(()=>{this.viewer?.plugin.dispose();}).catch(()=>{});}
}
export class ContactGraph{
 constructor(canvas,onSelect){this.canvas=canvas;this.context=canvas.getContext('2d');this.onSelect=onSelect;this.rotation=0;this.tilt=.25;this.zoom=1;this.nodes=[];this.edges=[];this.pixels=[];this.drag=false;this.moved=false;canvas.addEventListener('pointerdown',e=>{this.drag=true;this.moved=false;this.x=e.clientX;this.y=e.clientY;canvas.setPointerCapture(e.pointerId);});canvas.addEventListener('pointermove',e=>{if(this.drag){const dx=e.clientX-this.x,dy=e.clientY-this.y;if(Math.abs(dx)+Math.abs(dy)>1)this.moved=true;this.rotation+=dx*.012;this.tilt+=dy*.012;this.x=e.clientX;this.y=e.clientY;this.draw();}else{const p=this.closest(e);canvas.title=p?this.label(p.node):'Drag to rotate the coordinate-derived contact graph';}});canvas.addEventListener('pointerup',e=>{this.drag=false;if(!this.moved){const p=this.closest(e);if(p)this.onSelect(p.node.id);}});canvas.addEventListener('wheel',e=>{e.preventDefault();this.zoom=Math.max(.35,Math.min(4,this.zoom*(e.deltaY>0?.9:1.1)));this.draw();},{passive:false});this.resizeObserver=new ResizeObserver(()=>this.draw());this.resizeObserver.observe(canvas);}
 label(r){return r.residue_name+' '+(r.author_chain_id||'_')+':'+r.author_residue_number+r.insertion_code;}
 set(geometry,ids){this.geometry=geometry;this.nodes=geometry.residues.filter(r=>r.ca_xyz&&(!ids||ids.includes(r.id)));const set=new Set(this.nodes.map(r=>r.id));this.edges=geometry.graph.edges.filter(e=>set.has(e.source)&&set.has(e.target));this.draw();}
 select(id){this.selected=id;this.draw();}
 closest(e){const rect=this.canvas.getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top;return this.pixels.map(p=>({...p,d:Math.hypot(p.x-x,p.y-y)})).filter(p=>p.d<10).sort((a,b)=>a.d-b.d)[0];}
 draw(){const canvas=this.canvas,c=this.context;if(!c)return;const rect=canvas.getBoundingClientRect(),w=rect.width||330,h=rect.height||300,dpr=Math.min(devicePixelRatio||1,2);canvas.width=w*dpr;canvas.height=h*dpr;c.setTransform(dpr,0,0,dpr,0,0);c.fillStyle='#f4f7f9';c.fillRect(0,0,w,h);if(!this.nodes.length)return;const center=[0,1,2].map(i=>this.nodes.reduce((s,r)=>s+r.ca_xyz[i],0)/this.nodes.length);const xyz=this.nodes.map(node=>{const [x,y,z]=node.ca_xyz.map((a,i)=>a-center[i]);const a=x*Math.cos(this.rotation)+z*Math.sin(this.rotation),b=-x*Math.sin(this.rotation)+z*Math.cos(this.rotation);return {node,x:a,y:y*Math.cos(this.tilt)-b*Math.sin(this.tilt),z:y*Math.sin(this.tilt)+b*Math.cos(this.tilt)};});const span=Math.max(1,...xyz.flatMap(p=>[Math.abs(p.x),Math.abs(p.y)]));const scale=Math.min(w,h)*.42/span*this.zoom;this.pixels=xyz.map(p=>({...p,x:w/2+p.x*scale,y:h/2+p.y*scale}));const byId=new Map(this.pixels.map(p=>[p.node.id,p]));c.strokeStyle='#6286a738';c.lineWidth=.7;c.beginPath();for(const e of this.edges){const a=byId.get(e.source),b=byId.get(e.target);c.moveTo(a.x,a.y);c.lineTo(b.x,b.y);}c.stroke();for(const p of [...this.pixels].sort((a,b)=>a.z-b.z)){c.fillStyle=p.node.id===this.selected?'#b13d47':(p.node.hydropathy??0)>0?'#b98568':'#287fae';c.beginPath();c.arc(p.x,p.y,p.node.id===this.selected?5:Math.max(1.6,Math.min(3.4,200/this.nodes.length)),0,Math.PI*2);c.fill();}}
 dispose(){this.resizeObserver.disconnect();}
}


