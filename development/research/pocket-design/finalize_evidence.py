"""Build compact, hash-traceable handoff without editing scientific outcomes."""
import ast
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(name):return json.loads((HERE/name).read_text())
def write(name,value):(HERE/name).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')

comparison=read('comparison.json'); workflow=read('workflow-test.json'); units=read('unit-tests.json')
for relative,digest in comparison['source_hashes'].items():
    current=WORK/relative
    frozen=HERE/'frozen-sync-v1-sources'/Path(relative).name
    assert sha(current)==digest or frozen.is_file() and sha(frozen)==digest,relative
for relative in ('app/mitsukeru/fragment_design.py','app/mitsukeru/pocket_design.py','app/mitsukeru/server.py'):
    ast.parse((WORK/relative).read_text(encoding='utf8'))
results=comparison['results']
audits=[a for r in results for a in r['independent_audits']]
assert units['tests']==11 and units['failures']==units['errors']==0
assert workflow['tested_count']==3 and comparison['deterministic_repeat']
assert len(audits)==72 and all(a['finite'] and a['identity_and_stereo_sdf_roundtrip'] and a['gate_agrees'] for a in audits)
handoff={
    'schema':'mitsukeru.pocket-design-handoff.v1',
    'status':'staged backend and real isolated workflow tested; root owns packaging and deployment',
    'changed_application_files':['app/mitsukeru/fragment_design.py','app/mitsukeru/pocket_design.py','app/mitsukeru/server.py'],
    'new_dependencies':[],
    'api':{'method':'POST','path':'/api/design/fragments',
        'legacy':{'scaffold':'c1ccc([*:1])cc1','fragments':['[*:1]C']},
        'optional_addition':{'pocket':{'target':'EGFR','structure_id':'2ITY','pocket_id':1}},
        'response_additions':['pocket_design method/parameters/provenance/counts/pocket_residue_profile/limitations',
                              'candidates[].pocket_pose status/reason/screening/conformers/coordinates/SDF/residue_contacts/pose_sha256'],
        'candidate_policy':'Retain every original canonical SMILES and name. Accepted geometry can be selected for import; rejected poses remain reviewable and must not be silently accepted.',
        'geometry_definition':'Ligand heavy atom sphere fits use distance-to-alpha-sphere-center + ligand vdW radius <= alpha-sphere radius + 0.5 Angstrom. >=80% contained atoms and no receptor atom pair below 0.75 of summed vdW radii. These declared engineering thresholds are not fitted hit-probability calibration.'},
    'comparison':{'products':12,'pockets':6,'candidate_pocket_pairs':72,'geometry_gate_accepted':72,
        'independent_audits_passed':72,'center_only_diagnostic_passes':31,
        'historical_baseline_3d_poses':0,'deterministic_repeat':True,
        'minimum_whole_receptor_vdw_ratio':min(a['all_receptor_minimum_vdw_ratio'] for a in audits),
        'minimum_containment':min(a['contained_heavy_atom_fraction'] for a in audits),
        'pocket_residue_records':sum(r['residue_profile_count'] for r in results),
        'seconds_cpu1_by_pocket':[r['seconds'] for r in results],
        'observed_process_rss_mib':150.0,'observed_process_peak_working_set_mib':157.0,
        'memory_note':'One Windows process observation during the comparison, not a complete cross-machine memory bound.'},
    'tests':{'unit_controls':11,'http_contracts':7,'real_foundation_workflow_import_targets':3,
        'actual_source_states':[{'target':r['target'],'structure':r['structure'],'variant':r['variant']} for r in workflow['records']]},
    'positive_result':'The existing fragment products now have reproducible, source-hashed geometric placements and residue-contact evidence in saved real pockets, and can be imported through the existing study workflow.',
    'not_demonstrated':'All twelve small known products fit every selected pocket. This does not demonstrate target selectivity, reduced false-positive HIT rate, affinity improvement, novel chemistry, synthesis feasibility or prospective success. The 31/72 initial-placement comparison is a diagnostic of placement search, not an accuracy comparison with the historical 2D algorithm.',
    'promotion':'Additive experimental geometry-screening capability only. Existing scientific scores, native engines and default fragment workflow preserved.',
    'remaining_gaps':['Full external target/scaffold/time-split docking and confirmed-active/inactive HIT evaluation.',
        'Full PoseBusters or equivalent complete geometry evaluation; this runtime does not contain PoseBusters.',
        'A trained pocket-conditioned generation model needs verified licensed checkpoints, reproducible inference and external validity; no missing weights replaced by model claims.',
        'Free-only Daytona GPU availability and actual native score parity/timing are owned by deployment root; no GPU provision or GPU benchmark performed here.',
        'Wet-lab hit confirmation and synthesis remain separate experiments.'],
    'source_hashes':comparison['source_hashes'],
    'evidence_files':['primary-evidence.json','protocol.json','comparison.json','workflow-test.json','unit-tests.json','baseline.json','first-run-correction.json']}
write('handoff.json',handoff)
files=[p for p in HERE.rglob('*') if p.is_file() and p.name!='evidence-index.json']
write('evidence-index.json',{'schema':'mitsukeru.pocket-design-evidence-index.v1',
    'files':[{'path':p.relative_to(HERE).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(files)]})
print(json.dumps({'verified':True,'evidence_files':len(files),'unit_controls':11,'poses':72,'workflow_targets':3}))
