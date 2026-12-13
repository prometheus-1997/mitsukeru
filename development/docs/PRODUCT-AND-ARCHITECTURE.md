# Mitsukeru: product and architecture handoff

> Historical Mitsukeru V2 proof-of-concept record. The next build is Metastability Onco; see the root METHODOLOGY.md and CURRENT-GAPS.md.

**Purpose.** Mitsukeru is an oncology discovery research prototype available on the web and as a Windows package for examining explicit target contexts, structures and candidate molecules. It helps researchers inspect evidence and decide what to investigate next. It is not a clinical decision system, an experimental assay, or a guarantee that a computationally ranked molecule is active, selective, safe or synthesizable.

**Reading this handoff.** This document describes the product, scientific contracts and architecture. The companion `DEVELOPMENT-AND-VALIDATION.md` contains the detailed experiments, metrics, failure history, unresolved work and migration instructions. Results are reported at the endpoint and scope actually measured. A passing software test demonstrates behavior on the tested cases; it does not make an entire scientific phase fully validated.

## 1. Product workflow and boundaries

A researcher chooses one of ten oncology target families, selects a reference structure and variant context, examines residues and pocket geometry, imports molecules, evaluates supported predictions and records decisions. A study revision binds its target, reference, variant, pocket and molecule identities. The workbench keeps prediction, docking, measured assay evidence and user decisions distinct and offers calculation records and study exports. A selected mutation is validated against the canonical sequence; it is a study annotation and does not rebuild or mutate the displayed three-dimensional coordinates.

The ten structural families are EGFR, ERBB2, BRAF, ALK, MET, KIT, PIK3CA, AKT1, KRAS and ESR1. A separate PTEN activity model assesses an assay-specific functional endpoint. The existence of a structure does not mean every target state has a supported affinity model, binding model, prepared receptor or qualified docking protocol. Unsupported contexts must abstain, not silently use a nearby model or a different biological state.

The principal user activities are:

1. Choose a target and inspect source identity, modeled or experimental status, construct, chain and residues.
2. Inspect molecular surfaces, distances, angles, contacts, computed cavities, approximate solvent-path depth and prepared-reference electrostatic potential. Save a pocket where applicable.
3. Import candidates as SMILES, name-tab-SMILES or a headed CSV. Chemical canonicalization and sanitization reject invalid batches before study mutation; candidate IDs and revisions prevent cross-study and stale actions.
4. Evaluate supported biochemical binding or affinity estimates, with endpoint units, uncertainty and domain restrictions. Review exact matched measured evidence separately.
5. On a supported receptor state, dock a selected molecule, inspect ranked poses and contacts and export the source-bound result. Assemble fragment designs at explicitly marked attachment sites when useful.
6. For ESR1 WT, optionally run the experimental functional-antagonism ranking action over selected candidates. Its relative score is not a binding Kd, calibrated clinical probability or binary HIT decision; its applicability domain and decision threshold remain unvalidated.
7. Record review decisions and export a research record. A shortlist is a human research decision, not a measured label.

The approved public visual identity and landing presentation are preserved while the interactive workbench evolves. The local browser renders, displays interpretation and manages studies; the connected machine performs native computations. Machine budgets and engineering diagnostics belong in technical records rather than ordinary scientific choice controls.

## Capability answers: HIT, design, terrain and docking

**Does HIT screening work?** The system runs supported biochemical binding/affinity assessments and an experimental ESR1 functional-antagonism ranking action, with separate assay-specific outputs. A retrospective ESR1 test of 482 compounds (16 actives) found four actives in the top 25, EF5% 4.82, with wide uncertainty. This is evidence that a measured HIT-enrichment benchmark was run, not proof that a newly suggested compound is a hit. Production ESR1 affinity is unavailable, the functional ranking's decision threshold/domain are unvalidated, and prospective EGFR laboratory results are pending. A model-estimated hit and an experimentally confirmed hit remain different states.

**Does de novo design work?** The implemented baseline is constrained molecular enumeration from a researcher-supplied scaffold and fragments with exactly one marked `[*:1]` attachment each. It validates valence, deduplicates, and displays chemical descriptors and alerts. A direct packaged-runtime check joined a marked phenyl scaffold with methoxy and ethyl fragments, returning anisole and ethylbenzene and removing a duplicate. This is constructive design from supplied pieces; it is not a trained generative model, evidence that a product is novel, a synthesis route, or laboratory synthesis. An additional pocket-aware research action enumerates those same products, creates finite 3D conformers and rigidly places and filters them against the selected source-bound fpocket geometry. It runs as a queued, cancellable study job with progress and archived inputs. In a real worker control, 200 fragment inputs deduplicated to 30 products, all 30 were processed and imported, and a separate cancellation published no receipt. It is geometry-conditioned screening, not a learned pocket generator, binding-affinity ranker, full flexible docking or synthesis. In a retrospective engineering control 72/72 small candidate–pocket pairs met its defined geometric filter, not a measured HIT or PoseBusters success rate. The existing 2D path remains available without a pocket.

