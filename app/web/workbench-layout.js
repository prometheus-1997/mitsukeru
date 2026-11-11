export function workbench(){return `<div class="workbench-shell mk-workbench">
<aside class="workbench-sidebar">
<div class="workspace-label">Oncology workspace</div>
<button class="sidebar-new" id="new-study">New study <span>+</span>
</button>
<label for="study-open" class="side-heading">Saved studies</label>
<select id="study-open">
<option value="">Choose a study</option>
</select>
<div class="side-heading">Cancer targets</div>
<div id="target-list" class="target-list">
</div>
<div class="sidebar-bottom">A MetaStability product<a href="#docs/getting-started">Getting started ↗</a>
</div>
</aside>
<div class="workbench-main">
<div class="workbench-breadcrumb">
<span id="context-label">Target context</span>
<span id="save-state">
</span>
</div>
<div class="workbench-title">
<div>
<h1 id="target-title">Your oncology study</h1>
<p id="target-subtitle">
</p>
</div>
<div class="workbench-actions">
<button class="button button-small button-outline" id="save-study">Save study</button>
<button class="button button-small button-outline" id="export-study" disabled>Export study ↓</button>
</div>
</div>
<div class="study-controls">
<label class="mobile-target">Cancer target<select id="mobile-target">
</select>
</label>
<label>Study name<input id="study-name" placeholder="Name your study" maxlength="120">
</label>
<label>Target variant<select id="variant">
</select>
</label>
<label>Reference structure<select id="structure">
</select>
</label>
<label id="custom-variant-wrap" hidden>Canonical substitution<input id="custom-variant" placeholder="e.g. G12D" maxlength="80">
</label>
</div>
<p id="engine-recovery-status" class="inspection-note" role="status" aria-live="polite" hidden></p>
<p id="workspace-error" class="workspace-error" role="alert" hidden>
</p>
<div id="workbench-activity" class="workbench-activity" aria-label="Current calculations" hidden></div>
<div class="workbench-tabs" role="tablist" aria-label="Study views">
<button role="tab" aria-selected="true" data-tab="structure" aria-controls="structure-tab">1. Structure & pockets</button>
<button role="tab" aria-selected="false" data-tab="candidates" aria-controls="candidates-tab">2. Candidates <span id="candidate-count">
</span>
</button>
<button role="tab" aria-selected="false" data-tab="design" aria-controls="design-tab">3. Pocket design</button>
<button role="tab" aria-selected="false" data-tab="docking" aria-controls="docking-tab">4. Docking</button>
<button role="tab" aria-selected="false" data-tab="hit" aria-controls="hit-tab">5. HIT screening</button>
<button role="tab" aria-selected="false" data-tab="results" aria-controls="results-tab">6. Results</button>
</div>
<section id="structure-tab" class="view-panel">
<div class="structure-reference-bar">
 <p id="structure-coverage" role="status">Choose a reference structure.</p>
 <button id="full-length-reference" type="button" hidden>View full-length prediction</button>
 <button id="open-structure-design" type="button">Open pocket design</button>
 <button id="open-structure-docking" type="button">Go to docking →</button>
</div>
<div class="structure-toolbar">
<div class="representation-controls" aria-label="Structure representation">
<button data-style="cartoon" aria-pressed="true" title="Ribbon view of the protein backbone">Ribbon</button>
<button data-style="surface" aria-pressed="false">Surface</button>
<button data-style="chains" aria-pressed="false">Chains</button>
<button data-style="sticks" aria-pressed="false">Atom bonds</button>
<button data-style="hydropathy" aria-pressed="false">Residue chemistry</button>
<button data-style="electrostatics" aria-pressed="false">Electrostatics</button>
<button data-style="confidence" aria-pressed="false">Confidence</button>
</div>
<div>
<button id="fit-structure" title="Fit the whole loaded reference in view">Fit whole structure</button>
<button id="toggle-waters" aria-pressed="false" hidden>Show waters</button>
<button id="hide-docked-pose" hidden>Hide docked pose</button>
<button id="viewer-tools">Viewer tools</button>
<button id="save-image">Save image</button>
</div>
</div>
<div class="molecular-grid">
<div class="molecular-primary">
<div id="protein-viewer" class="protein-viewer">
<div id="protein-scene" class="protein-scene">
</div>
<div class="structure-loading" id="structure-loading">Loading the source coordinates…</div>
</div>
<div class="structure-caption">
<span id="structure-caption">
</span>
<span id="surface-legend">
</span>
</div>
<p class="viewer-guide">Ribbon shows the protein fold. Sticks show atom bonds. Water molecules are hidden by default. When a pocket is selected, rose markers show where its cavity was detected.</p>
<div id="observed-sequence" class="observed-sequence" aria-label="Observed structure residues">
</div>
<div class="measurement-bar">
<span id="measurement-text">Select residues to inspect them.</span>
<button id="measure-distance">Cα distance</button>
<button id="measure-angle">Cα angle</button>
<button id="clear-measurement">Clear</button>
</div>
<details class="source-details">
<summary>Structure source & interpretation</summary>
<div id="source-description">
</div>
<a id="download-structure">Download source structure ↓</a>
</details>
</div>
<aside class="structure-inspector">
<div class="inspector-tabs" role="tablist" aria-label="Structure inspection">
<button data-inspector="residues" aria-selected="true">Residues</button>
<button data-inspector="pockets" aria-selected="false">Pockets</button>
<button data-inspector="contacts" aria-selected="false">Contacts</button>
</div>
<div id="residues-inspector">
<label for="residue-search">Find a residue</label>
<input id="residue-search" placeholder="Chain, residue or number">
<div id="selected-residue" class="selected-residue">
<p>Click a residue in the structure, sequence or contact graph.</p>
</div>
<div id="residue-list" class="residue-list">
</div>
</div>
<div id="pockets-inspector" hidden>
<label for="pocket-select">Computed cavity</label>
<select id="pocket-select">
<option value="">Choose a pocket</option>
</select>
<p id="pocket-status">
</p>
<div id="pocket-metrics">
</div>
<button id="use-pocket" class="button button-small button-primary" disabled>Use this pocket</button>
<p class="inspection-note">Rose dots mark sampled centres inside the cavity. Depth estimates how far the cavity lies from bulk solvent.</p>
<div id="pocket-residues" class="pocket-residues">
</div>
</div>
<div id="contacts-inspector" hidden>
<div id="contact-layers">
</div>
<p class="inspection-note">Drag to rotate and select a node to inspect its residue. Typed edges are geometric contacts.</p>
<canvas id="contact-graph" aria-label="Interactive coordinate-derived residue contact graph" tabindex="0">
</canvas>
<div id="contact-summary">
</div>
<div id="contact-neighbours" class="contact-neighbours">
</div>
</div>
</aside>
</div>
</section>
<section id="candidates-tab" class="view-panel" hidden>
<div class="candidate-heading">
<h2>Your candidate molecules</h2>
<p>Add molecules from your library, or build them with the fragment tool below. Select any set to compare binding estimates, or choose a single molecule in Docking.</p>
</div>
<div class="candidate-import">
<label for="candidate-input">Molecule structures (SMILES)</label>
<p class="inspection-note" id="smiles-help">SMILES is a text code for a chemical structure. Paste one per line, or import a SMILES or CSV file. For named lines, separate the name and structure with a tab.</p>
<textarea id="candidate-input" rows="3" aria-describedby="smiles-help" placeholder="Paste molecular structures here">
</textarea>
<div class="candidate-import-actions">
<label>Source<input id="candidate-source" placeholder="Your library or reference" maxlength="300">
</label>
<label class="file-control">Import file<input id="candidate-file" type="file" accept=".smi,.tsv,.txt,.csv">
</label>
<button id="import-molecules" class="button button-small button-primary">Add molecules</button>
</div>
<div class="reference-library">
<label>Reference ligand <select id="reference-ligand"><option value="">Choose a deposited ligand</option></select></label>
<button id="import-reference" class="button button-small button-outline" type="button" disabled>Add reference ligand</button>
<p id="reference-ligand-source" class="inspection-note"></p>
</div>
</div>
<div class="candidate-selection">
<label>
<input type="checkbox" id="select-all"> Select all</label>
<span id="selection-count">0 selected</span>
<button id="open-candidate-hit" type="button" class="button button-small button-primary">Open HIT screening ↗</button>
<button id="open-candidate-design" type="button" class="button button-small button-outline">Pocket design</button>
<button id="open-candidate-docking" type="button" class="button button-small button-outline">Go to docking →</button>
</div>
<div id="candidate-list" class="candidate-list">
</div>
<p id="prediction-scope" class="inspection-note">
</p>
</section>
<section id="design-tab" class="view-panel" hidden>
<div class="candidate-heading"><h2>Pocket-guided design</h2><p>Generate new combinations from a scaffold and fragments. The engine places products in the saved cavity and reports geometry and residue contacts.</p></div>
<div class="study-next"><strong id="design-site">Save a pocket to generate in it.</strong><button type="button" id="design-pick-pocket" class="button button-small button-outline">Choose a pocket</button></div>
<details id="fragment-design" open>
<summary>Scaffold and fragment inputs</summary>
<form id="fragment-design-form">
<div class="design-presets">
<label>Scaffold preset<select id="design-scaffold"><option value="">Custom</option><option value="phenyl">Phenyl</option><option value="pyridyl">Pyridyl</option></select></label>
<label>Fragment set<select id="design-fragments"><option value="">Custom</option><option value="starter">Methyl and methoxy</option><option value="alkyl">Small alkyl groups</option><option value="oxygen">Oxygen-containing groups</option></select></label>
</div>
<p>Presets fill the fields below. Custom inputs need one [*:1] attachment on each molecule.</p>
<label>Scaffold <input name="scaffold" required spellcheck="false"></label>
<label>Fragments, one per line <textarea name="fragments" required spellcheck="false"></textarea></label>
<button class="button button-small button-primary" type="submit" disabled>Generate in pocket</button>
<button type="button" id="design-clear" class="button button-small button-outline">Clear design inputs</button>
</form>
<div id="fragment-design-output" aria-live="polite"></div>
</details>
</section>
<section id="hit-tab" class="view-panel" hidden>
<div class="candidate-heading"><h2>HIT screening</h2><p>Screen the selected library for the study target. A predicted hit is a candidate for follow-up testing. This runs inference from saved model weights. Docking and benchmark training are separate jobs.</p></div>
<div class="study-next"><strong id="hit-selected">0 selected</strong><button id="hit-select-candidates" type="button" class="button button-small button-outline">Choose candidates</button><button id="evaluate" class="button button-small button-primary" disabled>Run binding screen</button></div>
<p id="hit-endpoint" class="inspection-note"></p>
<section id="candidate-evidence-panel">
<button id="candidate-evidence" class="button button-small" disabled>Review selected candidate evidence</button>
<div id="candidate-evidence-results" aria-live="polite">
</div>
</section>
</section>
<section id="docking-tab" class="view-panel" hidden>
<section id="docking-panel">
<div class="candidate-heading"><h2>Pocket docking</h2><p>Choose one molecule and a prepared binding site. Run docking, then inspect the ranked poses and residue contacts. Flexible docking can take several minutes. While it runs, the activity bar shows the current stage and elapsed time.</p></div>
<div class="docking-setup">
<div><label>1. Prepared receptor<select id="dock-reference"><option value="">Choose a receptor</option></select></label>
<label>Search pocket<select id="dock-pocket"><option value="">Choose a pocket</option></select></label>
<p id="dock-site-summary" class="inspection-note"></p><button id="dock-pick-site" class="button button-small button-outline">Inspect receptor and pockets</button></div>
<div><label for="dock-molecule">2. Molecule</label><select id="dock-molecule"><option value="">Choose an added molecule</option></select>
<label>Import from reference library<select id="dock-library"><option value="">Choose a deposited ligand</option></select></label>
<button id="dock-import-reference" class="button button-small button-outline" type="button" disabled>Add to this study</button>
<button id="dock-add-molecule" class="button button-small button-outline">Import your own</button></div>
<div><label id="dock-method-wrap" hidden>3. Search method <select id="dock-method">
<option value="search">Pocket search</option>
<option value="ensemble">Conformer ensemble</option>
<option value="template">Related ligand template</option>
</select>
</label><p id="dock-method-help" class="inspection-note"></p><button id="dock-candidate" class="button button-small button-primary" disabled>Run docking</button> <button id="dock-cancel" hidden>Cancel docking</button></div>
</div>
<p id="docking-status" role="status"></p>
<div class="run-controls"><button id="dock-clear" class="button button-small button-outline" type="button">Clear run</button>
<label>Docking history<select id="dock-history"><option value="">Select a saved run</option></select></label></div>
<details class="docking-evidence"><summary>What has been tested</summary>
<p>Known-pocket evaluation: 5 of 6 valid first poses. Unknown-pocket evaluation: 1 of 12 first poses and 4 of 12 at any rank. These are different test sets. The receptor dropdown lists prepared inputs, and run history lists calculations in this study.</p><p><a href="#science/comparison">View the benchmark comparison ↗</a></p></details>
<div class="docking-output">
<div class="docking-visual"><div class="docking-view-heading"><h3>Receptor and predicted pose</h3><div><label>View<select id="dock-representation"><option value="cartoon">Ribbon</option><option value="surface">Molecular surface</option><option value="sticks">Atom bonds</option><option value="hydropathy">Residue chemistry</option></select></label><button id="dock-fit-view" type="button">Fit structure</button><button id="dock-protein-only" type="button">Hide pose</button></div></div>
<div id="docking-scene-slot"></div><p id="dock-view-caption" class="inspection-note">Select a prepared receptor to inspect the search site.</p></div>
<div id="docking-result"></div></div>
</section>
</section>
<section id="results-tab" class="view-panel" hidden>
<div class="results-heading">
<div>
<h2>Candidate comparison</h2>
<p id="results-context">Evaluate a candidate set to compare results.</p>
</div>
<div>
<button id="cancel-run" hidden>Cancel calculation</button>
<button id="download-results" hidden>Export comparison ↓</button>
<button id="clear-screen" class="button button-small button-outline" type="button" disabled>Clear result view</button>
</div>
</div>
<div class="run-controls"><label>Screening history<select id="screen-history"><option value="">Select a saved screen</option></select></label></div>
<p id="run-status" role="status">
</p>
<div id="results-empty" class="results-empty">
<h3>Begin with your molecules.</h3>
<p>Import a set in Candidates, select the molecules you want to evaluate, then run HIT screening.</p>
<button class="button button-small button-outline" id="go-candidates">Open candidates ↗</button>
</div>
<div id="results-content" hidden>
<p id="hit-summary" class="hit-summary"></p>
<label class="hit-filter"><input id="only-hits" type="checkbox"> Show predicted hits only</label>
<div class="comparison-scroll">
<table class="comparison-table">
<thead>
<tr>
<th>Molecule</th>
<th>Binding call</th>
<th>Calibrated probability</th>
<th><button id="sort-score">pKd estimate ↓</button></th>
<th>Decision</th>
</tr>
</thead>
<tbody id="comparison-body">
</tbody>
</table>
</div>
<label class="decision-notes">Decision rationale<input id="decision-notes" maxlength="2000" placeholder="Optional note for your next experiment">
</label>
<p class="inspection-note">Affinity estimates refer to biochemical Kd and use ligand/target features. They are not conditioned on the displayed pocket. Uncertainty is empirical under scaffold shift; a high probability is not evidence of cellular efficacy. Descriptors are not a complete ADMET profile.</p>
<div id="specificity-panel">
</div>
<details class="model-evidence">
<summary>Model evidence & coverage</summary>
<div id="affinity-evidence">
</div>
</details>
<a id="download-record" class="text-link">Download research record ↓</a>
</div>
</section>
</div>
</div>`;}




