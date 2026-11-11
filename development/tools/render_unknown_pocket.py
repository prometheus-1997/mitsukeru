"""Plot the locked unknown-pocket DockGen cohort from its archived results."""
import json
import matplotlib.pyplot as plt
import render_scientific_media as style

source = "outputs/phase5-blind-scale/results.json"
result = style.load(source)["benchmarks"]["large"]
n = result["n"]
first = result["valid_top1"]
any_rank = result["any_valid"]
assert (n, first, any_rank) == (12, 1, 4)
fig = style.canvas(9, "Unknown pocket · DockGen", "Can docking find the right pocket?",
                   "The reference binding site was withheld. The search had to locate it from the protein.")
style.panel(fig, .055, .22, .89, .44)
for y, count, label in [(.52, first, "Valid first pose"), (.34, any_rank, "Valid pose at any rank")]:
    style.txt(fig, .08, y + .044, label, 18, kind="bold")
    for i in range(n):
        x = .37 + .038 * i
        fig.add_artist(plt.Rectangle((x, y), .024, .046, transform=fig.transFigure,
                                    facecolor="#246c95" if i < count else "#d8e5ed",
                                    edgecolor="#8ba9bc", linewidth=.6))
    style.txt(fig, .875, y + .049, f"{count}/{n}", 23, kind="bold", ha="center")
style.txt(fig, .055, .17, "Each square is one test case. Filled squares count successful recoveries.", 14)
style.footer(fig, "Locked 12-case unknown-pocket cohort. A valid pose requires receptor-frame RMSD ≤2 Å and physical checks.\n"
                 "The six-case known-pocket test used different inputs and should be read separately.")
style.save(fig, "09_unknown_pocket_docking", {"n": n, "valid_first_pose": first, "valid_any_rank": any_rank}, [source])
index_path = style.OUT / "media-index.json"
index = json.loads(index_path.read_text(encoding="utf-8-sig"))
index["figures"] = [entry for entry in index["figures"] if entry["image"] != "09_unknown_pocket_docking.png"]
path = style.OUT / "09_unknown_pocket_docking.png"
index["figures"].append({"image":path.name,"dimensions_px":[1600,900],"sha256":style.sha(path),
                         "source_metrics":path.with_suffix(".source.json").name,"svg":path.with_suffix(".svg").name})
index_path.write_text(json.dumps(index,indent=2)+"\n",encoding="utf8")
