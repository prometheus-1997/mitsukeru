"""Render current measured benchmarks and actual structural diagrams."""
import hashlib,json,sys,html
from pathlib import Path
stage=Path(__file__).resolve().parents[1]
research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
sys.path.insert(0,str(stage/"tools"))
import render_scientific_media as m
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle
from rdkit import Chem
from rdkit.Chem.Draw import rdMolDraw2D

def header(title,description):
    fig=plt.figure(figsize=(16,9),dpi=100,facecolor=m.BG)
    m.txt(fig,.055,.947,"MetaStability × Mitsukeru v2",15,kind="bold")
    m.txt(fig,.945,.947,"09 NOV 2026",11,color=m.MUTED,ha="right")
    fig.add_artist(plt.Line2D([.055,.945],[.9,.9],transform=fig.transFigure,color=m.LINE,lw=1))
    m.txt(fig,.055,.854,title,32,kind="bold")
    m.txt(fig,.055,.775,description,14,color=m.MUTED)
    return fig

def save(fig,name,metrics,sources):
    for ext in ("png","svg"):fig.savefig(stage/"media"/(name+"."+ext),dpi=100,facecolor=m.BG)
    plt.close(fig)
    spec={"figure":name,"dimensions_px":[1600,900],"metrics":metrics,"sources":[{"path":str(path),"sha256":m.sha(path)}for path in sources],"renderer_sha256":m.sha(Path(__file__)),"method":"Scientific figure from recorded experiment results"}
    (stage/"media"/(name+".source.json")).write_text(json.dumps(spec,indent=2),encoding="utf8")

def benchmark_figures():
    path=stage/"tests/results/mapk1-assay-benchmark.json"
    data=json.loads(path.read_text())
    baseline=data["test"]["nearest_active"];current=data["test"][data["selected"]]
    fig=header("MAPK1 screening on new molecular scaffolds","Functional-inhibition assay · 11,464 held-out compounds · 68 measured actives")
    ax=fig.add_axes([.17,.31,.34,.35])
    ax.barh([1,0],[baseline["top_1_percent"]["actives"],current["top_1_percent"]["actives"]],color=[m.PALE,"#246a91"],height=.45)
    ax.set_yticks([1,0],["Nearest-active\nsimilarity","Trained fingerprint\nclassifier"],fontproperties=m.SANS,fontsize=13,color=m.INK)
    ax.set_xlim(0,10);ax.set_xticks([0,2,4,6,8,10]);ax.set_xlabel("Measured actives in the first 115 compounds",fontproperties=m.SANS,fontsize=12)
    ax.spines[["top","right"]].set_visible(False);ax.set_facecolor(m.BG)
    for y,value in [(1,6),(0,8)]:ax.text(value+.15,y,str(value),va="center",fontproperties=m.BOLD,fontsize=22,color=m.INK)
    m.txt(fig,.61,.655,"11.73× enrichment",26,kind="bold")
    m.txt(fig,.61,.59,"8 actives / 115 selected compounds",15)
    m.txt(fig,.61,.52,"AUROC  0.683 vs 0.605\nAverage precision  0.0263 vs 0.0197",15,linespacing=1.7)
    m.txt(fig,.61,.35,"38,114 fit · 12,297 development\nDevelopment AP chose the classifier\nCPU fit 2.89 s · complete experiment 110 s",13,color=m.MUTED,linespacing=1.7)
    m.footer(fig,"LIT-PCBA / PubChem AID 995. Deterministic scaffold split; 0.59% active prevalence in test. Each method used only fitting labels.\nSingle-assay retrospective result. The top 115 also contained 107 inactives. This experiment is outside the deployed target panel.")
    save(fig,"10_mapk1_scaffold_screening",data,[path,stage/"tests/results/mapk1-selection.json"])
    paths=[stage/"tests/results"/("erlotinib-2ity-"+x+".json") for x in ("crossdock","template-crossdock")]
    a,b=[json.loads(path.read_text())for path in paths]
    fig=header("Erlotinib pose recovery with a related ligand prior","EGFR 2ITY · pocket 1 · compare to independently deposited Erlotinib in 1M17")
    ax=fig.add_axes([.16,.32,.35,.34])
    ax.barh([1,0],[a["top_pose"]["heavy_atom_rmsd_angstrom"],b["top_pose"]["heavy_atom_rmsd_angstrom"]],height=.45,color=[m.PALE,"#246a91"])
    ax.axvline(2,color="#a75740",ls="--",lw=1)
    ax.set_yticks([1,0],["Pocket search","Related-ligand\nscaffold prior"],fontproperties=m.SANS,fontsize=14)
    ax.set_xlabel("First-pose heavy-atom RMSD / Å · lower is closer",fontproperties=m.SANS,fontsize=12)
    ax.set_xlim(0,11);ax.spines[["top","right"]].set_visible(False);ax.set_facecolor(m.BG)
    for y,value in [(1,a["top_pose"]["heavy_atom_rmsd_angstrom"]),(0,b["top_pose"]["heavy_atom_rmsd_angstrom"])]:ax.text(value+.15,y,f"{value:.2f} Å",va="center",fontproperties=m.BOLD,fontsize=18,color=m.INK)
    m.txt(fig,.61,.655,"1.24 Å first pose",29,kind="bold")
    m.txt(fig,.61,.577,"13 of 13 returned poses within 2 Å",15)
    m.txt(fig,.61,.50,"Prior supplied by Gefitinib in 2ITY\nShared-scaffold embedding + local refinement",13,linespacing=1.65)
    m.txt(fig,.61,.35,"CPU execution\nPocket search 41.0 s · scaffold prior 6.3 s",14,color=m.MUTED,linespacing=1.7)
    m.footer(fig,"One retrospective known-pocket case; local receptor alignment RMSD 0.53 Å across 73 Cα atoms. No ligand superposition.\nRMSD measures pose similarity. Physical validity, new-pocket transfer and biological binding require separate evaluation.")
    save(fig,"11_egfr_erlotinib_transfer",{"search":a,"template":b},paths)
    index_path=stage/"media/media-index.json";index=json.loads(index_path.read_text())
    names=["10_mapk1_scaffold_screening","11_egfr_erlotinib_transfer"]
    for name in names:
        entry={"image":name+".png","dimensions_px":[1600,900],"sha256":m.sha(stage/"media"/(name+".png")),"source_metrics":name+".source.json","svg":name+".svg"}
        index["figures"]=[x for x in index["figures"]if x["image"]!=entry["image"]]+[entry]
        web={"10_mapk1_scaffold_screening":"mapk1-scaffold-screening","11_egfr_erlotinib_transfer":"egfr-erlotinib-transfer"}[name]
        (stage/"app/web/assets"/(web+".png")).write_bytes((stage/"media"/(name+".png")).read_bytes())
    index["visual_review"]="Current figures retain their experiment source hashes and qualification scope."
    index_path.write_text(json.dumps(index,indent=2),encoding="utf8")
    posts_path=stage/"media/linkedin-posts.json";posts=json.loads(posts_path.read_text())
    newposts=[
     {"image":names[0]+".png","title":"MAPK1 screening across held-out scaffolds","text":"A new MAPK1 functional-inhibition experiment trained on 38,114 compounds and evaluated 11,464 compounds on held-out molecular scaffolds. The selected model recovered 8 measured actives in its top 115, versus 6 for nearest-active similarity. Enrichment was 11.73×, with AUROC 0.683. The shortlist also contained 107 inactives. It is an assay-specific retrospective result and remains a research experiment."},
     {"image":names[1]+".png","title":"Related-ligand geometry improves one EGFR docking case","text":"For Erlotinib in EGFR 2ITY pocket 1, a Gefitinib scaffold prior improved first-pose receptor-frame RMSD from 9.33 Å to 1.24 Å against the independently deposited 1M17 ligand. CPU compute was about 41 s for pocket search and 6 s for the related-ligand route. This is one retrospective known-pocket comparison. It supports further testing of scaffold-guided sampling, with physical validity and broad transfer evaluated separately."}
    ]
    posts=[x for x in posts if x["image"] not in {p["image"]for p in newposts}]+newposts
    posts_path.write_text(json.dumps(posts,indent=2,ensure_ascii=False),encoding="utf8")
    (stage/"media/linkedin-posts.txt").write_text("\n\n".join(x["title"]+"\nImage "+x["image"]+"\n"+x["text"]for x in posts),encoding="utf8")

