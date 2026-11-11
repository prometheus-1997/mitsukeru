"""Render factual validation figures; titles describe the actual experiment."""
from pathlib import Path
import json,sys,textwrap,hashlib
sys.path.insert(0,str(Path(__file__).parent))
import render_scientific_media as m
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pose_benchmark_figure import render_pose_benchmark
P=m.PROJECT;OUT=m.OUT
old=m.canvas
TITLES={2:('Measured functional screening','ESR1 antagonist ranking on held-out scaffolds'),3:('Matched CPU scoring','Inference runtime and pose-rank agreement'),4:('Trained affinity model','Onco architecture and learned parameters'),5:('Separate internal holdouts','Binding classification and PTEN activity')}
def canvas(number,kicker,title,sub):
 kicker,title=TITLES.get(number,(kicker,title))
 fig=plt.figure(figsize=(16,9),dpi=100,facecolor=m.BG)
 m.txt(fig,.055,.952,'MetaStability × Mitsukeru v2',15,kind='bold');m.txt(fig,.945,.952,'VALIDATION  |  09 NOV 2026',10,color=m.MUTED,ha='right')
 fig.add_artist(plt.Line2D([.055,.945],[.907,.907],transform=fig.transFigure,color=m.LINE,lw=1))
 m.txt(fig,.055,.872,kicker.upper(),10,color=m.MUTED,kind='bold');m.txt(fig,.055,.824,title,32,kind='bold');m.txt(fig,.057,.748,sub,14,color=m.MUTED)
 return fig
m.canvas=canvas
# Use explicit baseline names, not an undefined "baseline" label.
p=Path(m.__file__);source=p.read_text(encoding='utf8');source=source.replace("['Baseline','Geometry-gated']","['Vina 1.2.7 · E8','Mitsukeru · geometry gate']").replace("'Baseline',11","'Vina E8',11").replace("'Gated',11","'Mitsukeru',11").replace("'EVERY CASE STAYS VISIBLE'","'CASE-LEVEL RESULTS'").replace("'Ranking is the task.'","'Endpoint: antagonist activity'")
source=source.replace("'measured actives in the top 5%'","'measured actives in the first 25 ranked'")
source=source.replace("'482 test compounds  ·  16 measured actives'","'482 tested · 16 active · dots show counts'")
source=source.replace("'Keep the adaptive route.'","'Four threads took less time.'")
source=source.replace("'No forced one-core setting across machines.'","'The app used four threads on this host.'")
source=source.replace("'Variant encoding'","'Variant encoding · 42'").replace("'42 features'","'WT flag, residue identities, position'")
source=source.replace("'Linear output is de-standardized to a neural pKd estimate.'","'pKd estimates binding strength: one unit is a tenfold change in Kd.'")
source=source.replace("'Explore structures  →  Inspect pockets  →  Rank candidates  →  Review evidence'","'Balanced accuracy averages the success rates for the positive and negative classes.'")
# Only replace these drawing definitions in memory; stored metrics stay unchanged.
namespace=m.__dict__;exec(compile(source.split('POSTS=[')[0],str(p),'exec'),namespace);m.canvas=canvas
for fn in (m.hit,m.compute,m.architecture,m.capabilities):fn()

def table(fig,headers,rows,widths,top=.67,rowheight=.088,fontsize=11.5):
 xs=np.cumsum([.055]+widths[:-1]).tolist();total=sum(widths)
 for x,w,h in zip(xs,widths,headers):
  fig.add_artist(Rectangle((x,top-rowheight),w,rowheight,transform=fig.transFigure,facecolor=m.INK,edgecolor=m.BG,lw=1));m.txt(fig,x+.012,top-.018,h,12,color='white',kind='bold')
 for i,row in enumerate(rows):
  y=top-rowheight*(i+1)
  for x,w,value in zip(xs,widths,row):
   fig.add_artist(Rectangle((x,y-rowheight),w,rowheight,transform=fig.transFigure,facecolor=m.WHITE if i%2==0 else m.BG,edgecolor=m.LINE,lw=.5))
   m.txt(fig,x+.012,y-.017,value,fontsize,color=m.INK,kind='bold' if x==xs[0] else 'sans',linespacing=1.35)

