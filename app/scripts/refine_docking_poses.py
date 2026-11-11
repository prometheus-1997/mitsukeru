"""Refine a docked pose ensemble with a second scoring function on native Windows."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import re
import subprocess

from dock_pocket import grid_capacity, native_backend, pocket_box, resource_plan


LOCAL_SCORE = re.compile(r"^Estimated Free Energy of Binding\s*:\s*([-+0-9.eE]+)\s*\(kcal/mol\)", re.M)


def local_score(log):
    matches = LOCAL_SCORE.findall(log)
    if len(matches) != 1 or not math.isfinite(score := float(matches[0])):
        raise ValueError("Missing finite Vina local refinement score")
    return score


def refine(receptor, pocket, poses, output, *, skip_outside=False):
    center, size = pocket_box(pocket)
    models = re.findall(r"^MODEL[^\n]*\n(.*?)^ENDMDL\s*$",
                        poses.read_text(encoding="ascii"), re.M | re.S)
    if not models:
        raise ValueError("Expected a multi-model Vina PDBQT")
    output.mkdir(parents=True, exist_ok=False)
    vina = native_backend()
    box = []
    for axis, midpoint, width in zip("xyz", center, size):
        box.extend([f"--center_{axis}", str(midpoint), f"--size_{axis}", str(width)])

    def process(job):
        rank, body = job
        source = output / f"seed-{rank}.pdbqt"
        dest = output / f"refined-{rank}.pdbqt"
        source.write_text(body, encoding="ascii")
        cmd = [str(vina), "--receptor", str(receptor), "--ligand", str(source),
               "--scoring", "vina", "--cpu", "1", "--seed", str(rank),
               "--local_only", "--out", str(dest), *box]
        log_path = output / f"refined-{rank}.log"
        with log_path.open("wb") as log:
            process = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        message = log_path.read_text(encoding="utf-8", errors="replace")
        if process.returncode:
            if skip_outside and "Vina runtime error: The ligand is outside the grid box." in message:
                return None
            process.check_returncode()
        text = dest.read_text(encoding="ascii")
        score = local_score(message)
        # Local-only output can copy an old scoring remark from the seed.
        text = re.sub(r"^REMARK VINA RESULT:[^\n]*\n?", "", text, flags=re.M)
        return score, rank, text

    # Independent jobs use one native thread each. Limit concurrent map allocations.
    plan = resource_plan()
    workers = min(len(models), plan["threads"], grid_capacity(size, plan))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = sorted(row for row in pool.map(process, enumerate(models, 1)) if row is not None)
    if not results:
        raise ValueError("No seed could be refined within the pocket grid")
    with (output / "ranked.pdbqt").open("w", encoding="ascii") as file:
        for new_rank, (_, _, text) in enumerate(results, 1):
            if re.search(r"^MODEL", text, re.M):
                text = re.sub(r"^MODEL.*$", f"MODEL {new_rank}", text, count=1, flags=re.M)
            else:
                text = f"MODEL {new_rank}\n{text.rstrip()}\nENDMDL\n"
            first, separator, body = text.partition("\n")
            file.write(first + separator + f"REMARK VINA RESULT: {results[new_rank-1][0]:.3f} 0.000 0.000\n" + body.rstrip() + "\n")
    (output / "ranking.json").write_text(json.dumps(
        {"workers": workers, "scoring": "vina", "method": "local refinement ranked by native log score", "rejected_outside":len(models)-len(results),
         "ranks": [{"original_rank": rank, "vina_score": score} for score, rank, _ in results]}, indent=2),
        encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("receptor", "pocket", "poses", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    refine(args.receptor, args.pocket, args.poses, args.output)

