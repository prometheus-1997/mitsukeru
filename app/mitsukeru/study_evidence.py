"""Collect verified, context-matched observations for one saved candidate."""
def _same_context(left, right):
    fields = ("target", "variant", "structure_id")
    if any(left.get(k) != right.get(k) for k in fields):
        return False
    return (left.get("pocket") or {}).get("alpha_spheres_sha256") == (
        right.get("pocket") or {}).get("alpha_spheres_sha256")


def collect(workflow, study_id, candidate_id, smiles, target, variant):
    study = workflow.study(study_id)
    context = study["context"]
    if (context["target"], context["variant"]) != (target, variant):
        raise ValueError("Select the candidate's current saved target state")
    if not any(c["id"] == candidate_id and c["smiles"] == smiles for c in study["candidates"]):
        raise ValueError("The candidate does not belong to this study")
    evidence = {"affinity": None, "binding": None, "docking": None}
    selected_pocket = context.get("pocket") or {}
    checked_evaluation = False
    for event in reversed(study["history"]):
        payload = event["payload"]
        kind = event["kind"]
        if kind == "evaluation_submitted" and not checked_evaluation:
            if candidate_id not in payload["candidate_ids"] or not _same_context(payload["context"], context):
                continue
            job = workflow.f.job(payload["job_id"])
            receipt = job.get("receipt")
            if not receipt or job["status"] != "complete":
                continue
            candidate = next((c for c in receipt["result"]["result"]["candidates"]
                              if c["id"] == candidate_id and c["smiles"] == smiles), None)
            if not candidate:
                continue
            checked_evaluation = True
            for key, source in (("affinity", "affinity"), ("binding", "binding_classifier")):
                if candidate.get(source):
                    evidence[key] = {"job_id": job["id"], "observation": candidate[source]}
        elif kind == "docking_submitted" and not evidence["docking"]:
            request = payload["input"]
            if (request["candidate"]["id"], request["candidate"]["smiles"], request["target"],
                request["structure_id"], request["pocket_id"]) != (
                candidate_id, smiles, target, context["structure_id"], selected_pocket["id"] if selected_pocket else None) or request.get("variant", "WT") != variant:
                continue
            job = workflow.f.job(payload["job_id"])
            receipt = job.get("receipt")
            if not receipt or job["status"] != "complete":
                continue
            pocket = receipt["outputs"].get("input:" + request["pocket_path"])
            if selected_pocket:
                expected = selected_pocket["alpha_spheres_sha256"]
            else:
                state = context.get("receptor_state")
                if not state or state != request.get("receptor_state"):
                    continue
                expected = (request.get("search_box") or {}).get("files", {}).get(request["pocket_path"])
            if not expected or not pocket or pocket["sha256"] != expected:
                continue
            result = receipt["result"]["result"]
            if not result.get("score_definition") or not result["poses"]:
                continue
            pose = result["poses"][0]
            evidence["docking"] = {"job_id": job["id"], "method": result["method"],
                "structure_id": result["structure_id"], "pocket_id": result["pocket_id"],
                "pose_count": len(result["poses"]), "top_pose_score": pose["score"],
                "close_heavy_atom_pairs": pose["close_heavy_atom_pairs"],
                "directional_contact_count": len(pose.get("typed_interactions", []))}
            if result["method"] == "ensemble":
                evidence["docking"].update({"score_label": "CNN pose score", "score_definition": result["score_definition"],
                    "ranking_method": result.get("ranking_method"), "contact_tanimoto": pose.get("contact_tanimoto"),
                    "qualified_top_id": result.get("qualified_top_id"), "steric_pass": pose.get("steric_pass", False)})
        if checked_evaluation and evidence["docking"]:
            break
    return evidence

