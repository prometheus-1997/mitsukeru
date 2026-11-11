"""Verify release hygiene and record checksums for distribution."""

import hashlib
import json
from pathlib import Path

ROOT = Path("E:/Codex-Projects/MetaStability-x-Mitsukeru-v2")
MANIFEST = ROOT / "release-manifest.json"
DOCS = {"DEVELOPMENT-AND-VALIDATION.md", "PRODUCT-AND-ARCHITECTURE.md"}
FORBIDDEN_DIRS = {".git", "outputs", "runtime-userdata", "research", "private", "runs", "temp"}
FORBIDDEN_FILES = {"service-key.json", "worker-engine-secrets.json", "preview-access.json"}
FORBIDDEN_SUFFIXES = {".log", ".sqlite", ".sqlite3", ".db", ".pyc", ".pyo"}
WEB_IMAGES = {
    "01_docking_progress.png": "braf-docking-overlay.png",
    "02_functional_hit_ranking.png": "functional-hit-evidence.png",
    "03_adaptive_compute.png": "cpu-scoring-benchmark.png",
    "04_real_onco_architecture.png": "onco-engine-actual.png",
    "05_research_capabilities.png": "binding-variant-benchmarks.png",
    "06_v1_v2_capabilities.png": "v1-v2-capabilities.png",
    "07_matched_docking_baselines.png": "matched-docking-baselines.png",
    "08_neural_training_history.png": "neural-training-history.png",
    "09_unknown_pocket_docking.png": "unknown-pocket-docking.png",
    "10_mapk1_scaffold_screening.png": "mapk1-scaffold-screening.png",
    "11_egfr_erlotinib_transfer.png": "egfr-erlotinib-transfer.png",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    files = {}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path == MANIFEST:
            continue
        relative = path.relative_to(ROOT)
        if (FORBIDDEN_DIRS.intersection(relative.parts[:-1])
                or path.name in FORBIDDEN_FILES
                or path.name == ".env" or path.name.startswith(".env.")
                or path.suffix.lower() in FORBIDDEN_SUFFIXES):
            raise ValueError(f"Unexpected release file: {relative}")
        files[relative.as_posix()] = {"bytes": path.stat().st_size, "sha256": digest(path)}

    assert {name for name in files if name.lower().endswith(".md")} == DOCS
    media = json.loads((ROOT / "media/media-index.json").read_text(encoding="utf-8-sig"))
    assert len(media["figures"]) == 11
    for figure in media["figures"]:
        name = figure["image"]
        expected = files[f"media/{name}"]["sha256"]
        assert expected == figure["sha256"], name
        assert f"media/{figure['svg']}" in files and f"media/{figure['source_metrics']}" in files
        if name in WEB_IMAGES:
            assert expected == files[f"app/web/assets/{WEB_IMAGES[name]}"]["sha256"], name

    overview = {
        "schema": "mitsukeru.clean-release.v2",
        "product": "MetaStability × Mitsukeru v2",
        "files": len(files),
        "bytes": sum(file["bytes"] for file in files.values()),
        "authored_markdown": sorted(DOCS),
        "publication_figures": len(media["figures"]),
        "file_hashes": files,
    }
    MANIFEST.write_text(json.dumps(overview, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in overview.items() if key != "file_hashes"}))


if __name__ == "__main__":
    main()