# V1 issue report is distinguished from a controlled numeric V1 benchmark.
fig=canvas(6,'Build comparison','V1 → V2: implemented capabilities','Earlier gaps are the reported V1 problems; the V2 column lists executed checks.')
rows=[['Target panel','Incomplete ten-target workflow\nreported at project start','10 oncology target families\n23 source-bound structures'],['Structure inspection','Limited interaction and\nunclear source identity','Full available source coordinates;\nresidue, pocket and field inspection'],['Candidate design','One-site substitutions;\nno pocket-conditioned placement','Fragment assembly + 3D pocket screen;\n30 unique products completed in queue'],['Training and prediction','No matched V1 holdout\nreplayed for this report','744,449 neural parameters;\nseparate binding and PTEN holdouts'],['Docking qualification','No controlled V1-versus-V2\nrun archived on this six-case panel','Matched Vina comparison available;\n5/6 versus 4/6 valid first poses'],['Functional screening','No matched V1 assay\ncomparison claimed','4 measured actives in top 25;\n482-compound ESR1 holdout']]
table(fig,['Capability','V1 reported gap / evidence status','V2 verified result'],rows,[.2,.33,.36],top=.69,rowheight=.078,fontsize=10.5)
m.footer(fig,'This is a feature and evidence comparison, not a claim of a numeric V1-to-V2 accuracy gain on identical held-out data.\nStructure availability, predicted binding, functional assay activity and docking pose quality are different endpoints.')
m.save(fig,'06_v1_v2_capabilities',{'comparison_type':'reported V1 gaps versus verified V2 checks','v1_matched_holdout_replayed':False,'v2_targets':10,'v2_structures':23,'queued_design_unique_products':30},['data/targets/catalog.json','models/phase4/affinity.json'])

D=m.load('outputs/build2-validation-acceleration/docking/comparison.json');n=D['planned'];methods=[('Vina 1.2.7 · E8','legacy_vina_e8'),('Vina 1.2.7 · E16','vina_e16_single'),('Expanded empirical Vina','stronger_empirical_vina'),('Global CNN ranking','global_cnn'),('Template CNN ranking','template_cnn'),('Mitsukeru geometry gate','primary_geometry_gate')]
render_pose_benchmark(m,D)
fig=canvas(7,'Matched baseline comparison','Which docking methods recovered the first pose?',
           'Same six known-pocket cases. The cells show where each method passed and where it failed.')
headers=['Docking method'] + [row['case'].replace('-','\n').upper() for row in D['cases']] + ['Valid first\nposes']
xs=[.055,.325,.41,.495,.58,.665,.75,.835,.945]
for x,x1,label in zip(xs,xs[1:],headers):
    fig.add_artist(Rectangle((x,.625),x1-x,.072,transform=fig.transFigure,facecolor=m.INK,edgecolor=m.BG,lw=1))
    m.txt(fig,(x+x1)/2,.661,label,11,color='white',ha='center',va='center',kind='bold')
for i,(label,key) in enumerate(methods):
    y=.625-i*.069
    fill=m.WHITE if i%2==0 else '#e4ebef'
    fig.add_artist(Rectangle((xs[0],y-.069),xs[-1]-xs[0],.069,transform=fig.transFigure,facecolor=fill,edgecolor=m.LINE,lw=.5))
    m.txt(fig,.068,y-.034,label,13,va='center',kind='bold' if i==len(methods)-1 else 'sans')
    for j,row in enumerate(D['cases']):
        passed=row['methods'][key]['success']
        x=(xs[j+1]+xs[j+2])/2
        m.txt(fig,x,y-.034,'Pass' if passed else 'Fail',11,color='#145d86' if passed else '#9b491f',ha='center',va='center',kind='bold')
    passed=D['successes'][key]
    m.txt(fig,.89,y-.034,f'{passed}/{n}  ·  {passed/n:.0%}',12,ha='center',va='center',kind='bold')
