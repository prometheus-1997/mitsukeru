"""Summarize verified asynchronous design and numerical-inference correction."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parents[1]
def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
test=read(HERE/'async-job-test.json');units=read(HERE/'unit-tests-async.json')
inventory=read(WORK/'backend-runtime-inventory.json')
assert test['completed']['processed_products']==30 and test['completed']['imported']==30
assert test['cancelled']['terminal_status']=='cancelled' and not test['cancelled']['receipt_published']
assert units['tests']==13 and units['failures']==units['errors']==0
precision=read(WORK/'tests/results/Linuxparity/fifty-holdout-precision-regression.json')
files=['mitsukeru/fragment_design.py','mitsukeru/pocket_design.py','mitsukeru/pocket_design_jobs.py',
    'mitsukeru/worker.py','mitsukeru/foundation.py','mitsukeru/server.py','mitsukeru/affinity.py']
handoff={'schema':'mitsukeru.queued-pocket-design-handoff.v1','status':'Stable staged source; real isolated queued worker, cancellation, completed resubmission and study import tested',
    'API':{'method':'POST','path':'/api/studies/{study_id}/design','body':{'revision':1,'scaffold':'c1ccc([*:1])cc1','fragments':['[*:1]C']},
        'response':'202 standard Foundation job. Poll /api/jobs/{job_id}; cancel via POST /api/jobs/{job_id}/cancel with {}.',
        'result':'job.receipt.result.result contains existing candidates + pocket_design plus saved study/variant/provenance.',
        'selection':'Uses saved study pocket, source structure and receptor variant; no request-supplied coordinates or filesystem paths.',
        'legacy':'POST /api/design/fragments without pocket retains fast synchronous 2D schema. The optional synchronous pocket utility remains available; the UI uses the queued route.'},
    'limits':{'fragment_inputs':'Existing 1..200 mapped fragment inputs; duplicates canonicalized. No additional 24-product cap.',
        'molecule_size':'No new heavy-atom or conformer-radius cap. Supported organic closed-shell chemistry attempts embedding and MMFF/UFF convergence; failures reported per molecule.',
        'resources':'Adaptive worker threads, live host/cgroup headroom batch sizing, process-group cancellation; no default time or per-job RAM cap.',
        'scientific_search':'Fixed declared four conformers, 24 proper rigid rotations and up to 12 cavity centers remain the experimental method, not user resource ceilings.'},
    'measured':{'input_fragments':200,'unique_products':30,'processed_products':30,'imported_products':30,
        'geometry_counts':test['completed']['counts'],'enqueue_seconds':test['completed']['enqueue_seconds'],
        'wall_seconds':test['completed']['resource_usage']['wall_seconds'],
        'peak_sampled_process_tree_rss_bytes':test['completed']['resource_usage']['peak_sampled_process_tree_rss_bytes'],
        'worker_threads':test['completed']['resource_usage']['resource_policy']['threads'],
        'cancel_seconds':test['cancelled']['cancellation_seconds'],'cancel_receipt_published':False,'unit_controls':13},
    'archiving':'Immutable snapshot binds canonical products, saved catalog protocol ID/hash, parameter dictionary and exact selected structure/geometry/SIFTS/fpocket/depth dependency hashes. Worker reconstructs verified archive-only data view. Receipt includes exact source modules, package versions and progress asset; parent validates molecule/SDF/coordinates/source/gates before publication.',
    'scientific_scope':'Heuristic geometry-conditioned enumeration/rigid placement only. No new measured affinity, HIT precision, selectivity, novelty, learned-generator, synthesis or wet-lab claim. Prior 12-product/six-pocket evidence retained with frozen synchronous sources.',
    'precision_correction':{'file':'mitsukeru/affinity.py','change':'Same pinned FP32 trained weights evaluated with FP64 neural inference arithmetic; training unchanged. Tight 1e-10 chemistry validator unchanged.',
        'observed_linux_failure':'Default parent versus worker FP32 specificity pKd/interval delta 1.1920928955078125e-7; thread-limited 1/4 matched. Root supplied exact failed-job diagnostic.',
        'heldout_rows':50,'maximum_pKd_drift':precision['maximum_pKd_absolute_drift'],
        'fp32_metrics':precision['fp32_metrics'],'fp64_metrics':precision['fp64_metrics'],
        'classifications_domains_membership_identity_hashes_scaffold_support':'unchanged in all tested rows',
        'five_wt_panel_thread_default_1_4':'strict parity passed','material_and_identity_tampering':'12 rejection controls passed',
        'live_linux_replay':'Root owns deployment and confirmation; local precision regression alone does not establish live cloud repair.'},
    'current_source_sha256':{p:sha(WORK/'app'/p) for p in files},
    'served_closure':inventory['runtime_closure_checks'],
    'artifacts':['async-job-test.json','async-job-evidence/state','unit-tests-async.json','comparison.json','workflow-test.json','primary-evidence.json','frozen-sync-v1-sources',
        '../../tests/results/Linuxparity/fifty-holdout-precision-regression.json','../../tests/results/Linuxparity/gefitinib-five-wt-precision-regression.json','../../tests/results/Linuxparity/strict-tamper-regression.json']}
(HERE/'async-handoff.json').write_text(json.dumps(handoff,indent=2)+'\n')
paths=[p for p in HERE.rglob('*') if p.is_file() and p.name!='evidence-index.json']
(HERE/'evidence-index.json').write_text(json.dumps({'schema':'mitsukeru.pocket-design-evidence-index.v2',
    'files':[{'path':p.relative_to(HERE).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(paths)]},indent=2)+'\n')
print(json.dumps({'ready':True,'source_files':len(files),'evidence_files':len(paths),'served_source_files':inventory['runtime_closure_checks']['files']}))
