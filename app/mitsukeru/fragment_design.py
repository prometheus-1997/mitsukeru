"""Chemically constrained one-site fragment enumeration for oncology studies."""
from rdkit import Chem
from rdkit.Chem import Crippen, Descriptors, FilterCatalog, rdMolDescriptors


def attachment(smiles, label):
    if not isinstance(smiles, str) or not 1 <= len(smiles) <= 4096:
        raise ValueError(f"{label} needs a SMILES with one [*:1] attachment")
    molecule = Chem.MolFromSmiles(smiles)
    if molecule is None or len(Chem.GetMolFrags(molecule)) != 1:
        raise ValueError(f"{label} must be one valid connected molecule")
    markers = [a for a in molecule.GetAtoms() if a.GetAtomicNum() == 0 or a.GetAtomMapNum()]
    if len(markers) != 1 or markers[0].GetAtomicNum() or markers[0].GetAtomMapNum() != 1:
        raise ValueError(f"{label} must contain exactly one [*:1] and no other atom maps")
    marker = markers[0]
    if marker.GetDegree() != 1 or marker.GetBonds()[0].GetBondType() != Chem.BondType.SINGLE:
        raise ValueError(f"{label} attachment must have one single bond")
    return molecule


def enumerate_candidates(body, structure_data=None):
    if not isinstance(body, dict) or set(body)-{"scaffold", "fragments", "pocket"} or not {"scaffold", "fragments"} <= set(body):
        raise ValueError("Provide a mapped scaffold and a list of mapped fragments")
    fragments = body["fragments"]
    if not isinstance(fragments, list) or not 1 <= len(fragments) <= 200:
        raise ValueError("Provide 1 to 200 fragments")
    scaffold = attachment(body["scaffold"], "Scaffold")
    prepared = [attachment(value, f"Fragment {i}") for i, value in enumerate(fragments, 1)]
    params = FilterCatalog.FilterCatalogParams()
    params.AddCatalog(FilterCatalog.FilterCatalogParams.FilterCatalogs.PAINS)
    catalog = FilterCatalog.FilterCatalog(params)
    products = {}
    for fragment in prepared:
        try:
            product = Chem.molzip(Chem.CombineMols(scaffold, fragment))
            Chem.SanitizeMol(product)
        except (RuntimeError, ValueError) as exc:
            raise ValueError("An attachment creates invalid chemical valence") from exc
        if any(a.GetAtomicNum() == 0 for a in product.GetAtoms()):
            raise ValueError("Unresolved attachment")
        identity = Chem.MolToSmiles(product)
        if identity in products:
            continue
        mw, logp = Descriptors.MolWt(product), Crippen.MolLogP(product)
        hbd = rdMolDescriptors.CalcNumHBD(product)
        hba = rdMolDescriptors.CalcNumHBA(product)
        products[identity] = {"smiles": identity, "name": f"Designed compound {len(products)+1}",
            "fragment": Chem.MolToSmiles(fragment),
            "molecular_weight_Da": mw, "logP": logp, "TPSA_A2": rdMolDescriptors.CalcTPSA(product),
            "rule_of_five_violations": sum([mw > 500, logp > 5, hbd > 5, hba > 10]),
            "pains_alerts": sorted({match.GetDescription() for match in catalog.GetMatches(product)})}
    result = {"scaffold": Chem.MolToSmiles(scaffold), "candidates": list(products.values()),
            "scope": "One-site fragment assembly with structural alerts and physicochemical rules. Experimental ADMET and synthetic feasibility require separate evidence."}
    if 'pocket' in body:
        from .pocket_design import condition_candidates
        return condition_candidates(result, structure_data, body['pocket'])
    return result

