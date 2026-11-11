"""Study-bound docking jobs backed by the Windows pose pipeline."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import uuid

from .foundation import atomic, sha

ENGINE = "deployment/docking/vina_1.2.7_win.exe" if os.name=='nt' else "deployment/docking/vina_1.2.7_linux_x86_64"
SCRIPTS = ("run_phase5_docking.py", "dock_pocket.py", "refine_docking_poses.py",
           "prepare_docking_ligand.py", "profile_docking_poses.py", "receptor_frame.py", "pose_distance_backend.py", "template_docking.py",
           "run_study_ensemble.py", "ensemble_docking.py", "gnina_rescore.py", "template_contact_ranking.py",
           "workbench_acceleration.py", "build2_gnina_acceleration.py", "build2_gnina_cpu_adapter.py", "build2_acceleration_policy.py", "native_execution.py")
ENDPOINT = "Rigid-receptor ligand docking"
SCOPE = "Experimental reference coordinates and either a selected fpocket cavity or a qualified preset site. Pose scores rank conformations. Binding affinity and selectivity require separate evidence."


def runtime(root):
    from .runtime_paths import python_executable
    return python_executable(root)


def references(root):
    path = root / "data/docking/references.json"
    return load_input(path) if path.is_file() and runtime(root).is_file() else []


def ensemble_runtime_pins(root):
    folder = root / "deployment/docking/gnina"
    binary, runtime_manifest = folder / "gnina.cuda12.8.static", folder / "runtime-manifest.json"
    if not binary.is_file() or not runtime_manifest.is_file():
        raise ValueError("The verified CNN docking runtime is unavailable")
    # Full binary/library verification belongs to the worker before sampling;
    # reading gigabytes while holding the study lock would block the UI.
    return {"binary_sha256": "3340c1f49cd3c7c84d8699182a1c6af13c7fa2a22448d1204640446106f72172",
            "runtime_manifest_sha256": sha(runtime_manifest), "model": "default"}


def ranking_prior(root, entry, pocket, smiles):
    """Only a qualified, different ligand in the selected reference frame is eligible."""
    from rdkit import Chem
    prior = entry.get("template")
    if not prior or not pocket or prior.get("pocket_id") != pocket["id"]:
        return None
    path = root / prior["path"]
    if not path.is_file() or sha(path) != prior["sha256"]:
        raise ValueError("Ranking template integrity check failed")
    mol = Chem.SDMolSupplier(str(path), removeHs=False)[0]
    if mol is None or mol.GetNumConformers() != 1:
        raise ValueError("Ranking template coordinates unavailable")
    if Chem.MolToSmiles(Chem.RemoveHs(mol)) == Chem.MolToSmiles(Chem.MolFromSmiles(smiles)):
        return None
    return dict(prior, structure_id=entry["structure_id"], frame="reference")


def submit(workflow, study_id, body):
    if not isinstance(body, dict) or not {"revision", "candidate_id"} <= set(body) <= {"revision", "candidate_id", "method"}:
        raise ValueError("Choose a candidate from the current study")
    method = body.get("method", "search")
    if method not in ("search", "template", "ensemble"):
        raise ValueError("Choose a supported docking method")
    with workflow.f.lock:
        study = workflow.study(study_id)
        if type(body["revision"]) is not int or body["revision"] != study["revision"]:
            raise ValueError("Study changed. Reload before docking.")
        context = study["context"]
        target, structure = context["target"], context["structure_id"]
        entry = next((r for r in references(workflow.root) if (r["target"],r["structure_id"]) == (target,structure)), None)
        if entry is None or context["variant"] != entry.get("variant", "WT"):
            raise ValueError("Choose a supported prepared receptor in its reference state")
        pocket = context.get("pocket")
        fixed_box = entry.get("fixed_search_box")
        if fixed_box and (pocket is not None or context.get("receptor_state") != entry.get("receptor_state")):
            raise ValueError("Choose the qualified receptor state and its preset docking site")
        if not fixed_box and (not pocket or pocket["structure_id"] != structure):
            raise ValueError("Save a pocket on this reference before docking")
        qualified_pockets = entry.get("qualified_pocket_ids")
        if qualified_pockets is not None and pocket["id"] not in qualified_pockets:
            raise ValueError("Choose a qualified docking pocket on this reference")
        contacts = [] if fixed_box else workflow.structure_data.pocket(target, structure, pocket["id"])[1]["contact_residues"]
        prepared = set(entry.get("prepared_chains", []))
        if not fixed_box and prepared and (not contacts or 2*sum(row["author_chain"] in prepared for row in contacts)<=len(contacts)):
            raise ValueError("Choose a pocket on the prepared receptor chain")
        candidate = next((c for c in study["candidates"] if c["id"] == body["candidate_id"]), None)
        if candidate is None:
            raise ValueError("Choose a candidate belonging to this study")
        template = entry.get("template") if method == "template" else None
        if method == "template" and (not template or template.get("pocket_id") != pocket["id"]):
            raise ValueError("This receptor has no qualified ligand template")
        root = workflow.root
        if not runtime(root).is_file():
            raise ValueError("The Windows docking runtime is unavailable")
        external_runtime = None
        if method == "ensemble":
            external_runtime = ensemble_runtime_pins(root)
        ranking_template = ranking_prior(root, entry, pocket, candidate["smiles"]) if method == "ensemble" else None
        reference = next(s for s in workflow.targets[target]["structures"] if s["id"] == structure)
        workflow._verify_file(reference)
        if reference["sha256"] != entry["source_sha256"]:
            raise ValueError("Receptor preparation uses a different source")
        receptor_dir = f"data/docking/{structure}"
        dependencies = {
            reference["path"]: reference["sha256"],
        }
        if pocket:
            dependencies.update({pocket["alpha_spheres_path"]: pocket["alpha_spheres_sha256"],
                                 pocket["result_path"]: pocket["result_sha256"]})
        receptor_files = [f"{receptor_dir}/receptor.pdbqt", f"{receptor_dir}/receptor.pdb"]
        interaction_receptor = entry.get("interaction_receptor", receptor_files[1])
        for relative in dict.fromkeys([*receptor_files, interaction_receptor, ENGINE]):
            if not (root / relative).is_file():
                raise ValueError("Prepared receptor or docking engine is unavailable")
            digest = sha(root / relative)
            if relative in entry["files"] and digest != entry["files"][relative]:
                raise ValueError("Prepared receptor integrity check failed")
            dependencies[relative] = digest
        if template:
            if sha(root / template["path"]) != template["sha256"]:
                raise ValueError("Template ligand integrity check failed")
            from rdkit import Chem
            ligand = Chem.SDMolSupplier(str(root/template["path"]))[0]
            if ligand is None or Chem.MolToSmiles(ligand) == candidate["smiles"]:
                raise ValueError("Choose a candidate different from the deposited ligand template")
            dependencies[template["path"]] = template["sha256"]
        if ranking_template:
            dependencies[ranking_template["path"]] = ranking_template["sha256"]
        search_box = fixed_box or (entry.get("search_boxes") or {}).get(str(pocket["id"]))
        search_pocket_path = search_box["path"] if fixed_box else pocket["alpha_spheres_path"]
        if search_box:
            if not fixed_box and search_box["source_pocket_sha256"] != pocket["alpha_spheres_sha256"]:
                raise ValueError("The prepared search box belongs to another pocket")
            for path, digest in search_box["files"].items():
                if sha(root / path) != digest:
                    raise ValueError("Prepared search box integrity check failed")
                dependencies[path] = digest
            search_pocket_path = search_box["path"]
        dependencies["data/docking/references.json"] = sha(root / "data/docking/references.json")
        manifest = {"study_id": study_id, "revision": study["revision"], "candidate": candidate,
                    "target": target, "structure_id": structure, "pocket_id": pocket["id"] if pocket else None,
                    "variant": context["variant"], "receptor_state": context.get("receptor_state"),
                    "search_protocol": entry.get("search_protocol", "vinardo-refined"),
                    "pocket_path": pocket["alpha_spheres_path"] if pocket else search_pocket_path,
                    "receptor_files": receptor_files,
                    "interaction_receptor": interaction_receptor, "search_pocket_path": search_pocket_path,
                    "search_box": search_box,
                    "method": method, "template": template, "ranking_template": ranking_template}
        if external_runtime:
            manifest["external_runtime"] = external_runtime
            from scripts.workbench_acceleration import submission_proof
            manifest["acceleration_proof"] = submission_proof(root)
            dependencies.update(manifest["acceleration_proof"]["files"])
        path = workflow.f.workspace_data_root / "studies" / study_id / (uuid.uuid4().hex + "-docking.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic(path, manifest)
        artifact = workflow.f.register("dataset", "Docking input " + candidate["name"], path,
            {"format": "mitsukeru.docking-input.v1", "source": "Saved study and prepared RCSB reference",
             "endpoint": ENDPOINT, "units": "Angstrom; CNN pose score; raw Vina energy" if method == "ensemble" else "Angstrom and Vina score", "scope": SCOPE,
             "dependencies": [{"path": p, "sha256": digest} for p, digest in dependencies.items()]})
        job = workflow.f.submit({"operation": "dock_candidate", "artifact_ids": [artifact]})
        workflow._event(study_id, "docking_submitted", {"job_id": job["id"], "input": manifest})
        workflow.f.db.commit()
        return job


def load_input(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def collect(manifest, output, interaction_receptor=None, ranking_template_path=None, ranking_receptor_path=None):
    if manifest.get("method") == "ensemble":
        return collect_ensemble(manifest, output, interaction_receptor, ranking_template_path, ranking_receptor_path)
    from rdkit import Chem
    interactions = json.loads((output / "interactions.json").read_text(encoding="utf-8"))
    source = output / "ranked-poses.sdf"
    molecules = list(Chem.SDMolSupplier(str(source), removeHs=False))
    if not molecules or len(molecules) != len(interactions["poses"]):
        raise ValueError("Pose records and interaction results differ")
    identity = Chem.MolToSmiles(Chem.MolFromSmiles(manifest["candidate"]["smiles"]))
    from .pose_interactions import receptor_roles, typed_contacts
    roles = receptor_roles(Path(interaction_receptor)) if interaction_receptor else None
    poses = []
    previous_score = -math.inf
    for rank, (mol, profile) in enumerate(zip(molecules, interactions["poses"]), 1):
        if mol is None or Chem.MolToSmiles(Chem.RemoveHs(mol)) != identity:
            raise ValueError("Docking output ligand identity changed")
        score = mol.GetDoubleProp("mitsukeru_vina_score")
        if not math.isfinite(score) or score < previous_score or profile["backend_rank"] != rank:
            raise ValueError("Invalid pose ranking")
        previous_score = score
        poses.append({"rank": rank, "score": score, "contacts": profile["contacts"],
                      "close_heavy_atom_pairs": profile["close_heavy_atom_pairs"],
                      "molfile": Chem.MolToMolBlock(mol),
                      "typed_interactions": typed_contacts(mol, roles) if roles else []})
    return {"endpoint": ENDPOINT, "units": "Angstrom and Vina score", "scope": SCOPE,
            "study_id": manifest["study_id"], "revision": manifest["revision"],
            "target": manifest["target"], "structure_id": manifest["structure_id"],
            "pocket_id": manifest["pocket_id"], "candidate": manifest["candidate"],
            "poses": poses, "method": manifest.get("method","search"),
            "score_definition": "native Vina global search score" if manifest.get("search_protocol") == "vina-direct" else "native Vina local optimization log",
            "variant": manifest.get("variant", "WT"), "receptor_state": manifest.get("receptor_state"),
            "template": manifest.get("template"), "search_box": manifest.get("search_box"),
            "ranked_sdf_sha256": sha(source),
            "interaction_sha256": sha(output / "interactions.json")}


def collect_ensemble(manifest, output, interaction_receptor=None, ranking_template_path=None, ranking_receptor_path=None):
    """Keep CNN ranking and native energy distinct; verify every archived pose row."""
    from rdkit import Chem
    from .pose_interactions import receptor_roles, typed_contacts
    result = load_input(output / "result.json")
    source = output / "ranked-poses.sdf"
    interactions = load_input(output / "interactions.json")
    rows = result["ranked"]
    molecules = list(Chem.SDMolSupplier(str(source), removeHs=False))
    if not rows or len(rows) != len(molecules) or len(rows) != len(interactions["poses"]):
        raise ValueError("Ensemble pose records differ")
    if result.get("schema") != "mitsukeru.ensemble-docking.v1" or result.get("ranked_sdf_sha256") != sha(source):
        raise ValueError("Ensemble pose integrity check failed")
    pins = result.get("external_runtime", {})
    acceleration = result.get("workbench_acceleration")
    if "acceleration_proof" in manifest:
        if (not isinstance(acceleration, dict) or acceleration.get("proof") != manifest["acceleration_proof"]
                or acceleration.get("model") != "default" or type(acceleration.get("qualified")) is not bool
                or type(acceleration.get("threads")) is not int or acceleration["threads"] < 1
                or (acceleration["qualified"] and acceleration.get("fallback_reason") is not None)
                or (not acceleration["qualified"] and not acceleration.get("fallback_reason"))):
            raise ValueError("Ensemble acceleration proof or decision changed")
    if any(pins.get(key) != value for key, value in manifest["external_runtime"].items()):
        raise ValueError("Ensemble runtime changed")
    identity = Chem.MolToSmiles(Chem.MolFromSmiles(manifest["candidate"]["smiles"]))
    if result["manifest"]["smiles"] != manifest["candidate"]["smiles"]:
        raise ValueError("Ensemble input identity changed")
    if len(result["manifest"]["receptors"]) != 1 or result["manifest"]["receptors"][0]["id"] != "reference":
        raise ValueError("Study ensemble must use one reference frame")
    ids = [r["pose_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate ensemble pose id")
    for row in rows:
        steric = row["steric"]
        ratio = steric["minimum_vdw_ratio"]
        if type(steric["passes"]) is not bool or not math.isfinite(ratio) or ratio < 0 or steric["passes"] != (ratio >= 0.55):
            raise ValueError("Invalid ensemble steric screen")
    prior = manifest.get("ranking_template")
    if prior:
        ranking_receptor_path = ranking_receptor_path or interaction_receptor
        from scripts.template_contact_ranking import protein_atoms, contacts, tanimoto
        if not ranking_template_path or not interaction_receptor or sha(Path(ranking_template_path)) != prior["sha256"]:
            raise ValueError("Ranking template archive missing or changed")
        template_mol = Chem.SDMolSupplier(str(ranking_template_path), removeHs=False)[0]
        if template_mol is None or Chem.MolToSmiles(Chem.RemoveHs(template_mol)) == identity:
            raise ValueError("Ranking template must be a different ligand")
        protein = protein_atoms(ranking_receptor_path)
        template_contacts = contacts(template_mol, protein)
        ranking = result.get("contact_ranking", {})
        raw_features = ranking.get("ranked", [])
        by_id = {feature.get("pose_id"): feature for feature in raw_features}
        features = [by_id.get(pid, {}) for pid in ids]
        if (prior.get("frame") != "reference" or prior.get("structure_id") != manifest.get("structure_id")
                or prior.get("pocket_id") != manifest.get("pocket_id")
                or result.get("ranking_method") != "steric_then_cnn_with_reference_contacts"
                or result.get("ranking_template_sha256") != prior["sha256"]
                or prior["sha256"] not in ranking.get("input_sha256", {}).values()
                or sha(Path(ranking_receptor_path)) not in ranking.get("input_sha256", {}).values()
                or ranking.get("selection_applied") is not False
                or ranking.get("cutoff_angstrom") != 4.0 or len(raw_features) != len(ids) or set(by_id) != set(ids)):
            raise ValueError("Invalid independent template ranking provenance")
        for row, feature, mol in zip(rows, features, molecules):
            intersection, union = feature.get("intersection_count"), feature.get("union_count")
            if (type(intersection) is not int or type(union) is not int or not 0 <= intersection <= union
                    or row.get("contact_tanimoto") != (intersection / union if union else 0.0)
                    or feature.get("contact_tanimoto") != row["contact_tanimoto"]
                    or feature.get("cnn_pose_score") != row["cnn_pose_score"]
                    or feature.get("steric_pass") != row["steric"]["passes"]
                    or mol is None or row["contact_tanimoto"] != tanimoto(contacts(mol, protein), template_contacts)):
                raise ValueError("Invalid template contact coefficient")
        order = lambda row: (not row["steric"]["passes"], -row["cnn_pose_score"], row["pose_id"])
    else:
        if result.get("contact_ranking") or result.get("ranking_method", "steric_then_cnn") != "steric_then_cnn":
            raise ValueError("Unexpected template ranking")
        order = lambda row: (not row["steric"]["passes"], -row["cnn_pose_score"], row["pose_id"])
    if rows != sorted(rows, key=order):
        raise ValueError("Invalid ensemble ranking")
    shortlist = result["shortlist"]
    qualified = {row["pose_id"] for row in rows if row["steric"]["passes"]}
    if len(set(shortlist)) != len(shortlist) or not set(shortlist) <= qualified or result["qualified_top_id"] != (shortlist[0] if shortlist else None):
        raise ValueError("Invalid qualified ensemble shortlist")
    roles = receptor_roles(Path(interaction_receptor)) if interaction_receptor else None
    poses = []
    for rank, (row, mol, profile) in enumerate(zip(rows, molecules, interactions["poses"]), 1):
        if mol is None or Chem.MolToSmiles(Chem.RemoveHs(mol)) != identity or row["chemical_identity"] != identity:
            raise ValueError("Docking output ligand identity changed")
        if mol.GetNumConformers() != 1 or not mol.GetNumHeavyAtoms() or not all(math.isfinite(float(v)) for point in mol.GetConformer().GetPositions() for v in point):
            raise ValueError("Invalid ensemble pose coordinates")
        score, energy = row["cnn_pose_score"], row["raw_energy"]
        if not math.isfinite(score) or not 0 <= score <= 1 or not math.isfinite(energy):
            raise ValueError("Invalid ensemble score")
        if (row["rank"] != rank or profile["backend_rank"] != rank or row["frame"] != "reference" or row["receptor_id"] != "reference"
                or mol.GetProp("ensemble_pose_id") != row["pose_id"] or mol.GetProp("frame") != "reference"
                or mol.GetDoubleProp("mitsukeru_cnn_pose_score") != score or mol.GetDoubleProp("mitsukeru_raw_vina_energy") != energy):
            raise ValueError("Invalid ensemble pose mapping")
        poses.append({"rank": rank, "pose_id": row["pose_id"], "score": score, "cnn_pose_score": score,
                      "contact_tanimoto": row.get("contact_tanimoto"),
                      "raw_vina_energy": energy, "steric_pass": row["steric"]["passes"],
                      "shortlisted": row["pose_id"] in shortlist, "contacts": profile["contacts"],
                      "close_heavy_atom_pairs": profile["close_heavy_atom_pairs"], "molfile": Chem.MolToMolBlock(mol),
                      "typed_interactions": typed_contacts(mol, roles) if roles else []})
    return {"endpoint": ENDPOINT, "units": "Angstrom; CNN pose score (unitless); raw Vina energy (kcal/mol)",
            "scope": result["scope"] + " Reference-specific conformer search; CNN score is not binding probability. Severe overlap screen is not full validation.",
            **{key: manifest.get(key) for key in ("study_id", "revision", "target", "structure_id", "pocket_id", "candidate", "variant", "receptor_state", "search_box")},
            "poses": poses, "method": "ensemble", "template": None,
            "ranking_method": result.get("ranking_method", "steric_then_cnn"), "ranking_template": prior,
            "contact_ranking": result.get("contact_ranking"),
            "score_definition": "Official default GNINA CNN pose score, descending within steric-pass group; independent 4-A residue-contact Jaccard is explanatory only; raw Vina energy separate" if prior else "Official default GNINA CNN pose score, descending within steric-pass group; raw Vina energy kept separately",
            "qualified_top_id": result["qualified_top_id"], "external_runtime": pins,
            "workbench_acceleration": acceleration,
            "ranked_sdf_sha256": sha(source), "interaction_sha256": sha(output / "interactions.json"),
            "ensemble_result_sha256": sha(output / "result.json")}


def execute(spec):
    run = Path(spec["execution_directory"])
    root = Path(spec['application_root']).resolve()
    if not run.resolve().is_relative_to(root): raise ValueError('Docking execution escaped application workspace')
    snapshot = run / "source"
    inputs = spec["archived_dependencies"]
    manifest = load_input(spec["artifact_path"])
    engine = run / ("vina.exe" if os.name=='nt' else 'vina')
    shutil.copyfile(inputs[ENGINE], engine)
    if os.name!='nt':engine.chmod(engine.stat().st_mode | 0o100)
    opencl = root / "deployment/docking/opencl-local"
    if not opencl.is_dir():
        opencl = root / "deployment/docking/opencl"
    from .runtime_paths import python_environment,site_packages
    env = python_environment(root) | {"MITSUKERU_VINA_ARCHIVED": str(engine),
                        "MITSUKERU_OPENCL_PATH": str(opencl),
                        "MITSUKERU_DOCK_THREADS": str(spec["resource_policy"]["threads"]),
                        "PYTHONPATH": str(site_packages(root))}
    template = manifest.get("template")
    ensemble = manifest.get("method") == "ensemble"
    script = "run_study_ensemble.py" if ensemble else "template_docking.py" if template else "run_phase5_docking.py"
    command = [str(runtime(root)), "-B", str(snapshot / "scripts" / script),
               *(inputs[p] for p in manifest["receptor_files"]), inputs[manifest.get("search_pocket_path", manifest["pocket_path"])],
               manifest["candidate"]["smiles"]]
    if template:
        command.append(inputs[template["path"]])
    command.append(str(run / "docking"))
    if ensemble:
        if sha(root / "deployment/docking/gnina/runtime-manifest.json") != manifest["external_runtime"]["runtime_manifest_sha256"]:
            raise ValueError("CNN runtime manifest changed since submission")
        command.extend(["--runtime-root", str(root)])
        if "acceleration_proof" in manifest:
            from scripts.workbench_acceleration import verify_archived
            proof = manifest["acceleration_proof"]
            verify_archived(proof, inputs)
            descriptor = run / "acceleration-proof.json"
            descriptor.write_text(json.dumps({"proof": proof, "archived_files": {p:inputs[p] for p in proof["files"]}}, indent=2))
            command.extend(["--acceleration-proof", str(descriptor)])
        if manifest.get("ranking_template"):
            command.extend(["--ranking-template", inputs[manifest["ranking_template"]["path"]],
                            "--ranking-template-sha256", manifest["ranking_template"]["sha256"]])
    elif not template and manifest.get("search_protocol"):
        command.extend(["--protocol", manifest["search_protocol"]])
    subprocess.run(command, cwd=snapshot, env=env, check=True)
    return collect(manifest, run / "docking", inputs[manifest["interaction_receptor"]],
                   inputs[manifest["ranking_template"]["path"]] if manifest.get("ranking_template") else None,
                   inputs[manifest["receptor_files"][1]])




def contact_geometry(root, receipt):
    """Coordinates from the verified archived receptor used for pose profiling."""
    outputs = receipt["outputs"]
    artifact = receipt["manifest"]["input_artifacts"][0]["path"]
    manifest = load_input(root / outputs["input:" + artifact]["path"])
    receptor = root / outputs["input:" + manifest["receptor_files"][1]]["path"]
    xyz = []
    for line in receptor.read_text(encoding="ascii").splitlines():
        if line.startswith("ENDMDL"):
            break
        if not line.startswith("ATOM  ") or line[16] not in " A":
            continue
        element = line[76:78].strip().title()
        if element in {"H", "D"}:
            continue
        if not element:
            raise ValueError("Prepared receptor is missing element symbols")
        coords = [float(line[i:i+8]) for i in (30, 38, 46)]
        if not all(math.isfinite(value) for value in coords):
            raise ValueError("Prepared receptor has invalid coordinates")
        xyz.extend(coords)
    if not xyz:
        raise ValueError("Prepared receptor has no heavy atoms")
    return {"receptor_xyz": xyz, "units": "angstrom", "source": "archived profiling receptor"}
