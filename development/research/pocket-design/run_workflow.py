"""Real isolated Foundation/Workflow/HTTP design-to-candidate-import replay."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import sys
import tempfile
import threading

WORK=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(WORK/'app'))
from mitsukeru.foundation import Foundation
from mitsukeru.seed import seed
from mitsukeru.server import create_server


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--package',type=Path,required=True);args=parser.parse_args()
    out=Path(__file__).resolve().parent
    catalog=json.loads((args.package/'data/targets/catalog.json').read_text())
    paths={'data/targets/catalog.json','models/Davis-HIT-kernel-model.npz','data/provenance/hit-kernel.json'}
    def collect(value):
        if isinstance(value,dict):
            for item in value.values():collect(item)
        elif isinstance(value,list):
            for item in value:collect(item)
        elif isinstance(value,str) and value.startswith('data/') and (args.package/value).is_file():paths.add(value)
    collect(catalog)
    selected={('EGFR','2ITY'),('MET','8AU3'),('KRAS','7RPZ')}
    for relative,rows in [('data/geometry/index.json','structures'),('data/structure-mapping/index.json','entries'),('data/terrain/index.json','runs'),('data/pocket-depth-v2/index.json','runs')]:
        paths.add(relative); index=json.loads((args.package/relative).read_text())
        for entry in index[rows]:
            if (entry.get('target',entry.get('symbol')),entry['structure_id']) in selected:
                collect(entry)
                if entry.get('result_path'):
                    # Includes all sphere files in selected fpocket results.
                    collect(json.loads((args.package/entry['result_path']).read_text()))
    copies=[]
    with tempfile.TemporaryDirectory(prefix='workflow-',dir=out) as temp:
        root=Path(temp)/'app';root.mkdir()
        for relative in sorted(paths):
            destination=root/relative;destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(args.package/relative,destination)
            copies.append({'path':relative,'sha256':hashlib.sha256(destination.read_bytes()).hexdigest()})
        f=Foundation(root,autostart=False);seed(f);server=create_server(f,0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        records=[]
        def request(method,path,body=None,expected=200):
            connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=120)
            connection.request(method,path,body=json.dumps(body) if body is not None else None,headers={'Content-Type':'application/json'})
            response=connection.getresponse();data=json.loads(response.read());connection.close()
            if response.status!=expected:raise AssertionError((response.status,path,data))
            return data
        try:
            for target,structure in sorted(selected):
                target_record=next(t for t in catalog['targets'] if t['symbol']==target)
                source=next(s for s in target_record['structures'] if s.get('id',target_record['accession']+'-AF')==structure)
                variant=source.get('receptor_state',{}).get('variant','WT')
                selection={'target':target,'structure_id':structure,'pocket_id':1}
                study=request('POST','/api/studies',{'name':'Isolated generated candidate '+target,'variant':variant,**selection},201)
                design=request('POST','/api/design/fragments',{'scaffold':'c1ccc([*:1])cc1','fragments':['[*:1]C'],'pocket':selection})
                candidates=design['candidates']
                imported=request('POST',f"/api/studies/{study['id']}/candidates",{'text':'\n'.join(c['smiles'] for c in candidates),'revision':study['revision'],'source':'Geometry-conditioned fragment enumeration; no affinity/hit claim'})
                reopened=request('GET',f"/api/studies/{study['id']}")
                assert imported['added']==len(candidates)==reopened['candidate_count']
                assert {c['smiles'] for c in reopened['candidates']}=={c['smiles'] for c in candidates}
                assert reopened['context']['pocket']['input_sha256']==design['pocket_design']['provenance']['structure_sha256']
                record={'target':target,'structure':structure,'variant':variant,'design_counts':design['pocket_design']['counts'],
                    'imported':imported['added'],'saved_candidate_count':reopened['candidate_count'],
                    'pocket_source_sha256':design['pocket_design']['provenance']['structure_sha256'],
                    'pose_sha256':candidates[0]['pocket_pose'].get('pose_sha256'),
                    'same_identity_after_import':True,'saved_pocket_provenance_matches':True}
                records.append(record);print(json.dumps(record),flush=True)
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5);f.close()
    result={'schema':'mitsukeru.pocket-design-workflow-test.v1','real_http':True,
        'mocked_science_or_workflow':False,'isolated_state':True,'live_service_untouched':True,
        'path':'create actual study -> optional pocket-conditioned design -> import generated canonical SMILES -> reopen study',
        'records':records,'fixture_sources':copies,'tested_count':len(records),
        'scope':'Design, geometry and candidate-import workflow only. No binding model, native docking, prospective screening or synthesis tested.'}
    (out/'workflow-test.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
