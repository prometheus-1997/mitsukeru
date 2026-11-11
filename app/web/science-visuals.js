import {families, familyName} from './architecture.js';
import {scienceData} from './science-data.js';

const engines = [
    ['Context','Define the biological state','Tie the chosen protein and variant to one coordinate source and carry that context through the study.','#workbench'],
    ['Design','Build molecules inside a saved pocket','Assemble a marked scaffold and fragments, place the products in 3D and inspect their contacts and clashes.','#workbench/design'],
    ['Physics','Trace each predicted pose','Use the receptor and pocket to define a search, then inspect the ranked coordinates, residue contacts and geometry.','#workbench/docking'],
    ['Learn','Estimate the chosen assay endpoint','Use the available binding, affinity or functional model and review its domain and uncertainty.','#workbench/hit'],
];
const capabilities = [
    ['Structure','Inspect the complete reference','Choose a full-length prediction for sequence context and a prepared experimental receptor for docking.','#workbench'],
    ['Design','Explore fragment combinations','Generate products in a saved cavity, inspect geometry and transfer selected candidates into the study.','#workbench/design'],
    ['Docking','Search and inspect ligand poses','Choose a receptor, search pocket and molecule. The engine performs the chosen sampling, refinement and ranking calculation.','#workbench/docking'],
    ['HIT screening','Prioritise a molecule library','Screen selected candidates and review binding calls, supported affinities and withheld estimates.','#workbench/hit'],
];

function coreVisual(index) {
    const graphics = [
        '<div class="science-source-control"><button type="button" data-source-view="full" aria-pressed="true">Full-length prediction</button><button type="button" data-source-view="construct" aria-pressed="false">Experimental construct</button></div>' +
        '<div data-source-diagram="full">'+scienceData.full+'</div><div data-source-diagram="construct" hidden>'+scienceData.construct+'</div>' +
        '<div class="science-readout"><strong data-source-count>1,210 coordinate residues</strong><span>EGFR · projected Cα trace from the source file</span></div>' +
        '<p>Protein identity, variant and source are recorded with the study. Choose the experimental construct when preparing this docking site.</p>',
        '<div class="chemistry-equation"><span>Phenyl scaffold</span><b>+</b><span>Methoxy fragment</span><b>→</b><span>New C–O bond</span></div>'+
        '<div class="science-molecule">'+scienceData.molecule+'</div><div class="science-readout"><strong>Assemble → place → inspect</strong><span>Anisole illustrates one valid attachment product</span></div>'+
        '<p>The design job generates conformers, tests pocket fit and records residue contacts. You choose which products enter the study.</p>',
        '<div class="science-pose">'+scienceData.physics+'</div><div class="science-source-control"><button type="button" data-contact-toggle aria-pressed="true">Distance contacts</button><a href="#workbench/docking">Inspect a docking run ↗</a></div>'+
        '<div class="science-readout"><strong>Predicted Erlotinib in EGFR 2ITY</strong><span>'+scienceData.contact_labels.join(' · ')+'</span></div>'+
        '<p>Actual pocket and predicted ligand coordinates, projected in 2D. Dashed lines show atom-distance contacts. The viewer provides the interactive three-dimensional structure.</p>',
        scienceData.topology+'<div class="science-readout"><strong>744,449 fitted parameters</strong><span>Grouped nodes show the saved 2,100 → 320 → 224 → 1 layers</span></div>'+
        '<div class="parameter-bars"><span style="--share:90.3%">672,320 · first hidden layer</span><span style="--share:9.66%">71,904 · second hidden layer</span><span style="--share:.04%">225 · output</span></div>'+
        '<p>The neural branch estimates pKd. Separate kernels, binding classifiers and activity models serve their own assay endpoints.</p>',
    ];
    return '<div class="science-diagram science-instrument">'+graphics[index]+'</div>';
}

function capabilityVisual(index) {
    const inputs = ['Canonical sequence + source coordinates','A saved pocket + chemical constraints','A prepared receptor + one molecule','Selected compounds + an assay model'];
    const names = [
        ['Inspect residues','Map cavities','Measure contacts'],
        ['Generate bonds','Place conformers','Review geometry'],
        ['Sample poses','Refine coordinates','Rank and inspect'],
        ['Compute features','Estimate the endpoint','Review uncertainty'],
    ];
    const details = [
        ['Full-length prediction or observed experimental construct','Volumes, chemistry and solvent-path depth','Source residue identities and distances'],
        ['Marked scaffold and fragment attachment','Three-dimensional pocket placement','Clash flags, contacts and chemical profiles'],
        ['Pocket search or a related-ligand prior','Native energy minimization','Ranked SDF poses and an archived calculation'],
        ['Saved model weights are reused','Binding, affinity or functional activity','Unsupported probabilities remain withheld'],
    ];
    return '<div class="capability-route capability-process"><h3>'+inputs[index]+'</h3><ol>'+
        names[index].map((name,i)=>'<li><span>'+name+'</span><small>'+details[index][i]+'</small></li>').join('')+
        '</ol><p>'+[
            'Choose an experimental construct for a qualified docking site.',
            'Products are available for separate screening and docking.',
            'Results show compute time, contacts and any overlap flags.',
            'Training and benchmark jobs run separately from this screen.',
        ][index]+'</p></div>';
}

