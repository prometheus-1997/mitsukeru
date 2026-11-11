const layers = {
    ca_proximity: 'Cα proximity',
    salt_bridge_candidate: 'Salt bridge candidates',
    disulfide_candidate: 'Disulfide candidates',
    hydrophobic_contact: 'Hydrophobic contacts',
    interface: 'Inter-chain contacts',
};

function node(tag, text) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    return element;
}

export function structureContacts(container, geometry, graph, focus, pick) {
    container.replaceChildren();
    const data = geometry.chemical_contacts;
    if (!data) return;
    const residues = new Map(geometry.residues.map(r => [r.id, r]));
    const caption = node('p');
    caption.className = 'inspection-note';
    const type = node('select');
    type.setAttribute('aria-label', 'Contact graph layer');
    for (const [value, label] of Object.entries(layers)) type.add(new Option(label, value));
    const list = node('div');
    list.className = 'pocket-residues';
    const summary = node('p');
    summary.className = 'inspection-note';
    const ligands = node('select');
    ligands.setAttribute('aria-label', 'Deposited ligand or ion');
    ligands.add(new Option('Choose a deposited ligand or ion', ''));
    for (const ligand of data.deposited_ligands) {
        const id = ligand.author_chain_id || '_';
        ligands.add(new Option(ligand.residue_name + ' · ' + id + ':' + ligand.author_residue_number, ligand.residue_id));
    }
    const label = r => r.residue_name + ' ' + (r.author_chain_id || '_') + ':' + r.author_residue_number + r.insertion_code;
    function renderLayer() {
        const value = type.value;
        const edges = value === 'ca_proximity' ? geometry.graph.edges : data.edges.filter(
            edge => value === 'interface' ? edge.inter_chain : edge.type === value);
        const ids = value === 'ca_proximity' ? undefined : [...new Set(edges.flatMap(edge => [edge.source, edge.target]))];
        graph.set({...geometry, graph: {...geometry.graph, edges}}, ids);
        caption.textContent = edges.length + ' edges · ' + (value === 'ca_proximity' ? '8 Å Cα cutoff' :
            value === 'interface' ? 'typed heavy-atom contacts across chains' : data.cutoffs_angstrom[value] + ' Å heavy-atom cutoff');
    }
    type.onchange = () => {
        ligands.value = '';
        list.replaceChildren();
        summary.textContent = '';
        renderLayer();
    };
    ligands.onchange = () => {
        list.replaceChildren();
        const ligand = data.deposited_ligands.find(entry => entry.residue_id === ligands.value);
        if (!ligand) {
            summary.textContent = '';
            renderLayer();
            return;
        }
        const ids = ligand.contacts.map(row => row.residue_id);
        type.value = 'ca_proximity';
        graph.set(geometry, ids);
        focus([ids[0] ?? ligand.residue_id]);
        caption.textContent = 'Cα graph of residues around the deposited ligand';
        summary.textContent = ids.length + ' residues within 4.5 Å · closest heavy-atom distances';
        for (const row of ligand.contacts) {
            const residue = residues.get(row.residue_id);
            if (!residue) continue;
            const button = node('button', label(residue) + ' · ' + row.distance_angstrom.toFixed(2) + ' Å');
            button.type = 'button';
            button.className = 'residue-link';
            button.title = row.ligand_atom + ' → ' + row.protein_atom;
            button.onclick = () => pick(row.residue_id);
            list.append(button);
        }
    };
    const graphLabel = node('label', 'Contact graph');
    graphLabel.append(type);
    container.append(graphLabel, caption);
    if (data.deposited_ligands.length) {
        const ligandLabel = node('label', 'Deposited binding site');
        ligandLabel.append(ligands);
        container.append(ligandLabel, summary, list);
    }
    renderLayer();
}
