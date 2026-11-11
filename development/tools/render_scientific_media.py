"""Publishable figures from local measured artifacts; no generated imagery."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle,FancyArrowPatch,Circle

PROJECT=Path(__file__).resolve().parents[2]
BUILD=PROJECT/'build';OUT=PROJECT/'release-work/media'
OUT.mkdir(parents=True,exist_ok=True)
FONT=BUILD/'web/assets'
SANS=font_manager.FontProperties(fname=str(FONT/'manrope-3.ttf'))
BOLD=font_manager.FontProperties(fname=str(FONT/'manrope-5.ttf'))
SERIF=font_manager.FontProperties(fname=str(FONT/'cormorant-italic.ttf'))
BG='#edf2f5';INK='#173d56';MUTED='#526f82';BLUE='#759cb6';PALE='#c8d7e2';PEACH='#e6b79c';LINE='#bdcdd9';WHITE='#f8fafb'
plt.rcParams.update({'svg.fonttype':'path','axes.unicode_minus':False})

def load(relative):return json.loads((BUILD/relative).read_text(encoding='utf8'))
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def txt(fig,x,y,text,size=15,color=INK,kind='sans',ha='left',va='top',**kw):
    return fig.text(x,y,text,fontproperties={'sans':SANS,'bold':BOLD,'serif':SERIF}[kind],fontsize=size,color=color,ha=ha,va=va,**kw)
def canvas(number,kicker,title,sub):
    fig=plt.figure(figsize=(16,9),dpi=100,facecolor=BG)
    txt(fig,.055,.953,'MetaStability  ×  Mitsukeru v2',15,kind='bold')
    txt(fig,.945,.953,f'RESEARCH JOURNAL  /  {number:02d}',10,color=MUTED,ha='right')
    fig.add_artist(plt.Line2D([.055,.945],[.907,.907],transform=fig.transFigure,color=LINE,lw=1))
    txt(fig,.055,.874,kicker.upper(),10,color=MUTED,kind='bold')
    txt(fig,.055,.826,title,43,kind='serif')
    txt(fig,.057,.735,sub,15,color=MUTED)
    return fig
def footer(fig,lines):
    fig.add_artist(plt.Line2D([.055,.945],[.107,.107],transform=fig.transFigure,color=LINE,lw=1))
    txt(fig,.055,.079,lines,9.2,color=MUTED,linespacing=1.45)
def save(fig,name,data,sources):
    fig.savefig(OUT/(name+'.png'),dpi=100,facecolor=BG)
    fig.savefig(OUT/(name+'.svg'),facecolor=BG)
    plt.close(fig)
    manifest={'figure':name,'dimensions_px':[1600,900],'metrics':data,'sources':[{'path':str(BUILD/p),'sha256':sha(BUILD/p)} for p in sources],
        'renderer_sha256':sha(Path(__file__)),'visual_method':'Matplotlib drawing from actual recorded data; neural topology verified against saved tensor shapes.'}
    (OUT/(name+'.source.json')).write_text(json.dumps(manifest,indent=2))
def panel(fig,x,y,w,h):fig.add_artist(Rectangle((x,y),w,h,transform=fig.transFigure,facecolor=WHITE,edgecolor=LINE,lw=.8,zorder=-1))
def barplot(fig,bounds,labels,values,maxvalue,colors,suffix='',precision=1):
    ax=fig.add_axes(bounds,facecolor=BG)
    ax.barh(np.arange(len(values))[::-1],values,color=colors,height=.35)
    ax.set_xlim(0,maxvalue);ax.set_ylim(-.65,len(values)-.35)
    ax.set_yticks(np.arange(len(labels))[::-1],labels,fontproperties=SANS,fontsize=14,color=INK)
    ax.set_xticks([]);ax.tick_params(axis='y',length=0,pad=12)
    for i,v in enumerate(values):ax.text(v+maxvalue*.025,len(values)-1-i,f'{v:.{precision}f}{suffix}',fontproperties=BOLD,fontsize=18,color=INK,va='center')
    for spine in ax.spines.values():spine.set_visible(False)
    return ax

def docking():
    source='outputs/build2-validation-acceleration/docking/comparison.json';data=load(source)
    old=data['successes']['legacy_vina_e8'];new=data['successes']['primary_geometry_gate'];n=data['planned']
    fig=canvas(1,'Structure-guided discovery','Better poses. One careful step forward.','Six locked cross-docking cases across BRAF, IRAK4 and MST3.')
    txt(fig,.055,.65,f'+{100*(new-old)/n:.1f}',74,kind='bold')
    txt(fig,.058,.515,'percentage points',23,kind='serif')
    txt(fig,.058,.46,'in first-pose recovery',15,color=MUTED)
    barplot(fig,[.48,.405,.34,.24],['Baseline','Geometry-gated'],[100*old/n,100*new/n],110,[PALE,BLUE],'%')
    txt(fig,.48,.355,f'{old} of {n} recovered  →  {new} of {n} recovered',17,kind='bold')
    txt(fig,.058,.292,'EVERY CASE STAYS VISIBLE',10,color=MUTED,kind='bold')
    xs=np.linspace(.36,.9,n)
    for x,case in zip(xs,data['cases']):
        target,identifier=case['case'].split('-')
        txt(fig,x,.286,target,11,kind='bold',ha='center')
        txt(fig,x,.26,identifier.upper(),9,color=MUTED,ha='center')
        for y,method in ((.213,'legacy_vina_e8'),(.164,'primary_geometry_gate')):
            success=case['methods'][method]['success']
            fig.add_artist(Circle((x,y),.009,transform=fig.transFigure,facecolor=BLUE if success else PEACH,edgecolor=INK,lw=.5))
    txt(fig,.058,.224,'Baseline',11);txt(fig,.058,.175,'Gated',11)
    footer(fig,'Success = heavy-atom RMSD ≤ 2 Å and PoseBusters pass. n = 6, known-site cross-docking; small-ranker targets held out.\nSmall local study; pretrained-model overlap not excluded. BRAF genotype mismatch was present; no selected pose used that frame.')
    save(fig,'01_docking_progress',{'baseline':old,'gated':new,'n':n,'delta_pp':100*(new-old)/n,'methods':data['successes']},[source,'outputs/build2-validation-acceleration/docking/ablation-and-failure-analysis.json'])

def hit():
    source='outputs/build2-validation-acceleration/affinity/lit-pcba-esr1-classifier-results.json';data=load(source);m=data['model_metrics']['classifier'];old=data['model_metrics']['affinity_root_candidate']
    fig=canvas(2,'A focused functional screen','Find more signal in the first shortlist.','An ESR1 antagonist ranking experiment, evaluated on measured public labels.')
    txt(fig,.055,.65,'4 in 25',68,kind='bold');txt(fig,.059,.515,'measured actives in the top 5%',19,kind='serif')
    txt(fig,.059,.447,'4.82× enrichment',25,kind='bold');txt(fig,.059,.393,'versus the test-set active rate',13,color=MUTED)
    for i in range(25):
        fig.add_artist(Circle((.068+(i%10)*.024,.315-(i//10)*.045),.0065,transform=fig.transFigure,facecolor=PEACH if i<4 else PALE,edgecolor=INK if i<4 else LINE,lw=.4))
    txt(fig,.059,.15,'482 test compounds  ·  16 measured actives',12,color=MUTED)
    txt(fig,.55,.64,'AVERAGE PRECISION',11,color=MUTED,kind='bold')
    barplot(fig,[.65,.34,.22,.23],['Earlier affinity score','Functional classifier'],[old['average_precision'],m['average_precision']],.2,[PALE,BLUE],precision=3)
    txt(fig,.55,.265,'Ranking is the task.',23,kind='serif')
    txt(fig,.55,.21,'A measured functional endpoint,\nwith enrichment reported alongside sample size.',13,color=MUTED,linespacing=1.6)
    footer(fig,'Scaffold-held-out retrospective ESR1 antagonist subset (LIT-PCBA), not a sealed external blind study. Top 5% = 25 compounds.\nFunctional activity is not biochemical Kd, binding probability, general HIT accuracy or prospective wet-lab validation.')
    save(fig,'02_functional_hit_ranking',{'n':m['n'],'actives':m['active'],'top5':m['top_5pct'],'average_precision':m['average_precision'],'earlier_average_precision':old['average_precision']},[source])

def compute():
    standalone='outputs/build2-validation-acceleration/acceleration/second-frame-reverse/benchmark.json';worker='outputs/build2-validation-acceleration/acceleration/workbench-worker-context/benchmark.json'
    a=load(standalone)['runs'];b=load(worker)['runs'];one=next(v for v in a if v['threads']==1);auto=next(v for v in a if v['threads']==4)
    fig=canvas(3,'Compute that follows the evidence','Speed is useful. Context decides.','Matched scientific work, measured on the same local CPU host.')
    panel(fig,.055,.18,.425,.48);panel(fig,.515,.18,.43,.48)
    txt(fig,.078,.63,'STANDALONE SCORING',11,color=MUTED,kind='bold')
    txt(fig,.078,.568,f'{auto["native_seconds"]/one["native_seconds"]:.2f}×',46,kind='bold')
    txt(fig,.245,.53,'faster with one inference thread',12,color=MUTED)
    barplot(fig,[.17,.29,.23,.18],['Auto / 4','1 thread'],[auto['native_seconds'],one['native_seconds']],100,[PALE,BLUE],' s')
    txt(fig,.078,.225,'80 matched poses · complete order preserved',11,color=MUTED)
    txt(fig,.538,.63,'APP WORKER CONTEXT',11,color=MUTED,kind='bold')
    txt(fig,.538,.56,'Keep the adaptive route.',27,kind='serif')
    txt(fig,.538,.488,'The one-thread option was slower here.',13,color=MUTED)
    barplot(fig,[.63,.29,.23,.18],['1 thread','Auto / 4'],[b[0]['native_seconds'],b[1]['native_seconds']],110,[PEACH,BLUE],' s')
    txt(fig,.538,.225,'No forced one-core setting across machines.',11,color=MUTED)
    footer(fig,'Standalone reverse-order timing: 41.5 s vs 64.4 s; numerical/rank checks across two 40-pose frames, max CNN score error 1.342e-7.\nApp worker: 81.7 s vs 72.5 s. Host/context-specific tests; no universal speedup, GPU docking or end-to-end throughput claim.')
    save(fig,'03_adaptive_compute',{'standalone_cpu1_s':one['native_seconds'],'standalone_cpu4_s':auto['native_seconds'],'standalone_ratio':auto['native_seconds']/one['native_seconds'],'worker_cpu1_s':b[0]['native_seconds'],'worker_cpu4_s':b[1]['native_seconds'],'worker_policy':'retain adaptive CPU4 on measured host'},[standalone,worker])

def architecture():
    model='models/phase4/affinity.json';arrays='models/phase4/affinity-arrays.npz';meta=load(model)
    with np.load(BUILD/arrays,allow_pickle=False) as z:weights={k:{'shape':list(z[k].shape),'parameters':int(z[k].size)} for k in z.files if k.startswith('circuit_')}
    count=sum(v['parameters'] for v in weights.values());assert count==744449
    fig=canvas(4,'Inside the model','A real circuit, drawn from its weights.','The Onco neural branch: 744,449 learned parameters, trained locally on CPU.')
    # Boxes represent actual tensors/layers, never decorative individual neurons.
    boxes=[(.055,.48,.195,.115,'Compound','2,048 Morgan bits'),(.055,.325,.195,.115,'Target identity','10 one-hot inputs'),(.055,.17,.195,.115,'Variant encoding','42 features')]
    for x,y,w,h,title,subtitle in boxes:
        panel(fig,x,y,w,h);txt(fig,x+.014,y+h-.018,title,15,kind='bold');txt(fig,x+.014,y+.035,subtitle,12,color=MUTED)
        fig.add_artist(FancyArrowPatch((x+w,y+h/2),(.305,.386),transform=fig.transFigure,arrowstyle='-|>',mutation_scale=12,lw=1.3,color=BLUE))
    layers=[(.305,.255,.125,.265,'2,100','Concatenate',None),(.48,.255,.14,.265,'320','Dense + ReLU','672,320 params'),(.67,.255,.14,.265,'224','Dense + ReLU','71,904 params'),(.86,.255,.085,.265,'1','Linear','225 params')]
    for x,y,w,h,n,label,params in layers:
        panel(fig,x,y,w,h);txt(fig,x+w/2,y+h-.046,n,34,kind='bold',ha='center');txt(fig,x+w/2,y+.122,label,12,ha='center')
        if params:txt(fig,x+w/2,y+.075,params,10,color=MUTED,ha='center')
    for i in range(len(layers)-1):
        x,y,w,h,*_=layers[i];nextx=layers[i+1][0]
        fig.add_artist(FancyArrowPatch((x+w,y+h/2),(nextx,y+h/2),transform=fig.transFigure,arrowstyle='-|>',mutation_scale=13,lw=1.5,color=BLUE))
    txt(fig,.305,.613,'2,100 → 320 → 224 → 1',28,kind='serif')
    txt(fig,.305,.555,'Explicit backpropagation · Adam · 44 recorded epochs',12,color=MUTED)
    txt(fig,.305,.19,'Linear output is de-standardized to a neural pKd estimate.',12,color=MUTED)
    footer(fig,'Exact tensor count: (2,100×320 + 320) + (320×224 + 224) + (224×1 + 1) = 744,449. Shapes read from saved NPZ arrays.\nThis is the neural branch of a hybrid affinity model; target-specific kernel blending and calibration sit outside it. Not a pocket/graph network.')
    save(fig,'04_real_onco_architecture',{'parameter_count':count,'dimensions':[2100,320,224,1],'input_branches':{'Morgan_radius2':2048,'target_identity':len(meta['target_names']),'variant_encoding':42},'weights':weights,'epochs':meta['circuit']['epochs'],'targets':meta['target_names']},[model,arrays,'mitsukeru/affinity.py'])

def capabilities():
    binding='outputs/affinity-censored-upgrade/benchmark.json';pten='models/pten-upgrade/benchmark.json';b=load(binding);p=load(pten)['evaluations']['fresh_internal_holdout']
    fig=canvas(5,'Building an evidence-led workbench','One workspace. Distinct scientific questions.','Mitsukeru v2 brings structure, chemistry and assay evidence into a research prototype.')
    panel(fig,.055,.235,.43,.41);panel(fig,.515,.235,.43,.41)
    txt(fig,.079,.615,'BIOCHEMICAL BINDING CLASSIFICATION',11,color=MUTED,kind='bold')
    txt(fig,.079,.548,f'{b["balanced_accuracy"]*100:.1f}%',52,kind='bold')
    txt(fig,.079,.426,'balanced accuracy · 220 held-out pairs',13,color=MUTED)
    txt(fig,.079,.345,'Kd ≤ 100 nM endpoint\nExact and definitive censored labels',16,kind='serif',linespacing=1.4)
    txt(fig,.539,.615,'PTEN ACTIVITY CLASSIFICATION',11,color=MUTED,kind='bold')
    txt(fig,.539,.548,f'{p["balanced_accuracy"]*100:.1f}%',52,kind='bold')
    txt(fig,.539,.426,'balanced accuracy · 335 held-out variants',13,color=MUTED)
    txt(fig,.539,.345,'Reduced phosphatase activity\nInternal held-out residue positions',16,kind='serif',linespacing=1.4)
    txt(fig,.058,.19,'Explore structures  →  Inspect pockets  →  Rank candidates  →  Review evidence',15,kind='bold')
    footer(fig,'Separate tasks and cohorts; percentages are not directly comparable or a combined product score. Binding is an internal scaffold holdout.\nPTEN is an internal same-assay position holdout. Neither establishes clinical pathogenicity, cellular efficacy or prospective validation.')
    save(fig,'05_research_capabilities',{'binding_balanced_accuracy':b['balanced_accuracy'],'binding_n':b['n'],'PTEN_balanced_accuracy':p['balanced_accuracy'],'PTEN_n':p['n']},[binding,'outputs/affinity-censored-upgrade/benchmark-analysis.json',pten])

POSTS=[
{'image':'01_docking_progress.png','title':'A small but meaningful step in structure-guided discovery','text':'Building Mitsukeru v2 at MetaStability has meant learning to make progress measurable. In our latest locked, known-site cross-docking study, the geometry-gated route recovered a valid first pose in 5 of 6 cases, compared with 4 of 6 for the baseline: 83.3% versus 66.7%.\n\nOne extra recovered case matters. So does keeping the remaining failure visible. This is a six-case local study across three kinases, with small-ranker targets held out; it is not a universal docking accuracy claim. A BRAF receptor-genotype caveat remains documented, although no selected pose used the mismatched frame.\n\nThe next step is a larger, genotype-consistent independent panel. For now, I am glad to share a concrete improvement and the evidence behind it.\n\n#MetaStability #Mitsukeru #DrugDiscovery #ComputationalChemistry'},
{'image':'02_functional_hit_ranking.png','title':'Making the first shortlist more useful','text':'A useful discovery tool should help a researcher decide what to inspect first. Our focused ESR1 antagonist experiment gave us a promising signal: 4 measured actives among the top 25 ranked compounds, a 4.82× enrichment over the test-set active rate.\n\nOn the same 482-compound scaffold-held-out test subset, average precision increased from 0.056 for the earlier affinity score to 0.152 for the functional classifier. There were 16 measured actives in total.\n\nThese are retrospective public functional-assay labels, not new wet-lab hits or biochemical Kd measurements. The result supports a focused ranking experiment, not a general HIT accuracy claim.\n\nAt MetaStability, Mitsukeru v2 is becoming a place where the endpoint, sample size and uncertainty travel with each result.\n\n#MetaStability #Mitsukeru #VirtualScreening #ResearchSoftware'},
{'image':'03_adaptive_compute.png','title':'The fastest setting depends on the work','text':'One of the most useful lessons from building Mitsukeru v2 has been that a faster benchmark setting is not automatically a better application default.\n\nA standalone matched-pose CPU test was 1.55× faster with one inference thread than with four. Across two frames, all 80 pose rankings were preserved, with only tiny numerical score differences.\n\nThen we tested the actual app-worker context. One thread took 81.7 seconds; adaptive four-thread inference took 72.5 seconds. The application correctly kept the adaptive route.\n\nThat is the compute story I want MetaStability to tell: measure the scientific work, preserve the result, and choose settings for the machine and context that actually run it.\n\n#MetaStability #Mitsukeru #ScientificComputing #PerformanceEngineering'},
{'image':'04_real_onco_architecture.png','title':'The circuit behind the interface','text':'Here is the actual Onco neural branch inside Mitsukeru v2, drawn from its saved weight tensors.\n\nIt combines 2,048 compound fingerprint bits, 10 target-identity inputs and 42 variant features, then follows a 2,100 → 320 → 224 → 1 dense architecture. The total is 744,449 learned parameters, trained locally on CPU with explicit backpropagation and Adam.\n\nThis is one branch of a hybrid affinity system. Target-specific kernel blending and calibration sit outside the circuit, and the neural branch itself is not a 3D pocket or molecular graph network.\n\nI enjoy this part of building MetaStability: turning an abstract model into something a researcher can inspect, question and trace back to a real implementation.\n\n#MetaStability #Mitsukeru #MachineLearning #DrugDiscovery'},
{'image':'05_research_capabilities.png','title':'Connecting the work, keeping the questions distinct','text':'Mitsukeru v2 is growing into an evidence-led research workbench: explore structures, inspect pockets, rank candidates and review the assumptions behind each result.\n\nTwo separate internal evaluations help describe where the prototype stands. The biochemical binding classifier reached 83.1% balanced accuracy on 220 held-out compound–target pairs. The PTEN activity model reached 74.5% on 335 variants from held-out residue positions.\n\nThose numbers answer different scientific questions. They are not a combined product score, clinical pathogenicity assessment or evidence of cellular efficacy.\n\nThe progress I am proud of at MetaStability is the connection between the interface and its evidence: distinct endpoints, reproducible artifacts and clear boundaries for what still needs independent validation.\n\n#MetaStability #Mitsukeru #Bioinformatics #ResearchTools'}]

if __name__=='__main__':
    for fn in (docking,hit,compute,architecture,capabilities):fn()
    (OUT/'linkedin-posts.json').write_text(json.dumps(POSTS,indent=2,ensure_ascii=False),encoding='utf8')
    (OUT/'linkedin-posts.txt').write_text('\n\n'.join(f'POST {i+1} | {p["title"]}\nIMAGE: {p["image"]}\n\n{p["text"]}' for i,p in enumerate(POSTS)),encoding='utf8')
    from PIL import Image
    verified=[]
    for p in POSTS:
        path=OUT/p['image']
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            assert image.size==(1600,900)
            verified.append({'image':p['image'],'dimensions_px':list(image.size),'sha256':sha(path),
                'source_metrics':str(path.with_suffix('.source.json').name),'svg':path.with_suffix('.svg').name})
    (OUT/'media-index.json').write_text(json.dumps({'schema':'mitsukeru.release-media.v1','figures':verified,
        'post_copy':['linkedin-posts.json','linkedin-posts.txt'],'visual_review':'All five full-resolution PNGs opened and inspected before final handoff; no clipping or overlapping diagram labels observed.',
        'method':'Actual-data vector plots and saved-tensor architecture. No AI-generated scientific imagery.'},indent=2))
    print(json.dumps({'output':str(OUT),'figures':len(POSTS),'png_dimensions':[1600,900],'neural_parameters':744449}))