m.txt(fig,.055,.165,'BRAF 5FD2 accounts for the extra valid first pose over Vina E8.',15,kind='bold')
m.footer(fig,'Pass requires receptor-frame heavy-atom RMSD ≤2 Å and all independent PoseBusters checks. E8/E16 are Vina exhaustiveness settings.\nSearch budgets and receptor pools differ. One BRAF template has a genotype mismatch. Pretrained overlap is unresolved.')
m.save(fig,'07_matched_docking_baselines',{'n':n,'successes':{key:D['successes'][key] for _,key in methods},
       'case_outcomes':{row['case']:{key:row['methods'][key]['success'] for _,key in methods} for row in D['cases']}},
       ['outputs/build2-validation-acceleration/docking/comparison.json','outputs/build2-validation-acceleration/docking/ablation-and-failure-analysis.json'])

S=m.load('data/phase4/selection-locked.json');history=S['history'];best=min(history,key=lambda v:v['validation_MSE']);cohort=m.load('data/phase4/cohort.json');counts={name:sum(r['split']==name for r in cohort['rows'])for name in ('train','validation','calibration','test')}
fig=canvas(8,'Recorded optimization history','Onco neural training: validation loss by epoch','Actual saved history; explicit backpropagation and Adam, trained locally on CPU.')
ax=fig.add_axes([.09,.24,.54,.42],facecolor=m.WHITE);epochs=[r['epoch']for r in history];loss=[r['validation_MSE']for r in history];ax.plot(epochs,loss,color='#165a86',lw=2);ax.scatter([best['epoch']],[best['validation_MSE']],color='#bf7053',zorder=3);ax.set_xlabel('Epoch',fontproperties=m.SANS);ax.set_ylabel('Validation mean squared error (pKd²)',fontproperties=m.SANS);ax.grid(alpha=.18);ax.spines[['top','right']].set_visible(False)
m.txt(fig,.69,.64,'744,449 parameters',24,kind='bold');m.txt(fig,.69,.566,f"44 epochs recorded\nBest saved epoch: {best['epoch']}\nBest validation MSE: {best['validation_MSE']:.3f}",17,linespacing=1.6)
m.txt(fig,.69,.382,f"Cohort partitions\nTrain {counts['train']} · validation {counts['validation']}\nCalibration {counts['calibration']} · test {counts['test']}",14,linespacing=1.6,color=m.MUTED)
m.footer(fig,'The saved neural checkpoint uses the lowest validation MSE. The full cohort includes rows not admitted to final affinity inference.\nThe separately reported hybrid affinity test uses 50 supported held-out pairs; loss reduction is not a HIT accuracy percentage.')
m.save(fig,'08_neural_training_history',{'history':history,'best_checkpoint':best,'cohort_partitions':counts,'parameters':744449,'loss_units':'pKd squared','hybrid_supported_test_n':50},['data/phase4/selection-locked.json','data/phase4/cohort.json','models/phase4/affinity.json'])

