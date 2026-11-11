import {api, node as n} from './api.js';

const ACTIVE = new Set(['queued','preparing','running','validating','cancelling']);

export function initVariantPanel() {
    const form = document.getElementById('variant-form');
    if (!form) return;
    const status = document.getElementById('variant-status');
    const box = document.getElementById('variant-results');
    const submit = form.querySelector('[type=submit]');
    const clear = document.getElementById('variant-clear');
    const cancel = document.getElementById('variant-cancel');
    const time = document.getElementById('variant-time');
    let busy = false;
    let jobId = null;
    let started = 0;
    let timer;
    function setBusy(value) {
        busy = value;
        submit.disabled = clear.disabled = value;
        cancel.hidden = !value;
        status.toggleAttribute('data-busy', value);
        if (!value) clearInterval(timer);
    }
    form.onsubmit = async event => {
        event.preventDefault();
        if (busy) return;
        setBusy(true);
        box.replaceChildren();
        started = Date.now();
        status.textContent = 'Submitting PTEN substitutions…';
        timer = setInterval(() => {
            if (!form.isConnected) { clearInterval(timer); return; }
            time.textContent = Math.floor((Date.now()-started)/1000) + ' s elapsed';
        }, 1000);
        try {
            const mutants = document.getElementById('variant-input').value.split(/[\s,;]+/).filter(Boolean);
            let job = await api('/api/variants/evaluate', {target:'PTEN',mutants});
            jobId = job.id;
            while (ACTIVE.has(job.status)) {
                if (!form.isConnected) return;
                status.textContent = job.status === 'queued' ? 'Waiting for compute…' :
                    job.status === 'cancelling' ? 'Cancelling assessment…' : 'Scoring substitutions with the saved activity model…';
                await new Promise(resolve => setTimeout(resolve, 700));
                job = await api('/api/jobs/' + jobId);
            }
            if (!form.isConnected) return;
            if (job.status !== 'complete' || !job.receipt || job.integrity_error) {
                throw Error(job.integrity_error || job.error || (job.status === 'cancelled' ? 'Assessment cancelled.' : 'Assessment stopped. Check the input and try again.'));
            }
            const result = job.receipt.result.result;
            const seconds = job.receipt.resource_usage?.wall_seconds;
            time.textContent = Number.isFinite(seconds) ? seconds.toFixed(2) + ' s compute' : '';
            status.textContent = 'Assessment completed · ' + result.endpoint;
            const table = n('table', undefined, 'comparison-table');
            const head = n('tr');
            for (const text of ['Variant','Estimated activity-loss probability','Model call','Training overlap']) head.append(n('th',text));
            table.append(head);
            for (const prediction of result.predictions) {
                const row = n('tr');
                for (const text of [
                    prediction.mutant,
                    prediction.reduced_activity_probability == null ? 'Withheld' : (100*prediction.reduced_activity_probability).toFixed(1)+'%',
                    prediction.predicted_reduced_activity == null ? 'Withheld' : prediction.predicted_reduced_activity ? 'Predicted reduced activity' : 'Predicted retained activity',
                    prediction.training_variant ? 'Training variant' : prediction.position_seen_in_fit ? 'Position seen in training' : 'Unseen training position',
                ]) row.append(n('td',text));
                if (/^[A-Z](124|130)[A-Z]$/.test(prediction.mutant) && prediction.predicted_reduced_activity === false) {
                    const note=n('small','Review catalytic-site substitution. This model call conflicts with published functional evidence.');
                    row.children[2].append(note);
                }
                table.append(row);
            }
            box.append(table, n('p','Decision cutoff ' + (100*result.decision_threshold).toFixed(2) +
                '%. This assay model estimates PTEN lipid-phosphatase activity. Training overlap is reported for every substitution.'));
            const record = n('a','Download assessment and sources');
            record.href='/api/jobs/'+jobId+'/receipt';
            record.download='mitsukeru-PTEN-assessment.json';
            box.append(record);
        } catch (error) {
            if (form.isConnected) { status.textContent=error.message; time.textContent=''; }
        } finally {
            setBusy(false);
        }
    };
    cancel.onclick = async () => {
        if (!jobId || !busy) return;
        cancel.disabled=true;
        try { await api('/api/jobs/'+jobId+'/cancel',{}); }
        catch (error) { status.textContent=error.message; }
        finally { cancel.disabled=false; }
    };
    clear.onclick = () => {
        form.reset();
        box.replaceChildren();
        status.textContent='';
        time.textContent='';
        jobId=null;
    };
    api('/api/benchmarks/variants').then(report => {
        const evidence=document.getElementById('variant-evidence');
        if (!evidence) return;
        const fresh=report.fresh_internal_holdout;
        if (fresh) evidence.append(n('p','Internal residue holdout · '+fresh.n+' measured variants at '+fresh.positions+
            ' positions · '+(100*fresh.balanced_accuracy).toFixed(1)+'% balanced accuracy · 95% residue-bootstrap interval '+
            fresh.BA_residue_bootstrap95.map(x=>(100*x).toFixed(1)+'%').join('–')+'.'));
        evidence.append(n('p','The model can make errors. In the current software check, C124S was predicted to retain activity although its source assay score indicated reduced activity. Independent activity validation remains open.'));
        const record=n('a','Download variant benchmark');
        record.href='/api/benchmarks/variants';
        record.download='mitsukeru-variant-benchmark.json';
        evidence.append(record);
    }).catch(() => {});
}