**Does terrain mapping work?** Yes, as a source-bound geometric and modeled-field workflow: 23 references have computed pocket maps and prepared APBS fields; 998 of 1,091 solvent-path depths resolve under the recorded grid and probe assumptions. A pocket is a cavity proposal, not a binding affinity. Predicted references and partial experimental constructs are explicitly distinguished; selecting a mutation does not alter their coordinates.

**Does docking and interaction profiling work end to end?** On the Windows local package, a real source-bound gefitinib study completed candidate evaluation, native docking with 40 poses, interaction profiling and receipt validation; PTEN R130Q also completed as a separate activity job. The pose pipeline profiles heavy-atom contacts within 4 Å, severe geometric overlaps below 0.75 times summed van der Waals radii, and element-pair counts within 12 Å. It can present a contact-diverse shortlist while retaining full rank order. These are modeled structural interactions, not experimental proof or affinity. The 12-case unknown-pocket benchmark achieved 1/12 valid first poses and 4/12 at any rank; a later template-site-conditioned six-case test achieved 5/6 primary first poses versus 4/6 legacy but is small, shares cases across methods, uses different sampling budgets, and has a documented BRAF template genotype mismatch. The template scorer also achieved 5/6, so the result does not isolate a gain from the geometry gate. The evidence supports a working scoped workflow and leaves broad unseen transfer unqualified.

## 2. Endpoints must remain separate

| Output | Meaning | What it does not establish |
|---|---|---|
| Structure and coordinates | Deposited experimental construct or separately labeled predicted reference. | Full-length resolved protein, a rebuilt selected mutant, or evidence of binding. |
| Pocket, depth, field or contacts | Coordinate-derived geometric or modeled physical context under stated preparation. | A measured affinity or proven functional binding site. |
| Docking pose and rank | Candidate geometry and a model-specific ranking signal in a prepared receptor frame. | Measured Kd, an experimental HIT, or broad cross-target performance. |
| pKd / Kd estimate | Supported biochemical-assay estimate based on ligand, target and state features. | Pocket-conditioned thermodynamics or cellular activity. |
| Binding classification | Defined biochemical Kd threshold classification, with probability withheld where calibration is inadequate. | Selectivity or patient outcome. |
| Same-assay selectivity evidence | Matched experimental comparisons with original endpoint, dose and bounds. | A universal off-target profile or reliable novel-compound alert. |
| ESR1 functional ranking | Relative ranking for a specific public antagonist assay model. | A Kd prediction, validated HIT call, clinically meaningful probability or portable score across assays. |
| PTEN functional assessment | Reduced lipid-phosphatase activity surrogate for its measured assay. | Clinical pathogenicity or a general variant effect. |
| ADMET endpoint screen | Dataset-specific screen and applicability restrictions. | Full ADMET, patient toxicity or a clinical safety finding. |

The standard biochemical conversion is `pKd = 9 − log10(Kd in nM)`. The example HIT threshold Kd ≤100 nM corresponds to pKd ≥7. That definition belongs to this biochemical endpoint and cannot be silently transferred to a functional antagonist assay or a single-dose percent-inhibition panel.

## 3. Source inventory and provenance

The local catalog contains **23 distinct coordinate sources** for the ten targets: 13 experimental RCSB entries and ten AlphaFold predictions. Each selected coordinate file is hashed and tied to the target/accession, geometry and derived artifacts. Fresh downloads of all 13 experimental PDB files matched the locally cataloged bytes in the source audit. The ten prediction files matched their local manifests; they were not live-refetched in that check. None of these 23 has the archived first-version demonstration structure's hash. The workbench fetches the selected source through its identity-bound API and renders it in Mol*; the landing animation is a presentation asset, not target evidence.

Real experimental coordinates are usually partial constructs and can include substitutions, tags, partner chains and unresolved residues. The table gives the deposited polymer sequence (`SEQRES`), selected Cα identifiers and explicitly reported missing residues (`REMARK 465`) by author chain. Counts do not by themselves prove canonical sequence mapping; 4JPS B is a partner chain. The raw accounting may differ from simple subtraction because of alternate conformers or nonstandard residues. AlphaFold counts describe predicted coordinates, not experimentally observed residues.