posts=[
('01_docking_progress.png','What docking gets right in BRAF 5FD2','Docking predicts how a molecule sits in a protein pocket. In BRAF 5FD2, Mitsukeru’s first predicted pose was 0.58 Å RMSD from the experimental ligand after mapping it into the receptor frame. Vina E8 returned 8.55 Å on the same case. The figure overlays the actual coordinates. Across six known-pocket cases, Mitsukeru recovered 5 valid first poses and Vina E8 recovered 4. A valid result requires RMSD of 2 Å or less and passing all physical checks.'),
('02_functional_hit_ranking.png','Measured ESR1 active recovery','On a scaffold-held-out ESR1 antagonist subset, the assay-specific classifier recovered 4 measured actives in the first 25 compounds. Precision in that shortlist was 16%; the complete test set contained 16 actives among 482 compounds (3.32%). Enrichment was 4.82×. Average precision was 0.152 versus 0.056 for the earlier affinity-based ranking on the same molecules. This is retrospective functional-assay ranking, not experimental confirmation of newly generated hits.'),
('03_adaptive_compute.png','CPU timing under matched conditions','The same 80 saved poses retained their complete ranking in CPU thread-comparison tests. Standalone one-thread scoring took 41.5 s versus 64.4 s with four threads. In the app-worker context, one thread was slower: 81.7 s versus 72.5 s. The application retains the measured adaptive configuration rather than applying the standalone setting everywhere. These are scoring-stage timings, not end-to-end docking or GPU throughput.'),
('04_real_onco_architecture.png','Onco neural architecture','The saved Onco affinity branch contains 744,449 learned parameters: 2,100 → 320 → 224 → 1. Inputs combine 2,048 molecular fingerprint bits, 10 target-identity features and 42 mutation-context features. Training uses explicit backpropagation and Adam. Target-specific kernels and calibration form separate parts of the hybrid predictor. The diagram is generated from the saved tensor shapes.'),
('05_research_capabilities.png','Internal prediction benchmarks','Two separate internal tests describe current prediction performance. The biochemical binding classifier reached 83.1% balanced accuracy on 220 held-out compound–target pairs. The PTEN activity model reached 74.5% on 335 variants at held-out residue positions. The endpoints and cohorts differ, so the percentages are reported separately. External assay transfer and prospective confirmation remain validation work.'),
('06_v1_v2_capabilities.png','V1 to V2 implementation comparison','V2 now has a verified ten-family oncology panel, 23 source-bound protein structures, residue and pocket inspection, queued pocket-guided fragment placement, candidate profiling and native docking. A real 200-fragment request produced 30 distinct designs; cancellation published no partial scientific result, and a fresh run completed all 30. This figure compares the originally reported V1 gaps with verified V2 capabilities; it does not invent a controlled numeric V1 accuracy baseline.'),
('07_matched_docking_baselines.png','First-pose recovery by case','On six known-pocket cases, Mitsukeru and template CNN ranking each placed 5 valid poses first. The three tested Vina configurations each placed 4 first. The table shows the result for each protein structure, including MST3 4W8E, which every method missed. The methods share the test cases and success criterion, with different search budgets and receptor pools.'),
('08_neural_training_history.png','Recorded Onco optimization history',f"The training plot contains the saved validation-loss history, not a reconstructed illustration. Training recorded 44 epochs and retained epoch {best['epoch']} with the lowest validation MSE ({best['validation_MSE']:.3f} pKd²). The complete cohort has {counts['train']} training, {counts['validation']} validation, {counts['calibration']} calibration and {counts['test']} test pairs. Final affinity estimates are available only where per-row support requirements pass; the reported hybrid test covers 50 supported pairs.")]
POSTS=[{'image':image,'title':title,'text':text+'\n\n#Mitsukeru #Oncology #DrugDiscovery'}for image,title,text in posts]
(OUT/'linkedin-posts.json').write_text(json.dumps(POSTS,indent=2,ensure_ascii=False),encoding='utf8');(OUT/'linkedin-posts.txt').write_text('\n\n'.join(f"POST {i+1} | {p['title']}\nIMAGE: {p['image']}\n\n{p['text']}"for i,p in enumerate(POSTS)),encoding='utf8')
from PIL import Image
figures=[]
for post in POSTS:
 path=OUT/post['image']
 with Image.open(path)as im:im.verify()
 manifest_path=path.with_suffix('.source.json')
 manifest=json.loads(manifest_path.read_text(encoding='utf8'))
 manifest['template_renderer_sha256']=manifest['renderer_sha256']
 manifest['renderer_sha256']=m.sha(Path(__file__))
 if path.name=='01_docking_progress.png':
  manifest['pose_renderer_sha256']=m.sha(Path(render_pose_benchmark.__code__.co_filename))
 manifest_path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
 figures.append({'image':path.name,'dimensions_px':[1600,900],'sha256':m.sha(path),'source_metrics':path.with_suffix('.source.json').name,'svg':path.with_suffix('.svg').name})
(OUT/'media-index.json').write_text(json.dumps({'schema':'mitsukeru.release-media.v2','figures':figures,'post_copy':['linkedin-posts.json','linkedin-posts.txt'],'method':'Matplotlib from recorded artifacts; factual titles; no generated protein imagery; matched comparator status explicit','visual_review':'Pending final image inspection'},indent=2))
print(json.dumps({'figures':len(figures),'best_neural_checkpoint':best,'cohort':counts}))