def trace(path):
    chains={}
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("ENDMDL"):break
        if line.startswith("ATOM") and line[12:16].strip()=="CA" and line[16] in " A":
            chains.setdefault(line[21],[]).append((int(line[22:26]),[float(line[i:i+8])for i in (30,38,46)]))
    return chains

def project(points,width=560,height=270,pad=22):
    xyz=np.array(points,dtype=float);xyz-=xyz.mean(axis=0)
    _,_,v=np.linalg.svd(xyz,full_matrices=False)
    xy=xyz@v[:2].T
    scale=min((width-2*pad)/max(float(np.ptp(xy[:,0])),1),(height-2*pad)/max(float(np.ptp(xy[:,1])),1))
    return xy*scale+np.array([width/2,height/2])

def protein_svg(path,color="#267e83",width=560,height=270):
    chains=trace(path)
    data=[row for chain in chains.values()for row in chain]
    xy=project([xyz for _,xyz in data],width,height)
    svg=f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Projection of source protein C alpha coordinates">'
    offset=0
    for chain in chains.values():
        for i in range(1,len(chain)):
            if chain[i][0]-chain[i-1][0]>2:continue
            a,b=xy[offset+i-1],xy[offset+i]
            svg+=f'<path d="M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}" fill="none" stroke="{color}" stroke-width="2" opacity=".78"/>'
        offset+=len(chain)
    return svg+"</svg>"

def molecule_svg(smiles):
    mol=Chem.MolFromSmiles(smiles)
    drawer=rdMolDraw2D.MolDraw2DSVG(500,215)
    drawer.drawOptions().clearBackground=False
    drawer.DrawMolecule(mol);drawer.FinishDrawing()
    text=drawer.GetDrawingText()
    return text[text.index("<svg"):]

