"""PTEN activity: genuine SaProt35M features and a supervised assay classifier."""
from pathlib import Path
import hashlib,json,re
import numpy as np
from .resources import checkpoint
AA='ACDEFGHIKLMNPQRSTVWY'

def feature_matrix(mutants,sequence,a,embedding=False):
    rows=[]
    for mutant in mutants:
        m=re.fullmatch(r'([ACDEFGHIKLMNPQRSTVWY])(\d+)([ACDEFGHIKLMNPQRSTVWY])',mutant)
        if not m or not 1<=int(m[2])<=len(sequence) or sequence[int(m[2])-1]!=m[1] or m[1]==m[3]:
            raise ValueError('Mutation must match the canonical PTEN sequence and change the residue')
        i=int(m[2])-1;wi=AA.index(m[1]);mi=AA.index(m[3]);one=np.zeros(40);one[wi]=1;one[20+mi]=1
        window=sequence[max(0,i-4):i+5];comp=[window.count(c)/len(window) for c in AA]
        hydro=a['hydro'];charge=a['charge'];lp=a['saprot_log_probs'][i]
        scalar=[(i+1)/len(sequence),hydro[wi]/5,hydro[mi]/5,(hydro[mi]-hydro[wi])/5,charge[wi],charge[mi],charge[mi]-charge[wi],a['blosum'][wi,mi]/10,lp[mi]-lp[wi],lp[wi],lp[mi],-np.sum(np.exp(lp)*lp)]
        x=np.r_[one,comp,scalar,a['structure'][i]]
        if embedding:x=np.r_[x,a['saprot_embeddings'][i]]
        rows.append(x)
    return np.asarray(rows,dtype=np.float32)

def raw_probability(x,a,kind):
    if kind=='logistic':
        z=((x-a['mean'])/a['scale'])@a['coef']+a['intercept'][0]
        return 1/(1+np.exp(-np.clip(z,-700,700)))
    p=np.zeros(len(x))
    for k in range(int(a['tree_count'][0])):
        left=a[f't{k}_left'];right=a[f't{k}_right'];feature=a[f't{k}_feature'];threshold=a[f't{k}_threshold'];values=a[f't{k}_probability']
        nodes=np.zeros(len(x),dtype=int)
        active=left[nodes]>=0
        while active.any():
            ix=np.flatnonzero(active);n=nodes[ix];nodes[ix]=np.where(x[ix,feature[n]]<=threshold[n],left[n],right[n]);active=left[nodes]>=0
        p+=values[nodes]
    return p/int(a['tree_count'][0])

def calibrated(p,cal):
    raw=np.log(np.clip(p,1e-7,1-1e-7)/np.clip(1-p,1e-7,1))
    return 1/(1+np.exp(-np.clip(cal['slope']*raw+cal['intercept'],-700,700)))

def validate_arrays(a,meta):
    """Reject malformed/nonfinite arrays before any feature or tree evaluation."""
    for name,value in a.items():
        if not isinstance(value,np.ndarray) or value.dtype.kind not in 'iuf' or not np.isfinite(value).all():raise ValueError('Invalid numeric variant model array: '+name)
    n=len(meta['sequence']);shapes={'saprot_log_probs':(n,20),'saprot_embeddings':(n,480),'structure':(n,5),'hydro':(20,),'charge':(20,),'blosum':(20,20)}
    for name,shape in shapes.items():
        if name not in a or a[name].shape!=shape:raise ValueError('Invalid variant feature shape: '+name)
    if np.any(a['saprot_log_probs']>0):raise ValueError('Invalid SaProt log probabilities')
    dimension=77+(480 if meta['selection']['embedding'] else 0)
    if meta['selection']['kind']=='logistic':
        for key,shape in {'mean':(dimension,),'scale':(dimension,),'coef':(dimension,),'intercept':(1,)}.items():
            if key not in a or a[key].shape!=shape:raise ValueError('Invalid logistic array shape: '+key)
        if np.any(a['scale']<=0):raise ValueError('Invalid logistic scale')
    elif meta['selection']['kind']=='trees':
        if 'tree_count' not in a or a['tree_count'].shape!=(1,) or a['tree_count'].dtype.kind not in 'iu' or not 1<=a['tree_count'][0]<=10000:raise ValueError('Invalid tree count')
        for k in range(int(a['tree_count'][0])):
            prefix=f't{k}_';keys=[prefix+s for s in ('left','right','feature','threshold','probability')]
            if any(key not in a or a[key].ndim!=1 for key in keys):raise ValueError('Invalid tree array shape')
            left,right,feature,threshold,prob=[a[key] for key in keys];size=len(left)
            if not size or any(len(v)!=size for v in (right,feature,threshold,prob)) or any(v.dtype.kind not in 'iu' for v in (left,right,feature)):raise ValueError('Invalid tree node arrays')
            internal=left>=0;indices=np.arange(size)
            if np.any((left==-1)!=(right==-1)) or np.any(left<-1) or np.any(right<-1) or np.any(left>=size) or np.any(right>=size):raise ValueError('Invalid tree child index')
            if np.any(left[internal]<=indices[internal]) or np.any(right[internal]<=indices[internal]):raise ValueError('Cyclic or backwards tree links')
            if np.any(feature[internal]<0) or np.any(feature[internal]>=dimension) or np.any(prob<0) or np.any(prob>1):raise ValueError('Invalid tree features or probabilities')
    else:raise ValueError('Unsupported variant model kind')

