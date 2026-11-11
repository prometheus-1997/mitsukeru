"""Matched default-GNINA score-only CPU/CUDA parity. Requires RDKit/numpy and pinned runtime."""
import argparse,hashlib,json,math,os,pathlib,subprocess,time
import numpy as np
from rdkit import Chem
BASE=pathlib.Path(__file__).resolve().parent

def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def same_pose(a,b,tol):
 if a is None or b is None:return False
 a=Chem.RemoveHs(a);b=Chem.RemoveHs(b)
 if a.GetNumConformers()!=1 or b.GetNumConformers()!=1 or Chem.MolToSmiles(a)!=Chem.MolToSmiles(b):return False
 x=a.GetConformer().GetPositions();y=b.GetConformer().GetPositions()
 if x.shape!=y.shape or not np.isfinite(x).all() or not np.isfinite(y).all():return False
 return any(np.allclose(x,y[list(match)],atol=tol,rtol=0) for match in b.GetSubstructMatches(a,uniquify=False,useChirality=True,maxMatches=100000))
def ordering(rows):return sorted(range(len(rows)),key=lambda i:(-rows[i][0],rows[i][1],i))
def compare(a,b):
 if len(a)!=len(b) or not a:raise ValueError('Mismatched or empty scores')
 if any(not all(math.isfinite(v) for v in pair) for pair in a+b):raise ValueError('Nonfinite scores')
 x,y=ordering(a),ordering(b);posx={v:i for i,v in enumerate(x)};posy={v:i for i,v in enumerate(y)};discord=sum((posx[i]-posx[j])*(posy[i]-posy[j])<0 for i in range(len(a)) for j in range(i+1,len(a)))
 return {'max_cnn_absolute_error':max(abs(u[0]-v[0]) for u,v in zip(a,b)),'max_native_score_absolute_error':max(abs(u[1]-v[1]) for u,v in zip(a,b)),'full_rank_equal':x==y,'top1_equal':x[0]==y[0],'top5_order_equal':x[:5]==y[:5],'pairwise_order_disagreements':discord,'cpu_order_1based':[i+1 for i in x],'gpu_order_1based':[i+1 for i in y]}
def run(binary,frame,protocol,out,backend,iteration,threads,env):
 receptor=BASE/frame['receptor'];poses=BASE/frame['poses'];name=f"{frame['name']}-{backend}-{iteration}";dest=out/(name+'.sdf')
 cmd=[str(binary),'--cpu',str(threads),'--score_only','--receptor',str(receptor),'--ligand',str(poses),'--out',str(dest),'--seed',str(protocol['seed'])]
 if backend=='cpu':cmd.insert(1,'--no_gpu')
 start=time.perf_counter();p=subprocess.run(cmd,env=env,capture_output=True,text=True);elapsed=time.perf_counter()-start
 (out/(name+'.stdout.txt')).write_text(p.stdout,encoding='utf8');(out/(name+'.stderr.txt')).write_text(p.stderr,encoding='utf8')
 if p.returncode:raise RuntimeError(name+' failed: exit '+str(p.returncode)+'; inspect stderr')
 if backend=='gpu' and ('--no_gpu' in cmd or not __import__('re').search(r'(using|selected|found|detected).{0,80}(cuda|gpu)|(cuda|gpu).{0,80}(device|enabled|available)',p.stdout+'\n'+p.stderr,__import__('re').I)):raise RuntimeError(name+' did not provide explicit GPU/CUDA device evidence; do not treat fallback as GPU parity')
 old=list(Chem.SDMolSupplier(str(poses),removeHs=False));new=list(Chem.SDMolSupplier(str(dest),removeHs=False));
 if len(old)!=frame['pose_count'] or len(new)!=len(old):raise ValueError(name+' pose count mismatch')
 if not all(same_pose(a,b,protocol['coordinate_tolerance_angstrom']) for a,b in zip(old,new)):raise ValueError(name+' identity or coordinates changed')
 scores=[]
 for m in new:
  c=m.GetDoubleProp('CNNscore');v=m.GetDoubleProp('minimizedAffinity')
  if not math.isfinite(c) or not 0<=c<=1 or not math.isfinite(v):raise ValueError(name+' invalid scores')
  scores.append((c,v))
 return {'native_wall_seconds':elapsed,'command':cmd,'scored_sha256':sha(dest),'pose_count':len(new),'identity_and_coordinates_preserved':True,'scores':scores}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--binary',type=pathlib.Path,required=True);ap.add_argument('--output',type=pathlib.Path,required=True);ap.add_argument('--threads',type=int,default=4);a=ap.parse_args()
 if a.threads<1:raise ValueError('threads must be positive')
 protocol=json.loads((BASE/'protocol.json').read_text());binary=a.binary.resolve()
 if sha(binary)!=protocol['binary_sha256']:raise ValueError('GNINA binary mismatch')
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 for f in protocol['frames']:
  if sha(BASE/f['receptor'])!=f['receptor_sha256'] or sha(BASE/f['poses'])!=f['poses_sha256']:raise ValueError('Input hash mismatch')
 env=os.environ.copy();env.update(OMP_NUM_THREADS=str(a.threads),MKL_NUM_THREADS=str(a.threads),OPENBLAS_NUM_THREADS=str(a.threads));results=[]
 # Alternate backend order per frame; separate first and second process-launch times. A second process is warm only in OS/runtime-cache sense, not a persistent model session.
 for index,f in enumerate(protocol['frames']):
  calls={};order=('cpu','gpu') if index%2==0 else ('gpu','cpu')
  for rep in (1,2):
   for backend in order:calls[f'{backend}_{rep}']=run(binary,f,protocol,out,backend,rep,a.threads,env)
  results.append({'frame':f['name'],'calls':calls,'parity_first':compare(calls['cpu_1']['scores'],calls['gpu_1']['scores']),'parity_second':compare(calls['cpu_2']['scores'],calls['gpu_2']['scores'])})
  (out/'partial-results.json').write_text(json.dumps(results,indent=2,allow_nan=False),encoding='utf8')
 result={'scope':'Fixed-input CPU/CUDA GNINA default score-only numerical and ordering parity; not fresh docking, accuracy, end-to-end app acceleration or safety qualification.','binary_sha256':sha(binary),'protocol_sha256':sha(BASE/'protocol.json'),'threads':a.threads,'results':results}
 (out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf8');print(json.dumps({'status':'complete','frames':len(results),'output':str(out)}))
if __name__=='__main__':main()
