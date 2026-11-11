import json
from pathlib import Path
from daytona import Daytona,DaytonaConfig
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');key=json.loads((P/'private/daytona/service-key.json').read_text())['value'];s=Daytona(DaytonaConfig(api_key=key,target='us',otel_enabled=False)).get('mitsukeru-v2-engine')
debug=r'''import json,sys,math
from pathlib import Path
root=Path('/opt/mitsukeru/app');sys.path.insert(0,str(root))
from mitsukeru.affinity import AffinityModel
from mitsukeru.chemistry import specificity_panel
from threadpoolctl import threadpool_limits
reports=[]
for path in root.glob('runtime-userdata/workspaces/*/state/runs/*/worker-input.json'):
 spec=json.loads(path.read_text());result=path.parent/'result.json'
 if spec.get('operation')!='analyze_candidates' or not result.is_file():continue
 out=json.loads(result.read_text());actual=out['result']['candidates'][0]
 snapshot=json.loads(Path(spec['artifact_path']).read_text());target=snapshot['context']['target'];extra=next(a for a in spec['supporting_artifacts'][2:] if a['metadata'].get('format')!='binding-classifier.v2');model=AffinityModel(path.parent,extra['absolute_path'],spec['archived_dependencies']['models/phase4/affinity-arrays.npz'])
 def diffs(a,b,p=''):
  if isinstance(a,dict)and isinstance(b,dict):return [x for k in set(a)|set(b) for x in diffs(a.get(k),b.get(k),p+'/'+k)]
  if isinstance(a,list)and isinstance(b,list):return [x for i,(u,v)in enumerate(zip(a,b))for x in diffs(u,v,p+'/'+str(i))]
  if isinstance(a,(int,float))and isinstance(b,(int,float))and not isinstance(a,bool)and not isinstance(b,bool):return []if math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)else [{'path':p,'worker':a,'recomputed':b,'absolute_difference':abs(a-b),'relative_difference':abs(a-b)/max(abs(a),abs(b),1e-30)}]
  return []if type(a)==type(b) and a==b else [{'path':p,'type_difference':[str(a)[:80],str(b)[:80]]}]
 samples={'default':diffs(actual['specificity'],specificity_panel(model,actual['smiles'],target))}
 for n in (1,4):
  with threadpool_limits(n):samples[str(n)]=diffs(actual['specificity'],specificity_panel(model,actual['smiles'],target))
 reports.append({'job':path.parent.name,'thread_comparisons':samples})
print(json.dumps(reports))
'''
s.fs.upload_file(debug.encode(),'/opt/mitsukeru/app/temp/diagnose-model-roundtrip.py');r=s.process.exec('/opt/mitsukeru/runtime/python/bin/python -B /opt/mitsukeru/app/temp/diagnose-model-roundtrip.py',timeout=90)
(P/'tests/results/linux-affinity-roundtrip-diff.json').write_text(r.result);print(r.result[:5500])
