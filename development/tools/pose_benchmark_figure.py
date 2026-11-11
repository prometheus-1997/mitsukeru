"""Draw two archived first poses in their common receptor frame."""

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from rdkit import Chem
from rdkit.Chem import rdMolAlign


def load_pose(file, pose_id=None):
    molecules = [mol for mol in Chem.SDMolSupplier(str(file)) if mol is not None]
    if pose_id is None:
        assert len(molecules) == 1
        return molecules[0]
    matches = [
        mol for mol in molecules
        if any(mol.GetProp(key) == pose_id for key in mol.GetPropNames())
    ]
    assert len(matches) == 1, (file.name, pose_id, len(matches))
    return matches[0]


def draw_pose(ax, molecule, transform, color, zorder):
    xy = transform(molecule.GetConformer().GetPositions())
    segments = [
        xy[[bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()]]
        for bond in molecule.GetBonds()
    ]
    ax.add_collection(LineCollection(segments, colors=color, linewidths=2.1, zorder=zorder))
    ax.scatter(*xy.T, s=12, color=color, edgecolor="white", linewidth=.25, zorder=zorder + 1)


def render_pose_benchmark(style, comparison):
    case = next(row for row in comparison["cases"] if row["case"] == "BRAF-5fd2")
    base = "outputs/build2-validation-acceleration/docking/"
    archive = "legacy/runs/BRAF-5fd2/query-evaluation/"
    reference_path = base + archive + "reference-4mbj-A.sdf"
    vina_path = base + archive + "poses-4mbj-A.sdf"
    mitsu_path = base + "template/runs/BRAF-5fd2/query-evaluation/poses-4mbj-A.sdf"
    receptor_path = base + "receptors/BRAF-5fd2/4mbj-A/protein-docking.pdb"
    reference = load_pose(style.BUILD / reference_path)
    gold_xyz = reference.GetConformer().GetPositions()
    center = gold_xyz.mean(axis=0)
    axes = np.linalg.svd(gold_xyz - center, full_matrices=False)[2][:2].T

    def project(xyz):
        return (xyz - center) @ axes

    atoms = []
    for line in (style.BUILD / receptor_path).read_text().splitlines():
        if line.startswith("ATOM") and line[76:78].strip() != "H":
            atoms.append([float(line[a:a + 8]) for a in (30, 38, 46)])
    atoms = np.asarray(atoms)
    nearby = atoms[np.min(np.linalg.norm(atoms[:, None] - gold_xyz, axis=2), axis=1) <= 5]
    gray, bronze, blue = "#4d5660", "#9b491f", "#145d86"
    fig = style.canvas(1, "Docking | BRAF 5FD2", "What a correct first docking pose looks like",
                       "A pose describes where a molecule sits in a protein pocket and how it is oriented.")
    panels = [
        ("AutoDock Vina E8", "legacy_vina_e8", vina_path, bronze, .055),
        ("Mitsukeru v2", "primary_geometry_gate", mitsu_path, blue, .515),
    ]
    records, poses = {}, []
    for name, method, file, color, x in panels:
        evidence = case["methods"][method]
        pose = load_pose(style.BUILD / file, evidence["pose_id"])
        rmsd = rdMolAlign.CalcRMS(pose, reference)
        assert abs(rmsd - evidence["label"]["rmsd_angstrom"]) < .002, (name, rmsd)
        poses.append((name, color, x, pose, rmsd, evidence["success"]))
        records[method] = {"pose_id": evidence["pose_id"], "recomputed_rmsd_A": rmsd,
                           "valid_first_pose": evidence["success"]}
    projection = np.vstack([project(nearby), project(gold_xyz)] +
                           [project(pose.GetConformer().GetPositions()) for _, _, _, pose, _, _ in poses])
    low, high = projection.min(axis=0) - .9, projection.max(axis=0) + .9
    for name, color, x, pose, rmsd, passed in poses:
        style.panel(fig, x, .185, .43, .49)
        style.txt(fig, x + .024, .647, name, 20, kind="bold")
        style.txt(fig, x + .024, .600, f"{rmsd:.2f} Å RMSD  ·  {'Pass' if passed else 'Fail'}", 15, color=color, kind="bold")
        ax = fig.add_axes([x + .027, .251, .375, .317], facecolor=style.WHITE)
        ax.scatter(*project(nearby).T, s=10, color="#adbfca", alpha=.48, linewidth=0)
        draw_pose(ax, reference, project, gray, 2)
        draw_pose(ax, pose, project, color, 4)
        ax.set(xlim=(low[0], high[0]), ylim=(low[1], high[1]), aspect="equal")
        ax.axis("off")
        ax.plot([low[0] + .3, low[0] + 2.3], [low[1] + .35] * 2, lw=1.4, color=gray)
        ax.text(low[0] + 1.3, low[1] + .56, "2 Å", ha="center", fontsize=8, color=gray)
        legend = [
            Line2D([0], [0], color=gray, lw=2, label="Crystal ligand"),
            Line2D([0], [0], color=color, lw=2, label="First predicted pose"),
            Line2D([0], [0], color="#adbfca", marker="o", linestyle="", label="Nearby receptor atoms"),
        ]
        fig.legend(handles=legend, loc="center", bbox_to_anchor=(x + .215, .216),
                   ncol=3, frameon=False, fontsize=9)
    style.txt(fig, .055, .154, "Across all six cases", 13, kind="bold")
    style.txt(fig, .248, .154, "Vina E8  4/6     ·     Mitsukeru v2  5/6 valid first poses", 13)
    style.footer(fig, "BRAF 5FD2 crystal ligand mapped into the 4MBJ chain A receptor frame. Both panels share the same projection and scale.\n"
                 "RMSD measures atom-position error in 3D. A valid first pose also requires the physical checks to pass.")
    style.save(fig, "01_docking_progress", {
        "case": case["case"], "receptor_frame": "4MBJ chain A",
        "nearby_atom_cutoff_A": 5, "projection": "reference ligand principal axes",
        "case_methods": records, "panel_n": comparison["planned"], "panel_successes": comparison["successes"]
    }, [base + "comparison.json", reference_path, vina_path, mitsu_path, receptor_path])