| Target | Reference | Kind | Canonical length | Chain: deposited sequence / Cα / REMARK 465 |
|---|---|---|---:|---|
| EGFR | P00533-AF | Predicted | 1210 | A: 1210 / 1210 / 0 |
| EGFR | 2ITY | Experimental | 1210 | A: 327 / 300 / 27 |
| ERBB2 | P04626-AF | Predicted | 1255 | A: 1255 / 1255 / 0 |
| ERBB2 | 3PP0 | Experimental | 1255 | A: 338 / 286 / 52; B: 338 / 296 / 42 |
| BRAF | P15056-AF | Predicted | 766 | A: 766 / 766 / 0 |
| BRAF | 1UWH | Experimental | 766 | A: 276 / 264 / 12; B: 276 / 264 / 12 |
| ALK | Q9UM73-AF | Predicted | 1620 | A: 1620 / 1620 / 0 |
| ALK | 2XP2 | Experimental | 1620 | A: 327 / 285 / 38 |
| MET | P08581-AF | Predicted | 1390 | A: 1390 / 1390 / 0 |
| MET | 3DKC | Experimental | 1390 | A: 317 / 312 / 5 |
| MET | 8AU3 | Experimental | 1390 | A: 299 / 285 / 14; B: 299 / 281 / 18 |
| MET | 6SDE | Experimental | 1390 | A: 309 / 268 / 41 |
| KIT | P10721-AF | Predicted | 976 | A: 976 / 976 / 0 |
| KIT | 1T46 | Experimental | 976 | A: 313 / 297 / 16 |
| PIK3CA | P42336-AF | Predicted | 1068 | A: 1068 / 1068 / 0 |
| PIK3CA | 4JPS | Experimental | 1068 | A: 1074 / 999 / 75; B: 293 / 227 / 66 |
| AKT1 | P31749-AF | Predicted | 480 | A: 480 / 480 / 0 |
| AKT1 | 4EJN | Experimental | 480 | A: 446 / 376 / 70 |
| KRAS | P01116-AF | Predicted | 189 | A: 189 / 189 / 0 |
| KRAS | 6GJ8 | Experimental | 189 | A: 169 / 169 / 0 |
| KRAS | 7RPZ | Experimental | 189 | A: 170 / 168 / 2 |
| ESR1 | P03372-AF | Predicted | 595 | A: 595 / 595 / 0 |
| ESR1 | 3ERT | Experimental | 595 | A: 261 / 246 / 14 |

A source-bound SIFTS sidecar maps experimental author chain, residue number and insertion code to the selected target's UniProt position where a mapping exists. The mapping artifacts bind the PDB source hash, SIFTS XML hash, catalog identity and canonical sequence hash. The geometry API returns the canonical residue alongside the actual coordinate residue and marks construct differences; partner-chain and unmapped residues remain explicit. For example, KRAS 7RPZ author A:12 is coordinate ASP while canonical position 12 is GLY. Neither this mapping nor selecting a variant creates missing atoms. A separate feasibility audit found the 4JPS B residues to be partner protein rather than PIK3CA; a few target-coordinate identifiers remain unmapped. Mapping and source fingerprints are rechecked on access. AlphaFold direct mapping retains its separately verified sequence recipe.

## 4. Architecture and execution lifecycle

The architecture separates a browser interface, a loopback-only scientific API, a study store, a calculation scheduler and content-addressed scientific inputs. Native worker processes carry out supported CPU calculations; optional accelerators are separately qualified. A calculation has a validated operation and parameters, registered model/data/protocol artifacts, immutable input snapshots and a source/environment receipt. It progresses through queue, preparation, execution, validation and publication. Results are withheld on failure, cancellation or interruption. The archived receipt identifies the actual source, input, output and resource evidence, so a later model file does not rewrite the history of a prior run.

The service verifies selected source, derived geometry, pocket and mapping hashes against catalog indexes before returning them. Cached data do not bypass source integrity checks. The interface uses request epochs and identity guards to prevent late scene or context responses from replacing a newer selection. Study revisions protect against stale mutation; imported candidates belong to their originating study. A completed prediction and a human review decision remain separate records.

Cancellation stops the worker's process group and waits for descendant completion before reporting success. On Windows, termination is asynchronous; the implementation holds and waits on process handles and rechecks the job membership. Startup marks abandoned unfinished work interrupted rather than presenting partial output as a completed calculation. Generic recovery does not yet resume an interrupted numerical calculation from a model-specific checkpoint.

The resource planner observes available CPU affinity, quota and memory headroom, adjusts supported threads and batches and monitors process-tree memory. There is no default 45/90-minute runtime deadline, fixed two-thread limit, or 2/4 GB per-job ceiling. Optional administrative limits and a critical-memory safety response are different from a universal researcher-facing cap. Memory estimates are not reservations and cannot ensure every operation fits every computer.

