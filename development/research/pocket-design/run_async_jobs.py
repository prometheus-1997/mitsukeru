"""Real 200-input/30-product async cancellation and complete resubmission."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time

WORK=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(WORK/'app'))
from mitsukeru.foundation import Foundation,TERMINAL
from mitsukeru.seed import seed
from mitsukeru.server import create_server


def fixture(package,root):
    catalog=json.loads((package/'data/targets/catalog.json').read_text())
    paths={'data/targets/catalog.json','models/Davis-HIT-kernel-model.npz','data/provenance/hit-kernel.json'}
    def collect(value):
        if isinstance(value,dict):
            for item in value.values():collect(item)
        elif isinstance(value,list):
            for item in value:collect(item)
        elif isinstance(value,str) and value.startswith('data/') and (package/value).is_file():paths.add(value)
    collect(catalog)
    for relative,rows in [('data/geometry/index.json','structures'),('data/structure-mapping/index.json','entries'),('data/terrain/index.json','runs'),('data/pocket-depth-v2/index.json','runs')]:
        paths.add(relative);index=json.loads((package/relative).read_text())
        for entry in index[rows]:
            if (entry.get('target',entry.get('symbol')),entry['structure_id'])==('EGFR','2ITY'):
                collect(entry)
                if entry.get('result_path'):collect(json.loads((package/entry['result_path']).read_text()))
    for relative in paths:
        target=root/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(package/relative,target)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--package',type=Path,required=True);parser.add_argument('--runtime',type=Path,required=True);args=parser.parse_args()
    os.environ['MITSUKERU_RUNTIME_ROOT']=str(args.runtime.resolve())
    out=Path(__file__).resolve().parent;record={}
    with tempfile.TemporaryDirectory(prefix='async-',dir=out) as temp:
        root=Path(temp)/'app';root.mkdir();fixture(args.package,root)
        f=Foundation(root,autostart=True);seed(f);server=create_server(f,0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def request(method,path,body=None,expected=200):
            connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=120)
            started=time.perf_counter();connection.request(method,path,body=json.dumps(body) if body is not None else None,headers={'Content-Type':'application/json'})
            response=connection.getresponse();value=json.loads(response.read());connection.close()
            if response.status!=expected:raise AssertionError((response.status,path,value))
            return value,time.perf_counter()-started
        try:
            study,_=request('POST','/api/studies',{'name':'Async design 200 inputs','target':'EGFR','variant':'WT','structure_id':'2ITY','pocket_id':1},201)
            pool=['[*:1]'+'C'*n+suffix for n in range(1,6) for suffix in ('','O','N','F','Cl','Br')]
            fragments=[pool[i%len(pool)] for i in range(200)]
            body={'revision':study['revision'],'scaffold':'c1ccc([*:1])cc1','fragments':fragments}
            from mitsukeru.fragment_design import enumerate_candidates
            expected=enumerate_candidates({k:body[k] for k in ('scaffold','fragments')})
            assert len(expected['candidates'])==30
            cancelled,enqueue_time=request('POST',f"/api/studies/{study['id']}/design",body,202)
            observations=[]
            while True:
                job,_=request('GET',f"/api/jobs/{cancelled['id']}")
                observations.append({'status':job['status'],'stage':job['stage'],'elapsed':job['elapsed']})
                if job['status'] in TERMINAL:raise AssertionError(('Job ended before cancellation',job))
                if job['status']=='running' and job['stage'].startswith('Design '):break
                time.sleep(.2)
            started=time.perf_counter();request('POST',f"/api/jobs/{cancelled['id']}/cancel",{})
            while True:
                job,_=request('GET',f"/api/jobs/{cancelled['id']}")
                if job['status'] in TERMINAL:break
                time.sleep(.1)
            assert job['status']=='cancelled' and job['receipt'] is None
            record['cancelled']={'job_id':job['id'],'enqueue_seconds':enqueue_time,'terminal_status':job['status'],
                'receipt_published':False,'cancellation_seconds':time.perf_counter()-started,'observed_progress':observations,
                'worker_pid':job['pid']}
            print(json.dumps({'cancelled':record['cancelled']}),flush=True)
            completed,enqueue_time=request('POST',f"/api/studies/{study['id']}/design",body,202)
            observed=[];previous=None
            while True:
                job,_=request('GET',f"/api/jobs/{completed['id']}")
                state=(job['status'],job['stage'])
                if state!=previous:
                    detail={'status':job['status'],'stage':job['stage'],'elapsed':job['elapsed']};observed.append(detail);print(json.dumps(detail),flush=True);previous=state
                if job['status'] in TERMINAL:break
                time.sleep(.5)
            if job['status']!='complete':raise AssertionError((job['status'],job['error']))
            receipt=job['receipt'];assert receipt is not None
            result=receipt['result']['result'];assert len(result['candidates'])==30
            assert [c['smiles'] for c in result['candidates']]==[c['smiles'] for c in expected['candidates']]
            archived=receipt['manifest']['archived_inputs']
            assert any(x['original_path']=='data/targets/catalog.json' for x in archived)
            assert 'mitsukeru/pocket_design_jobs.py' in receipt['manifest']['code']
            assert receipt['resource_usage']['resource_policy']['default_deadline_seconds'] is None
            text='\n'.join(c['smiles'] for c in result['candidates'])
            imported,_=request('POST',f"/api/studies/{study['id']}/candidates",{'revision':study['revision'],'text':text,'source':'Async archived geometry design test'})
            assert imported['added']==30
            record['completed']={'job_id':job['id'],'enqueue_seconds':enqueue_time,'terminal_status':job['status'],
                'input_fragment_count':200,'unique_products':30,'processed_products':len(result['candidates']),
                'counts':result['pocket_design']['counts'],'imported':imported['added'],
                'observed_progress':observed,'resource_usage':receipt['resource_usage'],
                'archived_inputs':archived,'source_hashes':receipt['manifest']['code'],
                'receipt_hash':job['receipt_hash'],'no_default_deadline':True,'no_admin_caps':all(v is None for v in receipt['resource_usage']['resource_policy']['admin_caps'].values())}
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5);f.close()
        evidence=out/'async-job-evidence';evidence.mkdir(exist_ok=True)
        # Preserve the entire independently hash-verified run/archive ledger.
        shutil.copytree(root/'state',evidence/'state',dirs_exist_ok=True)
        snapshots=evidence/'snapshots';snapshots.mkdir(exist_ok=True)
        for path in (root/'data/studies'/study['id']).glob('*.json'):shutil.copyfile(path,snapshots/path.name)
    record.update(schema='mitsukeru.async-pocket-design-test.v1',real_worker=True,real_http=True,
        runtime=str(args.runtime),scope='Cancellation discards results, new resubmission completes all products; no partial scientific success or automatic resume claimed.')
    (out/'async-job-test.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'complete':True,'inputs':200,'products':30,'cancelled_then_resubmitted':True}),flush=True)


if __name__=='__main__':main()
