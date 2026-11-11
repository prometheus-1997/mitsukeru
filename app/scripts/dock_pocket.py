"""Native pocket docking with independently seeded Vina and Vinardo searches."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mitsukeru.resources import resource_plan as machine_resource_plan
from native_execution import vina_name,vina_sha256


def resource_plan():
    maximum = os.environ.get("MITSUKERU_DOCK_THREADS")
    return machine_resource_plan({"threads": int(maximum)} if maximum else None)


def pocket_box(path):
    """Use fpocket sphere centers plus their radii and a local search margin."""
    rows = []
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith(("ATOM  ", "HETATM")):
            values = [float(value) for value in line.split()[-5:]]
            rows.append([*values[:3], values[-1]])
    spheres = np.asarray(rows)
    if not rows or spheres.shape[1] != 4 or not np.isfinite(spheres).all() or (spheres[:, 3] <= 0).any():
        raise ValueError("Expected finite fpocket sphere coordinates and positive radii")
    coordinates, radii = spheres[:, :3], spheres[:, 3:]
    low = (coordinates - radii).min(axis=0)
    high = (coordinates + radii).max(axis=0)
    return (low + high) / 2, np.maximum(high - low + 4.0, 12.0)


def native_backend():
    vina = Path(os.environ.get("MITSUKERU_VINA_ARCHIVED", ROOT / 'deployment/docking' / vina_name()))
    if hashlib.sha256(vina.read_bytes()).hexdigest() != vina_sha256():
        raise ValueError("Native Vina executable failed the pinned integrity check")
    return vina


def grid_capacity(size, plan):
    # Conservative allowance for 32 double-precision grids and working copies.
    estimated_bytes = 4 * math.prod(math.ceil(edge / 0.375) + 3 for edge in size) * 32 * 8
    capacity = plan["machine"]["additional_memory_headroom_bytes"] // estimated_bytes
    if capacity < 1:
        raise MemoryError("The pocket grid exceeds currently available memory headroom")
    return capacity


def validate_pdbqt(path):
    """Reject empty/nonfinite preparation output before spending native search time."""
    atoms = []
    for line in path.read_text(encoding="ascii").splitlines():
        if not line.startswith(("ATOM  ", "HETATM")):
            continue
        try:
            xyz = [float(line[i:i+8]) for i in (30, 38, 46)]
            charge = float(line.split()[-2])
            kind = line.split()[-1]
        except (ValueError, IndexError) as error:
            raise ValueError("Malformed prepared PDBQT atom") from error
        if not all(math.isfinite(x) for x in [*xyz, charge]) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", kind):
            raise ValueError("Prepared PDBQT has nonfinite coordinates/charge or invalid atom type")
        atoms.append((line[12:16].strip(), kind))
    if not any(kind not in {"H", "HD", "HS"} for _, kind in atoms):
        raise ValueError("Prepared docking molecule has no heavy atoms")
    return atoms


def dock(receptor, ligand, spheres, output, scoring=("vina", "vinardo"), seed_base=179,
         *, exhaustiveness=8, num_modes=20):
    if type(exhaustiveness) is not int or exhaustiveness < 1 or type(num_modes) is not int or num_modes < 1:
        raise ValueError("Search effort and pose count must be positive integers")
    if not scoring or len(set(scoring)) != len(scoring) or any(m not in {"vina", "vinardo"} for m in scoring):
        raise ValueError("Choose distinct supported scoring functions")
    validate_pdbqt(receptor)
    ligand_atoms = validate_pdbqt(ligand)
    vina = native_backend()
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    center, size = pocket_box(spheres)
    plan = resource_plan()
    grid_capacity(size, plan)
    threads = plan["threads"]
    output.mkdir(parents=True, exist_ok=False)
    env = os.environ | {"TEMP": str(output.resolve()), "TMP": str(output.resolve()), "TMPDIR": str(output.resolve())}
    arms = []
    for index, model in enumerate(scoring):
        seed = seed_base + index * 173
        pose_path = output / (model + ".pdbqt")
        log_path = output / (model + ".log")
        command = [str(vina), "--receptor", str(receptor), "--ligand", str(ligand),
                   "--scoring", model, "--seed", str(seed), "--cpu", str(threads),
                   "--exhaustiveness", str(exhaustiveness), "--num_modes", str(num_modes), "--energy_range", "5",
                   "--out", str(pose_path)]
        for axis, midpoint, width in zip("xyz", center, size):
            command.extend([f"--center_{axis}", str(midpoint), f"--size_{axis}", str(width)])
        started = time.perf_counter()
        with log_path.open("wb") as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env, check=True)
        scores = [float(x) for x in re.findall(r"^REMARK VINA RESULT:\s+([-+\d.]+)", pose_path.read_text(encoding="ascii"), re.M)]
        if not scores or not np.isfinite(scores).all():
            raise ValueError(f"{model} returned no finite poses")
        pose_text = pose_path.read_text(encoding="ascii")
        models = re.findall(r"^MODEL[^\n]*\n(.*?)^ENDMDL", pose_text, re.M | re.S)
        if len(models) != len(scores):
            raise ValueError("Docking pose and score counts differ")
        for block in models:
            atom_lines = [line for line in block.splitlines() if line.startswith(("ATOM  ", "HETATM"))]
            identities = [(line[12:16].strip(), line.split()[-1]) for line in atom_lines]
            if identities != ligand_atoms or not all(math.isfinite(float(line[i:i+8])) for line in atom_lines for i in (30,38,46)):
                raise ValueError("Docking output changed atom identity or returned nonfinite coordinates")
        arms.append({"scorer": model, "seed": seed, "scores_in_backend_order": scores,
                     "seconds": time.perf_counter() - started, "poses_sha256": digest(pose_path)})
    report = {"schema": "mitsukeru.pocket-docking.v1", "engine": "AutoDock Vina 1.2.7",
              "threads": threads, "center_angstrom": center.tolist(), "size_angstrom": size.tolist(),
              "input_sha256": {key: digest(path) for key, path in
                               {"receptor": receptor, "ligand": ligand, "pocket": spheres, "engine": vina}.items()},
              "search_exhaustiveness_per_arm": exhaustiveness, "requested_modes": num_modes, "arms": arms,
              "score_scope": "Scores rank poses within each scoring function. Experimental Kd is a separate endpoint."}
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receptor", type=Path, help="Prepared receptor PDBQT")
    parser.add_argument("ligand", type=Path, help="Prepared ligand PDBQT")
    parser.add_argument("pocket", type=Path, help="fpocket alpha-sphere PQR")
    parser.add_argument("output", type=Path, help="New output directory")
    parser.add_argument("--scoring", nargs="+", choices=["vina", "vinardo"], default=["vina", "vinardo"])
    args = parser.parse_args()
    if len(set(args.scoring)) != len(args.scoring):
        parser.error("Choose each scoring method once")
    dock(args.receptor, args.ligand, args.pocket, args.output, args.scoring)


if __name__ == "__main__":
    main()