Cloudflare serves the public frontend at [metastability.tech/mitsukeru/](https://metastability.tech/mitsukeru/) and [mitsukeru.metastability.tech](https://mitsukeru.metastability.tech/). The Daytona CPU sandbox completed a public browser workflow with ten targets, EGFR structure and pockets, binding assessment, PTEN R130Q, two accepted pocket designs, and native docking with 40 poses. This verifies the tested workload on four CPU threads. The Windows package runs the same core operations locally and uses a separate working directory for studies. A public site that relies on laptop compute would be available only while the laptop and connection are up. GitHub Pages can serve static assets and GitHub Actions can run build and regression jobs. The Python engine, native workers and study storage need a separate runtime. See the [GitHub Pages runtime documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site). The repaired pages, benchmark gallery and reconnect logic are deployed on both public domains. Public availability of the frontend is independent of the compute sandbox. An open workbench can request a restart when a compute action encounters a sleeping engine.

Daytona's currently advertised $200 introductory compute credit is a finite introductory allowance, not a promise of perpetual free compute. Provision only against available credits, prefer idle auto-sleep, monitor usage and do not enable paid upgrades automatically. The Cloudflare website free tier and the compute provider's credit are separate resources; confirm current pricing and terms before use. Hosted compute must preserve authentication, per-workspace state, request and job isolation, protected service credentials and source-bound receipts.

## 5. Implemented phases and their scope

### Phase 1 — reproducible foundation

Artifacts, input and output hashes, immutable records, isolated worker execution, validation, cancellation and adaptive local resource planning are implemented. A generic numerical resume/checkpoint mechanism remains an implementation gap. Local loopback service design is not a multiuser or remotely authenticated deployment.

### Phase 2 — studies, context and identity

Ten target families, source-labeled structures, canonical substitutions, imports, chemical identity, saved revisions, candidate selection and review/export are implemented. The SIFTS extension adds source-bound experimental residue mapping without modifying the original PDB or inventing missing coordinates. The API and a real browser displayed KRAS 7RPZ position 12 as canonical G and coordinate D. A selected variant is never a coordinate remodeling operation.

### Phase 3 — structural context and physical fields

The viewer uses the selected PDB coordinates. Geometry uses dominant-occupancy alternate conformers, the first model and all unordered Cα pairs within 8 Å, including sequence neighbors. These are geometric proximity edges, not chemical bonds or learned energies. Typed salt-bridge, cysteine, hydrophobic and deposited-ligand overlays are geometry/type candidates; chemical interpretation remains dependent on preparation and protonation.

Cavities come from actual fpocket alpha spheres and source-tied outputs. The expanded catalog contains 1,091 cavities over all 23 references. Whole-reference solvent-path depth uses atomic-sphere occupancy, a 1.4 Å small probe, a 5 Å bulk envelope and collision-aware, Euclidean-weighted 26-neighbor paths. It is a grid-dependent descriptor, not cavity volume; 998 of 1,091 paths resolved and 93 remain unresolved. APBS/PDB2PQR fields exist for all 23 references and use the recorded pH, salt, dielectric and preparation parameters. Water, heteroligands, ions and incomplete or nonstandard residues may be excluded; these are prepared-protein fields, not full-complex binding energies.

### Phase 4 — affinity, binding and PTEN activity

The 744,449-parameter exact-affinity circuit is a NumPy CPU model, not the earlier structural difference model. Its input is 2,100 features: 2,048 Morgan radius-2 fingerprint bits, ten target indicators and 42 variant-context features: one WT flag, 20 reference-amino-acid one-hot indicators, 20 alternate-amino-acid one-hot indicators and one scaled mutation-position feature. The dense network is 2,100 → 320 → 224 → 1 with ReLU hidden layers. Parameters are `(2100×320+320) + (320×224+224) + (224×1+1) = 744,449`. It uses normalized pKd, squared error, backpropagation, Adam, gradient clipping, regularization and development-set early stopping. The state encoding does not remodel protein geometry. The original 901-row cohort was divided into 432 train, 142 validation, 186 calibration and 141 test rows; 50 test pairs met the reported hybrid evaluation eligibility. The saved neural checkpoint is epoch 26 of 44 recorded epochs, selected at validation MSE 1.25159058 pKd². This is training/selection evidence, not proof that all test rows or deployment contexts achieve that error.

A target/state-row Tanimoto ridge estimator is also available. For binary fingerprints `a,b`, `T(a,b) = |a∩b| / |a∪b|`; with similarity matrix `K`, ridge fits `(K+λI)α = y−mean(y)` and predicts `mean(y)+k·α`. Validation chooses regularization and any neural/kernel mixture. Held-out empirical conformal intervals use the appropriate order statistic; their coverage depends on exchangeability and can degrade under scaffold shift. Probabilities and decisions are withheld when target support or calibration is insufficient. No selected cavity, docked pose or electrostatic grid is an input to the production exact-affinity model.

The exact cohort contains 901 curated ChEMBL37 examples with exact uncensored Kd/nM, human single-protein confidence-9 assays and curated target/state admission. A separate interval-aware binding classifier uses exact labels and only bounds that determine the side of 100 nM, without pretending a bound is an exact regression value. It contains 2,181 consistent groups and supports a different set of target/states. PTEN uses genuine pretrained structure-aware feature material and an assay-specific downstream classifier; feature caching is not equivalent to a live full model pass for each mutation.

### Phase 5 — discovery, docking and research screening

The workbench can assemble explicitly attached fragments, produce molecular descriptors, inspect exact matched same-assay evidence, dock candidates against supported receptor preparations and render poses. Registered docking references are EGFR 2ITY, KIT 1T46, ALK 2XP2, ESR1 3ERT, BRAF 1UWH, AKT1 4EJN, PIK3CA 4JPS, ERBB2 3PP0, KRAS 7RPZ and MET 8AU3/6SDE. ERBB2 is restricted to chain-A pocket 2; KRAS G12D and the two MET constructs use explicit state-bound fixed sites. A reference in this list does not establish broad first-pose accuracy for all ligands or all receptor states.

Native search uses freshly generated ligand conformers, prepared receptor files, pocket or fixed-site geometry, recorded search settings and Vina-family scoring/refinement. Ranks, coordinates and scores are distinct from affinity. Pose evaluation compares symmetry-aware heavy-atom RMSD in the receptor frame without independently superposing the ligand, and also tests chemical/physical validity. Redocking into a cognate structure is more favorable than cross-docking into a different receptor. The workbench ensemble currently uses one registered receptor frame; automatic state-aware multi-receptor routing is not implemented.

The ESR1 functional model is separately scoped to antagonist assay AID 743080 and outputs a relative research score for supported WT studies. The job binds the selection and study revision, model/source hashes and receipt. Changing a candidate selection or context invalidates prior displayed results. Exact matched selectivity panels retain measured assay values; novel-compound selectivity alerts remain unqualified. Endpoint-specific ADMET screens are not a complete ADMET assessment.

### Phase 6 and V3 — planned

Controlled learning from genuinely new assay results, immutable datasets, predeclared updates, held-out evaluation, model promotion and rollback are planned. Future work also needs end-to-end qualification and operation of the hosted remote/multiuser path, model-specific resumable checkpoints, broader receptor-state coverage, genotype-aware ensemble routing, independent docking and assay transfer, quantified calibration, robust selectivity, synthesis and appropriate experimental verification. The two documents provide a handoff; they do not assert that these planned capabilities already exist.

## Visual evidence and interpretation

The release media directory contains eleven 1600×900 figures with source-metric records. The architecture graphic depicts the actual inputs and model layers; the research-capabilities graphic distinguishes working methods from unqualified claims. The old-versus-current workflow graphic describes capabilities, not a controlled accuracy comparison. See the companion technical document for denominators, failures, timing context and qualification boundaries before sharing any figure.

![Current affinity model architecture](media/04_real_onco_architecture.png)

### Workbench quick start

1. In **Structure & pockets**, select your target. The full-length AlphaFold model supplies canonical sequence context. The EGFR model contains 1,210 coordinate residues. EGFR 2ITY contains 300 observed residues in its experimentally deposited kinase construct. Use **Fit** to frame the active structure. The ribbon shows the protein fold. Rose markers show sampled points inside a selected cavity. Waters can be toggled separately.
2. In **Docking**, choose a prepared receptor, its search pocket (or its preset site), and a molecule. **Import from reference library** offers 14 deposited ligand identities across the ten target families. For EGFR, choose Gefitinib, Erlotinib, Lapatinib or TAK-285. Each option identifies its source PDB entry. It adds the molecule's chemical identity and generates its conformer at docking time. The coordinates of the selected ligand deposition are not loaded into the docking search.
3. Start with **Pocket search**. The activity bar shows the stage and elapsed time. After completion, select a ranked pose and click **View pose in structure**. Inspect reported residue contacts and export the complete SDF or calculation record. **Clear run** clears the displayed pose and molecule selection. **Docking history** reopens calculations belonging to the saved study. **Choose a study** changes studies. The research benchmark results are separate from these saved calculations.
4. In **Design**, save a pocket, select a scaffold and a fragment set or enter your own marked inputs, then click **Generate in pocket**. Review geometry and residue contacts. **Use selected designs** transfers the products into the Candidates input. Add them to the study to screen or dock them. The method assembles and places scaffold derivatives. It does not claim unrestricted generation or synthesis.
5. In **Candidates**, select one or more compounds. Choose **HIT screening** and run the binding screen. **Results** shows the binding call, calibrated probability when supported, and a separate pKd estimate when available. Expand **Molecule details** for the interval and descriptors. A hit call can appear without a qualified probability. **Clear result view** and **Screening history** let you start fresh and recover a saved result without recomputing. Use the separate ESR1 functional workflow when that is your assay question.
6. To start with a new target context and empty library, choose **New study**. The previous saved study remains in **Choose a study**. A quick binding screen loads trained weights and computes descriptors and scores for the selected rows. It performs no training or flexible docking. The engine and browser times may differ because queue, network and polling time also affect the browser.

![Research capabilities and limitations](media/05_research_capabilities.png)

## 6. Design and operation principles for V3

Keep every scientific endpoint, unit, source and domain visible. Separate experimental measurements, predictions, heuristics, unknowns and user judgments. Bind all reusable artifacts and prepared receptor states to hashes and archive immutable run inputs before scoring. Establish eligibility and splits before examining held-out labels; retain errors and nonrecoveries in the planned denominator. Report sampling, ranking, pose validity, runtime and assay enrichment independently. Avoid changing a cutoff or promoting a model merely to meet an aspirational number. Add targeted regression and real-browser checks when behavior changes, but make scientific promotion depend on relevant independent experimental evidence.

Protect the original project and its historical evidence during migration. Verify copied source, models, data, licenses and assets before removing any copy. Exclude transient study state, credentials, temporary files, logs and experimental artifacts from a clean release package unless an explicitly documented operational need requires them. Never confuse a cleaned release package with deletion of the historical source of record.


### Direct workflow links

- [Pocket design](https://metastability.tech/mitsukeru/#workbench/design). Save a cavity first, then choose a scaffold and fragment preset or supply marked inputs. Generate, inspect the geometry results and transfer selected products into Candidates.
- [Docking](https://metastability.tech/mitsukeru/#workbench/docking). Choose the prepared receptor, its supported pocket and a molecule from the workbench dropdowns. The activity bar reports the job stage and elapsed time. The first recorded pose appears in the Docking viewer after completion. Change the pose selector to inspect another rank.
- [HIT screening](https://metastability.tech/mitsukeru/#workbench/hit). Import and select candidates first, then run the binding screen. Results gives the predicted-hit and withheld counts and can filter to predicted hits. For ESR1 WT, run the separate functional antagonist screen. These outputs prioritise experiments; they do not confirm newly discovered hits.


## Current operating guide and completion checklist

### Run an EGFR docking control

1. Open the workbench and choose **New study** to clear the working inputs. Previously saved studies remain available.
2. Open **Docking**. In **Prepared receptor**, select **PDB 2ITY · WT**. In **Search pocket**, choose **Pocket 1**. This saves the search site in the study.
3. In **Import from reference library**, choose **Erlotinib · 1M17** and click **Add to this study**. The molecule then appears in the Molecule selector. The other EGFR choices are Gefitinib, Lapatinib and TAK-285. You can also import your own chemical structures in Candidates.
4. Choose **Related ligand template** for the recorded Erlotinib comparison or **Pocket search** for the broader search. Click **Run docking**. The engine prepares the ligand, samples conformers, refines coordinates, ranks poses and records the result. The activity bar shows its stage and elapsed time.
5. Inspect the receptor and pose in the Docking viewer. It reuses the workbench's one molecular scene. The pose selector changes the displayed rank and contacts. The **Representation** dropdown switches the receptor between ribbon, surface, sticks and hydropathy. **Fit structure** resets the camera, **Hide pose** returns to the receptor, and the result controls export ranked coordinates and the calculation record.
6. **Clear run** clears the displayed pose and molecule selection. **Docking history** restores an earlier result in this study. **Choose a saved study** is grouped by target and identifies receptor, pocket, molecule count and date.

A completed calculation has produced and verified its software records. Structural correctness for a new ligand remains a research question. In a benchmark with a known complex, we can measure receptor-frame RMSD and independent physical checks. For a novel molecule, inspect pose contacts and geometry and use the separate assay models. Experimental binding requires an assay. The program automates the numerical search after the researcher chooses the biological question and inputs.

### Run a binding screen

In **Candidates**, add or import molecules and select the rows. Open **HIT screening** and select **Run binding screen**. The engine reuses saved model weights and computes features and scores for that small library. It performs no model fit during this action. The recorded two-compound Gefitinib/Erlotinib screen took 3.02 s of compute and 6.85 s including browser, network and polling time on the final live test.

In **Results**, a predicted binding call and a calibrated probability have separate support requirements. The tested control returned two predicted hits with two probabilities withheld. Expand molecule details for intervals, descriptors and training overlap. **Clear result view** clears the display. **Screening history** restores a saved result. A newly submitted screen receives a new calculation record.

Training a new model, evaluating thousands of compounds, searching unknown pockets, generating many flexible conformers, trying alternative receptor conformations and scoring multiple methods are separate workloads. Their runtimes can span seconds to many minutes. The new MAPK1 experiment took about 110 seconds overall, including molecule preparation. Its classifier fit took 2.89 seconds. HADDOCK3's official ligand example took 188 seconds. These timings describe different operations and hardware contexts.

### What PTEN does

The PTEN form is in **Science → Capabilities → PTEN mutation activity analysis**. It accepts canonical single substitutions and estimates reduced lipid-phosphatase activity in the Mighell yeast assay. PTEN is a tumour suppressor associated with PI3K–AKT regulation. This form supports mutation research and is distinct from docking a molecule.

The verified control submitted R130Q, C124S and G129E, reported their training overlap, and rejected R999Q. The current model assigned C124S 45.7% probability and predicted retained activity at its 50.668% cutoff. The source DMS score is −4.8956428, below the activity-loss boundary of −1.11. This is a confirmed model error. The panel now flags a retained-activity call at the catalytic C124/R130 positions for review and exposes model evidence. It includes elapsed time, cancellation and clear controls. The predicted probability remains visible for audit.

The internal 74.5% balanced accuracy on 335 variants is an aggregate with errors. The source model uses cached, genuine SaProt35M features and a fitted activity classifier. Correcting feature design and independently validating a revised model remain part of the scientific work. It has no autonomous corrective learning loop in deployment.

### Checklist

| Requested item | Current status |
| --- | --- |
| Full-header background film and left-aligned CTA | Implemented. The original 736 × 414 source limits desktop sharpness. |
| Receptor, pocket and molecule dropdowns | Implemented. Pocket choices follow prepared-chain and site eligibility. |
| More reference compounds | Fourteen verified RCSB ligand identities across the ten target families; four EGFR options. |
| Docking portal with a real structure | Implemented with one reusable molecular viewer and automatic pose display. Final deployed browser checks are recorded in the technical document. |
| Fresh run and saved history | Separate clear actions for Docking, Results and Design; New study clears the working library and input drafts. Saved studies and records remain available. |
| Target-specific organization | Saved studies grouped by target with state, receptor, pocket, molecule count and date. Docking and screening histories remain separate. |
| Loading and compute feedback | Real structure-loading and job-stage indicators with elapsed time. The interface displays cancellation, interruption and error states. |
| Full protein references | Ten full-length predicted sources plus source-specific experimental constructs. A PDB deposition can cover a domain or omit unresolved regions. |
| Pocket terrain and residue contacts | Implemented with source-bound geometry and the documented preparation and depth limits. |
| Pocket-guided design | Working scaffold/fragment assembly, placement, geometry inspection and transfer into Candidates. Unrestricted de novo molecular design and synthesis are further work. |
| HIT and affinity workflow | Working saved-model binding inference and supported pKd estimates, with separate functional ranking and calibration boundaries. |
| PTEN assessment | Executes and reports overlap and errors. The C124S counterexample remains a scientific model issue. |
| New literature and data work | Firecrawl and Exa records stored by source and topic. New MAPK1 training, three EGFR ligand comparisons, physical checks, four runnable repository workflows, a catalogue audit and the 5S8I same-case control are documented. |
| Fresh benchmark figures | Two new sourced figures in the landing gallery, with benchmark selection and case-specific captions. |
| Science core graphics | Actual protein traces, ligand chemistry, contact geometry and saved neural topology replace the earlier generic diagrams. |
| Capabilities and Comparison | Selectable workflow descriptions and measured comparisons with distinct endpoints and denominators. |
| Two comprehensive Markdown files | This product guide and DEVELOPMENT-AND-VALIDATION.md. |
| Clean distribution | Inference source, required models and structural data, runtime, publication media and two authored documents. Research installations and transient studies are outside it. |
| Automatic learning and model promotion | Further implementation and independent qualification required. |
| Reliable unknown-pocket docking, first-pose ranking, novel-ligand affinity and selectivity | Further scientific qualification required. Current numerical evidence and errors are retained. |
| GPU flexible docking parity | Further matched qualification required. CPU execution is the verified production route. |
| Prospective wet-lab hits | Deferred according to the user's instruction. |

Repository setup issues are recorded as compatibility work. Scientific advantages require matched input preparation, test cases and metrics. The current Vina comparisons satisfy their stated local protocols. The same-case 5S8I control illustrates why both sampling and ordering matter. Mitsukeru's closest passing pose was 0.292 Å away at rank four. Protenix-Dock's closest passing pose was 0.965 Å away at rank two, and its first pose was 1.064 Å away. The companion technical document reports the receptor preparation differences and complete evidence.

## November 10 product status and first run

Mitsukeru is a CPU-first oncology research workbench. It connects curated target structures and pockets to ligand import, automated docking, constrained fragment design and supported binding predictions. It records ranked hypotheses, uncertainty and the inputs needed to reproduce the calculation. This version uses custom study, modeling and scoring code together with existing engines and scientific libraries. CPU-only operation is demonstrated for supported routes, and CPU docking as a technique is already established.

1. Choose **New study → EGFR → Structure & pockets**. The full-length 1,210-residue reference is a prediction. PDB **2ITY** is a deposited experimental kinase construct. Choose it for this control and inspect Pocket 1 and its residues.
2. In **Candidates**, add a reference ligand or import your own SMILES or CSV. In **Docking**, choose **2ITY → Pocket 1**, add **Erlotinib** from the reference library, then select **Run docking**. The engine searches and ranks poses. The activity bar shows the stage and elapsed time.
3. Review poses, contacts and the saved receptor frame. **Complete** means the engine returned output. A pose requires independent evidence to establish that it is close to the experimental arrangement. The workbench shows failures, cancellation and relevant error messages. Use **Clear run** for a fresh view. Opening an archived calculation retains your current study context. To overlay a historical pose, select its original receptor.
4. In **HIT screening**, select compounds and run the binding screen. A supported prediction helps choose assay candidates. A withheld probability signals insufficient calibration or applicability. Binding classification, pKd, docking score and experimental confirmation are separate.
5. In **Pocket design**, choose a pocket, scaffold and fragments. Generate geometry-filtered candidates, inspect and transfer the selected products into Candidates, then dock or screen them. Export the study and the structures you plan to follow up.

You can import your own ligand library. Protein selection is currently limited to registered curated sources. Uploading an arbitrary protein, creating its prepared receptor and qualifying its target-specific model require additional support. Entering a custom variant does not generate new protein coordinates. PTEN is a separate variant activity workflow and reports the known C124S counterexample.

The verified Erlotinib search was about 41 s of compute for one ligand in one prepared pocket. Screening two compounds with saved weights took about 3 s. Both were real calculations of different kinds. Campaigns grow with compounds, pockets, states, conformers, repeated search and expensive scoring. Sequence-to-complex prediction and iterative molecular generation have separate costs.

| Original question or request | Status |
| --- | --- |
| Timing and whether docking is automatic | Measured supported single runs and documented how user preparation differs from automated search. |
| CPU capability and proprietary components | Supported CPU paths verified. Custom application, model and workflow code uses existing docking engines and libraries. Algorithmic novelty and general competitive parity remain unestablished. |
| Repository comparisons | Four earlier executable comparators and a same-case 5S8I diagnostic are recorded. Boltz prepared with genuine inputs and public artifacts, with no completed inference. |
| 20 development + 10 blind | Candidate inventory contains 30 distinct-scaffold complexes across six shared kinase families. Two development cases have been executed. Ten proposed holdouts remain unopened. A 30-distinct-target comparison and a locked target-disjoint cohort are separate remaining work. |
| Pose ranking to 60% | Three-pocket replay sampling was 7/12, with a first-pose rate of 2/12. A new CPU reranker gave 3/16 vs 2/16 on a larger already-open replay. PIM1 transfer was mixed. No blind 60% result. |
| HIT, affinity, kinetics, variants, and de novo gains | Existing supported routes and earlier public results remain available. New assay-qualified weights, kinetic prediction and broader generation are still open. |
| Researcher workflow and clear/history | Live six-step guide, existing progress and clear controls, and a fix for receptor/pocket changes triggered by viewing old runs. |
| Benchmark gallery and publication | Eleven verified gallery assets. New exploratory results are stored in research with their scope. A competitive claim requires locked independent outcomes and comparable input information. |
| Code refactor and push | Fixed and published the docking-history context bug and updated Getting Started on both existing domains. Updated Windows release includes the same source changes. |
| Two Markdown handoff files | Product guide and detailed technical audit are present in the clean Windows distribution. |
