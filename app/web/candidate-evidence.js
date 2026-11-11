import {api, node} from './api.js';

export function candidateEvidence({getStudy, getSelection, signal, activity=()=>{}}) {
    const button = document.getElementById('candidate-evidence');
    const results = document.getElementById('candidate-evidence-results');
    const functionalButton = node('button', 'Score functional antagonism', 'button button-small button-outline');
    functionalButton.type = 'button';
    functionalButton.hidden = true;
    button.insertAdjacentElement('afterend', functionalButton);
    let context = null;
    let inFlight = false;
    function current() {
        const study = getStudy();
        if (!study || getSelection().size !== 1) return null;
        const candidate = study.candidates.find(row => getSelection().has(row.id));
        if (!candidate) return null;
        return {candidate, studyId: study.id, target: study.context.target, variant: study.context.variant,
            key: [study.id, study.revision, candidate.id].join(':')};
    }
    function currentBatch() {
        const study = getStudy();
        if (!study || !getSelection().size) return null;
        const candidates = study.candidates.filter(row => getSelection().has(row.id));
        if (candidates.length !== getSelection().size) return null;
        return {candidates, studyId: study.id, revision: study.revision, target: study.context.target,
            variant: study.context.variant, key: [study.id, study.revision, study.context.target, study.context.variant, ...candidates.map(c => c.id).sort()].join(':')};
    }
    function sync() {
        const selected = current();
        const batch = currentBatch();
        if (batch?.key !== context) {
            results.replaceChildren();
            context = batch?.key;
        }
        button.disabled = !selected || inFlight;
        functionalButton.hidden = batch?.target !== 'ESR1' || batch?.variant !== 'WT';
        functionalButton.disabled = !batch || inFlight;
    }
    functionalButton.onclick = async () => {
        const selected = currentBatch();
        if (!selected || selected.target !== 'ESR1' || selected.variant !== 'WT' || inFlight) return;
        inFlight = true; activity('functional','ESR1 functional screen','Submitting candidates'); results.setAttribute("aria-busy", "true"); sync();
        results.replaceChildren(node('p', 'Scoring experimental ESR1 functional antagonism…'));
        try {
            const study = getStudy();
            let job = await api('/api/studies/' + selected.studyId + '/esr1-functional',
                {revision: study.revision, candidate_ids: selected.candidates.map(c => c.id)}, signal);
            while (['queued','preparing','running','validating','cancelling'].includes(job.status)) {
                activity('functional','ESR1 functional screen',job.stage||job.status,job);
                await new Promise((resolve, reject) => {
                    const timer = setTimeout(resolve, 500);
                    signal.addEventListener('abort', () => { clearTimeout(timer); reject(new DOMException('Aborted','AbortError')); }, {once:true});
                });
                job = await api('/api/jobs/' + job.id, undefined, signal);
            }
            if (signal.aborted || currentBatch()?.key !== selected.key) return;
            if (job.status !== 'complete' || !job.receipt) throw Error(job.error || 'Research score did not complete.');
            const value = job.receipt.result.result;
            if (value.candidates.length !== selected.candidates.length) throw Error('Candidates missing from verified result.');
            const receipt = node('a', 'Download calculation record');
            receipt.href = '/api/jobs/' + job.id + '/receipt'; receipt.download = 'mitsukeru-esr1-functional-record.json';
            const list = node('dl', undefined, 'residue-facts');
            for (const item of [...value.candidates].sort((a,b) => b.score-a.score))
                list.append(node('dt', item.name), node('dd', item.score.toFixed(3)));
            results.replaceChildren(node('h4', 'Relative research scores'), list,
                node('p', 'ESR1 antagonist functional assay · PubChem AID 743080. Applicability domain and decision threshold are not validated.', 'inspection-note'), receipt);
        } catch (error) {
            if (error.name !== 'AbortError' && currentBatch()?.key === selected.key) results.replaceChildren(node('p', error.message));
        } finally { activity("functional"); inFlight = false; results.removeAttribute("aria-busy"); sync(); }
    };
    button.onclick = async () => {
        const selected = current();
        if (!selected || inFlight) return;
        inFlight = true; results.setAttribute("aria-busy", "true");
        button.disabled = true;
        results.replaceChildren(node('p', 'Checking candidate evidence…'));
        try {
            const data = await api('/api/candidates/evidence', {
                smiles: selected.candidate.smiles, target: selected.target, variant: selected.variant,
                study_id: selected.studyId, candidate_id: selected.candidate.id
            }, signal);
            if (signal.aborted || current()?.key !== selected.key) return;
            results.replaceChildren(node('h4', selected.candidate.name));
            const linked = data.study_evidence || {};
            for(const [key,label] of [['affinity','Biochemical affinity'],['binding','Binding assessment'],['docking','Docking and contacts']]){
                const item=linked[key];
                if(!item)continue;
                const receipt=node('a',label+' calculation record');
                receipt.href='/api/jobs/'+item.job_id+'/receipt';
                receipt.download='mitsukeru-'+key+'.json';
                let summary;
                if(key==='docking')summary=item.pose_count+' poses · '+(item.score_label || 'refined score')+' '+item.top_pose_score.toFixed(2)+
                    ' · '+item.directional_contact_count+' directional contacts on top pose'+
                    (item.contact_tanimoto != null ? ' · reference footprint Jaccard '+item.contact_tanimoto.toFixed(2) : '')+
                    (item.method==='ensemble' ? (item.qualified_top_id ? ' · experimental pose ranking' : ' · no pose passed the steric screen') : '');
                else if(key==='affinity'&&typeof item.observation.pKd==='number')summary='Estimated pKd '+item.observation.pKd.toFixed(2);
                else if(key==='binding'&&typeof item.observation.predicted_binding_hit==='boolean')
                    summary=item.observation.predicted_binding_hit?'Predicted biochemical binder':'Predicted below the binding criterion';
                else summary=item.observation.status;
                const row=node('p',summary+' · ');
                row.append(receipt);results.append(row);
            }
            const endpoints = node('dl', undefined, 'residue-facts');
            for (const row of data.admet.predictions) {
                endpoints.append(node('dt', row.endpoint),
                    node('dd', row.prediction === null ? row.status :
                        row.prediction ? (row.external_sensitivity ? row.status : 'Predicted positive') : 'Predicted negative'));
            }
            if (data.admet.predictions.length) results.append(node('h4', 'ADMET screening'), endpoints);
            results.append(node('p', data.admet.scope, 'inspection-note'));
            const inhibition=data.matched_inhibition;
            if(inhibition){
                const values=node('dl',undefined,'residue-facts');
                for(const [target,value] of Object.entries(inhibition.measurements))
                    values.append(node('dt',target),node('dd',value.toFixed(1)+'% inhibition'));
                const source=node('a','PKIS2 assay source');
                source.href=inhibition.reference;
                results.append(node('h4','Measured inhibition · '+inhibition.assay),values,source);
            }
            const lincs = data.matched_lincs;
            if (lincs) {
                const values = node('dl', undefined, 'residue-facts');
                for (const [target, value] of Object.entries(lincs.measurements))
                    values.append(node('dt', target), node('dd', value.toFixed(1) + '% control'));
                const source = node('a', 'LINCS/UNC assay source');
                source.href = lincs.reference;
                results.append(node('h4', 'Measured assay response · ' + lincs.assay), values, source);
            }
            const panel = data.selectivity;
            if (panel.comparisons.length) {
                const list = node('dl', undefined, 'residue-facts');
                for (const row of panel.comparisons) {
                    const fold = row.fold_preference_for_selected_target;
                    list.append(node('dt', row.target), node('dd', fold === null ?
                        'Indeterminate from assay bounds' : row.fold_relation + ' ' + fold.toPrecision(3) + '× preference for ' + panel.target));
                }
                const paper = node('a', 'Davis assay source');
                paper.href = panel.reference;
                results.append(node('h4', 'Measured selectivity'), list, paper);
            } else {
                results.append(node('p', 'No exact compound and target match in the measured selectivity panel.', 'inspection-note'));
            }
        } catch (error) {
            if (error.name !== 'AbortError' && current()?.key === selected.key) {
                results.replaceChildren(node('p', error.message));
            }
        } finally {
            inFlight = false; results.removeAttribute("aria-busy");
            sync();
        }
    };
    return {sync};
}









