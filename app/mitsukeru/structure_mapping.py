"""Attach source-bound SIFTS positions without changing deposited coordinates."""
import copy, hashlib, json

def sequence_sha(sequence):return hashlib.sha256(sequence.encode('ascii')).hexdigest()

def apply_mapping(geometry, mapping, target):
    """Annotate copies. A positional mapping does not imply a WT coordinate."""
    result=copy.deepcopy(geometry)
    if mapping.get('target')!=target['symbol'] or mapping.get('accession')!=target['accession'] or mapping.get('structure_id')!=geometry['structure_id'] or mapping.get('source_sha256')!=geometry['provenance']['source_sha256'] or mapping.get('canonical_sequence_sha256')!=sequence_sha(target['sequence']):
        raise ValueError('SIFTS mapping identity mismatch')
    count=0
    for r in result['residues']:
        if not r['polymer']:continue
        key=f"{r['author_chain_id']}|{r['author_residue_number']}|{r['insertion_code']}"
        m=mapping['mappings'].get(key)
        if m:
            p=m['canonical_position'];aa=m['canonical_residue']
            if type(p) is not int or not 1<=p<=len(target['sequence']) or target['sequence'][p-1]!=aa:raise ValueError('SIFTS position or sequence mismatch')
            if m.get('sifts_pdb_residue')!=r['residue_name']:raise ValueError('SIFTS and source coordinate residue mismatch')
            same=(r['one_letter']==aa) if r['one_letter'] else None
            r.update(canonical_position=p,canonical_residue=aa,canonical_accession=target['accession'],mapping_status='verified_sifts_residue',coordinate_matches_canonical=same,construct_substitution=(not same if same is not None else None))
            if r['ca_xyz'] is not None:count+=1
        else:
            refs=mapping.get('chain_accessions',{}).get(r['author_chain_id'],[])
            partner=bool(refs and target['accession'] not in refs)
            r.update(canonical_position=None,canonical_residue=None,canonical_accession=None,mapping_status='partner_chain' if partner else 'unmapped_sifts_residue',coordinate_matches_canonical=None,construct_substitution=None)
    result['counts']['canonical_mapped_ca_residues']=count
    result['provenance']['residue_mapping']={'method':'PDBe SIFTS author chain/residue/insertion code join','sifts_sha256':mapping['sifts_sha256'],'canonical_sequence_sha256':mapping['canonical_sequence_sha256'],'source_url':mapping['sifts_url'],'coordinates_remodeled':False}
    return result