function variantPanel() {
    return '<details class="variant-assessment"><summary>PTEN mutation activity analysis</summary>'+
        '<h2>How a substitution affects PTEN activity</h2><p>PTEN is a tumour-suppressor protein involved in PI3K–AKT regulation. This separate model estimates reduced lipid-phosphatase activity for a single amino-acid substitution.</p>'+
        '<p>The ten-target molecule panel and this mutation assay have different inputs. Use this form for PTEN substitutions such as R130Q.</p>'+
        '<form id="variant-form"><label for="variant-input">PTEN substitutions, one per line</label><textarea id="variant-input" rows="3" placeholder="R130Q" required></textarea>'+
        '<div class="variant-actions"><button class="button button-primary" type="submit">Assess variants</button><button id="variant-clear" class="button button-outline" type="button">Clear assessment</button><button id="variant-cancel" class="button button-outline" type="button" hidden>Cancel assessment</button></div></form>'+
        '<p id="variant-status" role="status"></p><p id="variant-time" class="inspection-note"></p><div id="variant-results"></div>'+
        '<details><summary>Model evidence and known errors</summary><div id="variant-evidence"></div></details></details>';
}

export function scienceContent(view, selectedEngine) {
    const isEngines=view==='engines';
    const entries=isEngines?engines:capabilities;
    const initial=isEngines?Math.max(0,families.findIndex(f=>f.id===selectedEngine)):0;
    const tabs=entries.map(([name],i)=>
        '<button type="button" id="science-step-'+i+'" data-science-step="'+i+'" role="tab" aria-controls="science-panel-'+i+'" aria-selected="'+(i===initial)+'" tabindex="'+(i===initial?0:-1)+'">'+
        (isEngines?familyName(families[i]):name)+'</button>').join('');
    const panels=entries.map(([name,title,description,route],i)=>
        '<div class="science-feature" id="science-panel-'+i+'" role="tabpanel" aria-labelledby="science-step-'+i+'" '+(i===initial?'':'hidden')+'>'+
        (isEngines?coreVisual(i):capabilityVisual(i))+
        '<article><h3>'+title+'</h3><p>'+description+'</p><a class="button button-primary" href="'+route+'">Open '+name.toLowerCase()+' ↗</a></article></div>').join('');
    return '<section class="science-explore" data-science-explore="'+view+'"><div class="mk2-section-head"><h2>'+
        (isEngines?'Four research cores':'From structure to shortlist')+'</h2><p>'+
        (isEngines?'How the Onco Engine carries a defined target through a study.':'Choose a workflow and inspect what goes into the calculation and what it returns.')+
        '</p></div><div class="science-step-tabs" role="tablist" aria-label="'+(isEngines?'Onco Engine cores':'Study workflow')+'">'+
        tabs+'</div>'+panels+'</section>'+(isEngines?'':variantPanel());
}

export function initScienceVisuals() {
    const section=document.querySelector('[data-science-explore]');
    if(!section)return;
    const tabs=[...section.querySelectorAll('[data-science-step]')];
    function select(index) {
        tabs.forEach((tab,i)=>{
            tab.setAttribute('aria-selected',String(i===index));
            tab.tabIndex=i===index?0:-1;
            document.getElementById(tab.getAttribute('aria-controls')).hidden=i!==index;
        });
        if(section.dataset.scienceExplore==='engines')history.replaceState(null,'','#science/engines/'+families[index].id);
    }
    for(const button of section.querySelectorAll('[data-source-view]'))button.onclick=()=>{
        const view=button.dataset.sourceView;
        for(const control of section.querySelectorAll('[data-source-view]'))control.setAttribute('aria-pressed',String(control===button));
        for(const diagram of section.querySelectorAll('[data-source-diagram]'))diagram.hidden=diagram.dataset.sourceDiagram!==view;
        section.querySelector('[data-source-count]').textContent=view==='full'?'1,210 coordinate residues':'300 observed coordinate residues';
    };
    const toggle=section.querySelector('[data-contact-toggle]');
    if(toggle)toggle.onclick=()=>{
        const visible=toggle.getAttribute('aria-pressed')!=='true';
        toggle.setAttribute('aria-pressed',String(visible));
        section.querySelector('.science-contact-lines').style.display=visible?'':'none';
    };
    tabs.forEach((tab,i)=>{
        tab.onclick=()=>select(i);
        tab.onkeydown=event=>{
            const options={ArrowRight:(i+1)%tabs.length,ArrowLeft:(i+tabs.length-1)%tabs.length,Home:0,End:tabs.length-1};
            if(!(event.key in options))return;
            event.preventDefault();
            tabs[options[event.key]].focus();
            select(options[event.key]);
        };
    });
}
