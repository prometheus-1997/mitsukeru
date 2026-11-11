from pathlib import Path
import json,sys
stage=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(stage.parent/"research/docking-methods-2026-11-09/operator-lib"),str(stage/"tools")]
from publish_current_benchmarks import header,save
import render_scientific_media as m
import matplotlib.pyplot as plt
import numpy as np
root=stage/"tests/results"
reports=json.loads((root/"egfr-transfer/evaluation.json").read_text(encoding='utf8'))
first=json.loads((root/"erlotinib-2ity-crossdock.json").read_text(encoding='utf8'))
prior=json.loads((root/"erlotinib-2ity-template-crossdock.json").read_text(encoding='utf8'))
names=["Erlotinib","Lapatinib","TAK-285"]
search=[first["top_pose"]["heavy_atom_rmsd_angstrom"]]+[next(x["top_rmsd"]for x in reports if x["name"]==name and x["method"]=="search")for name in names[1:]]
template=[prior["top_pose"]["heavy_atom_rmsd_angstrom"]]+[next(x["top_rmsd"]for x in reports if x["name"]==name and x["method"]=="template")for name in names[1:]]
fig=header("EGFR pose transfer across three ligands","One receptor, EGFR 2ITY · pocket search compared with a Gefitinib scaffold prior")
ax=fig.add_axes([.14,.27,.42,.40]);ys=np.arange(3)[::-1]
ax.barh(ys+.16,search,height=.27,color=m.PALE,label="Pocket search")
ax.barh(ys-.16,template,height=.27,color="#246a91",label="Related-ligand scaffold prior")
ax.axvline(2,color="#a75740",ls="--",lw=1)
for y,a,b in zip(ys,search,template):
    for value,offset in [(a,.16),(b,-.16)]:ax.text(value+.15,y+offset,f"{value:.2f}",va="center",fontproperties=m.BOLD,fontsize=12,color=m.INK)
ax.set_yticks(ys,names,fontproperties=m.SANS,fontsize=14,color=m.INK)
ax.set_xlim(0,11);ax.set_xlabel("First-pose heavy-atom RMSD / Å · lower is closer",fontproperties=m.SANS,fontsize=12)
ax.set_facecolor(m.BG);ax.spines[["top","right"]].set_visible(False)
ax.legend(frameon=False,loc="upper left",bbox_to_anchor=(0,-.18),prop=m.SANS)
m.txt(fig,.63,.66,"Closer poses in all three cases",23,kind="bold")
m.txt(fig,.63,.59,"Erlotinib reached 1.24 Å and passed\nconfigured physical checks.",14,linespacing=1.6)
m.txt(fig,.63,.48,"Two follow-up ligands stayed above 2 Å.\nTheir first template poses also had\nprotein-overlap checks to resolve.",13,color=m.MUTED,linespacing=1.6)
m.txt(fig,.63,.31,"CPU search → scaffold-prior compute\nErlotinib 41 → 6 s\nLapatinib 111 → 14 s\nTAK-285 92 → 12 s",13,linespacing=1.6)
m.footer(fig,"Erlotinib was the development diagnostic. Lapatinib and TAK-285 predictions were recorded before this comparison opened their crystal-pose labels.\nPublic retrospective, known-pocket transfer within EGFR; no new-target or prospective accuracy claim. Scoring in the receptor frame, without ligand superposition.")
paths=[root/"egfr-transfer/evaluation.json",root/"egfr-transfer/execution.json",root/"erlotinib-2ity-crossdock.json",root/"erlotinib-2ity-template-crossdock.json"]
data={"names":names,"first_pose_rmsd_search":search,"first_pose_rmsd_scaffold_prior":template,"physical_evaluation":reports,"scope":"Three known-pocket EGFR ligands, two follow-ups; all outcomes retained"}
save(fig,"11_egfr_erlotinib_transfer",data,paths)
index_path=stage/"media/media-index.json";index=json.loads(index_path.read_text(encoding='utf8'))
for row in index["figures"]:
 if row["image"]=="11_egfr_erlotinib_transfer.png":row["sha256"]=m.sha(stage/"media"/row["image"])
index_path.write_text(json.dumps(index,indent=2))
(stage/"app/web/assets/egfr-erlotinib-transfer.png").write_bytes((stage/"media/11_egfr_erlotinib_transfer.png").read_bytes())
posts_path=stage/"media/linkedin-posts.json";posts=json.loads(posts_path.read_text(encoding='utf8'))
for post in posts:
 if post["image"]=="11_egfr_erlotinib_transfer.png":
  post["title"]="EGFR scaffold transfer across three ligands"
  post["text"]="A Gefitinib scaffold prior moved predicted poses closer to the independently deposited ligand geometries in three EGFR cases. First-pose RMSDs changed from 9.33 to 1.24 Å for Erlotinib, 8.46 to 2.77 Å for Lapatinib and 9.51 to 3.69 Å for TAK-285. Erlotinib passed the configured physical checks. The two follow-ups stayed above 2 Å and retained protein-overlap issues. Compute was faster on these cases. This known-pocket result supports further receptor-conformation work and does not establish broad unseen-target accuracy."
posts_path.write_text(json.dumps(posts,indent=2,ensure_ascii=False))
(stage/"media/linkedin-posts.txt").write_text("\n\n".join(x["title"]+"\nImage "+x["image"]+"\n"+x["text"]for x in posts),encoding="utf8")
print(json.dumps(data|{"physical_evaluation":"See source metrics"}))