class VariantModel:
    def __init__(self,root):
        self.root=Path(root);self.path=self.root/'models/pten-upgrade/PTEN-activity.json';self.hash=hashlib.sha256(self.path.read_bytes()).hexdigest();self.meta=json.loads(self.path.read_text());self.arrays_path=self.path.with_suffix('.npz')
        self.provenance_path=self.path.parent/'feature-provenance.json';self.features_path=self.path.parent/'SaProt-features.npz'
        if self.meta.get('schema')!='mitsukeru.PTEN-activity.v2' or not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{403}',self.meta.get('sequence','')):raise ValueError('Invalid variant metadata')
        c=self.meta.get('calibrator',{});values=[c.get('slope'),c.get('intercept'),self.meta.get('decision_threshold')]
        if any(type(v) not in (int,float) or not np.isfinite(v) for v in values) or values[0]<=0 or not 0<values[2]<1:raise ValueError('Invalid variant calibration')
        if type(self.meta.get('selection',{}).get('embedding')) is not bool:raise ValueError('Invalid feature selection')
        if hashlib.sha256(self.arrays_path.read_bytes()).hexdigest()!=self.meta['arrays_sha256'] or hashlib.sha256(self.provenance_path.read_bytes()).hexdigest()!=self.meta['feature_provenance_sha256']:raise ValueError('Variant model integrity check failed')
        self.provenance=json.loads(self.provenance_path.read_text())
        if self.provenance.get('labels_used') is not False or self.provenance.get('forwards')!=403 or self.provenance.get('model')!='SaProt_35M_AF2' or hashlib.sha256(self.features_path.read_bytes()).hexdigest()!=self.provenance.get('features_sha256'):raise ValueError('Variant source feature integrity check failed')
        with np.load(self.arrays_path,allow_pickle=False) as z:self.arrays={k:z[k] for k in z.files}
        validate_arrays(self.arrays,self.meta)
        with np.load(self.features_path,allow_pickle=False) as z:
            if any(key not in self.arrays or not np.array_equal(z[key],self.arrays[key]) for key in z.files):raise ValueError('Serving features differ from verified source inference')
    def predict(self,target,mutants):
        if target!='PTEN':return {'target':target,'status':'unavailable','reason':'No trained variant-activity model for this target; affinity variants are a separate endpoint','predictions':[]}
        if not isinstance(mutants,list) or not 1<=len(mutants)<=200 or any(not isinstance(x,str) for x in mutants) or len(set(mutants))!=len(mutants):raise ValueError('Provide 1–200 distinct PTEN single substitutions')
        if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.hash or hashlib.sha256(self.arrays_path.read_bytes()).hexdigest()!=self.meta['arrays_sha256']:raise ValueError('Variant model integrity check failed')
        x=feature_matrix(mutants,self.meta['sequence'],self.arrays,self.meta['selection']['embedding']);checkpoint();raw=raw_probability(x,self.arrays,self.meta['selection']['kind']);p=calibrated(raw,self.meta['calibrator']);threshold=self.meta['decision_threshold']
        return {'status':'experimental','target':'PTEN','endpoint':self.meta['endpoint'],'units':self.meta['units'],'scope':self.meta['scope'],'calibration_status':'held_out_position_calibration','model_sha256':self.hash,'decision_threshold':threshold,'feature_method':'Actual pretrained SaProt35M masked marginal inference, AlphaFold geometry and sequence properties; no DMS scores in serving features','predictions':[{'mutant':m,'reduced_activity_probability':float(v),'predicted_reduced_activity':bool(v>=threshold),'training_variant':m in self.meta['train_variants'],'position_seen_in_fit':int(m[1:-1]) in self.meta['training_positions']} for m,v in zip(mutants,p)]}