def diagrams():
    build=stage.parent/"build"
    full=protein_svg(build/"data/targets/EGFR/alphafold.pdb",height=255)
    construct=protein_svg(build/"data/targets/EGFR/rcsb/2ITY/2ITY.pdb",height=255,color="#195b8a")
    mol=molecule_svg("COc1ccccc1")
    topology='<svg viewBox="0 0 560 270" role="img" aria-label="Affinity neural layer diagram, 2100 inputs, 320 and 224 hidden units, one output">'
    for x,count,label in [(45,13,"2,100 features"),(220,10,"320 hidden"),(380,8,"224 hidden"),(515,1,"1 pKd")]:
        ys=np.linspace(52,205,count) if count>1 else [128]
        if x!=515:
            nx={45:220,220:380,380:515}[x];n={45:10,220:8,380:1}[x]
            ny=np.linspace(52,205,n)if n>1 else[128]
            for y in ys:
                for y2 in ny:topology+=f'<path d="M{x} {y:.1f}L{nx} {y2:.1f}" stroke="#99b4c6" stroke-width=".6" opacity=".35"/>'
        for y in ys:topology+=f'<circle cx="{x}" cy="{y:.1f}" r="4" fill="#245f85"/>'
        topology+=f'<text x="{x}" y="244" text-anchor="middle" fill="#173d56" font-size="13">{label}</text>'
    topology+='</svg>'
    pose=Chem.SDMolSupplier(str(stage/"tests/results/erlotinib-2ity-template-poses.sdf"),removeHs=True)[0]
    ligand_xyz=pose.GetConformer().GetPositions()
    receptor=[]
    for line in (build/"data/targets/EGFR/rcsb/2ITY/2ITY.pdb").read_text(encoding="ascii").splitlines():
        if line.startswith("ATOM") and line[16] in " A" and line[76:78].strip()!="H":
            xyz=np.array([float(line[i:i+8])for i in (30,38,46)])
            if np.linalg.norm(ligand_xyz-xyz,axis=1).min()<6:
                receptor.append((xyz,line[17:20]+" "+line[21:26].strip()))
    atoms=np.array([row[0]for row in receptor]);allxyz=np.vstack([atoms,ligand_xyz])
    center=allxyz.mean(axis=0);_,_,axes=np.linalg.svd(allxyz-center,full_matrices=False)
    local=(allxyz-center)@axes[:2].T
    scale=min(480/max(np.ptp(local[:,0]),1),220/max(np.ptp(local[:,1]),1))
    xy=local*scale+[280,135];lr=xy[len(atoms):]
    physics='<svg viewBox="0 0 560 290" role="img" aria-label="Actual predicted Erlotinib pose and nearby EGFR pocket atoms, projected into two dimensions">'
    for x,y in xy[:len(atoms)]:
        physics+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.8" fill="#8aa9b7" opacity=".32"/>'
    for bond in pose.GetBonds():
        a,b=[lr[i]for i in [bond.GetBeginAtomIdx(),bond.GetEndAtomIdx()]]
        physics+=f'<path d="M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}" stroke="#173d56" stroke-width="3"/>'
    for atom,(x,y) in zip(pose.GetAtoms(),lr):
        color={"N":"#356aa8","O":"#bd6755","C":"#174f69"}.get(atom.GetSymbol(),"#977546")
        physics+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="{color}"/>'
    contacts=[]
    for index,(xyz,label) in enumerate(receptor):
        distances=np.linalg.norm(ligand_xyz-xyz,axis=1);j=int(np.argmin(distances))
        if distances[j]<=3.5:contacts.append((float(distances[j]),index,j,label))
    selected=[];seen=set()
    for distance,i,j,label in sorted(contacts):
        if label in seen:continue
        seen.add(label);selected.append((distance,i,j,label))
        if len(selected)==3:break
    physics+='<g class="science-contact-lines">'
    for distance,i,j,label in selected:
        a,b=xy[i],lr[j]
        physics+=f'<path d="M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}" stroke="#a35f45" stroke-width="1.5" stroke-dasharray="4 3"/>'
    physics+='</g></svg>'
    source={"full":full,"construct":construct,"molecule":mol,"topology":topology,"physics":physics,
        "contact_labels":[f"{label} · {distance:.2f} Å"for distance,_,_,label in selected],
        "source_sha256":{str(path.relative_to(build)):m.sha(path)for path in [build/"data/targets/EGFR/alphafold.pdb",build/"data/targets/EGFR/rcsb/2ITY/2ITY.pdb"]}}
    matched=json.loads((build/"outputs/build2-validation-acceleration/docking/comparison.json").read_text())
    (stage/"app/web/benchmark-data.js").write_text("export const matchedDocking = "+json.dumps(matched)+";\n",encoding="utf8")

    (stage/"app/web/science-data.js").write_text("export const scienceData = "+json.dumps(source,ensure_ascii=False)+";\n",encoding="utf8")

if __name__=="__main__":
    benchmark_figures()
    diagrams()
    print("Published two new measured benchmark figures, updated source records, and generated structural diagrams from source coordinates.")
