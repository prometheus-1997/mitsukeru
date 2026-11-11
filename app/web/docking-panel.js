import {api, download, node} from './api.js';

const activeStatuses = new Set(['queued', 'preparing', 'running', 'validating', 'cancelling']);

export function dockingPanel({getStudy, getContext, getSelection, getPockets, isVisible, chooseReceptor, choosePocket, clearPose, canSubmit, refreshStudy, showPose, signal, reportError, activity=()=>{}}) {
    const start = document.getElementById('dock-candidate');
    const receptor = document.getElementById('dock-reference');
    const pocket = document.getElementById('dock-pocket');
    const clear = document.getElementById('dock-clear');
    const history = document.getElementById('dock-history');
    const molecule = document.getElementById('dock-molecule');
    const site = document.getElementById('dock-site-summary');
    const method = document.getElementById('dock-method');
    const methodWrap = document.getElementById('dock-method-wrap');
    const cancel = document.getElementById('dock-cancel');
    const status = document.getElementById('docking-status');
    const result = document.getElementById('docking-result');
    let activeId = null;
    let studyId = null;
    let busy = false;
    let setupBusy = false;
    let cleared = false;
    let loading = false;
    let rendered = null;
    let terminalId = null;
    let submissionError = null;
    let supportedReferences = new Map();
    let referenceRequest;
    let referencesLoaded = false;
    let referenceError = false;
    let candidateSignature = '';
    let contactWorker = null;
    let contactEpoch = 0;
    function cancelInspection() {
        contactEpoch++;
        contactWorker?.terminate();
        contactWorker = null;
    }
    signal.addEventListener('abort', cancelInspection, {once: true});
    function loadReferences() {
        if (referencesLoaded) return Promise.resolve();
        if (referenceRequest) return referenceRequest;
        referenceRequest = api('/api/docking/references', undefined, signal).then(data => {
            supportedReferences = new Map(data.references.map(r => [r.target + '/' + r.structure_id, r]));
            referencesLoaded = true;
            referenceError = false;
        }).catch(error => {
            if (error.name !== 'AbortError') referenceError = true;
        }).finally(() => {
            referenceRequest = null;
            if (!signal.aborted) sync();
        });
        return referenceRequest;
    }

    function referenceFor(target, structure) {
        return supportedReferences.get(target + '/' + structure);
    }

    function currentReference() {
        const {target, structure_id, variant} = getContext();
        const reference = referenceFor(target, structure_id);
        return reference && (reference.variant ?? 'WT') === variant ? reference : null;
    }

    function eligiblePockets(reference) {
        if (!reference || reference.fixed_search_box) return [];
        const chains = new Set(reference.prepared_chains || []);
        return getPockets().filter(pocket => {
            if (reference.qualified_pocket_ids && !reference.qualified_pocket_ids.includes(pocket.id)) return false;
            const contacts = pocket.contact_residues || [];
            return !chains.size || 2 * contacts.filter(residue => chains.has(residue.author_chain)).length > contacts.length;
        });
    }

    function canStart(study, reference) {
        if (!study || !reference || !molecule.value || !canSubmit() || busy || setupBusy ||
            (activeId && activeId !== terminalId)) return false;
        const {pocket, structure_id} = study.context;
        if (reference.fixed_search_box) return pocket == null;
        return pocket?.structure_id === structure_id && eligiblePockets(reference).some(site => site.id === pocket.id);
    }

    function render(job) {
        cancel.hidden = !activeStatuses.has(job.status);
        if (cancel.hidden) terminalId = job.id;
        sync();
        status.toggleAttribute('data-busy', activeStatuses.has(job.status));
        const labels = {queued:'Waiting for compute…',preparing:'Preparing the molecule and receptor…',running:'Searching and ranking poses…',validating:'Checking and recording poses…',cancelling:'Cancelling docking…'};
        activity('dock','Docking',labels[job.status],job);
        status.textContent = activeStatuses.has(job.status) ? labels[job.status]
            : job.status === 'complete' ? 'Docking complete' : (job.error || job.status);
        if (job.integrity_error) {
            status.textContent = 'The saved docking record could not be verified.';
            return;
        }
        if (job.status !== 'complete' || !job.receipt || rendered === job.id) return;
        const data = job.receipt.result.result;
        if (data.study_id !== studyId) return;
        cancelInspection();
        rendered = job.id;
        result.replaceChildren();
        result.append(node('h3', data.poses.length + ' ranked poses recorded'));
        const duration = job.receipt.resource_usage?.wall_seconds;
        if (Number.isFinite(duration)) result.append(node('p', duration.toFixed(1) + ' s compute · ' + (data.method === 'template' ? 'related-ligand scaffold prior' : data.method === 'ensemble' ? 'ensemble pose scoring' : 'pocket search'), 'inspection-note'));
        const severe = data.poses.filter(pose => pose.steric_pass === false).length;
        if (severe) result.append(node('p', severe + ' poses have severe steric overlap and are marked unqualified.'));
        const interpretation = node('details');
        interpretation.append(node('summary','How to interpret this run'),
            node('p','The calculation completed and its coordinate records passed the software checks. Scores order the sampled poses. For a new molecule, the correct pose remains unknown until independent evidence is available.'),
            node('p','Inspect the pocket placement, residue contacts and overlap flags. Export the pose set and record for review. A measured binding hit comes from an assay. The separate binding screen provides a model estimate.'));
        result.append(interpretation);
        result.append(node('p', data.candidate.name + ' · ' + data.structure_id + ' · ' + (data.receptor_state?.label ?? ('pocket ' + data.pocket_id))));
        if(data.template)result.append(node('p','Scaffold prior: '+data.template.name,'inspection-note'));
        if(!data.score_definition)result.append(node('p','This saved run uses the earlier ranking. Run docking again to rank poses by their refined scores.','inspection-note'));
        const label = node('label', 'Ranked pose ');
        const select = node('select');
        for (const pose of data.poses) {
            const option = node('option', 'Pose ' + pose.rank + ' · ' + (pose.contact_tanimoto != null ? 'contact ' + pose.contact_tanimoto.toFixed(2) + ' · ' : '') + (data.method === 'ensemble' ? 'CNN ' : 'score ') + pose.score.toFixed(2) + (pose.steric_pass === false ? ' · severe overlap, unqualified' : ''));
            option.value = String(pose.rank);
            select.append(option);
        }
        label.append(select);
        const view = node('button', 'Inspect selected pose', 'button button-small');
        const exportPose = node('button', 'Export ranked poses', 'button button-small');
        const receipt = node('a', 'Download calculation record');
        receipt.href = '/api/jobs/' + job.id + '/receipt';
        receipt.download = 'mitsukeru-docking.json';
        const contacts = node('p');
        const interactions = node('p');
        const geometric = node('p', '', 'inspection-note');
        let geometryPromise;
        const selected = () => data.poses.find(pose => String(pose.rank) === select.value);
        function showContacts() {
            const pose = selected();
            const residues = pose.contacts.map(item => item.residue.filter(Boolean).join(' ') +
                ' (' + item.distance_angstrom.toFixed(1) + ' Å)');
            contacts.textContent = (residues.length ? residues.join(', ') : 'No residue contacts within 4 Å') +
                (pose.close_heavy_atom_pairs ? ' · Close atom overlaps: ' + pose.close_heavy_atom_pairs : '');
            const typed = (pose.typed_interactions || []).map(row =>
                row.residue.filter(Boolean).join(' ') + ' ' + row.receptor_atom +
                ' (' + row.donor_acceptor_distance_angstrom.toFixed(2) + ' A, ' +
                row.dha_angle_degrees.toFixed(0) + ' degrees)');
            interactions.textContent = typed.length ?
                'Hydrogen-bond geometry candidates: ' + typed.join(', ') : '';

        }
        async function inspectContacts() {
            const epoch = ++contactEpoch;
            geometric.textContent = 'Inspecting pose contacts…';
            try {
                geometryPromise ||= api('/api/jobs/' + job.id + '/contact-geometry', undefined, signal);
                const geometry = await geometryPromise;
                if (epoch !== contactEpoch || signal.aborted) return;
                const worker = contactWorker ||= new Worker('./pose-contact-worker.js', {type: 'module'});
                worker.onmessage = ({data: inspection}) => {
                    if (inspection.id !== contactEpoch || signal.aborted) return;
                    geometric.textContent = inspection.error ? 'Pose contact inspection unavailable.' :
                        '4 Å heavy-atom contacts: ' + inspection.pairs + ' atom pairs; ' + inspection.contactingAtoms +
                        ' of ' + inspection.ligandAtoms + ' ligand atoms contact the protein.';
                    geometric.dataset.backend = inspection.backend || '';
                };
                worker.onerror = () => {
                    if (epoch === contactEpoch && !signal.aborted) geometric.textContent = 'Pose contact inspection unavailable.';
                    worker.terminate();
                    if (contactWorker === worker) contactWorker = null;
                };
                worker.postMessage({id: epoch, receptor: geometry.receptor_xyz, molfile: selected().molfile});
            } catch (error) {
                if (epoch === contactEpoch && !signal.aborted) geometric.textContent = 'Pose contact inspection unavailable.';
            }
        }
        function previewSelected() {
            const current = getContext();
            if (isVisible() && current.target === data.target && current.structure_id === data.structure_id) {
                showPose(data, selected()).catch(reportError);
            }
        }
        select.onchange = () => { showContacts(); inspectContacts(); previewSelected(); };
        view.onclick = () => showPose(data, selected()).catch(reportError);
        exportPose.onclick = () => download(data.poses.map(p =>
            p.molfile.trimEnd() + (data.method === 'ensemble' ? '\n>  <RANKING_METHOD>\n' + (data.ranking_method || 'steric_then_cnn') + (p.contact_tanimoto != null ? '\n\n>  <REFERENCE_RESIDUE_CONTACT_JACCARD>\n' + p.contact_tanimoto : '') + '\n\n>  <CNN_POSE_SCORE>\n' + p.cnn_pose_score + '\n\n>  <RAW_VINA_ENERGY>\n' + p.raw_vina_energy + '\n\n>  <STERIC_PASS>\n' + p.steric_pass : '\n>  <VINA_SCORE>\n' + p.score) + '\n\n$$$$\n').join(''),
            'mitsukeru-ranked-poses.sdf', 'chemical/x-mdl-sdfile');
        result.append(label, view, exportPose, receipt, contacts, interactions, geometric,
            node('p', 'Docking scores rank poses. Affinity is reported separately.', 'inspection-note'));
        if (data.method === 'ensemble') result.append(node('p', data.qualified_top_id ?
            (data.ranking_template ? 'Conformer ensemble · steric pass, then CNN pose order. Reference ligand residue-contact Jaccard is explanatory only and does not change this order. Known binding footprint; contact similarity and CNN are not binding probabilities. A steric pass does not validate binding.' : 'Conformer ensemble · one reference frame. No eligible independent template; CNN ranking is experimental. A steric pass does not validate binding.') :
            'No pose passed the ensemble steric screen. These poses are unqualified.', 'inspection-note'));
        showContacts();
        inspectContacts();
        previewSelected();
    }

    async function poll() {
        if (!activeId || activeId === terminalId || loading || signal.aborted) return;
        const id = activeId;
        loading = true;
        try {
            const job = await api('/api/jobs/' + id, undefined, signal);
            if (id === activeId && !signal.aborted) render(job);
        } catch (error) {
            if (error.name !== 'AbortError') status.textContent = error.message;
        } finally {
            loading = false;
        }
    }

    function sync() {
        const study = getStudy();
        const latest = study?.history.filter(event => event.kind === 'docking_submitted').at(-1);
        if (studyId !== (study?.id || null)) {
            activity('dock');
            studyId = study?.id || null;
            activeId = latest?.payload.job_id || null;
            terminalId = null;
            rendered = null;
            submissionError = null;
            cancel.hidden = true;
            cleared = false;
            status.removeAttribute('data-busy');
            cancelInspection();
            result.replaceChildren();
            status.textContent = '';
            candidateSignature = '';
            molecule.value = '';
        }
        const candidates = study?.candidates || [];
        const signature = JSON.stringify(candidates.map(c => [c.id, c.name]));
        if (candidateSignature !== signature) {
            const previous = molecule.value;
            const selected = getSelection();
            const onlySelected = selected.size === 1 ? [...selected][0] : '';
            molecule.replaceChildren(new Option('Choose an added molecule', ''), ...candidates.map(c => new Option(c.name, c.id)));
            molecule.value = candidates.some(c => c.id === previous) ? previous
                : candidates.length === 1 ? candidates[0].id : onlySelected;
            candidateSignature = signature;
        }
        molecule.disabled = !candidates.length;
        const supported = currentReference();
        methodWrap.hidden=!supported;
        const templateOption = method.querySelector('option[value="template"]');
        templateOption.disabled = !supported?.template || supported.template.pocket_id !== study?.context.pocket?.id;
        templateOption.hidden = templateOption.disabled;
        if (method.value === 'template' && templateOption.disabled) method.value = 'search';
        if(methodWrap.hidden)method.value='search';
        document.getElementById('dock-method-help').textContent = !supported ? '' : {
            search:'Start here. Sample flexible ligand poses within the chosen site.',
            ensemble:'Rescore poses within this receptor frame using the ensemble scoring method.',
            template:'Use the deposited ligand as a starting geometry when a match is available.',
        }[method.value];
        const current = getContext();
        const qualifiedPockets = eligiblePockets(supported);
        const qualified = qualifiedPockets.some(site => site.id === study?.context.pocket?.id);
        start.disabled = !canStart(study, supported);
        const choices = [...supportedReferences.values()].filter(r => r.target === current.target);
        receptor.replaceChildren(new Option('Choose a prepared receptor', ''),
            ...choices.map(r => new Option('PDB ' + r.structure_id + ' · ' + (r.variant ?? 'WT'), r.structure_id)));
        receptor.value = supported?.structure_id ?? '';
        receptor.disabled = setupBusy || !choices.length;

        if (supported?.fixed_search_box) {
            pocket.replaceChildren(new Option('Prepared binding site', ''));
        } else {
            pocket.replaceChildren(new Option('Choose a pocket', ''),
                ...qualifiedPockets.map(p => new Option('Pocket ' + p.id + ' · ' + Math.round(p.volume.value) + ' Å³', String(p.id))));
            pocket.value = qualified ? String(study?.context.pocket?.id ?? '') : '';
        }
        pocket.disabled = setupBusy || !supported || supported.fixed_search_box || !qualifiedPockets.length;
        if (setupBusy) site.textContent = 'Loading or saving the docking site…';
        else if (!referencesLoaded) site.textContent = referenceError ? 'Prepared sites could not load. Reopen Docking to retry.' : 'Loading prepared docking sites…';
        else if (!supported) site.textContent = choices.length ? 'Choose a prepared experimental receptor above.' : 'No prepared docking receptor is available for this target.';
        else if (supported.fixed_search_box) site.textContent = study?.context.pocket
            ? 'Clear the saved cavity in Structure & pockets to use the prepared site.'
            : current.structure_id + ' · prepared binding site';
        else if (study?.context.pocket && qualified) site.textContent = current.structure_id + ' · Pocket ' + study.context.pocket.id + ' saved';
        else site.textContent = qualifiedPockets.length ? 'Choose a search pocket above.' : 'No supported cavity is available for this receptor yet.';

        const events = (study?.history || []).filter(event => event.kind === 'docking_submitted').reverse();
        history.replaceChildren(new Option('Select a saved run', ''), ...events.map(event => {
            const input = event.payload.input;
            const name = input?.candidate?.name || 'Docking';
            return new Option(name + ' · ' + (input?.structure_id || '') + ' · ' +
                new Date(event.at * 1000).toLocaleString(), event.payload.job_id);
        }));
        history.value = activeId || '';
        const running = busy || Boolean(activeId && activeId !== terminalId);
        history.disabled = running || !events.length;
        clear.disabled = running || (!activeId && !molecule.value);
        if (!activeId && !submissionError) status.textContent = cleared
            ? 'Run view cleared. Saved records are in Docking history.'
            : !candidates.length ? 'Add a reference ligand or import your own molecule to begin.' : '';
    }

    async function changeSite(action) {
        if (setupBusy) return;
        setupBusy = true;
        sync();
        try { await action(); }
        catch (error) { reportError(error); }
        finally { setupBusy = false; if (!signal.aborted) sync(); }
    }
    receptor.onchange = () => {
        const value = receptor.value;
        if (value) changeSite(() => chooseReceptor(value));
        else sync();
    };
    pocket.onchange = () => {
        const value = Number(pocket.value);
        if (value) changeSite(() => choosePocket(value));
        else sync();
    };
    function resetView(id) {
        activeId = id;
        terminalId = rendered = submissionError = null;
        cleared = !id;
        cancel.hidden = true;
        status.removeAttribute('data-busy');
        cancelInspection();
        result.replaceChildren();
        sync();
    }
    clear.onclick = () => {
        molecule.value = '';
        method.value = 'search';
        resetView(null);
        clearPose().catch(reportError);
    };
    history.onchange = () => {
        if (!history.value) return;
        resetView(history.value);
        status.textContent = 'Opening saved docking result…';
        poll();
    };

    start.onclick = async () => {
        const study = getStudy();
        if (!canStart(study, currentReference())) return;
        busy = true;
        activity('dock','Docking','Submitting the receptor and molecule');
        submissionError = null;
        start.disabled = true;
        try {
            const job = await api('/api/studies/' + study.id + '/dock',
                {revision: study.revision, candidate_id: molecule.value, method: method.value}, signal);
            if (getStudy()?.id !== study.id || signal.aborted) return;
            activeId = job.id;
            rendered = null;
            cancelInspection();
            result.replaceChildren();
            render(job);
            await refreshStudy(study.id);
            await poll();
        } catch (error) {
            if (error.name !== 'AbortError') submissionError = error.message;
        } finally {
            busy = false;
            sync();
            if (submissionError) { activity('dock'); status.textContent = submissionError; }
        }
    };
    cancel.onclick = async () => {
        if (!activeId) return;
        try {
            await api('/api/jobs/' + activeId + '/cancel', {}, signal);
            await poll();
        } catch (error) {
            if (error.name !== 'AbortError') status.textContent = error.message;
        }
    };
    method.onchange = sync;
    molecule.onchange = () => { cleared = false; sync(); };
    function selectMolecule(id) {
        molecule.value = id;
        cleared = false;
        sync();
    }
    return {sync, poll, referenceFor, loadReferences, selectMolecule};
}



