"""Explicit ESR1 functional research job, separate from production affinity."""
import json, uuid
from pathlib import Path
from .foundation import atomic, sha
from .esr1_functional_research import ESR1FunctionalResearchRanker, MODEL_SHA256, SOURCE_SHA256, ENDPOINT
MODEL='models/esr1-functional/antagonism.joblib'
SOURCE='data/provenance/esr1-functional.json'
PROVENANCE_SHA256='826fc0171dd211dd7de2b1e5e14605150c7f997b2066980b05b5aff14e0521da'
FORMAT='mitsukeru.esr1-functional-input.v1'
SCOPE='Experimental relative ranking for a single curated functional assay; not Kd, a validated decision, or clinical efficacy. Applicability domain is unvalidated.'

def submit(workflow, study_id, body):
 if not isinstance(body,dict) or set(body)!={'candidate_ids','revision'} or type(body['revision']) is not int:raise ValueError('Provide candidate IDs and current revision')
 with workflow.f.lock:
  workflow.check(); study=workflow.study(study_id)
  if study['revision']!=body['revision']:raise ValueError('Study changed; refresh before scoring')
  if study['context']['catalog_sha256']!=workflow.catalog_hash or study['context']['catalog_id']!=workflow.catalog_id:raise ValueError('Study catalog changed; save context before scoring')
  if study['context']['target']!='ESR1' or study['context']['variant']!='WT':raise ValueError('Research score requires ESR1 WT study context')
  ids=body['candidate_ids']; candidates={c['id']:c for c in study['candidates']}
  if not isinstance(ids,list) or not ids or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids) or any(i not in candidates for i in ids):raise ValueError('Choose unique candidates from this study')
  model=workflow.root/MODEL;source=workflow.root/SOURCE
  if not model.is_file() or sha(model)!=MODEL_SHA256 or not source.is_file() or sha(source)!=PROVENANCE_SHA256:raise ValueError('Research model or source integrity check failed')
  ranker=ESR1FunctionalResearchRanker(model)
  for i in ids:ranker.predict(candidates[i]['smiles'])
  snapshot={'schema':FORMAT,'study_id':study_id,'revision':study['revision'],'target':'ESR1','variant':'WT','candidates':[{'id':i,'smiles':candidates[i]['smiles'],'name':candidates[i]['name']} for i in ids]}
  path=workflow.f.workspace_data_root/'studies'/study_id/(uuid.uuid4().hex+'.json');path.parent.mkdir(parents=True,exist_ok=True);atomic(path,snapshot)
  artifact=workflow.f.register('dataset','ESR1 functional research / '+study['name'],path,{'source':'Researcher candidate snapshot and LIT-PCBA PubChem AID 743080','endpoint':ENDPOINT,'units':'relative ranking score','scope':SCOPE,'format':FORMAT,'dependencies':[{'path':MODEL,'sha256':MODEL_SHA256},{'path':SOURCE,'sha256':PROVENANCE_SHA256}]})
  job=workflow.f.submit({'operation':'score_esr1_functional','artifact_ids':[artifact],'parameters':{}})
  workflow._event(study_id,'esr1_functional_submitted',{'job_id':job['id'],'snapshot_id':artifact,'candidate_ids':ids});workflow.f.db.commit();return job

def execute(spec):
 snapshot=json.loads(Path(spec['artifact_path']).read_text(encoding='utf-8'))
 if snapshot.get('schema')!=FORMAT or snapshot.get('target')!='ESR1' or snapshot.get('variant')!='WT':raise ValueError('Invalid ESR1 research snapshot')
 entries=snapshot.get('candidates')
 if not isinstance(entries,list) or not entries or len({c['id'] for c in entries})!=len(entries):raise ValueError('Invalid research candidates')
 deps=spec['archived_dependencies'];model=Path(deps[MODEL]);source=Path(deps[SOURCE])
 if sha(source)!=PROVENANCE_SHA256:raise ValueError('Research source changed')
 ranker=ESR1FunctionalResearchRanker(model); values=[]
 from .resources import checkpoint
 for c in entries:
  checkpoint()
  p=ranker.predict(c['smiles']);values.append({'id':c['id'],'name':c['name'],'canonical_smiles':p['canonical_parent_smiles'],'score':p['ranking_score']})
 return {'study_id':snapshot['study_id'],'revision':snapshot['revision'],'target':'ESR1','variant':'WT','candidates':values,'endpoint':ENDPOINT,'units':'relative ranking score','scope':SCOPE,'model_sha256':MODEL_SHA256,'source_sha256':SOURCE_SHA256,'source_provenance_sha256':PROVENANCE_SHA256}

def validate(value,spec):
 expected=execute(spec)
 if value!=expected:raise ValueError('ESR1 research results do not match locked model and snapshot')


