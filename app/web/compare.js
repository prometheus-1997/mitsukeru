import {matchedDocking} from './benchmark-data.js';

const evidence = {
    known: {
        title:'Known-pocket docking',
        description:'Six retrospective cross-docking cases shared by both methods. Recovery requires receptor-frame RMSD ≤2 Å and passing the independent physical checks.',
        rows:[['Mitsukeru geometry gate',5,6],['Vina 1.2.7 · exhaustiveness 8',4,6]],
        label:'Valid first poses',
        detail:'Different search budgets and receptor pools were used. The case matrix below keeps each result visible.',
    },
    unknown: {
        title:'Unknown-pocket evaluation',
        description:'Twelve cases where the target pocket was withheld. First-pose selection and the presence of a valid pose anywhere in the output measure different stages.',
        rows:[['Valid first pose',1,12],['Valid pose at any rank',4,12]],
        label:'Cases recovered',
        detail:'This is the locked DockGen cohort. Reliable unknown-pocket transfer remains open.',
    },
    mapk: {
        title:'MAPK1 functional screening',
        description:'A new scaffold split of LIT-PCBA assay AID 995. The model was chosen on development average precision before scoring 11,464 held-out molecules.',
        rows:[['Trained fingerprint classifier',8,115],['Nearest-active similarity',6,115]],
        label:'Actives in the first 115 compounds',
        detail:'Test contained 68 measured actives. Classifier AUROC 0.683, AP 0.0263 and enrichment 11.73×. The top 115 also contained 107 inactives. Research model outside the released target panel.',
    },
    erlotinib: {
        title:'One EGFR transfer diagnostic',
        description:'Erlotinib docked into EGFR 2ITY pocket 1, evaluated against the independently deposited 1M17 ligand in the receptor frame.',
        rows:[['Pocket search',9.3336,12],['Related-ligand scaffold prior',1.2430,12]],
        label:'First-pose heavy-atom RMSD / Å · lower is closer',
        units:' Å',
        detail:'Compute took 41.0 s and 6.3 s respectively. The prior uses the Gefitinib scaffold. One retrospective known-pocket case does not establish broad docking transfer.',
    },
};

export function comparisonTable() {
    return '<section class="mk2-comparison"><div class="mk2-section-head"><h2>Capabilities and measured evidence</h2>'+
        '<p>Choose a test to see its inputs, comparator and result.</p></div>'+
        '<label class="comparison-picker">Evidence<select id="comparison-cohort">'+
        '<option value="known">Known-pocket docking · six cases</option><option value="unknown">Unknown-pocket search · twelve cases</option>'+
        '<option value="mapk">New MAPK1 scaffold holdout</option><option value="erlotinib">New EGFR related-ligand diagnostic</option></select></label>'+
        '<div id="comparison-evidence" aria-live="polite"></div>'+
        '<details class="version-changes"><summary>What changed from V1 to V2</summary><ul>'+
        '<li>Ten oncology target families with 23 coordinate sources, full-length predictions and source-specific coverage.</li>'+
        '<li>Saved studies with receptor, variant, pocket, molecules, calculation history and downloadable records.</li>'+
        '<li>Pocket-guided fragment assembly, geometry inspection and transfer into docking or screening.</li>'+
        '<li>Native pose search, local refinement, residue contacts and related-ligand sampling.</li>'+
        '<li>A 744,449-parameter affinity circuit and separate binding, variant-activity and functional models.</li>'+
        '</ul><p>The initial V1 problems were reported by the user. A controlled numeric V1-versus-V2 accuracy experiment has not been replayed.</p></details>'+
        '<p class="comparison-actions"><a class="button button-primary" href="#workbench/docking">Open docking ↗</a><a class="button button-outline" href="#workbench/hit">Open HIT screening ↗</a></p></section>';
}
export const compare=comparisonTable;

export function initCompare() {
    const select=document.getElementById('comparison-cohort');
    if(!select)return;
    const panel=document.getElementById('comparison-evidence');
    function render(){
        const key=select.value, data=evidence[key];
        const largest=Math.max(...data.rows.map(row=>row[1]))*1.15;
        const bars=data.rows.map(([label,value,denominator],index)=>{
            const display=data.units?value.toFixed(2)+data.units:value+' / '+denominator;
            return '<div class="evidence-bar-row"><span>'+label+'</span><div class="evidence-bar"><i style="width:'+
                Math.max(1,100*value/largest)+'%;background:'+(index?'#9ab6c8':'#226b91')+'"></i></div><strong>'+display+'</strong></div>';
        }).join('');
        let cases='';
        if(key==='known'){
            cases='<div class="docking-case-matrix"><div><strong>Case</strong><strong>Vina E8</strong><strong>Mitsukeru</strong></div>'+
                matchedDocking.cases.map(row=>'<div><span>'+row.case.toUpperCase()+'</span>'+
                    ['legacy_vina_e8','primary_geometry_gate'].map(method=>'<span data-passed="'+row.methods[method].success+'">'+
                        (row.methods[method].success?'Recovered':'Missed')+'</span>').join('')+'</div>').join('')+'</div>';
        }
        panel.innerHTML='<h3>'+data.title+'</h3><p>'+data.description+'</p><div class="evidence-bar-chart" role="img" aria-label="'+
            data.label+'">'+bars+'</div><p class="evidence-axis">'+data.label+'</p>'+cases+
            '<p class="comparison-detail">'+data.detail+'</p>';
    }
    select.onchange=render;
    render();
}
