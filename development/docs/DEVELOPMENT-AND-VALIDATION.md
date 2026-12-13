# Mitsukeru: development and validation handoff

> Historical Mitsukeru V2 proof-of-concept record. The next build is Metastability Onco; see the root METHODOLOGY.md and CURRENT-GAPS.md.

This is a standalone technical handoff. Its companion `PRODUCT-AND-ARCHITECTURE.md` covers product behavior, system contracts, source inventory, and the current model equations. The clean release excludes routine logs, transient state and exploratory datasets; key experimental design, outcomes, failures and decisions are consolidated below. The historical project remains the source of detailed immutable receipts and is not to be deleted.

A passing software test establishes only the tested behavior. A retrospectively examined set is not an untouched blind study; public pretrained models may have seen published structures even when the local model did not. Docking pose RMSD is not active/inactive assay enrichment. Kd, IC50, single-dose inhibition, functional antagonism, toxicity screening and patient outcomes are different endpoints. Keep all planned cases, errors, abstentions and correlations in the denominator; do not infer broad success from a small favorable point estimate. Historical target percentages are aspirations, not universal release gates.

## Model lineage and phase 1–4 validation

The older 730,433-parameter structural difference model represented protein/ligand local graphs and predicted ΔpKd by subtracting alternate and reference outputs. A difference-only objective cannot identify absolute affinity, and a residue encoding does not physically mutate the coordinates. The current exact-affinity network has 744,449 parameters: (2100×320+320)+(320×224+224)+(224×1+1), using 2,048 fingerprint bits, ten target indicators and 42 state features. It trains on normalized pKd by backpropagation and Adam and competes with a target/state Tanimoto ridge model. pKd = 9 − log10(Kd in nM), so Kd ≤100 nM is pKd ≥7. The structure viewer's selected pocket is not an input to the production affinity model.


## Phase 1 — reproducible native execution

**Decision:** make the browser a researcher interface and the loopback service the scientific scheduler. Register each data/model/protocol artifact by content and role. Validate the request, capture source/input blobs, queue an isolated worker, validate its results, and publish a receipt with source, inputs, results, environment and resource evidence. Archived records retain the versions actually used. Cancellation stops the process group. Restart marks unfinished jobs interrupted, with partial scientific output withheld. Generic restart recovery does not resume a numerical computation from a model-specific checkpoint.

CPU affinity and cgroup quota determine usable threads. Live available headroom and workload footprint inform batches. Memory estimates are not OS allocation reservations. Process-tree memory is sampled and sustained critical pressure can stop an unsafe computation. Default research jobs have no fixed 45/90-minute timeout, 2/4 GB RAM ceiling or two-thread cap. Optional administrative controls stay out of the researcher flow.

Validation covered real worker receipts, malformed or mismatched inputs, source/result tampering, cancellation before launch and during work, process termination, restart and adaptive capacity. The loopback service is a local prototype. A separate remote gateway is staged; live hosted access still requires end-to-end qualification.



## Phase 2 — target, study and compound identity

**Decision:** the saved study is the research unit. Target, variant, reference, selected pocket and chemical identity are checked before evaluation. RCSB experimental and AlphaFold predicted structures are distinguishable. Reviewed human UniProt establishes canonical sequence. Author chain/residue/insertion code remains visible. A validated substitution checks the canonical WT residue and does not rebuild the displayed mutant.

Imports accept SMILES, name-tab-SMILES and headed CSV with quoted fields and BOM handling. RDKit canonicalizes and sanitizes the candidate; invalid input rejects the batch before mutation. Selection supports more than six compounds. Study revisions prevent stale actions. Candidate IDs cannot cross studies. Duplicate clicks, races and stale asynchronous scene/context updates are guarded. Review/shortlist decisions remain researcher actions rather than experimental labels.



## Phase 3 — geometry, terrain and physical fields

| Quantity | Math and reason | Scope |
| --- | --- | --- |
| Distance and angle | Euclidean norm and angle from normalized dot product. | Measurements apply to selected coordinates. |
| Cα graph | Unordered residue pairs within 8 Å, including sequence neighbours. | Spatial proximity, not bonds or a learned graph. |
| Hydropathy | Kyte–Doolittle residue lookup. | Empirical chemical tendency, separate from electrostatics. |
| Pockets | fpocket Voronoi/alpha spheres, volume, span and nearby residues. | Geometric cavity proposal. Volume, span and depth differ. |
| Depth | Continuous-coordinate atom-sphere occupancy on a whole-reference grid, 1.4 Å small probe, 5 Å bulk envelope, collision-aware 26-neighbour shortest path. | Grid-dependent solvent path, with unresolved paths explicit. |
| Potential | PDB2PQR/PROPKA preparation and linear Poisson–Boltzmann APBS solve, then sampling on the real Mol* surface. | Modeled electrostatic field, not a binding score. |

The improved depth algorithm removed the local collar, corrected occupancy and diagonal corner cutting, aligned dominant alternate conformer handling, and archived the selected result. It resolved **938/1,025** versus **814/1,025** before. **87** remain unresolved. On EGFR the 1.0 Å versus 0.75 Å grid comparison had 18 jointly resolved pockets, median difference 0.38 Å and maximum 1.10 Å.

Twenty APBS/PDB2PQR fields were computed with pH 7.4, 0.15 M monovalent salt, 298.15 K, protein dielectric 2 and solvent dielectric 78.54. Water, bound ligands, nonstandard residues and incomplete backbone residues were excluded in the recorded preparation. The eight analytical charge controls showed about **0.11%** numerical error under their test conditions. This tests a solver control, not every protein preparation. Chromium verified actual volume-based surface coloring and coordinate interaction. Scene race tests exercised stale downloads and representations.




The archived original exact-affinity 901-row cohort split was 432 training, 142 validation, 186 calibration and 141 test rows. The training history records 44 epochs; the saved best neural checkpoint is epoch 26 with validation MSE 1.25159058 pKd². The original reported hybrid benchmark covered 50 eligible supported test pairs, not all 141 test rows. This split is distinct from the later 480/141/118/162 retrospective re-split. Validation selection is not a new independent test.

## Phase 4 — Onco Engine V2 predictive heads

### Exact biochemical affinity circuit

The V2 exact-affinity circuit is distinct from the V1 structural ΔpKd model. It is a **744,449-parameter** NumPy implementation. Its 2,100 inputs combine 2,048 Morgan radius-2 bits, ten target indicators and 42 variant-context features: one WT flag, 20 reference-amino-acid one-hot indicators, 20 alternate-amino-acid one-hot indicators and one scaled mutation-position feature. Dense layers are 2,100 → 320 → 224 → 1, with ReLU hidden activations. The parameter count is (2,100×320+320)+(320×224+224)+(224×1+1). Training uses normalized pKd, squared loss, explicit backpropagation, Adam, gradient clipping, a small weight penalty and validation early stopping. The stored weights are FP32; the later verified inference repair evaluates them in FP64 for thread-stable receipt validation. The variant encoding is not a structural mutation.

The biochemical output is **pKd = 9 − log₁₀(Kd in nM)**. Kd ≤100 nM corresponds to pKd ≥7. Each supported target/state also has a Tanimoto ridge estimator. For binary fingerprints a,b, T is intersection / union. With a training similarity matrix K, ridge solves **(K+λI)α = y−mean(y)**, and estimates **mean(y)+k·α**. Validation selects λ and the neural/kernel mixture. A row may use the simpler estimator if it wins validation. The design gives the scratch-built circuit a fair test without making parameter count the selection criterion.

The 901-example ChEMBL37 cohort uses exact uncensored Kd/nM, human single-protein assays, confidence 9, curated target/variant admission and filtering of discordant repeats. Global scaffold groups separate train, validation, calibration and test. Supported exact rows include AKT1, BRAF, EGFR, ERBB2, KIT and KRAS G12D. Unsupported states abstain. Calibration uses held-out errors and the split-conformal order statistic ceil((n+1)×coverage). Where enough positive and negative calibration examples exist, a held-out sigmoid can estimate the probability of the 100 nM endpoint. Chemical domain is estimated by fit-set Tanimoto similarity. Scaffold shift can violate conformal exchangeability, so intervals are empirical. BRAF had enough probability-calibration support in the original benchmark. Several individual test rows were very small.

**Measured:** 50 supported scaffold-held-out pairs, **79.1% balanced accuracy**, 78% ordinary accuracy, **0.961 pKd RMSE** and compound-cluster BA interval about 66.9–89.5%. The inputs do not include the saved cavity, pose or electrostatics. This is an assay affinity estimator and cannot claim structure-conditioned Kd.

### Davis proxy and interval-aware biochemical binding head

Davis is used as a frozen historical kernel comparator and as measured same-assay evidence. The historical pooled 85.6% result had uneven class/target coverage, roughly 67.6% family-macro BA and 43.8% precision. These are different summaries of the same exploratory setting. They are not a promise of future kinase performance.

The separately served interval-aware ChEMBL model averages Morgan radius-2 and radius-3 Tanimoto kernels. It admits bounds only if they determine which side of 100 nM a measurement belongs to. For example, an exact 100 nM is positive, an upper bound at 100 nM is definitively positive, and a strict lower bound above 100 nM is negative. A non-strict lower bound at 100 nM is ambiguous. Conflicting records are removed. Bound values do not become exact regression labels. The curated set contains 2,181 consistent groups. Qualified states include AKT1, ALK, BRAF, EGFR, EGFR L858R, ERBB2, KIT, MET and PIK3CA. Specific domain and calibration checks govern output.

**Measured:** **83.1% BA** on 220 scaffold-held-out pairs with 27 positives, ROC AUC 0.866, scaffold-cluster BA interval about 70.8–92.1%. This cohort differs from the 50-pair exact model test. The two figures do not form a paired gain estimate. Forest/ExtraTrees alternatives, fingerprint changes, a row multikernel, class weighting and a ligand×protein sequence kernel ran. Their validation and test results did not warrant replacement. A strict independent BindingDB filter left four exact records, all negative, so external BA could not be estimated. The user's 85% is an improvement target, not a reason to discard useful gains or change endpoints.

### PTEN activity

The target is loss of lipid-phosphatase activity in a measured PTEN assay. The upgraded classifier uses genuine SaProt 35M masked marginal sequence/structure features for all 403 reference positions and local descriptors. The CPU preprocessing ran in minutes, with serving reduced to frozen features and a regularized logistic model. It fit 2,448 variants at 134 positions, selected on 563 validation variants, and calibrated on 492 variants from separate residues. The original exploratory 500-variant result increased from **55.0% to 72.3% BA**. The fresh same-assay holdout gave **74.5%** across 335 variants at 23 residues, with a residue-bootstrap interval of 65.4–81.4%. Expanding data and improving features both contributed. The point estimate exceeds 70%, while the interval spans it. This evaluates the assay label and does not establish clinical pathogenicity or general mutation performance. The API and job receipt use the calibrated validation-selected threshold and archived feature artifacts.



## Phase 5 — docking, mS physics and design

### Native pipeline and interpretation

A saved pocket and exact prepared PDB/PDBQT receptor define the geometry. RDKit ETKDG builds fresh ligand conformers, MMFF optimizes internal geometry, and the workflow uses independent seeds for pocket-guided Vinardo search. Vina local optimization refines the sampled poses. The workbench stores ranked coordinates, residue/atom contacts, preparation/search outputs, input hashes, native executable identity and scientific source. The Mol* ligand overlay uses the receptor frame. It hides the deposited ligand during inspection and restores it when the overlay is removed. The score, pose, binding probability and measured affinity have separate meanings.

RMSD uses symmetry-aware heavy atom comparison in the receptor frame without ligand superposition. Top-ranked RMSD and best sampled RMSD answer different questions. PoseBusters tests chemical and geometric validity. Holo redocking is favorable because the structure was crystallized with the query ligand. Cross-docking puts the query into a different ligand's receptor and tests transfer.

### The score provenance defect

Vina local optimization can update coordinates while copying the seed's stale `REMARK VINA RESULT` into its PDBQT. The earlier parser trusted that header. For EGFR one record retained **−5.106** while the true local optimization log reported **−7.786**. This was a consequential bug. The parser now requires exactly one finite native local score and overwrites the stale remark. Original receipts remain historical. The following replay supersedes their ranking claims, without changing sampled coordinates.

| Control | Corrected top pose RMSD | Best sampled RMSD | First corrected rank within 2 Å |
| --- | ---: | ---: | ---: |
| EGFR 2ITY | 3.05 Å | 1.51 Å | 9 |
| KIT 1T46 | 0.80 Å | 0.80 Å | 1 |
| ALK 2XP2 | 2.71 Å | 0.50 Å | 2 |
| ESR1 3ERT | 1.13 Å | 1.13 Å | 1 |
| BRAF 1UWH | 0.94 Å | 0.91 Å | 1 |
| EGFR 1M17 unguided cross-dock | 3.60 Å | 2.31 Å | None |

The earliest EGFR Vina E8/E32 runs had 3.30/3.08 Å best and 6.50/6.47 Å top. A crystal-initialized control optimized to 0.27 Å, distinguishing a local basin from global sampling. Pocket-derived Vinardo gave 3.00 Å top and 2.10 Å best on a single conformer. Two conformers improved sampling to 1.51 Å in holo redocking. Simple MMFF strain and cross-conformer agreement rerankers did not reliably improve selection. Their reports retain original score semantics. The corrected default BRAF workflow was rerun through the actual worker.

### Template-guided branch

The published kinase benchmark supports evaluating congeneric templates. Our compact method uses ring/bond-aware maximum common substructure, anchored ETKDG embedding, fixed-core MMFF, native Vina refinement, and a 1 Å allowed common-core drift. The same ligand is rejected as its own template. Users choose a visible template lane where available; the ordinary pocket search remains independent.

A robust Kabsch fit mapped canonical EGFR positions between 1M17 and 2ITY, retaining 73 of 75 local matches at 0.53 Å Cα RMSD. Erlotinib template geometry from 1M17 improved gefitinib sampling from **2.31 to 1.79 Å**, with 3.07 Å rank-one RMSD and the best pose at rank 8. The reciprocal erlotinib-in-2ITY run using the independent gefitinib prior achieved **1.24 Å rank one**. Both directions are related congeneric cases. This demonstrates a practical sampling improvement and leaves broad cross-target ranking unproven. Chromium verified 14 saved poses and the original template in the actual app receipt.

### Geometry, CPU/GPU routing and additional receptors

Contacts use heavy atoms within 4 Å. The overlap diagnostic uses distances below 0.75 times summed van der Waals radii. Directional hydrogen-bond candidates use RDKit roles and explicit modeled hydrogens, with donor–acceptor distance ≤3.5 Å, hydrogen–acceptor ≤2.6 Å and D–H–A angle ≥130°. The receptor and ligand role model and protonation matter. Both the top and closest EGFR cross-docked poses supported a hinge hydrogen-bond geometry, which explains why a hinge-only reranker cannot distinguish them.

Contact sets are packed into bitsets. XOR popcount divided by union popcount is Jaccard distance. It accelerates contact diversity comparisons, while the complete score order is retained because diversity filtering can remove good poses. Native refinement measured 43.54 s with one worker versus 20.03 s with four, with identical results under that recorded protocol. OpenCL FP64 atom distances matched CPU calculations on the actual Intel HD Graphics 520. Automatic selection includes initialization and transfer costs, so the measured small pose workload uses NumPy. This qualifies the distance kernel, not GPU docking search.

AKT1 4EJN and PIK3CA 4JPS new redocking top poses were 1.23 Å and 0.74 Å. Their independent physical checks and registry admission are documented in the continuation record. ERBB2 3PP0 initially used the best full-structure cavity on chain B while docking the prepared chain A receptor. A >40 Å failure exposed the need to match the cavity to the prepared chain. A second run uses the highest-ranked chain-A pocket, with no query coordinates used for box placement. MET nucleotide/metal chemistry and KRAS nucleotide/Mg states require deliberate, validated preparation.



### Independent ranking and pocket-conditioned activity

The published 589-structure kinase cross-docking data were used to test a histogram-gradient-boosted pose ranker. Inputs were published POSIT score/probability, fingerprint and shape similarity, and MCS coverage. Test targets and their scaffolds were excluded from fitting. The broader held-out set included BRAF, BTK, MAP2K1 and TRKA, with 5,393 poses over 150 query groups. **79.3%** top-one success exceeded **76.7%** for POSIT probability and **62.7%** for published docking score alone. The sampled oracle reached 86.0%. This validates an improvement on the published metadata and selected cohort. Vina does not provide POSIT confidence, so that model is not deployable in Mitsukeru's native path.

The geometry-only transfer study was designed to avoid backend-specific score features. The Cartesian SDF and CSV disagreed in sequence at record 196. A retry joined unique numeric score signatures and ligand graph identity, rejected ambiguous matches and checked receptor-frame geometry. It identified 13,690 metadata matches, but frame filtering and eligibility left only 181 poses, including 32 fit and 31 validation. This failed the preset sample gate. No model was fitted on mismatched pose labels. The data integration problem is a real gap in a native portable learned ranker.

The public Kinodata3D archive supplied matched pose and activity evidence. A CPU ablation compared a ligand fingerprint + target model, the same inputs with element-pair distance-bin counts, and a pose + target model. ChEMBL confidence 9, receptor-frame geometry, label agreement, and global scaffold exclusion governed admission. IC50 and Kd remained separate labels. The reported pIC50 endpoint provided 7,828 fit, 1,826 validation and 1,950 test pairs. The reported pKd endpoint provided 206/30/27.

| Test endpoint | Ligand + target RMSE | With pose features | Pose + target only | Decision |
| --- | ---: | ---: | ---: | --- |
| pIC50, 1,950 pairs | 0.877 | 0.872 | 1.010 | Small pooled change, with some target rows worse. Native pose transfer unverified. |
| pKd, 27 pairs | 1.263 | 1.293 | 1.326 | Pose features worsened held-out Kd estimation. No production substitution. |

The native Vina score, exact-Kd estimator, modeled pIC50 and geometric pose quality remain distinct. The test suggests that adding coordinates alone is insufficient. Assay identity, pose quality and transfer across receptor/chemistry determine whether structural features help. A future promotion needs aligned source records, native pose compatibility, stronger tests, and reproducible gains relative to the current ligand/target baseline.


### Candidate design, selectivity and ADMET

The live design tool attaches one marked `[*:1]` on a scaffold to one on each fragment, validates chemical valence, deduplicates products, and shows rule-of-five and PAINS diagnostics. It provides explicit chemistry choices beyond single-atom substitutions. The separate BRICS experiment used eight measured EGFR-active Davis seed molecules, decomposed and recombined their fragments and produced 80 valid structures distinct from the seed panel. Seventy-seven fell inside the existing biochemical binding classifier domain; three were withheld. The library is importable. Dataset novelty does not establish patent novelty, synthesis, bioactivity or experimentally confirmed hits.

For exact Davis compound and target matches, the workbench shows measured selectivity ratios. Preference for a target is Kd(other)/Kd(target). A value at 10,000 nM is conservatively treated as a lower bound. Two censored values cannot determine the ratio. Gefitinib illustrates the measured record: EGFR 1 nM and ERBB2 3,500 nM in that panel. This is evidence about one assay and source. A same-panel held-out nearest-neighbour model scored only 15 of 725 eligible comparisons from three compounds. That coverage is too small to serve. PKIS and Kinase-Bench were investigated for expansion. Synthetic decoys are not matched measured inactivity.

For ADMET, scaffold-disjoint training selects compact logistic models on circular fingerprints, molecular descriptors or both. A validation-derived similarity domain controls abstention. The labels and margins are specific to the source dataset. There is no calibrated patient exposure or toxicity probability.

| Endpoint | Held-out count | Balanced accuracy |
| --- | ---: | ---: |
| Human intestinal absorption | 92 | 92.3% |
| Blood–brain barrier penetration | 365 | 86.5% |
| Drug-induced liver injury label | 73 | 81.1% |
| CYP3A4 inhibition | 2,129 | 78.9% |
| Original hERG internal test | 75 | 65.8% |
| Original hERG transfer to Karim | 12,080 | 57.7% |
| Larger Karim fit, external legacy transfer | 607 | 71.1% |

The original hERG call was withheld after weak external transfer. The new fit excluded every legacy test scaffold before training on Karim, selected from Karim validation and cleared a predefined external gate. External sensitivity was 54.1%, specificity 88.1%, and AUC 0.811. Accordingly the new workbench policy can show a screening alert, while below-threshold and out-of-domain results remain inconclusive. This is a risk flag for follow-up. Full ADMET requires additional endpoints and validation.



## Corrections to the historical phase evidence

The earlier 20-reference terrain and field figures above are historical. Actual later calculations added 66 cavities for MET 8AU3, MET 6SDE and KRAS 7RPZ. The current inventory is 23 references, 1,091 cavities and 998 resolved solvent paths; 93 remain unresolved. All 23 have prepared APBS fields. Twenty original fields used pH 7.4, 0.15 M monovalent salt, 298.15 K, protein dielectric 2 and solvent dielectric 78.54. Eight analytical charge controls showed about 0.11% numerical error under those conditions; they do not validate all protein preparations. Water, ligands, ions, incomplete and nonstandard residues may be omitted. Added field timings were 34.57, 17.88 and 9.65 s for 8AU3, 6SDE and 7RPZ on the recorded host. The 1.0 versus 0.75 Å EGFR depth grid comparison had 18 jointly resolved pockets, median difference 0.38 Å and maximum 1.10 Å.

All 23 local coordinate hashes matched manifests; fresh public downloads matched all 13 experimental PDB files. Ten predicted sources were locally hash checked but not freshly downloaded. The earlier exhaustive coordinate/graph audit checked 2,242 referenced-file hashes, 120,353 selected atoms, 14,872 polymer Cα residues and 66,978 graph edges. Source-bound SIFTS sidecars now map experimental author-chain/residue/insertion identifiers to canonical positions while marking construct differences, partner and unmapped residues. They bind coordinate, SIFTS XML and canonical-sequence hashes. No coordinates are altered or invented. Five focused mapping tests, nine existing phase-3 contracts and seven geometry tests passed; an isolated HTTP and browser check showed KRAS 7RPZ A:12 canonical G, coordinate D, construct difference Yes. Unmapped and unobserved residues remain explicit.

A Windows cancellation defect once allowed a descendant to outlive terminal state. The repair censuses job members, terminates the process group, holds and waits on native handles, and fails on cleanup timeout rather than announcing success. Twenty process-tree stress repetitions and phase closure/barrier cases passed a 37-test run; a subsequent 75-test combined run passed. This is bounded system evidence, not a universal operating-system guarantee. Default jobs have no fixed 45/90-minute deadline, two-thread limit or 2/4 GB per-job cap. Administrator caps and critical-memory protection remain distinct. Generic interrupted numerical work is not automatically resumed.


## Phase 5 qualification, holdout and calibration

## Docking and first-pose ranking

MET preparation used chain A of 8AU3 and a 22 Å search box centered on the C-alpha coordinates of residues 1157, 1160, 1222 and 1230. Tepotinib was rebuilt from SMILES before search. The raw Vinardo ensemble ranked a 1.35 Å pose first and recovered a 1.00 Å best pose. A separate cross-docking control rebuilt 2WGJ crizotinib from SMILES and used the same 8AU3 receptor and box. The search did not receive the experimental crizotinib coordinates. Evaluation aligned the two receptors using 75 shared local C-alpha atoms at 0.57 Å alignment RMSD. The first Vina-ranked pose was 2.05 Å and the best was 1.71 Å. This improves on the previous 3DKC cross-dock (7.86 Å first, 4.56 Å best). It misses the first-pose 2 Å gate. Changing the receptor was a development decision, so this single challenge does not establish broad first-pose generalization.

The KRAS control uses noncovalent MRTX1133 and chain A of 7RPZ in the G12D GDP–Mg state. The box center uses C-alpha anchors 12, 61, 95 and 96. GDP and Mg are retained in the rigid receptor. Meeko's preparation log records unresolved protein residue templates and the cofactor typing is an experimental rigid approximation. The result applies only to this receptor state and ligand mechanism.

A native Vina refinement rejected a valid search output whose atoms extended beyond the local grid. The shared pipeline now skips this specific native rejection and records the rejected count. Other native errors still propagate. The coordinate-frame check explicitly matches retained cofactor heavy atoms. Protein contact summaries retain their protein-only definition.


## GPU

The fused OpenCL kernel performs rigid transforms, grid lookup and summation in one dispatch. It eliminates CPU construction and transfer of the full per-atom index matrix. On the Intel HD 520 it reproduced the top 100 CPU proposals for each tested batch, with maximum observed score error 0.000681. At 1,048,576 proposals the measured stage took 0.22 s on the GPU plus 13.31 s cold startup, compared with 53.90 s on CPU. At 16,384 proposals the startup would outweigh the compute savings. These were concurrent-host timings on one device and used an existing ERBB2 ligand as a numerical input. They establish a parity and speed result for rigid proposal scoring only. Flexible search and first-pose accuracy have separate promotion gates.

Fused GPU benchmark

## Affinity and chronological hit replay

The pKd experiment used 127 older fit rows, 24 older validation rows and 17 older calibration rows. It scored 82 rows from 67 scaffolds in the later publication cohort, excluding older scaffolds and overlapping source documents. The cut was 2017. Both models used the same rows and model family. The contact arm added 300 distance-binned atom-pair features from published poses. Validation selected tree leaf size. Calibration estimated the residual interval before scoring the later cohort.

| Metric | Ligand and target | Added contacts |
| --- | ---: | ---: |
| pKd RMSE | 1.826 | 1.805 |
| pKd MAE | 1.536 | 1.520 |
| Nominal 90% interval, observed coverage | 85.4% | 84.1% |
| Hit average precision at pKd 7 | 0.422 | 0.412 |
| Hits among the top five | 2 | 2 |

The paired scaffold bootstrap interval for contact-minus-baseline RMSE was −0.050 to +0.010. Neither model called any hits with its calibrated lower bound above pKd 7. These results do not support a production affinity change. The later set is unseen to these fitted models, but this public source was used in previous experiments and this is a retrospective replay. Published docking features also require validation on Mitsukeru-generated poses.


## Selectivity and prospective hits

The fixed PKIS2 predictor was recalibrated on 105 PKIS1 compounds and evaluated on a scaffold-disjoint holdout of 102. A one-alert-per-compound rule with a 50-point predicted separation and similarity of at least 0.30 reached 17/26 correct on holdout (65.4%, Wilson interval 46.2–80.6%), compared with 24/57 correct (42.1%) under the prior threshold. Its lower confidence bound missed the 65% gate. These are descriptive intervals with potential within-scaffold correlation. Production still limits this evidence to matched measured profiles.

For prospective confirmation, the frozen EGFR WT panel contains six ranked and six randomized, scaffold-distinct candidates. The protocol includes experimental controls, a direct Kd endpoint, fixed evaluation rules, a blinded sample file and a separate private allocation checksum. Experimental measurements are pending. Do not reuse a scored holdout for promotion after recalibration.


## KRAS sampling diagnostic and software verification

The full fresh-conformer KRAS run completed with 11.15 Å first-pose RMSD and 5.60 Å best RMSD. No sampled pose reached 2 Å. All crystal ligand atoms fit within the search box. A separate local-only run started from the crystallographic ligand as a positive control and stayed within 0.40 Å. Its Vina score was −15.113 versus −9.180 for the strongest fresh-search pose. This distinguishes a demonstrated sampling problem for this case from a claim that the prepared receptor cannot support a native-like pose. The geometry-seeded control is excluded from docking success statistics. At this stage KRAS promotion was withheld; later state-specific development and fixed-site work superseded this earlier routing status.

All 12 focused Phase 5 regression tests passed, including a reproduced native grid-boundary rejection. MET's first raw Vinardo redocking pose passed all PoseBusters checks, including the RMSD check. Its cross-docking result is tracked separately.


## Direct KRAS search and larger potency holdout

Changing the global scorer from Vinardo to Vina, with the same GDP–Mg receptor and lowest-energy fresh conformer, recovered MRTX1133 at rank one with 1.23 Å RMSD. The pose passed all PoseBusters checks. The scorer change followed inspection of the failed Vinardo run, so this is a development redock. MET's crizotinib cross-dock passed all PoseBusters checks at rank two. Its first pose stayed outside the 2 Å cutoff.

The pIC50 experiment used 5,494 fit, 1,322 validation, and 1,456 calibration rows. The chronological holdout included 2,927 rows across 1,379 scaffolds. Adding contacts reduced RMSE from 1.205 to 1.162. The paired scaffold bootstrap interval for the change was −0.059 to −0.029. Hit average precision increased from 0.781 to 0.808 and hits among the top 147 increased from 136 to 142. The nominal 90% prediction interval covered 80.5% with contacts, up from 76.5% and still under target. The contact model made 48 conservative hit calls, of which 47 were positive, at low coverage. These retrospective pIC50 results support further transfer testing. They do not establish a pKd gain or demonstrate the same performance on locally generated poses.


## Later potency recalibration and KRAS cross-dock

Keeping the original pIC50 predictors fixed, a separate replay estimated fresh radii from 1,524 rows dated 2017–2019. It evaluated 1,312 later rows on scaffolds excluded from the new calibration set. Contact-model interval coverage improved from 79.3% to 87.3%, with 34 confirmed hits among 35 conservative calls. The refreshed ligand-only model reached 87.1% coverage with 5 confirmed calls. The improvement shows that recent calibration mitigated undercoverage. The aggregate original holdout had already been inspected, and production promotion still requires a newly collected independent test.

The KRAS 7RT1 compound-15 challenge used the fixed direct-Vina arm with the 7RPZ receptor and a new conformer generated from component 7L8. The protocol saved receptor and box hashes before search. The experimental pose was aligned only for scoring and the first pose reached 1.79 Å. This is a different ligand from the same medicinal-chemistry series. It tests transfer within the G12D GDP state and series. It leaves generalization to unrelated scaffolds and nucleotide states open.


The rank-one KRAS cross-docked pose passed all PoseBusters checks. The full Python regression suite passed all 162 tests. The browser reference catalog still uses its existing qualified references. Adding a mutation-specific entry requires explicit genotype and nucleotide-state routing and corresponding workbench validation.


A post-hoc direct-Vina MET run on the same crizotinib case reached 2.58 Å at rank one and 1.96 Å best. It did not improve on the original state-matched cross-dock. The benchmark keeps the 2.05 Å first-pose result and the rank-two PoseBusters pass.

MET direct-search diagnostic

## Phase 5 independent benchmark and calibration follow-up

## Protocol

All three size tiers are nested within each endpoint. They show what changes as additional held-out cases are added. They are not independent repetitions. Counts refer to distinct PDB entries, compounds, or compound–target pairs as specified. Public experimental outcomes served as retrospective labels. Production model promotion requires the endpoint-specific evidence in addition to a completed run.

Exa identified the raw LINCS/UNC assay archive. The archive reader validated HTTP ranges and ZIP CRCs and extracted the measured single-dose table and 56 original Kd files without downloading the 28.6 GB archive. Firecrawl identified the D3R challenge and published kinase cross-docking resources. D3R's principal kinase test targets do not match the frozen v2 affinity rows. A separate Binding MOAD screen found only three exact Kd records by PDB membership for the supported v2 targets before stricter receptor and scaffold checks. It was insufficient for calibration.


## Selectivity

The locked model predicted the strongest pair among measured WT targets per compound. Exact 1 µM records were kept and previous PKIS1 and PKIS2 scaffolds excluded. No missing values were imputed. The distinct calibration set had 17 compounds. No rule passed the minimum-call and precision-interval requirements.

| Tier | Compounds | Correct alerts / calls | Precision |
| --- | ---: | ---: | ---: |
| Small | 6 | 1/1 | 100% |
| Medium | 13 | 1/3 | 33.3% |
| Large | 26 | 3/5 | 60.0% |

The largest tier's descriptive Wilson interval was 23.1–88.2%. Balanced directional accuracy on its strong measured effects was 75.0%, while strongest-pair mean absolute error was 37.08 percentage points. Directional accuracy and precision of emitted alerts are separate. The measured evidence remains available. The predicted alert gate stays closed.


## Frozen Kd model

Raw nM Kd records used exact WT labels and excluded scaffolds from the archived affinity cohort and earlier pKd evaluation. At the largest tier, the frozen model's pKd RMSE was 1.045 and thresholded hit accuracy was 80.0%. There were three positives. Balanced accuracy was 76.2% and average precision was 0.756. The model made zero interval-supported hit calls.

| Tier | Compound–target pairs | pKd RMSE | Hit accuracy |
| --- | ---: | ---: | ---: |
| Small | 2 | 0.707 | 50% |
| Medium | 5 | 1.075 | 80% |
| Large | 10 | 1.045 | 80% |

The calibration splits contained three bias-fit and nine interval rows before grouping by scaffold. The specified minimum independent scaffold support was absent. The released calibration was therefore not changed.


## Prospective and GPU readiness

The EGFR pilot now has a masked readout template and a CLI to lock and score the readout against the frozen allocation. A synthetic fixture exercised confirmed hits, censoring at 100 nM, both six-sample denominators, and checksum tamper rejection. No prospective measurement was produced. Twelve real assay rows and laboratory QC are still required.

The present Windows host has Intel HD 520. The prior pinned upstream flexible GPU executable stopped at NVIDIA platform selection. The Intel hybrid ran but failed pose quality. These results leave full flexible GPU qualification open. The released docking routes use their validated CPU protocol.


## Fresh DockGen cohorts

The locked protocol selected four validation and 12 distinct test entries from the official DockGen splits. It excluded the prior experiment's PDB IDs and restricted the ligand domain to 10–30 heavy atoms and up to five rotatable bonds. A precomputed P2Rank model used the protein-only input. Vina used a fresh CCD-derived conformer and the top receptor-predicted site. Reference coordinates were read after each prediction had been saved. All 12 cases were scored. The success criterion was a PoseBusters-valid pose with symmetry-aware RMSD at most 2 Å.

| Tier | Test complexes | Valid rank one | Valid at any rank |
| --- | ---: | ---: | ---: |
| Small | 3 | 0/3 | 0/3 |
| Medium | 6 | 0/6 | 1/6 |
| Large | 12 | 1/12 | 4/12 |

The 12-case first-pose estimate was 8.3%, with a descriptive 95% Wilson interval of 1.5–35.4%. Native preparation and search consumed 1,295 aggregate case-seconds across the test jobs. The pocket-probability gate accepted no threshold on the four validation cases. The highest P2Rank box covered at least 90% of native ligand atoms in 7/12 cases. Top three covered 9/12 and top five covered 10/12. These are localization diagnostics, not docking successes. A reference-free PoseBusters pass over the first six predictions retained 1/12 successful first poses while abstaining in two cases. Conditional precision was 1/10. The filter did not improve rank-one success.


## Workbench assay evidence

The workbench exposes matching measured LINCS/UNC responses for 43 exact compounds, including the independently partitioned compounds above. Responses retain the source percent-control scale at 1 µM. They are separate from PKIS2 inhibition percentages and Davis Kd ratios. The live API verified an exact WT match and withheld the result for an EGFR mutant. Chromium verified the displayed number and source link. The internal verification study was archived.


Only four of the 12 test ensembles contained a physically valid near-native pose. Even an oracle ranker on those fixed ensembles could therefore score at most 33.3%. Two post-hoc reruns used the reference to identify a covering alternate P2Rank site. They recovered valid rank-four poses for 4oal and 3uni. Best sampled RMSD was 1.44 Å and 0.38 Å, respectively. These results locate failures in site selection as well as downstream ranking. They are excluded from the blind score.

Alternate site diagnostics

The reference-free physical filter also kept rank one for both alternate-site diagnostic runs. It did not promote either correct rank-four pose. Alternate-site filter results

## Coordinate provenance

The live v2 catalog includes 13 experimental depositions and ten separately marked AlphaFold predictions. The browser verified the 7RPZ coordinate hash, and three archived files matched fresh RCSB downloads. Mol* renders the archived coordinates. Deposited ligand contacts and typed residue graphs are computed from the selected coordinates using explicit geometric rules.

## Remaining qualification criteria

- Unknown-pocket docking needs both broader pose coverage and independent rank-one gains. The next comparison should freeze top-site versus multi-site search and a reference-free ranker before scoring a new cluster-disjoint receptor and ligand set. Report site coverage, any-rank recovery, valid rank-one rate and elapsed time separately.
- Flexible GPU search needs matched seeds and docking inputs on supported hardware. Qualification requires comparable first-pose and any-rank accuracy plus a repeatable end-to-end speed gain against the existing CPU route, including preparation and device overhead.
- Selectivity requires more measured, dose- and assay-matched held-out kinase profiles to calibrate an alert threshold at a useful coverage. Keep measured and predicted outcomes separate.
- Pocket-conditioned affinity requires scaffold-disjoint gains with locally generated poses on new measured Kd. Compare the paired error against a matched baseline and report coverage of successfully docked pairs.
- Prospective hit validation requires the twelve blinded experimental readouts and assay QC under the existing EGFR protocol.

## Transfer to Windows-generated poses

This post-hoc comparison reused the previously scored LINCS affinity rows. The two matched ExtraTrees fits used 127 historical Kinodata pKd examples with all scaffolds represented by the ten LINCS test pairs excluded. Both fits used the same molecular fingerprint and target features. The experimental branch added element-pair contact counts within 9 Å from the local first pose, binned at 3.5 and 6 Å. Native Vina produced 9/10 usable poses from archived receptor structures. Exclusions: KIT: Specify stereochemistry before preparing a docking ligand.

Paired pKd RMSE was 1.413 for ligand and target features and 1.378 with local pose contacts. The matching MAEs were 1.220 and 1.206. The RMSE difference was -0.035, with a descriptive 95% bootstrap interval of [-0.133, +0.021] across 5 scaffold clusters. This small, reused cohort cannot qualify pocket contacts for production affinity.


## Software verification

The first full run had one transient Windows archive-worker AccessDenied error. Its focused rerun passed. The process cleanup path now allows an exiting process a bounded wait to signal its handle after a suspension failure and continues to fail closed for a live inaccessible process. The full rerun passed all 162 tests. The Chromium LINCS evidence check passed independently.


## Phase 5 follow-up on the five qualification gaps

## 1. Pocket localization and pose sampling

CoBDock combines independent cavity detectors and docking methods. CB-Dock2 searches multiple cavities and can use homologous templates. Mitsukeru's low-dependency experiment holds the receptor, ligand, box size and Vina backend constant and searches the first three P2Rank sites. This isolates search coverage before introducing extra detectors, templates or a larger search depth. The replay uses already scored cases and cannot qualify a release. A new release benchmark needs an untouched, pocket-cluster-disjoint set, with the receptor state and cross-dock versus redock scenario reported.


## 2. First-pose ranking

The CPU experiment compares single-site Vina, multi-site Vina, multi-site Vina with a receptor pocket prior, and the same prior plus the existing contact graph. The score is E + 0.6 × [-ln(max(0.01, pocket probability))] - w × contact, with w equal to 0 or 1. The contact feature uses saturated residue contact degree, directional enclosure and a close-clash penalty. Vina energies, the prior and geometry coefficients are heuristic scores. They have no thermodynamic or calibrated probability interpretation. Ranks and pose hashes are saved before scoring. The endpoint is symmetry-aware RMSD at most 2 Å plus PoseBusters validity. Reporting any-rank coverage separately prevents improvements in sampling from being attributed to the ranker.


## 3. Flexible GPU docking

The matched verifier checks identical locked inputs, complete CPU and GPU pairs, positive end-to-end time, and pose outcomes. It aggregates repeated seeds by case, compares speed with an exact sign test, and fails the proposed gate on any loss of a CPU-valid first pose or any-rank recovery. The proposed gate uses at least 12 distinct cases and three repeats, at least eight cases with a valid CPU first pose, median speedup at least 1.2 and one-sided sign-test p < .05. These are engineering promotion rules, not published effect estimates. Test warm-up and cold-start runs separately. Record the adapter, driver, binary and configuration. Published NVIDIA/AMD results do not establish performance on Intel HD 520. The verifier's synthetic success, quality-loss and digest-mismatch controls are software tests only.


## 4. Affinity and selectivity

The pKd experiment treats pose as an uncertain input. It predicts the same biochemical endpoint from each of the first five usable local poses with the existing matched contact model, then aggregates by median. This is a CPU ablation inspired by work that explicitly uses pose quality in kinase affinity models. It does not reproduce a multi-objective neural model or test fresh labels. Maintain separate endpoints for Kd, single-dose binding, and catalytic inhibition.

The paired-neighbour experiment trained from 639 PKIS2 compounds with complete profiles. It predicted the strongest kinase contrast using at most eight analogues and cubed Morgan-Tanimoto weights. A minimum of three analogues at Tanimoto ≥0.35 gave usable support on only 2 of the 26 prior LINCS test compounds. One of the two alerts was correct at the fixed 25 percentage-point threshold. This was worse than the prior 3/5, with lower coverage, and is not suitable for promotion.


## 5. Prospective EGFR hit validation

The frozen six-versus-six pilot is an initial yield estimate. Under hypothetical 65% versus 15% true hit rates and a two-sided Fisher test at 5%, its exact power is about 15%. The calculation enumerates independent binomial hit counts across both arms. The laboratory needs to supply blinded readouts from the specified assay. A dose-response curve or historical annotation from a different assay cannot close the prospective gate.


## Additional experimental results

The pKd ensemble covered nine usable pairs. RMSE was 1.413 for ligand and target features, 1.378 with rank-one pose contacts, and 1.401 with the median contact prediction across the first five poses. The respective MAEs were 1.220, 1.206 and 1.241. No affinity model change was promoted. Pose ensemble results

The Zenodo KCGS v2 workbook passed its published MD5 checksum. Inspection found mixed hit annotations and no per-compound, per-kinase complete percent-control matrix in the downloaded workbook. Missing target names cannot serve as negatives. Archived workbook · [Zenodo source](https://zenodo.org/records/7830352)

The EGFR private allocation digest matched its frozen checksum. Under the illustrative 65% versus 15% hit-rate assumption, a future 18-per-arm test would have about 84% exact Fisher power. This is a design calculation, separate from the existing 12-sample pilot.

## External source checks

The original HotSpot paper describes paired catalytic activity measured in one assay. The public PMC supplement link returned an HTML challenge on this machine, and the Europe PMC mirror rejected retrieval. No HotSpot observations were scored. If the table becomes available, evaluate it as a separate catalytic endpoint with scaffold exclusions and no inferred negatives. The KCGS workbook remains useful for measured-compound leads and assay provenance.

An independent kinase-focused ranking test can use the OpenKinome cross-docking benchmark. Its kinase state and ligand series annotations are useful for separating conformation failures from pose-score failures. Published GNINA is a candidate comparator on a compatible runtime. At that earlier stage GNINA and WSL were unavailable in the session; later CPU installation and checks supersede that availability statement.


## Three-pocket retrospective docking result

The replay scored 12/12 prior test cases. Any-rank recovery was 4/12 for one pocket and 7/12 for three pockets. Additional preparation, docking and prediction took 1685.4 aggregate case-seconds on this run.

| Arm | Valid first pose |
|---|---:|
| site1-vina | 1/12 |
| multi-vina | 2/12 |
| multi-prior | 1/12 |
| multi-contact | 1/12 |

Additional recovered cases: 4oal_2_245_0, 6uqy_2_AT3_0, 3uni_1_SAL_0. The replay cannot qualify unknown-pocket release or establish independent ranking gains.


## Fresh three-case docking pilot

The same one-pocket and three-pocket Vina methods were frozen before prediction on three previously unused PDB IDs in the official DockGen test split. The prior and contact corrections were excluded. Additional ECOD pocket-cluster separation was unverified. All outputs were scored against deposited coordinates after rankings had been saved.

Valid first poses were 1/3 with one pocket and 1/3 with three pockets. Valid poses at any rank were 2/3 and 2/3, respectively. Wall time including acquisition, preparation, both search arms, and scoring was 400.3 seconds. The pilot cannot establish a dependable population improvement. Run errors are retained in the results and count against the denominator.



## Additional search and selectivity diagnostics

Native Vinardo searched two previously failed top pockets that covered the reference ligand, plus a fifth-ranked P2Rank pocket selected after inspecting the 2CDC reference. The first two cases had best RMSD of 2.97 Å and 3.48 Å. The fifth pocket recovered a 1.69 Å PoseBusters-valid pose at rank 20. This reference-guided diagnostic demonstrates a recoverable pose and a ranking miss. It contributes no new blind successes. The local PoseBusters installation was inaccessible during this run, so the diagnostic used a separate version 0.6.5 wheel verified against the PyPI SHA-256.

A paired biochemical selectivity check found six comparisons across two compounds in the previously scored LINCS Kd holdout. Five measured differences were at least one pKd unit, equivalent to tenfold Kd. None of the predicted differences reached that magnitude. MAE was 1.020 delta-pKd. Comparisons share compounds and cannot support a release precision estimate. The independently calibrated alert gate remains open.


Native Vinardo rescored 676 fixed poses across all 12 replay complexes. Vina selected two valid first poses, Vinardo selected one, and the unweighted Vina/Vinardo mean selected two. The experiment uses existing labelled ensembles and supplies no independent ranking gain. No scorer was promoted.

Vinardo pose rescoring

## Receptor integrity, learned ranking and hardware contact batches

Two historical DockGen inputs reused chain IDs for spatially distinct assembly copies. Meeko produced empty PDBQT files, and Vina nevertheless returned poses. Those two results are workflow failures in the original 12-case denominator. The native docking entry point now rejects receptors without heavy atoms. A targeted test verified rejection before the executable starts. The repair assigned separate chain identifiers while preserving coordinates. Both cases prepared and docked successfully, but the top P2Rank centers remained 45.42 and 57.02 Å from the reference ligand centroids. Neither corrected run recovered a physically valid pose. These reruns are retrospective.

The logistic reranker learned from fixed Vina and Vinardo score offsets and pose and site ranks. After excluding the two empty-receptor complexes, leave-one-complex-out cross-fitting put 2 of 10 valid poses first, tied with Vina. Seven of ten had a valid pose somewhere. The old cohort was already examined and supplies no independent qualification.

The WebGPU kernel now caches the pipeline and reuses receptor storage across batches. On Intel HD 520 it exactly matched per-atom CPU contact counts for 34,159,578 heavy-atom pairs from ten real archived complexes. Aggregate first batch per receptor, including one device pipeline compilation, uploads and readback, was 106.8 ms versus 452.5 ms for the browser JavaScript reference. Warm batches totaled 40.2 ms. This measures contact counting and includes no flexible search or CPU Vina runtime. The comparison used a JavaScript CPU reference. No live routing decision is supported by this kernel test alone.

Direct same-panel Davis Kd contrasts reduced the paired LINCS error from 1.146 to 0.396 delta-pKd on the three comparisons with enough analogues. It abstained on the other three comparisons. The comparison reuses a two-compound cohort. It supports further testing, and remains insufficient to release alerts. There is no new evidence of pocket-feature affinity improvement.


## Phase 5 repair: implementation, experiments and decisions

This supplement records the latest completed repair work in the E: project. Read it with the comprehensive V2 audit, which describes every phase, the original 730,433-parameter engine, the new 744,449-parameter affinity circuit, training equations, data splits and earlier experiments. Wet-lab validation is deferred at the user's request.

## Current outcome

Official GNINA CPU inference now runs on this computer. MET and KRAS have real computed pocket maps, the production browser uses verified docking coordinates for WebGPU contact inspection, and the preset-site workflow has been repaired. Scientific performance remains mixed: the oncology shortlist improved, but unseen pose recovery and useful calibrated selectivity remain inadequate for declaring all Phase 5 goals achieved.

| Test | Baseline | New result | Meaning |
|---|---|---|---|
| Oncology replay, physically valid near-native first pose | 9/11 | GNINA fast 9/11 | Aggregate tie. ALK improved; AKT1 worsened. |
| Oncology replay, valid pose within first three | 9/11 | 11/11 | Better shortlist on archived ensembles, not independent unseen accuracy. |
| Median first-pose symmetry RMSD | 1.1332 Å | 1.0968 Å | Small median improvement. |
| New six-case transfer, valid first pose | Vina 0/6 | GNINA 1/6 | Weak generalization; two chemistry evaluation failures retained. |
| Any valid sampled pose in that transfer test | 1/6 | 1/6 | Reranking cannot recover a pose absent from the ensemble. |
| Higher-effort development search | 1/6 | 1/6 | More search improved one pose's RMSD but recovered no new complexes. |
| New terrain on MET 8AU3, MET 6SDE, KRAS 7RPZ | Missing indexed cavities | 66 cavities; 60 resolved depths | Actual fpocket output and whole-reference solvent paths. |
| PKIS2 paired-selectivity MAE | 21.880 percentage points | 18.243 | Retrospective error reduction of 16.6%; uncertainty still prevents reliable novel alerts. |
| Davis paired-selectivity MAE | 1.318 delta-pKd | 1.227 | Small gain with uncertainty spanning no improvement. |

The eleven-structure oncology replay scored 366 poses in 159.36 aggregate seconds. This is rescoring time, not a matched end-to-end docking acceleration claim. The separate six-case transfer scored 658 poses.


## Matched larger-ensemble result

The official default three-model GNINA ensemble completed all eleven archived oncology structures and 366 identical input poses. Valid first-pose recovery rose from Vina 9/11 (81.8%) to default-ensemble 10/11 (90.9%); fast GNINA was 9/11. Both learned variants recovered valid poses within the first three for 11/11, versus Vina 9/11. The default model gained EGFR 2ITY and ALK 2XP2, while losing AKT1 4EJN relative to Vina. Its median first-pose RMSD was 1.0968 Å versus Vina 1.1332 Å.

Default scoring took 635.86 aggregate seconds, versus 159.36 for the fast scorer on the same input sets, approximately 3.99 times as long. This sequential local comparison includes system load differences and excludes full preparation/search time. The result supports spending more computation on an ensemble where suitable; it does not establish 90.9% unseen-target docking accuracy or assay affinity accuracy. These are previously qualified ensembles with known labels, and all contain a valid pose.


## Architecture and why each calculation exists

The engine separates chemical identity, receptor/state selection, site proposal, conformational search, physical validation, pose ranking, assay-specific affinity and selectivity. A binding cavity is not proof of affinity; a docking score is not measured Kd; an active compound need not be selective. Separate metrics prevent one attractive number from hiding another task's failure.

For N matched heavy atoms, RMSD = sqrt(sum_i ||x_i - y_pi(i)||² / N), minimized over chirality-preserving chemical symmetries in the receptor frame. The ligand is not independently aligned to its reference, which would hide placement errors. A successful pose must also pass the recorded physical checks. Any-rank success measures sampling potential; top-k success measures whether the ranker exposes it.

Phase 1 supplies verified inputs, native workers, cancellation, archived receipts and machine-aware resource planning. Phase 2 binds an oncology target, structural state, pocket and compounds into a study. Phase 3 supplies real coordinate rendering, cavities, distance/contact graphs, hydropathy, electrostatic fields and geometric depth. Phase 4 predicts explicitly defined biochemical or variant endpoints with held-out labels and calibration. Phase 5 connects candidate generation, docking, pose inspection, interaction evidence and selectivity comparisons. The full audit describes these implementations and their limits in detail; these stages are not interchangeable models.

User-facing runtime, RAM and CPU-thread budgets remain absent. The scheduler responds to available hardware; scientific experiment settings such as search effort and number of sampled sites are recorded in provenance. They are not hardcoded 45-minute or two-core product limits.

## Official learned CPU scorer

The GNINA 1.3.3 executable is pinned by SHA-256 3340c1f49cd3c7c84d8699182a1c6af13c7fa2a22448d1204640446106f72172. The WSL Ubuntu adapter uses --no_gpu, --score_only and --cnn fast. Public NVIDIA runtime libraries are extracted from checksum-verified Linux wheels into E:. This executable needs those libraries to load even in CPU mode. It is an optional multi-gigabyte research dependency, not a small browser package.

The fast model uses published teacher/student knowledge distillation. Its learned weights are retained. XOR operations cannot reconstruct inaccessible learned parameters or guarantee the same predictions. The CNN pose score remains an uncalibrated ranking signal; CNNaffinity is not substituted for the separate assay-specific Kd estimator.

The adapter verifies executable, runtime and input hashes, finite coordinates, pose count, chemical identity and scores. OpenBabel can reorder atoms: preservation checks therefore require a chirality-preserving graph bijection with each heavy atom coordinate unchanged within 0.00011 Å, without fitting. Ranked outputs retain the original atom order. Six regression tests passed for atom reordering, translation rejection, individual atom motion, stereochemistry changes, NaNs and missing conformers.

Production Vina ordering has not been silently replaced by GNINA. The executable adapter and reproducible experiments work, but the tied first-pose replay and weak transfer do not justify promoting the new scorer as universally better.


## Blind evaluation and learning from failures

The new cohort uses six previously unused local PDB IDs from the official DockGen test split, representing five sequence groups. Sequence screening compares against previous local cohorts using BLOSUM62, gap-open -10, extension -0.5 and free terminal gaps. Identity includes internal gap columns in the aligned overlap. Comparisons require at least 70% shorter-chain coverage, with selected chains below 30% identity to the inventory. This does not establish exclusion from GNINA pretraining or all pocket-family overlap.

Protein-only P2Rank proposed up to six centers separated by at least 6 Å. Native Vina 1.2.7 used effort 8, up to twenty modes per site and one lowest-MMFF-energy conformer. All poses and learned rankings were saved before reference coordinates were evaluated.

Cases: 4tvd_1_BGC_4; 1uf7_1_CDV_0; 5fxe_1_CIY_1; 1uf8_1_ING_2; 6wyz_1_DGL_1; 4qo5_1_NAG_2. The 1uf8 reference stereochemistry conflicts with the CCD-defined locked ligand. The 4qo5 reference fails chemical template mapping. Both remain failures in the planned denominator of six. These are generic transfer probes, not an oncology-only benchmark.

After unblinding, four evaluable cases were diagnosed. Each had at least one proposed search box covering all reference heavy atoms. The follow-up reran five existing centroid-covering boxes at effort 32, including one additional prepared MMFF conformer, for six runs and 120 poses. Box selection used reference information, so this is explicitly retrospective development, not a deployable blind selection method.

Only 1uf7 recovered a physically valid near-native pose: rank 2, RMSD 0.24863 Å, versus the existing 0.70063 Å recovery. The other best RMSDs were 3.00819 Å for 4tvd, 3.13978 Å for 5fxe, and 2.00123 Å for 6wyz; its second conformer reached 2.74470 Å. The original success criterion was preserved, including the near-threshold failure. Greater effort alone did not close sampling or ranking.

These examined cases can inform development. They cannot be retrained and then advertised as unseen proof. Any recalibrated method requires another untouched cohort. Improvements below 85% remain useful; 85% is an aspiration, not a value written into the software or a reason to discard a valid gain.

## Real structures, terrain and workflow

The catalog contains ten target families and 23 distinct sourced structures: thirteen RCSB experimental references and ten AlphaFold predictions. The source audit verified hashes and established that none is the V1 1YCR demonstration structure. AlphaFold predictions and user-entered mutation annotations retain their proper scope.

New fpocket calculations produced 40 cavities for MET 8AU3, 18 for MET 6SDE and 8 for KRAS 7RPZ. All twenty earlier terrain entries are preserved. New terrain uses deposited full-complex coordinates, including their original ligands/cofactors, for visualization. This is distinct from the protein-only blind pocket-search experiment.

Depth uses continuous-coordinate atomic spheres, a 1.4 Å solvent probe, a finite 5 Å bulk envelope and Euclidean-weighted 26-neighbour shortest paths. Intermediate nodes must be clear at diagonal crossings. Resolution adapts to available memory and is recorded. Disconnected or unresolved paths remain unresolved. The new structures resolve 36/40, 16/18 and 8/8 depths; total indexed depth coverage is 998/1,091 cavities over 23 structures.

The fixed-site workflow previously required a saved pocket and WT even for qualified MET/KRAS presets, which could prevent docking. The repair keeps these cavities inspectable while preserving the qualified search box and receptor state. A previously saved incompatible cavity can be cleared through an explicit action. Backend state/hash guards remain authoritative.



## Completed electrostatic-field extension and interface checks

Real PDB2PQR/PROPKA preparation and APBS finite-difference calculations now cover all 23 catalog references, including the three added MET/KRAS structures. The added fields took 34.57 seconds for 8AU3 (129×129×97 grid), 17.88 seconds for 6SDE (97×97×97) and 9.65 seconds for 7RPZ (97×97×65). Their metadata records source hashes, charge assignments, solver inputs, units and omitted heteroligands/ions. They model standard protein electrostatics; they are not full-complex binding energies. The previous twenty-field index is preserved in phase5-terrain-expansion/electrostatics-index-before.json.

The actual Chromium regression passed KRAS 7RPZ G12D, MET 8AU3 Y1234E/Y1235E, MET 6SDE WT, and the ERBB2 3PP0 non-preset control. It verified inspect-only preset cavities, clearing an incompatible saved cavity, preserved qualified pocket selection and correctly formed docking requests. Requests were intercepted for this UI test; it did not execute new docking. A further real defect was fixed: submission errors were immediately overwritten by routine panel synchronization. They now remain visible.


## WebGPU contact execution

Completed docking receipts supply the exact archived receptor used by the interaction profiler and ligand coordinates. Tampered or unrelated records are rejected. A persistent worker reuses device, pipeline and receptor buffers, coalesces rapid pose changes and suppresses stale results.

The GPU counts heavy-atom contacts in Float32. Original coordinates remain Float64 on CPU. Threshold-adjacent values are flagged and recomputed on CPU, including equality and large-coordinate-offset cases. Absent GPUs and device loss fall back to CPU. The first measured batch selects the faster backend for that workload.

Precision and integration tests passed, including Intel hardware, absent-GPU and device-loss paths. A verified live case produced 57 contact pairs involving 25/31 ligand atoms. The prior real-coordinate batch checked 34,159,578 atom pairs. These results validate contact computation, not end-to-end flexible docking acceleration. No quantum computing is claimed.


## Affinity and selectivity

The affinity circuit uses fingerprints, target and state features. A viewer cavity does not make it pocket-conditioned. The earlier nine-pair comparison reduced RMSE from 1.413 to 1.378 pKd with pocket contacts, but uncertainty included no improvement. A dependable new pocket-affinity gain remains unproven.

The new paired-selectivity model compares same-assay target differences using scaffold-grouped train, validation, calibration and test sets. PKIS2 has 111 held-out compounds, 55 scaffolds and 3,108 correlated target pairs. Scaffold-macro MAE improved 23.906 to 19.175 percentage points; the paired scaffold-bootstrap difference interval was [-7.110,-2.508]. Strong-direction balanced accuracy improved 73.77% to 82.48%. These pairs are not independent compounds.

However, the 90% group interval radius was 94.822 percentage points, simultaneous scaffold coverage 87.27%, and qualified novel alerts zero. Davis used ten test scaffolds and 22 supported exact comparisons; the macro-error difference interval [-0.460,+0.174] included no gain. Seven exact calibration groups yield an unbounded selected 90% finite-sample interval. Model promotion stays disabled.

Production evidence matching separately fixed asymmetric charge-parent normalization, which missed five of 68 known Davis compounds. Stereochemistry remains explicit; ambiguous multi-organic mixtures abstain unless the exact archived formulation is supported. All 544 supported measured values were checked. This repairs real evidence retrieval without pretending to solve unseen selectivity.


## Verification record

The repaired build passed 20 Phase 5 unit regressions, 11 selectivity/contact endpoint checks, eight depth controls, nine physical-field checks and four actual-browser preset/non-preset workflow cases. The depth provenance test now requires exact catalog coverage and rejects duplicate/missing references rather than assuming twenty entries. Field checks verify source identity across all 23 references and finite signed values in all three new APBS volumes. A concurrent run briefly failed allocation guards under memory pressure; its log is preserved, and the isolated depth rerun passed without disabling those guards.


## Completed fresh oncology test

All predictions and learned rankings were locked before reference-pose scoring for JAK2 2W1I, BTK 4OT5 and TRKA 4PMM. These are previously unused local PDB entries and targets outside the live ten-target catalog. The cohort comes from the primary kinase benchmark's curated, resolved WT binding-site structures. This is cognate-receptor site-redocking, not cross-docking or proof of GNINA-training exclusion.

Native protein-only P2Rank three-site proposals, Vina effort 8 and the predefined fast scorer produced 162 poses. Vina selected zero valid first poses out of three; learned ranking selected one out of three. Two of three ensembles contain a physically valid pose. JAK2's valid pose moved from Vina rank 5 to learned rank 1. BTK contains a valid pose at native rank 2, but learned ranking chose a different pose with 2.58 Å RMSD. TRKA never sampled a pose within 2 Å; its best RMSD was 9.37 Å.

| Target | Best sampled RMSD (Å) | Valid Vina first pose | Valid learned first pose |
|---|---:|---|---|
| JAK2 | 1.641021926814421 | False | True |
| BTK | 1.3400346671227987 | False | False |
| TRKA | 9.374962350915393 | False | False |

The first evaluator failed to reconstruct JAK2 chemistry because coordinate-based bond perception gave an impossible nitrogen valence. The original evaluator and failed results are preserved. A separate corrected evaluator constructs the reference from official CCD atom-name bonds/charges, assigns stereochemistry from deposited coordinates, checks the graph against the prelocked ligand, then checks every unchanged pose with RMSD and PoseBusters. It did not change search, scores, cases or predictions. This evaluation repair is explicitly recorded after unblinding.

This small fresh test supports a real JAK2 ranking improvement, with BTK ranking and TRKA sampling failures retained. It does not establish a reliable population success rate or close the independent sampling/ranking gates.


## Remaining computational gaps

Scientific closure still requires better independent pocket/pose recovery, independently improved first-pose ranking, faster flexible search with retained quality, repeatable pocket-feature affinity gains and selectivity intervals narrow enough to support useful alerts. Laboratory validation is separately deferred. All original test failures remain visible.

Next-method candidates must be implemented and benchmarked: state-aware receptor ensembles, chemically appropriate conformer/protonation diversity, better site coverage and learned scoring evaluated on an untouched cohort. These are evidence-led directions, not promises that more mathematics or a different precision format guarantees a particular percentage.


## Build 2 affinity and measured HIT research

This is a retrospective scientific experiment, not independent blind validation or a production change. Phase4 cohort labels and chemistry had previously been explored. All subsequent comparisons, including the post-hoc kernel, are exploratory. Pose recovery was not used as a HIT endpoint.

The input is the archived ChEMBL exact biochemical Kd cohort (901 rows; 480 fit, 141 development, 118 calibration, 162 test). The new split keeps source-defined scaffold groups globally disjoint across targets and variants. The MLP updates parameters using backpropagation/Adam; selection by development RMSE preferred ridge (1.155 vs MLP 2.824). Test predictions and selected artifact were written before test metric computation. A deterministic rerun fixed constant-prediction reporting after initial test scores were computed, so the output is a reproduction, not a second blind experiment.

On 162 test rows across 57 scaffolds the selected ridge achieved RMSE 1.614 pKd, MAE 1.333, Spearman 0.310, compared with training mean RMSE 1.555 and MAE 1.319. Thus affinity accuracy did not beat this simple baseline. pKd >= 7 represents a measured Kd <= 100 nM, not cell efficacy: hit prevalence was 39.5%; AUROC 0.659, AP 0.579, balanced accuracy 0.654. Top 5% was 8 of 9 hits, enrichment 2.25 (small, pooled, and correlated set). A 90% scaffold-group maximum-error calibration produced +/-2.788 pKd, with 87.7% empirical simultaneous test-scaffold coverage; intervals remain too wide for routine decisions.

After viewing test outcomes, a stronger phase4-style target/variant-specific Tanimoto kernel was added, with its regularization selected by development RMSE. It supports 141/162 rows. On those 141, RMSE 1.384, MAE 1.146, Spearman 0.470, AUROC 0.766, AP 0.690, versus same-row ridge 1.635, 1.343, 0.344, 0.682 and 0.604. Top 5% kernel yielded 7/8 hits versus ridge 8/8. This is post-hoc evidence and cannot establish a blind gain. On 71 rows common to all methods, kernel RMSE was 1.214 versus ridge 1.327 and existing frozen production 0.953. This does not establish production superiority or a fair prospective comparison: the 71 contained 30 original training, 27 validation, 10 calibration, 4 old test rows, including 30 exact production training compounds. Twenty-one test rows lacked enough target/variant fit or development support. No model is promoted.

A label-free ChEMBL query for EGFR exact Kd nM records from 2024 onward returned 37 records and 11 unique compounds. Nine were exact compounds in the old cohort; two have both new identity and new scaffold. Assay variant and eligibility remain unverified; two molecules cannot establish external accuracy or enrichment. Outcome values were not downloaded during this initial metadata search. A larger independent, mutation-qualified matched-endpoint assay panel and fresh transfer evaluation remain necessary; strong-hit calibration and 21 unsupported rows also remain gaps. Matched selectivity retains the previous project's wide or unbounded intervals and no promotion; no fresh selectivity experiment is claimed.

Sources: ChEMBL API https://www.ebi.ac.uk/chembl/ ; binding-affinity leakage analysis https://pmc.ncbi.nlm.nih.gov/articles/PMC9850481/ ; clean split study https://www.nature.com/articles/s42256-025-01124-5 ; Davis https://doi.org/10.1038/nbt.1990 ; PKIS2 https://doi.org/10.1371/journal.pone.0181585.s004 . Firecrawl paper index also returned https://pmc.ncbi.nlm.nih.gov/articles/PMC10508770/ on kinase model generalization.


## Broader external metadata screen

An all-publication-year label-free ChEMBL search for exact Kd in nM across EGFR, ERBB2, BRAF, ALK and MET retrieved 1,876 records. After excluding records with metadata flags or obvious variant annotations, plus exact identities and Murcko scaffolds found in archived phase4, Kinodata, PKIS2 and Davis chemistry, 36 candidate target-compounds in nine assays remained. Every candidate assay has ChEMBL target confidence 8 and unspecified organism, below the archived phase4 confidence-9 qualification; annotations do not establish a WT sequence. Exclusion does not cover every other project model or dataset. These metadata candidates are not a qualified independent test; outcomes were fetched after predictions were frozen. The executable retrieval/screen scripts and external-metadata-screen.json preserve this search and its limits.


## Retrospective confidence-8 challenge

Predictions were frozen for 36 target-compound records before re-fetching outcomes. Subsequent lineage audit found all 36 Kd values already present in archived phase4 raw source responses; this is retrospective and cannot be called blind or independent, even though the candidates did not occur in the listed fitted/evaluation chemistry. All records retained exact Kd nM; organism and WT are not confirmed and confidence 8 is below phase4 qualification. Twenty-nine of 36 rows are BRAF. None is a prospective wet-lab observation.

On all 36 ridge RMSE was 1.082 pKd and MAE 0.964; the post-hoc kernel was 1.238 and 1.082. Production emitted 20 in-domain estimates, 13 out-of-domain estimates and 3 unavailable. On the common 20 in-domain records, production RMSE/MAE were 1.084/0.976, ridge 1.028/0.931 and kernel 1.001/0.866. These small selected subgroups have uncertain clinical or discovery relevance and no uncertainty estimates; they do not establish general improvement.

Measured pKd >=7 pooled ridge AUROC was 0.991, AP 0.989 and top-5% contained 2/2 hits (EF 2.25). These pooled HIT numbers are severely assay-confounded: one BRAF assay contains 15/15 hits, seven assays contain no hits, and only a two-record ALK assay contains both classes. They cannot establish within-assay HIT ranking or be treated as robust validation. Pooled metrics reflect differences across assay series, and early enrichment is based on just two records. No model is promoted.


## Single-assay LIT-PCBA ESR1 functional HIT experiment

The authors' LIT-PCBA AVE-curated ESR1 antagonist data (PubChem AID 743080) provides measured active and inactive classifications. This is a functional antagonist assay; binding Kd and clinical efficacy are different endpoints. The official source is https://lab.drugdesign.unistra.fr/datasets/lit-pcba/ and the paper is https://doi.org/10.1021/acs.jcim.0c00155. The public archive was downloaded to this directory. Duplicate canonical structures were merged; 8 source lines matched archived compound identities and 1,751 matched archived scaffolds, across the listed phase4, censored affinity, Kinodata, PKIS2 and Davis cohorts. This filter is not a complete audit of every possible project model. After filtering, 2,143 unique compounds remained. No artificial decoys or additional inactive subsampling were used. Prevalence describes this curated, filtered subset, not the underlying entire screen.

The predeclared SHA256 scaffold split provided 1,046 fit compounds (34 active), 354 development (6), 261 calibration (11) and 482 held-out test compounds (16), with 271 test scaffolds. A 1,024-bit Morgan-fingerprint logistic model learned by stochastic gradient and cross-entropy; alpha was selected by development average precision and sigmoid calibration fitted separately. Test member labels were not associated with test compounds for training, hyperparameter selection, calibration or test prediction; predictions and hashes were saved before scoring. The public archive itself contains labelled filenames, so this is a retrospective evaluation of a held-out partition, not a sealed external blind study or new wet-lab experiment.

The test classifier AUROC was 0.713 (scaffold-bootstrap 95% interval 0.520–0.857) and average precision 0.152 (interval 0.033–0.405), versus 0.033 test positive prevalence. The top 1% contained 2 hits in 5 (EF 12.05), and top 5% contained 4 in 25 (EF 4.82). Only 16 test hits and four top-5% hits make the estimates uncertain. Brier score was 0.03134, compared with 0.03209 for an oracle constant equal to the *test* prevalence; that oracle is descriptive and unavailable at deployment. At probability 0.5 the classifier made one positive call and balanced accuracy was 0.499. No reliable binary decision or broad calibration claim follows.

For the same 482 compounds, pre-existing frozen research pKd rankings yielded AP 0.056 for affinity-root and 0.034 for build2 ridge; neither placed a hit in the top 25. The existing production ESR1 affinity engine reports unavailable and has zero coverage; these are research model comparisons, not production performance. The split is after filtering against the old chemistry, but the classifier is trained on the same assay as its held-out test. Independent assay or prospective follow-up, additional positive scaffold groups, applicability-domain assessment and calibration validation remain open. No model was promoted.



The frozen ranker is available as the standalone research interface `mitsukeru/esr1_functional_research.py`; invoke it with the project science Python and a SMILES argument. It verifies the fixed model digest and returns an unthresholded ranking score, an explicitly research-only calibrated score, source/model digests, and an explicit unvalidated applicability-domain status. It does not return a clinical or binding Kd prediction or make a decision. It is available as an explicitly experimental ESR1 WT workbench action; it is not promoted to a general production HIT decision.

## Candidate workflow integration

An explicit ESR1 WT-only “Score functional antagonism” action appears in the candidate evidence panel for selected study molecules. It submits an isolated research job using a study-revision and candidate-bound snapshot, verifies and archives the model and original source archive, recomputes the returned score during receipt validation, and offers the saved receipt for download. The panel displays only the relative ranking score, source endpoint and the unvalidated applicability-domain warning; it does not display a threshold, hit call or probability and does not replace the production Kd or binding models. Wrong target, stale study, foreign candidate, invalid molecule and changed artifact are rejected. The existing job cancellation mechanism applies. Isolated backend lifecycle tests passed. A later real-browser check verified two-candidate ordering, receipt identity, selection and revision invalidation, and target scoping.


## Paired selectivity experiment

An executable paired kernel ranker and conditional calibration model were implemented and evaluated. The candidate is **not promoted**: it produced a small useful ranking subset, but worsened overall error and sacrificed simultaneous coverage. Original models, old test artifacts, common engines and live service were preserved.

## Same-data comparison

The experiment reuses the exact prior PKIS2 scaffold partitions: 352 fit compounds, 93 development compounds, 83 calibration compounds and 111 test compounds. Scaffold sets are disjoint. The test contains 55 scaffolds and 3,108 target-pair observations across eight known targets. These source data and test labels were already exposed in earlier work; this is retrospective internal evaluation, not a new blind cohort.

The endpoint is the difference in matched KINOMEscan percent inhibition at 1 micromolar, measured in percentage points. The optional normalized margin is exactly that difference divided by 100, not a probability. It is not a Kd ratio, affinity probability, or cellular selectivity estimate. A strong preference requires at least 25 percentage points of observed difference in the predicted direction.

| Method | Pair MAE, pp | Marginal interval coverage | All-pairs simultaneous scaffold coverage | Strong calls / 3,108 | Precision |
| --- | ---: | ---: | ---: | ---: | ---: |
| Existing 12-neighbor model, global scaffold maximum radius | 18.243 | 98.97% | 87.27% | 0 | — |
| Same old point model, independent endpoint intervals | 18.243 | 99.81% | 94.55% | 0 | — |
| New paired model, pair-specific marginal intervals | 18.642 | 94.76% | 45.45% | 17 | 17/17 |
| New paired model, pair and domain conditional intervals | 18.642 | 95.08% | 43.64% | 19 | 19/19 |

The conditional candidate made calls on eight test scaffolds: 0.61% pair coverage, with 3,089 pairs abstained. Strong-effect recall was 1.94%. The 19 apparently correct pair calls are correlated; eight supporting scaffolds do not establish a general 100% precision guarantee. Its scaffold macro MAE worsened from 19.175 to 19.817 pp. The original interval is deliberately broad because it targets simultaneous protection over all pairs in a scaffold. Replacing that protection with marginal pair coverage is a different uncertainty objective, not an equivalent calibration improvement. The internal gate requiring at least 20 calls over 10 scaffolds, adequate precision/coverage and no macro-MAE regression failed.

The baseline point predictions replay the existing frozen predictions within 8.36e-6 pp. Original source/model/selection/prediction hashes are checked before and after the experiment.

## Implementation and abstention

`scripts/build2_paired_selectivity.py` implements a direct target-pair local Tanimoto regressor. Each pair selects neighborhood size, similarity power and shrinkage to its fit-pair mean using development scaffold macro MAE. The domain threshold is selected only on development observations from a fixed quantile grid. The chosen threshold, 0.336575 maximum fit Tanimoto, is fixed before calibration or test evaluation.

Calibration uses the 90% finite-sample order statistic of scaffold maximum residuals separately for each target pair and each fixed domain stratum. A stratum without sufficient distinct calibration scaffolds produces an unbounded interval and abstains. This does not provide simultaneous kinome coverage or guarantees under chemical or assay shift. No score is presented as a universal probability. Target generalization is not tested; unseen targets return unavailable.

The research artifact is at `candidate.json`. The predictor explicitly distinguishes source-compound measurement retrieval from novel-compound inference. Its measurement lookup contains published source observations, including retrospectively evaluated compounds; those values never enter the fit or development selection for the held-out groups. Known source compounds are returned as `measured_same_assay`, never as model successes. Novel aspirin, caffeine and an alkane probe return out-of-domain abstention; no biological outcome is asserted for those unmeasured probes. Reversing target order reverses the margin and interval consistently.

The CPU1 run took about 20 seconds and peaked at approximately 76 MB working set. Six tests passed: finite calibration ranks, scaffold correlation counting, known measurements versus predictions, out-of-domain abstention, pair reversal, unknown targets, model tampering and split separation. Learned parameters, calibration strata and predictions are saved separately from `results.json`; no test-driven model or threshold retuning was performed. The repeat execution corrected interval-width reporting to the actual bounded [-100,100] endpoint, without changing predictions, selection or the gate outcome.

## Source and method audit


- The [original PKIS2 paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5540273/) reports single-dose competitive displacement profiling at 1 micromolar. The [published supplemental table](https://doi.org/10.1371/journal.pone.0181585.s004) is the already-local source. Single-dose inhibition differences cannot be converted into Kd ratios without additional measurements.
- [Conformal Risk Control](https://people.eecs.berkeley.edu/~angelopoulos/publications/downloads/conformal-risk.pdf) explains why calibration guarantees depend on exchangeability and the chosen loss. It does not make a conditional interval valid for arbitrary new chemistry. This implementation uses finite split-calibration quantiles, not a claim that it implements the paper's full risk-control algorithm.
- The [KCGS2 primary deposition](https://zenodo.org/records/7855618) was examined as a possible additional cohort. Its authors explicitly distinguish Nanosyn and DiscoverX panels, report mixed availability across compounds and provide a summary spreadsheet. The project already contains an older KCGS2 deposition and workbook. Neither changing deposition version nor treating summary target annotations as complete quantitative negatives yields a fresh homogeneous paired test. No new independent validation cohort was accepted or claimed.
- The [primary informer-set study](https://doi.org/10.1371/journal.pcbi.1006813) provides a practical direction for future work: measured target-specific informer compounds can condition ranking for a previously uncharacterized target. That requires genuine new assay measurements; those were not fabricated or substituted here.

The remaining requirement is an independently measured, lineage-audited same-assay paired panel with enough novel chemical scaffolds and strong margins to evaluate useful abstention. Wet-lab validation remains deferred. This experiment supplies a real research ranker and measured limitations, while leaving production selectivity qualification open.

## Build 2 acceleration qualification

The official default GNINA ensemble remains the scientific scorer. A separately locked runner can use the host-qualified CPU inference adapter. The distilled fast model fails the retrospective quality gate and is not promoted.

## Measured CPU results

All replays used the pinned official binary and all 5,199,679,834 bytes of binary/runtime artifacts were SHA256 checked. Inputs were the existing frozen blind pose sets, with no new query coordinates fetched. Every score-only output passed atom graph, chirality and fixed heavy-coordinate checks.

| Matched frame, order | Default CPU1 native wall | Default auto CPU4 native wall | Numerical/rank agreement |
| --- | ---: | ---: | --- |
| AurA-2j4z receptor 1, CPU4 then CPU1 | 43.598 s | 120.164 s | Full 40-pose order preserved; max CNN error 1.342e-7 |
| MAP2K1-6q0t receptor 2, CPU1 then CPU4 | 41.484 s | 64.427 s | Full 40-pose order preserved; max CNN error 7.45e-8; empirical energy error 0 |

The reversed order probe measures a 1.553x CPU1 speedup on this host. The first probe has a cold startup confound, and its 2.76x ratio should not be generalized. CPU1 is numerically close, not bitwise identical. Both top1, top5 and complete orders agree on 80 checked poses.

The first measured default CPU4 call took 181.533 s end to end, including 120.164 s for native WSL launch/scoring and roughly 61 s for runtime verification and other work. Repeating the identical content in the same verified process took 0.248 s including scored-file hashing, pose identity and coordinate checks. This is repeat-result reuse, not faster calculation on new poses. Existing build1 already batches all poses for each receptor frame.

`host-qualification.json` binds the selected thread count to the measured Windows host, processor, usable CPU count/affinity, thread environment and pinned runtime. On a different machine or environment the adapter calls the original machine-autodetected default scorer. It does not set a universal one-core limit. The separately locked runner must record `acceleration_policy()` and its source/evidence hashes before prediction. `acceleration_policy(require_qualified=True)` supports an explicit qualified-only request.

## Distilled model quality gate

The complete fast CPU1 replay scored 480 poses across 12 receptor frames and six frozen cases. Native scoring totaled 172.312 s. With the unchanged steric screen and rank/cluster function, default successes were 5/6 and fast successes 4/6. Original blind remained 2/3; confirmatory fell from 3/3 to 2/3. PIM1-2o64 changed to a failing 7.445 Angstrom top pose. This is retrospective evidence, not a new blind validation.

The single-frame fast CPU4 comparison also changed top1 and top5, with maximum CNN score difference 0.202895. Fast is an approximate distilled model and is not an exact accelerator. See `fast-cpu1-cohort/quality.json` for all cases and frame numerical comparisons.

## GPU boundaries

A fresh hardware WebGPU replay on Intel Gen9 checked 2,664,960 contact pairs from 40 frozen AurA poses, with zero mismatches. GPU dispatch/upload/readback took 11.4 ms initially and 4.2–5.0 ms on repeats, versus 44.3 ms for the JavaScript CPU reference. Device/pipeline/receptor setup added 629.7 ms; fresh browser setup added 60.423 s; complete observed wall time was 61.344 s. Only a persistent browser and repeated batches can amortize this startup. This kernel computes contact counts, not GNINA CNN scores or flexible docking.

Existing OpenCL evidence was retained, not repeated as a new docking success: `PHASE5-FUSED-OPENCL.json` shows a fast rigid proposal kernel with approximately 13.3 s startup, but `phase5-opencl-search-verified/benchmark.json` has top-pose RMSD 8.394 Angstrom and no recovered pose at 2 Angstrom. A fast proposal kernel is not validated end-to-end search. The native GNINA backend here remains CPU; no Intel WebGPU CNN implementation is qualified.

## Validation and integration

Eight tests pass, covering cache identity keys, corrupted cache rejection before launch, explicit invalid threads, rank changes despite tiny score changes, original-coordinate ranked output, rejection of distilled models by the default adapter, changed-host fallback and adaptive native fallback. Frozen blind and confirmatory source/input snapshots checked after the work have no mismatches. Native execution uses the existing Windows Job Object process group, and the retained `WSL-CANCELLATION-PROBE.json` confirms Linux compute exits with the matching launch chain.


## Workbench acceleration integration

The ensemble workbench route now loads the acceleration adapter through `scripts/workbench_acceleration.py`. The launcher supplies a trusted deployment root and archived qualification/evidence blobs. Submission archives the selected qualification and every evidence SHA256; source snapshots include the helper and the three frozen acceleration modules. Collection validates that the result retains the submitted proof and records the resolved thread decision and fallback reason.

The helper binds snapshot imports to the trusted deployment runtime only for the search context. It restores every modified module root, scorer binding and policy callback on completion or exception. Study request bodies cannot supply a runtime root or choose qualification files. Worker or administrator thread variables are preserved.

The actual worker environment was profiled separately, with `MITSUKERU_DOCK_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS` and `OPENBLAS_NUM_THREADS` all set to 4, matching the resource-controlled workbench launcher. On the existing 40-pose MAP2K1 receptor frame, CPU1 took 81.707 s and machine-autodetected CPU4 took approximately 72.472 s. The complete score order agreed and maximum CNN score error was 7.45e-8, but CPU1 did not improve elapsed time. Therefore `workbench-host-qualification.json` records `qualified: false`, and the workbench retains ordinary adaptive CPU inference. The earlier offline null-environment qualification is unchanged; its speedup is not claimed for the worker context.

Seven helper integration contracts and nine study ensemble contracts passed. They cover suffixless archived proof, evidence tampering, trusted runtime selection, source provenance, worker-environment fallback, preserved administrator settings, cleanup after exceptions, archived-proof launcher arguments, collector proof retention and existing ensemble/template behavior. No service was restarted for these tests. At the time of this integration record a complete native app job smoke test had not yet been run; consult final release verification for any later result.

No changes were made to `build2_gnina_acceleration.py`, `build2_gnina_cpu_adapter.py`, `build2_acceleration_policy.py`, frozen build1 engines, root benchmark runners or `resources.py` during integration. The worker-context evidence and qualification are separate files under this directory.

## Operational capability audit: from design to profiling

The existing `/api/design/fragments` contract accepts a supplied scaffold and a list of 1–200 supplied fragments. Each must be a connected valid SMILES with exactly one singly bonded `[*:1]`. RDKit joins the marked sites, sanitizes valence, rejects unresolved markers, deduplicates canonical identities and returns molecular weight, logP, TPSA, rule-of-five flags and PAINS alerts. It does not take a target, structure, pocket or terrain in this baseline contract. In an independent check using the packaged Python runtime, `c1ccccc1[*:1]` plus `CO[*:1]`, `CC[*:1]` and duplicate `CO[*:1]` produced `COc1ccccc1` and `CCc1ccccc1` exactly once each. This verifies a constrained enumeration path only; no reaction feasibility, lab synthesis, novel-compound activity or learned 3D pocket-conditioned generation follows from it.

A separately staged pocket-conditioned extension accepts the same 2D enumeration and an optional source-bound `{target, structure_id, pocket_id}`. It reads the hashed geometry and fpocket alpha spheres, builds up to four isolated-ligand conformers per product, searches 24 rigid orientations and up to 12 translation centers, then applies a minimum van der Waals distance ratio of 0.75, at least 80% heavy-atom containment, converged force-field geometry and a 20 kcal/mol sampled-conformer energy window. It records candidate 3D coordinates, geometry status, full nearby pocket-residue/proximity profile and source hashes. Polar proximity is not a directional hydrogen bond. Original bound organic ligands are excluded from steric screening, while retained non-water cofactors are screened. Waters, flexibility, full protonation and covalent chemistry are not modeled. Rejected or unsupported candidates remain in the result; no fit is forced. The historical bounded synchronous experiment limited a request to 24 unique pocket-screened candidates, 60 heavy atoms, 4,096 pocket spheres and a 60 Å pocket span; the original 2D enumeration accepts up to 200 fragments. The newer queued job removes that 24-product batch cap and the earlier hard 60-heavy-atom and conformer-radius caps; the existing 200-fragment-input limit remains, and unsupported or rejected results remain explicit. A failure within this finite search is not proof a molecule cannot bind.

A locked retrospective engineering comparison ran the same 12 small chemical products through six cavities: EGFR 2ITY pockets 1/2, MET 8AU3 pockets 1/2 and KRAS 7RPZ pockets 1/2. All 72 candidate–pocket pairs passed the declared geometry screen, independently checked against all receptor atoms for van der Waals/containment and SDF identity. A repeated EGFR run was deterministic. A deliberately defined center-only first-placement diagnostic passed 31/72; it is a diagnostic within the new search, not the earlier 2D method, which had no poses. CPU1 times by pocket were 29.40, 29.14, 35.41, 34.09, 20.88 and 14.70 seconds; observed peak was 157 MiB. Eleven unit and seven HTTP checks passed. The fpocket cavities were computed from deposited full complexes and may be ligand-influenced. The products are known small structures, there was no external binding-label test, and no full PoseBusters suite was run. Therefore 72/72 means only that these defined geometric filters passed; it is not 72 binding hits, synthesis success, a learned 3D generator, or a validated docking/affinity model. The local baseline without pocket remains 2D-only. A subsequent isolated Foundation→Workflow→HTTP design→study import and reopen check passed for EGFR 2ITY WT, KRAS 7RPZ G12D and MET 8AU3 Y1234E/Y1235E, preserving candidate identity and source hashes. This validates that bounded synchronous research workflow, not a docking or biological HIT result. A later real queued worker test accepted 200 fragment inputs that deduplicated to 30 products, processed and imported all 30 in 76.359 s, recorded progress and archived the input and scientific source. A separate cancellation completed in 0.157 s and published no receipt. This verifies that test workflow, not synthesis, docking quality or HIT accuracy.

For a supported receptor, the saved-study docking route binds candidate, study revision, source, receptor and pocket or state-specific fixed box to an isolated worker. The worker creates 3D conformers, performs native docking, validates the pose output and writes ranked SDF plus interaction artifacts and a receipt. Per-pose profiling uses receptor–ligand heavy-atom contacts ≤4 Å, a severe-overlap diagnostic below 0.75× summed van der Waals radii, and element-pair counts ≤12 Å. Optional contact Jaccard diversity does not erase the full score order. A final Windows execution completed 40 native docking poses for a gefitinib control and verified the receipt; the separately reported retrospective EGFR holo-redock had 3.05 Å top and 1.51 Å best, so operation is not equivalent to reliable first-pose recovery. Scientific evidence for unseen pockets and HIT enrichment is described in the respective benchmark sections, not inferred from job completion.

## Latest frozen six-case template-conditioned comparison

This locally fresh target-family holdout uses a template-informed site; it is not an unknown-pocket benchmark, and learned-score pretraining overlap is not excluded. Every one of the six planned cases, including failures, remains in the denominator. Rank-one success requires symmetry-aware RMSD ≤2 Å plus the recorded physical checks. Predictions were locked before reference scoring.

| Method | Valid first poses |
|---|---:|
| Legacy Vina E8 | 4/6 |
| Vina E16 single | 4/6 |
| Stronger empirical Vina | 4/6 |
| Global learned scoring | 4/6 |
| Template learned scoring | 5/6 |
| Predeclared geometry-gated primary | 5/6 |
| Small learned ranker | 5/6 |

The 5/6 versus 4/6 difference is one net case in a small correlated cohort, not a dependable population improvement. The methods use different sampling budgets, and template learned scoring also reached 5/6; this comparison does not isolate the causal effect of the geometry gate. Per-case primary RMSDs were BRAF 3TV6 0.641 Å, BRAF 5FD2 0.583 Å, IRAK4 5UIS 1.023 Å, IRAK4 5UIT 0.520 Å, MST3 4QMQ 1.749 Å and MST3 4W8E 3.497 Å (failure). Matching legacy E8 RMSDs were 1.255, 8.551, 1.195, 0.595, 1.749 and 6.008 Å. Methods share poses and cases and are not independent replications.

A metadata-only construct audit discovered that template 4EHG explicitly declares BRAF V600E while query 3TV6 and 5FD2 constructs have V600 in the reported alignment. The protocol matched recorded DFG/αC and pocket-state properties, not full genotype. All locked members and the six-case denominator are retained; do not describe every receptor pair as genotype matched. A future-only guard flags explicit mismatches and treats missing sites as unknown, not WT; it is not integrated into automatic multi-receptor routing. Any later filtering is post-hoc, not a new blind primary test.


## Visual benchmark artifacts

The docking graphic shows every result on the same six known-pocket cases. The methods use different search budgets and receptor pools. Vina E8 and E16 each recovered 4/6 valid first poses. Template CNN ranking and Mitsukeru geometry gating each recovered 5/6. The comparison includes the BRAF template genotype mismatch and cannot isolate a geometry-gate effect. The neural training graphic shows 44 recorded epochs, with epoch 26 saved for its lowest validation loss.

The BRAF 5FD2 overlay projects archived ligand coordinates into two dimensions with the same camera and scale in both panels. The experimental ligand was aligned into the 4MBJ chain A receptor frame during benchmark preparation. RMSDs were recomputed from the archived SDFs, without fitting either predicted ligand to the experimental ligand. The resulting symmetry-corrected 3D RMSDs were 8.55 Å for Vina E8 and 0.58 Å for the Mitsukeru first pose. The projection shows receptor heavy atoms within 5 Å of the crystal ligand.

![BRAF 5FD2 crystal ligand and archived first poses in the same receptor frame](media/01_docking_progress.png)

![Matched docking baseline comparison](media/07_matched_docking_baselines.png)

![Unknown-pocket DockGen benchmark](media/09_unknown_pocket_docking.png)

### Release checklist

| Request | Evidence and scope |
|---|---|
| V1 design and film | V1 headline, self-hosted typography, film, colours and navigation. The film fills the hero behind the left-aligned CTA. |
| Animation and feedback | Motion on the hero and tab changes, native gallery scrolling, and progress tied to structure and job states. Reduced-motion preferences are respected. |
| Science and benchmarks | Engines, Capabilities and Comparison tabs. The landing gallery includes the real neural architecture, training loss, known-pocket, unseen-pocket, classification, ranking and runtime figures. |
| Structure coverage | The viewer loads available deposited coordinates. All 23 package coordinate files match their catalog SHA-256 hashes. The ten AlphaFold references match their respective canonical sequence lengths in the Cα coordinate audit. EGFR 2ITY contains 300 observed protein residues, and the full-length prediction contains 1,210. Experimental constructs can omit protein regions or unresolved loops. Docking uses prepared receptor coordinates. |
| Candidate inputs | SMILES text or file, generated fragment products, or the deposited 2ITY ligand. Bulk selection belongs to candidate assessment. A single molecule is chosen independently in Docking. |
| Docking workflow | Dedicated entry at `#workbench/docking`. Receptor eligibility and required site are shown before submission. The previous public test returned 40 poses for EGFR. Blind pocket selection and consistent first-pose ranking remain open scientific work. |
| Terrain | Source-bound pocket volume, residue chemistry, contacts and modeled fields. Depth depends on probe and grid. Full-protein experimental terrain is limited by the available coordinates. |
| Pocket-guided design | Scaffold and fragment enumeration, 3D placement, clash checks, residue contacts and import are implemented. A real queued test completed 30 distinct products. General unconstrained de novo design and experimentally demonstrated synthesis remain open. |
| HIT and affinity | Biochemical binding estimates and a separate retrospective ESR1 functional ranking are implemented. Broader independent affinity/selectivity qualification and prospective HIT validation remain open. |
| Hosting | Cloudflare serves the public workbench and Daytona supplies on-demand CPU compute. The Windows launcher supplies a separate local engine. Daytona GPU provisioning lacked GPU credits. |

The gallery pairs the known-pocket benchmark with the locked DockGen unknown-pocket result of 1/12 valid first poses and 4/12 at any rank. The panels use different test conditions and are reported separately. The absolute numbers are more informative than a pooled score. The benchmark follows the [PoseBusters physical-validity criterion](https://doi.org/10.1039/D3SC04185A). The [RCSB 2ITY record](https://www.rcsb.org/structure/2ITY) identifies the deposited EGFR experiment as a kinase-domain construct.

![Recorded neural training history](media/08_neural_training_history.png)

![Measured ESR1 functional hit ranking](media/02_functional_hit_ranking.png)

![Measured compute and qualification context](media/03_adaptive_compute.png)

## Cross-platform affinity numerical validation repair

During the public Linux workflow, the same pinned FP32 affinity weights produced a maximum 1.1920928955078125×10⁻⁷ pKd discrepancy between the worker's four-thread math environment and the parent's default environment. A strict 10⁻¹⁰ receipt recomputation check rejected the otherwise equivalent Specificity-panel result. The repair performs the affinity inference arithmetic in FP64 using the same saved FP32 weights; training, weights, input features and thresholds are unchanged. It does not blanket-relax receipt tolerances.

Across all 50 supported original test pairs, one-thread, four-thread and default-thread inference parity passed, with maximum drift 2.4294×10⁻⁷ pKd relative to the old FP32 result. Aggregate MAE changed from 0.805688084155 to 0.805688086842 pKd and RMSE from 0.961002500379 to 0.961002499318 pKd; this rounding-scale difference is not a scientific accuracy gain. Domain/status, hit decisions and training Tanimoto fingerprints remained exact. Twelve adversarial validation cases rejected changed hashes, genes, decisions, nonfinite values and a 10⁻³ perturbation. The public scientific jobs must be rerun after deployment before claiming the public flow passed.

## Explicit research scorer and user-workflow check

The ESR1 antagonist classifier used a predeclared scaffold split of 1,046 fit compounds (34 active), 354 development (6), 261 calibration (11) and 482 test (16) after the stated source-identity/scaffold exclusions. Test AP was 0.152, AUROC 0.713 (scaffold bootstrap 95% 0.520–0.857), EF1% 12.05 (2/5) and EF5% 4.82 (4/25) at 3.32% prevalence. The test set comes from a publicly labeled archive; it is held out from training and selection but not a sealed prospective study. At threshold 0.5 it made one positive call with BA 0.499; its application domain and a useful threshold are unvalidated. It is a relative functional-assay research ranking, not a biochemical Kd or clinical decision.

A real isolated browser workflow used aspirin and caffeine as pipeline controls, checked descending relative scores, exact candidate IDs in the archived receipt and ESR1-only visibility. A stale multi-selection display defect was corrected by keying context to study, revision, target, variant and all sorted selected IDs. A change of selection or revision clears the shown result; a real-browser delayed-response control also verified that an in-flight result is discarded if the request key changes. These checks are software controls and assert no biological class for the test compounds.


## Current open and deferred work

There are 12 known actionable items: two missing implementations and ten qualification items, distributed P1 1, P2 0, P3 2, P4 3, P5 6. An earlier count of 13 became 11 after the scoped SIFTS and stale-documentation fixes; the newly introduced experimental ESR1 research scorer adds one qualification item. This is a scoped audit, not proof that no other scientific questions exist. The wet-lab item below is explicitly deferred and excluded from this count.

| ID | Phase | Type | Evidence and closure |
|---|---:|---|---|
| P1-01 | 1 | implementation missing | Restart marks unfinished calculations interrupted; generic numerical checkpoint resumption is absent. Implement source- and state-verified checkpoints and demonstrate interrupted/resumed results against uninterrupted runs. |
| P3-01 | 3 | qualification missing | Depth expansion resolves 998 of 1,091 cavities, leaving 93 unresolved; descriptor is grid/probe dependent. Resolve or explain the 93 and establish convergence/uncertainty on representative structures with independent controls. |
| P3-02 | 3 | qualification missing | All 23 fields are computed, but protein preparation excludes heteroligands/ions and nonstandard or incomplete residues. Define receptor-state applicability; assess alternative charge/protonation/cofactor preparations against suitable controls and show uncertainty. |
| P4-01 | 4 | qualification missing | Exact affinity 79.1% BA on 50 supported pairs; separate censored-label classifier 83.1% BA on 220 pairs; neither establishes performance on a new independent cohort. Freeze endpoint and threshold; evaluate adequate independent scaffold-disjoint target/state coverage with uncertainty and report prespecified metrics without leakage; the historical 85% objective is aspirational, not a hard release gate. |
| P4-02 | 4 | qualification missing | PTEN internal held-out benchmark 74.5% over 335 variants; prior benchmark was reused and neither is independent prospective confirmation. Evaluate frozen model against new independently generated or otherwise untouched assay data, reporting target, domain and uncertainty. |
| P4-03 | 4 | qualification missing | Production affinity features do not include selected pocket; local pose contact comparison on nine usable pairs yielded RMSE 1.413 vs 1.378 with interval crossing no improvement. Freeze a pocket-conditioned model and paired baseline; establish reproducible benefit and calibrated uncertainty on independent Kd labels and locally generated poses. |
| P5-01 | 5 | qualification missing | Prior untouched DockGen 12-case cohort had 1/12 valid rank-one and 4/12 at any rank; later six-case transfer 1/6 rank-one. Redocking and post-hoc development do not qualify unseen transfer. Freeze site search, scorer and physical checks; evaluate untouched pocket-cluster-disjoint receptors and ligands with errors retained, rank-one/any-rank and uncertainty. |
| P5-02 | 5 | implementation missing | Current workbench ensemble runs in one registered receptor frame; automatic multi-receptor selection and result reconciliation are not implemented. Metadata shows 4EHG V600E differs from 3TV6/5FD2 V600; a future-only genotype guard exists but is not routed into production. Implement source/state-aware multi-receptor dispatch, coordinate handling, provenance and failure behavior; integrate and validate conservative genotype/state checks, and verify end-to-end on distinct receptor frames. |
| P5-03 | 5 | qualification missing | Matched PKIS2 gains remain uncertain for individual alerts; the original paired model has 90% group interval radius 94.822 points and zero qualified novel alerts. A new retrospective conditional-kernel experiment made 19/19 correct calls at 0.61% coverage but worsened scaffold-simultaneous interval coverage to 43.64%; it failed internal criteria and was not promoted. Prespecify an assay-specific selectivity effect and precision/coverage criteria; evaluate new scaffold-disjoint same-assay profiles with calibrated uncertainty. |
| P5-04 | 5 | qualification missing | GPU contact counting and rigid proposal scoring are demonstrated; no matched flexible GPU route has established quality and end-to-end speed on this hardware. Run frozen matched CPU/GPU complete searches across adequate diverse cases and seeds, with pose-quality noninferiority and end-to-end performance gates. |
| P5-06 | 5 | qualification missing | The LIT-PCBA ESR1 functional assay classifier is experimental; the 482-compound scaffold-held-out test has 16 actives, wide uncertainty, and 0.499 balanced accuracy at threshold 0.5. Its applicability domain and decision threshold are unvalidated; independent assay transfer is not established. Specify and validate an applicability domain and calibrated decision threshold, then evaluate frozen scoring on independent assay-matched compounds with scaffold separation and uncertainty. |
| P5-05 | 5 | qualification missing | Endpoint-specific hERG screening has limited sensitivity and applicability; no full ADMET or synthesis validation follows from endpoint classifiers. Validate each intended endpoint on independent domain-matched data, report calibration and abstention, and supply synthesis feasibility evidence before broader claims. |


Resolved P2-01: source-bound SIFTS maps are integrated into the experimental geometry API, with actual-coordinate and construct-difference reporting and unmapped/partner abstention. Resolved P2-02: the product scope and reference documentation now identify 23 sources and the actual implemented docking scope. Neither fix implies that missing structure coordinates were reconstructed.

Deferred D-WET-01: a frozen EGFR WT pilot compares six ranked versus six randomized scaffold-distinct molecules in a direct Kd ≤100 nM assay, with blinded sample identifiers, controls, duplicate curves, QC and confirmatory preparation. Actual assay readouts remain pending. Under illustrative 65% versus 15% true hit rates the two-sided Fisher test has about 15% power with six per arm; it is an initial yield estimate, not decisive validation.

## Migration, reproduction and release boundary

Preserve original source, historical evidence and all model/data identities. Clean packaging excludes transient state, credentials, logs, demos and experimental output; it must retain required licenses, immutable runtime model/data assets and scientific provenance. Verify essential source and model hashes in the copied destination, test the clean package from a fresh location and do not delete the originals without verifying migration. The user's E: preference is a project-location instruction, not proof of migration of every C: source.

### Windows clean package and local startup

The staged clean distribution is `<distribution-directory>`. Double-click `Open Mitsukeru.cmd`, which invokes `Start-Mitsukeru.ps1`, or run `runtime\python\python.exe -B launch.py` from the package directory. The launcher stages a writable operating copy at the sibling path `<userdata>\application`, sets `MITSUKERU_RUNTIME_ROOT` to the distribution's `runtime` directory, and starts the local service on `127.0.0.1:4382`. It first reuses an already running service only when its health response identifies that exact operating copy; otherwise it stages and starts the service, opening the browser after readiness. It copies text-like files and tries hard links for large static files, falling back to copies. Studies, state and temporary operating files belong in the external writable copy, not the clean distribution. `runtime\python\python.exe -B launch.py --stage-only` stages the operating copy without starting the server. A hard link shares the underlying file: do not modify large linked release assets in place; rebuild or replace them through a verified release process.

The independent standalone runtime import check passed for CPython, NumPy, RDKit, SciPy, scikit-learn, Meeko and Gemmi. The packaged dependency closure currently includes 32 application modules and 17 runtime scripts (49 files), including extracted receptor-frame and cross-platform native-execution helpers. Eight portable contracts, three isolated gateway tests and a runtime-override test passed; these groups overlap and must not be added as independent test totals. The Linux WSL standard-library suite passed seven tests, including the official Linux Vina 1.2.7 version call, direct timed native arguments and nested process-group cancellation. Four Windows command tests passed and three Linux-only tests were skipped on Windows. Full Linux docking-pose parity has not been established. These checks do not by themselves demonstrate every scientific job on every machine. Run the shipped launcher and relevant end-to-end checks after copying to a clean target machine. Development-checkout component tests include `python -B -m unittest discover -s tests -p "test_sifts_mapping.py" -v` when those tests are present.

Before scientific changes, lock source hashes, candidate identities, splits, protocols, seeds and predictions; validate outputs and retain full denominators. Recreate SIFTS mappings only from authenticated public XML and exact coordinate sources, bind their hashes and canonical sequence, check insertion/alternate identities and test actual API/browser behavior. A file hash proves identity, not biological correctness.

### Verified Windows end-to-end scope

The final Windows local check reported all ten targets, an EGFR source of 250,452 bytes, 320 listed residues of which 300 mapped, 20 pockets and a completed electrostatic response. It completed a real gefitinib candidate evaluation and PTEN R130Q assessment with verified receipts, plus a native docking job with 40 poses. These are operational examples, not independent accuracy measurements. Chromium checks at 1440×1000 and 390×844 reported an actual loaded structure, no JavaScript errors and no horizontal overflow. They do not establish performance across every browser, chemistry or hardware configuration.

### Website and intended hosted compute

Cloudflare serves the workbench at [metastability.tech/mitsukeru/](https://metastability.tech/mitsukeru/) and [mitsukeru.metastability.tech](https://mitsukeru.metastability.tech/), with compute running in the Daytona CPU sandbox. The recorded public browser check completed ten-target catalog access, EGFR 2ITY with 320 residues and 20 pockets, a binding receipt, PTEN R130Q, two accepted queued pocket design products and a native 40-pose docking result on four CPU threads. The browser reported zero JavaScript errors. The deployed versions during that test were `a7d68a4a-5c9e-498f-b403-53e31f974e31` (main site) and `61a68c20-92be-4a27-ab4e-a4d47cbd6ef5` (subdomain). Local gateway tests verified trusted-edge authentication, workspace isolation, blocked routes, and queued cancellation. A completed gateway evaluation returned 404 for cross-workspace study and job access, 403 for an invalid key, and 403 for direct internal-port access. The subsequent UI and reconnect release shipped as Cloudflare versions 3996d522-58fc-4bae-91d5-fc3d934943d7 (main site) and 41fe5cb6-154f-4b01-80f2-8bdd3afea945 (subdomain). Local control tests verify that the Worker reports a sleeping engine before sending a mutation upstream. Sustained public load and detached long-job operation remain open checks. The final polish deployed as b17068ae-5d52-4501-82ec-608d7fd31af4 on the main domain and 7607b0bd-8185-4164-8a83-9de034308afe on the subdomain.

The updated public browser workflow began with Daytona reporting stopped. Opening Docking woke the existing CPU sandbox. The test added deposited gefitinib from EGFR 2ITY, selected pocket 1, returned 40 ranked poses, displayed the pose on the receptor, generated two fragment-derived candidates, imported them and completed the three-molecule comparison. A separate public test reproduced the archived displayed ESR1 functional scores for two held-out structures and verified the ERBB2 3PP0 water toggle after changing targets. The Windows package independently completed the same 40-pose gefitinib docking and showed the 1,210-residue full-length reference. The active laptop loopback service was refreshed while it had no active jobs and reported all ten targets. The desktop 1,366 px and narrow 390 px renders preserved the film at its native 16:9 ratio and passed gallery navigation. These checks validate the tested application paths. They leave broad docking, affinity and selectivity qualification and prospective HIT discovery open.

Daytona's currently advertised $200 introductory compute credit is a finite introductory allowance rather than a perpetual free tier. Use available credits only, configure idle auto-sleep, monitor consumption and do not automatically upgrade to paid resources. Cloudflare's free website tier and compute credits have separate terms and limits; verify current pricing before deployment. Linux full-pose parity, broader public job coverage and operational reliability remain to be verified. The company Daytona sign-in succeeded and the public browser workflow completed the bounded check described above. Idle recovery and stop/wake behavior require their own final verification; do not infer high availability from a single run. A 90-day control credential is scoped only to `write:sandboxes`, expires 2027-02-07 and is not included in these documents. Billing-read access returned 403. A GPU provisioning request returned HTTP 400 because the organization did not have GPU credits; no GPU sandbox was created and no purchase or card change was made. CPU execution remains the verified path. Local operation uses the loopback service and a separate working copy.

For V3, add model-specific checkpoint/resume, qualified genotype/state-aware multi-receptor routing, independent assay transfer, calibration/domain monitoring, controlled retraining and rollback, and operational testing of the hosted security and deployment boundary. Preserve the original project and historical evidence throughout migration.

## Selected primary sources

- [Vina](https://doi.org/10.1002/jcc.21334), [Vinardo](https://doi.org/10.1371/journal.pone.0155183), [fpocket](https://doi.org/10.1186/1471-2105-10-168), [P2Rank](https://doi.org/10.1186/s13321-018-0285-8), [PoseBusters](https://doi.org/10.1039/D3SC04185A), [GNINA](https://doi.org/10.1186/s13321-021-00522-2) and [GNINA 1.3](https://doi.org/10.1186/s13321-025-00973-x) describe distinct computational methods, not local performance guarantees.
- [Kinase cross-docking](https://doi.org/10.1021/acs.jcim.4c00905), [Kinodata3D](https://zenodo.org/records/20433386), [Davis](https://doi.org/10.1038/nbt.1990), [PKIS2](https://pmc.ncbi.nlm.nih.gov/articles/PMC5540273/), [LINCS kinase data](https://peerj.com/articles/16342/) and [LIT-PCBA](https://doi.org/10.1021/acs.jcim.0c00155) have different endpoint and assay scopes.
- [PTEN assay](https://pmc.ncbi.nlm.nih.gov/articles/PMC5986715/), [RCSB](https://www.rcsb.org/), [AlphaFold](https://alphafold.ebi.ac.uk/), [UniProt](https://www.uniprot.org/) and [SIFTS](https://www.ebi.ac.uk/pdbe/docs/sifts/) provide assay, experimental or predicted source, sequence and mapping provenance. A source label or coordinate hash does not establish a complete resolved protein.



## Workflow and benchmark refinement

An intermediate layout rendered the original 736 × 414 film at or below its native dimensions. The original film sits behind the headline and CTA on both desktop and narrow screens. The nine published figures live in a single gallery. Science uses separate context, fragment placement, contact geometry and neural architecture diagrams, with a compact evidence summary on Comparison.

The Workbench defaults to the full-length AlphaFold source for a new structure study. A saved study retains its original source and direct Docking entry can start from the prepared experimental construct. The experimental EGFR 2ITY and the 1,210-residue model remain separate coordinate sources. Docking continues to require a qualified prepared receptor and site. Pocket Design requires a saved cavity and uses scaffold/fragment enumeration with real placement and geometry checks. HIT screening evaluates the selected candidate library, displays withheld calls and offers a predicted-hit filter. ESR1 functional ranking remains separate from the biochemical binding screen.

### Fixed-rule retrospective replays

The following tests reused archived cohorts. Rules were set before running the new replay, but the underlying cohorts had already been scored. The release weights and pose ranking were unchanged.

| Test | Baseline | Candidate | Decision |
| --- | --- | --- | --- |
| 12 archived three-pocket docking cases | Vina 2/12 valid first poses | Vina/Vinardo reciprocal-rank fusion 1/12; Vinardo alone 1/12 | Retain Vina. Seven complexes contained a valid pose somewhere in the saved set. Empty receptor failures remain in the denominator. |
| 482 ESR1 antagonist molecules, 16 measured actives | Average precision 0.15245 and 4 actives in the first 25 | Fixed fusion of the assay classifier and nearest-active Morgan similarity, average precision 0.15865 and 5/25 actives | Research candidate only. Both recovered 2/5; require a separately qualified cohort before promotion. |
| 10 external exact-Kd pairs, three positives at pKd 7 | RMSE 1.045 pKd, threshold accuracy 80%, balanced accuracy 76.2% | The saved intervals straddled the boundary for all ten pairs | Keep all ten interval calls withheld. No calibration or affinity gain was established. |

The fixed fusion constant was 20. ESR1 neighbours were limited to the 34 assay actives in the original scaffold-fit partition. No held-out compound outcomes were used to compute those neighbour scores. Docking compared identical archived poses; the result measures pose selection and does not test the new search of unseen pockets. The previously quoted 100% was a single correct selectivity alert (1/1) in the smallest tier, not 100% binding or HIT accuracy.

Research leads include [DockM8 consensus scoring](https://pmc.ncbi.nlm.nih.gov/articles/PMC13613745/), the [LIT-PCBA assay dataset](https://doi.org/10.1021/acs.jcim.0c00155), the [scaffold-separated PKM2/MAPK1 virtual-screening study](https://pmc.ncbi.nlm.nih.gov/articles/PMC13257026/) and [Kinodata3D](https://zenodo.org/records/20433386) for future kinase endpoint and structure validation. Open requirements are untouched pocket-family and ligand-scaffold tests, independent affinity calibration, an independently replicated ESR1 shortlist gain, and prospective assay results for newly generated hits. General generation without a scaffold, GPU docking and browser-closed long jobs also remain unqualified.

The workflow refinement deployed as d77c48a9-0564-4770-bbe1-d03a3a726829 on the main domain and c4fa7a8f-12fd-48c5-b038-f57f35bc2e41 on the subdomain. A local design attempt during constrained memory failed closed under the existing headroom policy. The UI now presents a specific low-memory message; the safeguard remains active.


The live Chromium workflow on the main domain loaded the complete EGFR prediction, switched to 2ITY, saved pocket 1, generated two candidates and transferred them into the study. It screened three molecules and reported one predicted hit with zero withheld, then completed the native 40-pose docking job. The activity indicator was checked during generation and docking. That operational example does not establish assay accuracy. Desktop and narrow viewport checks confirmed the corrected background film overlaps the primary CTA, remains 16:9, and renders at 736 px and 390 px respectively. The measured navbar-to-headline gaps were about 42 px and 39 px. That intermediate layout is superseded by the full-bleed video described below.


## Reference controls and MAPK1 assay experiment

### Release changes

- The hero uses the original 736 × 414 film as a full-bleed background, with the copy and CTA at the left. Filling the hero can crop or upscale the source according to viewport proportions. It does not create higher-resolution footage.
- Docking now lists eligible receptor states, allowed cavities or fixed sites, and molecules separately. The reference library includes 14 RCSB ligands across the ten targets, four for EGFR. Each CCD SMILES was validated with an RDKit-generated InChIKey against the deposited component. A reference library entry is an input, not a measured result or a claim that this ligand is suitable for every receptor in that target family.
- Docking and binding screen histories use persisted study submission records. Clearing the displayed result leaves the records and candidate library in the study. Pocket design provides scaffold and fragment choices and clears its inputs separately. Completed binding tables distinguish missing binding calls from withheld calibrated probabilities.
- Benchmark figures and the **What has been tested** summary describe previous validation protocols. The Docking history only shows calculations belonging to the selected study. Previous research runs are not inserted as user results.

### New model fit and held-out scoring

Exa identified the labeled LIT-PCBA archive and MAPK1 assay. Firecrawl retrieved the kinase cross-docking, PoseBusters and RAPID-Net primary material. The new experiment uses the MAPK1 functional-inhibition labels from PubChem AID 995. These labels do not measure biochemical Kd. The LIT-PCBA training and validation archives were combined before canonicalizing the largest covalently connected fragment and deduplicating molecules. The deterministic Bemis–Murcko scaffold hash split targeted 60/20/20 across fit, development and test. Acyclic molecules shared a group. The resulting 61,875 molecules included 308 actives. There were no invalid or conflicting labels in the parsed archive.

A class-balanced logistic regression learned coefficients for 2,048 radius-2 Morgan fingerprint bits. The comparison ranks used nearest-active Tanimoto, using only fitting actives, and reciprocal-rank fusion with a constant of 20. Development AP determined the model choice before scoring test. The selected logistic model led on development AP (0.03931, versus 0.03839 for fusion and 0.03255 for nearest active). Split sizes and held-out metrics follow.

| Partition | Molecules | Actives | Scaffold groups |
| --- | ---: | ---: | ---: |
| Fit | 38,114 | 183 | 18,533 |
| Development | 12,297 | 57 | 6,220 |
| Test | 11,464 | 68 | 6,145 |

| Held-out ranking | Average precision | AUROC | Actives in first 115 | Enrichment over random |
| --- | ---: | ---: | ---: | ---: |
| Nearest active | 0.01973 | 0.6047 | 6 | 8.80× |
| Selected logistic regression | 0.02633 | 0.6830 | 8 | 11.73× |
| Reciprocal-rank fusion | 0.02628 | 0.6679 | 7 | 10.26× |

The two additional recovered actives are an assay-specific retrospective result. Test prevalence was 0.59%. The selected top 115 contained 8 actives and 107 inactives. Training took 2.89 s, scoring and measuring the held-out ranks took 0.80 s, and the whole run took 110.19 s, including molecule preparation and fingerprinting. This illustrates why inference on a handful of already imported molecules can be quick even though preparation, full validation and docking take longer. MAPK1 remains an experiment outside the released ten-target workbench. It needs independent assay transfer and a useful operating threshold before promotion.

The experiment is reproducible from the pinned archive and protocol in the research workspace. Only its specification and results are recorded here. Sources: [LIT-PCBA](https://doi.org/10.1021/acs.jcim.0c00155), [assay AID 995](https://pubchem.ncbi.nlm.nih.gov/bioassay/995), [kinase cross-docking](https://doi.org/10.1021/acs.jcim.4c00905), [PoseBusters](https://doi.org/10.1039/D3SC04185A), [RAPID-Net](https://pmc.ncbi.nlm.nih.gov/articles/PMC11838782/).


## Follow-up EGFR transfer and physical evaluation

After the Erlotinib diagnostic, the unchanged methods predicted Lapatinib and TAK-285 into the same EGFR 2ITY pocket. The query identities, receptor, methods, success definition and retention of errors were recorded before those predictions. Their query crystal coordinates were used for evaluation after the predicted pose sets had been recorded. This is a public retrospective follow-up within EGFR. Global historical or pretrained overlap was not excluded.

| Query and evaluation deposition | Search first / best RMSD | Scaffold-prior first / best RMSD | Search / prior compute |
| --- | --- | --- | --- |
| Erlotinib, 1M17/AQ4, development diagnostic | 9.334 / 2.023 Å | 1.243 / 1.242 Å | 41.0 / 6.3 s |
| Lapatinib, 1XKK/FMM, follow-up | 8.456 / 6.018 Å | 2.767 / 2.752 Å | 111.4 / 14.4 s |
| TAK-285, 3POZ/03P, follow-up | 9.511 / 6.964 Å | 3.695 / 2.518 Å | 92.0 / 12.2 s |

The Erlotinib run returned 40 search poses and 13 scaffold-prior poses. Lapatinib returned 39 and 5. TAK-285 returned 40 and 9. Alignment used 73 local Cα in the initial diagnostic with 0.532 Å alignment RMSD, 63 Cα for Lapatinib with 1.018 Å, and 66 Cα for TAK-285 with 0.946 Å. Symmetry-aware ligand RMSD was computed in the receptor frame without an independent ligand superposition.

Independent PoseBusters 0.6.5 configured docking checks passed the first Erlotinib pose for both methods. The search pose was geometrically far from the deposited ligand despite passing those physical checks. The first Lapatinib scaffold pose failed minimum protein distance. The first TAK-285 scaffold pose failed minimum protein distance and protein volume overlap. Both follow-ups remained above 2 Å at every returned rank. A reranker cannot select a ≤2 Å pose from those fixed pose sets.

The first diagnostic evaluator incorrectly treated every boolean in the full diagnostic report as a pass/fail criterion. Full reports also contain descriptive flags such as the presence of an extreme clash and fields for absent cofactors. The final evaluation uses the configured outputs from PoseBusters' docking protocol. The corrected results above supersede the interim diagnostic interpretation. Predicted coordinate files and ranking were unchanged.

The next development check used alternate 1XKK and 3POZ receptor conformations with each other's different ligands as priors. Both attempts were declined by the unchanged shared-scaffold admission rule. This identifies the need for a separately qualified cross-scaffold or pharmacophore route, in addition to receptor-state selection. These are development results after opening the two follow-up outcomes, and cannot serve as another untouched test.

The current related-ligand route uses complete-ring, exact-bond-order MCS matching, at least ten common atoms and 45% coverage of the smaller molecule. It generates ETKDGv3 conformers with mapped coordinates, minimizes the unanchored portion under MMFF, performs local Vina refinement and retains poses within 1 Å of the mapped core. It preserves chemical identity through reconstruction. The result is conditional on an appropriate prior, receptor conformation and enough converged conformers. The method is supported by template-based docking literature, including [ClusPro LigTBM](https://pmc.ncbi.nlm.nih.gov/articles/PMC7890944/). Ligand and receptor-state selection are also examined in the [EGFR structure-selection study](https://pmc.ncbi.nlm.nih.gov/articles/PMC10443354/).

## Current software refinements

Docking embeds the existing molecular viewer and automatically displays its first recorded pose. Switching between Structure and Docking relocates the same viewer, retaining one WebGL scene. Source-loading feedback remains attached to it. Clearing removes the displayed pose and chosen molecule; history restores the stored calculation. Candidate tables distinguish missing binding decisions from withheld probabilities and report model-training overlap in the details.

The public edge now provides a same-origin session bootstrap. The browser serializes that bootstrap before concurrent research requests, preventing separate first-visit requests from establishing conflicting workspace cookies. The regression checks a single bootstrap for three simultaneous research calls, cookie reuse, signature tampering, cross-site rejection and invalid methods. Browser session secrets remain server-side. Local loopback execution skips this hosted bootstrap.

The PTEN operating check produced R130Q 68.5%, C124S 45.7% and G129E 84.6%, all marked as training variants. It rejected R999Q against the canonical sequence. The C124S output conflicts with the measured −4.8956428 DMS score at the −1.11 endpoint boundary. The new panel exposes this example and flags conflicting retained-activity calls at catalytic C124/R130. This source-based review annotation does not change model weights, the decision threshold or benchmark metrics. See the [Mighell saturation-mutagenesis study](https://www.cell.com/ajhg/fulltext/S0002-9297(18)30107-1) for the experimental endpoint.

Eleven publication figures are registered. The two additions report MAPK1 scaffold screening and all three EGFR transfer outcomes. Source-metric records bind the data and renderer hashes. The gallery provides an evidence selector, arrows and swipe navigation. Engine graphics are generated from actual EGFR coordinate traces, an explicitly illustrative valid chemistry product, actual predicted ligand/pocket atom coordinates and the saved neural layer dimensions. They are separate from the gallery figures.

## Repository strategy audit

The new research workspace pins each source archive by commit and separates source, environment, execution and literature records. The catalogue repository was deduplicated from the supplied list. The repositories serve different endpoints, so a software execution check is distinguished from a scientific head-to-head benchmark.

| Source | Computational strategy | Relevance to Mitsukeru |
| --- | --- | --- |
| Protenix-Dock | C++ Monte Carlo walkers, torsion sampling, local optimization, cached receptor grids and force-field/empirical scoring terms. Geometry, pose order and affinity scores are separate functions. | Directly relevant to CPU ligand search and staged scoring. The source README marks affinity-ranking checkpoint and training code as unfinished; its shipped bscore-fake configuration does not qualify an affinity model. |
| HADDOCK3 | Modular topology preparation, information-driven rigid-body docking, flexible refinement, clustering and evaluation. Ambiguous interaction restraints constrain the search. | Relevant to PPI, ligand and peptide workflows, receptor flexibility, explicit restraints and modular calculation records. |
| GeoDock | Released iterative transformer over residue/pair representations with ESM2-650M embeddings, predicted backbone geometry and confidence. | Relevant to a distinct PPI workflow. Its representation and endpoint differ from small-molecule pocket docking. Sequence embeddings can be cached by sequence, model and preprocessing hash. |
| MeetDock | Global rigid sampling, surface and residue-depth calculations, amino-acid knowledge terms, electrostatics, Lennard–Jones and learned score combination. | Useful CPU PPI strategy and scoring decomposition. Its legacy scientific stack and external surface tools require compatibility work. |
| awesome-docking | Curated list of methods and resources. | Discovery catalogue for selecting methods and datasets; it has no docking engine or intrinsic accuracy. |

HADDOCK3's official protein-ligand example completed its full configured workflow in 188 seconds on the authorized CPU sandbox. Its original example used neuraminidase/oseltamivir and provided restraints and a reference for evaluation. This is an end-to-end software execution check. Its runtime and result do not establish a matched comparison to Mitsukeru's EGFR jobs. The source archive's executable permissions needed restoration before building. The example worker count was based on 48 visible affinity CPUs, while the sandbox's CPU quota was lower. Future comparisons must use the effective quota and equal protocols.

The Protenix-Dock setup is CPU-oriented and supports optional AVX2. Its published API uses automatically detected threads, receptor-grid caching and adjustable walker/refinement counts. The default 0.175 Å grid and the example 0.5 Å grid have different memory and interpolation costs. For illustration, a 30 Å box sampled at these spacings has roughly 5.18 million versus 0.227 million grid points before multiplying by atom types and numeric precision. This is a grid-size calculation, not a measured pose-quality guarantee.

GeoDock's repository notebook imports a runner absent from the pinned source snapshot. The published 1.0.4 package supplies that runner and already selects CPU when CUDA is unavailable. The inference model still needs the real ESM2-650M representation. The execution setup uses the original architecture and checkpoint and removes an unused inverse-folding import to avoid unrelated graph-library requirements. It prepares actual PD-1/PD-L1 4ZQK backbone inputs. The official notebook leaves refinement disabled. PPI backbone output requires further atom reconstruction and physical qualification before use as a full molecular complex.

The two supplied videos cover protein-protein docking/antibody analysis and information-driven HADDOCK methods. The retrieved second caption text explains how restraints can reduce search space and how incorrect prior information can bias it. It is methodological context; video presentation quality is not comparative accuracy evidence.

## CPU architecture choices and validation rules

Receptor grids, spatial neighbour lists, sequence-feature caches and deterministic chemical fingerprints can reduce repeated work. Their cache keys must include source coordinates, receptor state, preparation, numerical method and version. A cached result is reusable only under its recorded inputs.

For binary fingerprints, exact Tanimoto uses bit intersections and unions with population counts. XOR directly measures bit disagreement and does not replace force-field energy, torsion optimization or a learned protein embedding. Neural quantization, lower-rank layers or a distilled student need matched endpoint and numeric-drift evaluation. Replacing missing weights with a different mathematical model produces a new candidate method that requires training and independent tests.

A useful next research design is staged CPU search across source-verified receptor states, scaffold priors where admitted, and a separately trained cross-scaffold proposal route. Preserve a broad-search branch when a prior is weak. Refine and cluster proposals, reject physical inconsistencies, and fit pose-order models with target/pocket groups held out. Keep sampling recall, first-rank recovery, physical validity, runtime, affinity regression, screening enrichment and selectivity calibration as separate outputs. Repeatedly inspecting a test turns it into development evidence; further selection then needs another held-out cohort.

The production 744,449-parameter circuit serves exact-affinity features. The existing docking development ranker is a distinct six-feature linear pairwise model trained with Adam and analytical gradients, using CNN logit, energy percentile, reference-contact similarity, minimum vdW ratio and anchor descriptors. Its fitted weights are not evidence that the affinity circuit has learned a general docking force field. Deployment changes require a benchmarked gain within a stated domain and retention of existing scientific behavior.

The tracked phase gaps earlier in this document remain the scientific and implementation handoff. The new MAPK1 model is an additional research candidate. Compatibility issues in external repositories are recorded separately from measured method outcomes. No matched superiority claim over Protenix-Dock, GeoDock, MeetDock or HADDOCK3 has yet been established.


### Current browser regression results

The staged Chromium check completed the real 13-pose Erlotinib template job, displayed its first pose directly inside Docking, retained one viewer while changing tabs, cleared the pose and molecule selection, and restored the archived result from history. The elapsed browser check was about 12 seconds. The science check passed eleven distinct gallery images, four selectable core panels, four comparison datasets and four capability flows at the tested desktop and narrow widths. PTEN returned three expected records in about 5.1 seconds of browser time and 0.27 seconds of engine compute, displayed the C124S discrepancy, cleared the result, and rejected a sequence-invalid substitution. These are software checks on the stated examples.

The public first-visit session fix is covered by an independent regression that issued three concurrent research API calls through one session bootstrap, verified cookie reuse and rejected signature tampering and cross-site requests. Before the fix, the new operating check reproduced a submitted record disappearing from the current browser workspace. The subsequent real workflow completed after the session bootstrap was deployed.

Publication figure 11 now contains all three EGFR queries rather than only the initial positive diagnostic. Physical evaluation uses the configured PoseBusters outputs. Compatibility attempts, declined proposals and remaining physical issues remain recorded in the research workspace and this handoff.


### Why inference can be quick

The affinity network performs 2100×320 + 320×224 + 224 = 743,904 dense multiply-adds per molecule before biases, activations and the separate model branches. Two forward passes therefore use about 1.49 million dense multiply-adds. The 744,449 FP32 parameters occupy about 2.98 MB before metadata and working arrays. This is a small inference workload for a CPU with optimized matrix arithmetic. Fingerprint preparation, model and source verification, kernel comparisons, queueing and HTTP/polling can dominate a short request.

Training repeats forward and backward operations over many examples and epochs. Docking searches molecular coordinates and torsions repeatedly and performs local optimization. A full benchmark multiplies those searches over methods, seeds, pockets, receptor conformations and cases, and then evaluates against known structures. The previous half-hour runs and a three-second two-molecule binding screen measure different work. Neither elapsed time alone nor a completion status establishes prediction accuracy.


## Latest CPU proposal refinement and promotion decision

The two EGFR follow-up outcomes were opened before this iteration. All subsequent receptor and proposal choices are development work, rather than another blind test. Reciprocal alternate-conformation experiments used 1XKK/FMM as the receptor/prior for TAK-285 and 3POZ/03P for Lapatinib. The existing complete-ring, exact-bond MCS admission declined both. This records a conservative prior-admission boundary, not a benchmark of the external repositories.

A second proposal route used ETKDGv3 conformers, converged full MMFF relaxation and MMFF atom-property Open3DALIGN overlays to the different deposited ligand. Native Vina local refinement then ordered the resulting poses by its recorded energy. There was no use of the query's deposited coordinates to construct or rank proposals. Those coordinates were transformed into the receptor frame only for evaluation. The method is supported by [Open3DALIGN](https://doi.org/10.1007/s10822-011-9462-9); it supplies an alignment strategy, not a guarantee of docking correctness.

| Development query / receptor | Converged proposals / returned poses | First / best heavy-atom RMSD | Compute | Independent configured physical checks |
| --- | --- | --- | --- | --- |
| TAK-285 / 1XKK | 26 / 13 | 3.972 / 1.185 Å | 62.13 s | Native rank 1 passed; the 1.185 Å rank 2 failed minimum_distance_to_protein. No pose was both ≤2 Å and a complete physical pass. |
| Lapatinib / 3POZ | 30 / 2 | 2.112 / 2.112 Å | 51.92 s | Neither returned pose passed all configured checks. |

This is an encouraging geometric sampling change for TAK-285. The independent physical test prevents calling the near-native pose a qualified recovery. Filtering to physical passes while retaining native energy order still selects TAK-285's 3.972 Å pose and selects no Lapatinib pose. Consequently neither the overlay route nor a filtered reranking was promoted into the production engine. This avoids replacing a working scoped route with a method that has unqualified collision handling.

The physical evaluator used PoseBusters 0.6.5's configured dock checks with full_report=False. Descriptive full-report columns such as an extreme-clash flag must not be ANDed with pass/fail checks. An intermediate evaluator made that mistake, was corrected, and the final evaluation files and this table use the configured checks. Raw per-pose CSV files preserve each failure reason.

The likely next development question is controlled receptor flexibility around incompatible contacts, followed by rescoring and clustered independent ranking. A near-native pose in a different receptor conformation can clash even when the ligand conformation resembles its source crystal. Moving the receptor or loosening validity thresholds merely to improve this table would not establish the model. Retain the rigid reference, record moved residues and strain, compare flexible and rigid protocols, and then freeze a protocol for fresh structures with explicit genotype and pocket-family separation.

Experiment artifacts remain outside the clean release under release-work/tests/results/egfr-transfer/pharmacophore-development. They include protocol.json, results.json, physical-evaluation.json, input conformers, prepared-receptor references, ranked coordinates and physical-check CSVs. Research scripts are tools/test_alternate_egfr_conformations.py, tools/test_pharmacophore_egfr.py and tools/evaluate_pharmacophore_egfr.py. They can be reproduced from the retained source workspace; research installations and these trial poses are not distributed with the final application.

### Upstream runs and what constitutes an advantage

A repository dependency, filesystem or platform error is a compatibility result. A method that returns a poor pose supplies useful evidence about search, preparation, ranking or its domain. Neither result defines Mitsukeru as a failed experiment. Conversely a repository that cannot execute here does not imply that Mitsukeru exceeds its scientific accuracy. Claims of a Mitsukeru advantage require the same input receptor state, ligand identity, held-out cases, permitted priors, compute accounting and independent scoring rules.

HADDOCK3 completed its supplied neuraminidase/oseltamivir example in 188 seconds. The final selected top model had ligand RMSD 0.744 Å, interface RMSD 1.144 Å, native-contact fraction 0.842 and DockQ 0.822 under that example's CAPRI evaluation. The example includes restraints and an evaluation reference. It is not an oncology test, and its interface / ligand definitions differ from the Mitsukeru receptor-frame heavy-atom RMSD comparison. Final CAPRI tables are retained under research/docking-methods-2026-11-09/haddock3/execution.

The pinned Protenix-Dock requirement points to a specific ByteFF commit requiring torch==2.1.*. An initial CPU 2.3 constraint was incorrect and produced a dependency conflict. The corrected research environment uses torch==2.1.2+cpu, preventing unnecessary NVIDIA package downloads. A subsequent Vina wrapper build required SWIG. The source setup's unrestricted compilation worker count was adapted to the container's effective cgroup CPU quota. These repairs preserve the scientific source logic. The 10 GiB sandbox research volume temporarily exhausted space during redundant installs; only generated research environments and package caches were removed after path verification, leaving production models, studies and source evidence intact.

MeetDock generated 136 PDB files in its official sampling workflow. Its older scoring code required the equivalent sklearn.impute.SimpleImputer import and an available documented MSMS depth backend. Scoring was retried in the actual legacy Python environment and serial mode to expose errors rather than silently swallowing them. Output completion is checked separately from sampling and from the wrapper's exit code: the original wrapper can report a zero exit code after a nested scorer error.

### Docking portal verification

The final staged browser regression ran real Erlotinib template docking, returned 13 poses, automatically displayed the recorded pose in the Docking viewer, changed Surface and Ribbon representations, fitted the scene, moved the same viewer between tabs, cleared the run and restored it from history. The measured post-submission wall time was 11.58 seconds on this run. Exactly one molecular scene existed. This validates the tested workflow; the small control's quick runtime does not replace the separate broader-search and benchmark timings above.


## Final execution results and release verification

The four runnable upstream projects produced usable numerical output on the hosted CPU sandbox after setup repairs. The fifth source is a catalogue. Records are indexed by repository and task in research/docking-methods-2026-11-09/evidence-index.json. Upstream tools and weights remain in the research workspace. The clean Windows distribution contains Mitsukeru's own operating runtime, model and structure files.

| Source | Executed workload and outcome | Transfer to Mitsukeru |
| --- | --- | --- |
| Protenix-Dock | Source-supplied 5S8I pocket and prepared small molecule. CPU build with ByteFF on Torch 2.1.2+cpu, 16 walkers, 0.5 Å grid and four quota-available threads. Eight returned poses. The 43.49 s covers map generation and search through output. The logged receptor-cache hit rate was 91.04% of 2,392,632 lookups. Affinity was disabled. | Test grid reuse and flexible side-chain moves on genotype-checked states. Keep proposal recovery, score ranking and assay affinity as separate objectives. |
| GeoDock | Released DIPS checkpoint (4,289,544 parameters), genuine ESM2 650M embeddings, four CPU threads. Input chains A/B of PDB 4ZQK supplied 115/106 complete-backbone residues. Total measured 18.93 s, including model loading or download in this run, with 1.81 s in the timed embedding stage. The released inference timing excludes the separately measured optional refinement. | Sequence plus residue geometry remains an option for a future protein–protein route. In this one bound-input diagnostic, chain B Cα RMSD after aligning A was 30.67 Å and the predicted pose recovered 0 of 17 native 8 Å Cα contact pairs. This tests PD-L1/PD-1 assembly and does not compare small-molecule docking. |
| MeetDock | The supplied 1J5P sampler wrote 136 PDBs. MSMS depth, shape, electrostatics, Lennard-Jones, statistical potential and the original random forest produced 135 ranked records. One wrapper-generated self-complex lacked a score and stays in the 136-file denominator. The highest predicted TM score was 0.7317. | Keep local geometry, contact and electrostatics available to a separately validated ranker. A predicted TM score describes the model output. A ground-truth pose accuracy study requires independent reference evaluation. |
| HADDOCK3 | Completed the supplied neuraminidase/oseltamivir workflow, including flexible refinement and final evaluation. Its top selected model had ligand RMSD 0.744 Å and DockQ 0.822 under the supplied restraints and reference evaluation. | Explicit restraints and flexible refinement are useful experimental arms when input evidence allows them. Evaluate without using withheld query coordinates as restraints. |
| Awesome Docking | Audited the method catalogue and its cited projects. | Use its method map to choose test arms and datasets. |

Protenix-Dock also needed the compiled extensions visible in the source package and the installed AmberTools command-line directory on PATH. GeoDock's released embedding path needed Biopython and the setuptools release that supplies pkg_resources for its legacy Lightning runtime. The PDB loader retained complete backbones and source sequences, and the graph embedding code masks interchain geometry before prediction. MeetDock's original forest was read with aliases for renamed scikit-learn modules. No alternative weights were generated. The genuine ESM2 checkpoint is archived on E: with SHA-256 and byte count. The local Protenix structural evaluator reconstructs coordinates in mapped-atom order and verifies identity before RMSD.



The optional GeoDock all-atom refinement also completed on the Windows CPU in 31.19 s with four available threads. It used PDBFixer 1.12.0 and OpenMM 8.2. The original refinement function passes an energy quantity as its minimization tolerance. The current API expects force, so the execution adapter expresses the same numeric tolerance as 2.39 kcal/(mol nm), or 9.99976 kJ/(mol nm). Pinned upstream files remain available unchanged. The model used its original harmonic restraints and AMBER force field. Partner B Cα RMSD moved from 30.675 Å to 30.647 Å after aligning partner A, and both versions recovered 0/17 native Cα contact pairs. This case shows that local minimization preserved the wrong global placement. Its CPU runtime is independent of the Daytona inference timing. The input, raw and refined PDBs, execution records and identical metrics are stored together. [OpenMM minimization API](https://docs.openmm.org/latest/api-python/generated/openmm.openmm.LocalEnergyMinimizer.html)

The initial 20 repository dossiers are retained under outputs/repository-dossiers in the research workspace. This pass executed the four additional runnable sources above and audited the docking catalogue. Original dossiers distinguish end-to-end runs, component tests, source-only inspection and gated model availability.

### Same-case 5S8I structural comparison

The control held ligand identity, deposited receptor source, binding box and receptor-frame heavy-atom scoring fixed. The Windows arms used independent ETKDGv3/MMFF ligand preparation, Meeko receptor preparation and rigid Vina-family search. Protenix used its own preparation and flexible receptor torsion model on Daytona. The programs used different search settings and hardware, so raw times apply to their respective runs. This is a single known-pocket control with the receptor and binding location supplied.

| Method | Returned | First RMSD | Closest RMSD and rank | Poses at ≤2 Å passing configured checks against common fixed receptor |
| --- | ---: | ---: | --- | --- |
| Protenix-Dock | 8 | 1.064 Å | 0.965 Å, rank 2 | ranks 1, 2, 3 |
| Mitsukeru Vina search arm | 20 | 5.519 Å | 0.862 Å, rank 3 | rank 3 |
| Mitsukeru Vinardo search arm | 19 | 5.392 Å | 0.292 Å, rank 4 | ranks 4, 15 |

All three first poses passed the common fixed-receptor physical checks. A physical pass alone cannot distinguish the closest pose. Mitsukeru sampled the closest physically passing pose in this case. Protenix-Dock ranked a near-native pose first. The reported common fixed-receptor checks do not reconstruct Protenix's relaxed receptor side chains. The single case supports prioritizing rank selection. Broader advantage remains a question for locked oncology cohorts with comparable preparation and CPU budgets.

The learned ranker and the matched Vina comparison reported earlier use separate locked oncology cohorts. The six-case known-pocket comparison retained all six in the denominator (5/6 vs 4/6). The first untouched 12-case unknown-pocket evaluation still stands at 1/12 valid first poses and 4/12 valid poses anywhere in the returned list. The new EGFR overlay and the 5S8I diagnostic do not replace those denominators. Pocket-conditioned pKd gain and a deployable selectivity alert still require independent evidence.

### Live and Windows verification

The final Cloudflare deployment serves a release-bound, content-fingerprinted product entry. This fixed a verified discrepancy between uploaded and publicly served static versions. The product entry and its two changing assets use the deployed Worker version. Scientific API and media routing have separate tests. Published Worker versions were c33ff287-2f0f-4dfe-bc35-7c3609d5a271 for the main domain and eff57619-bedb-4fa5-8a11-2ebb8899b124 for the product subdomain.

A fresh browser session on the main domain verified full-width film behind the left CTA at 1366 px and 390 px, 11 distinct gallery figures, scientific views, the 1,210-residue EGFR prediction, the four-compound reference menu, receptor and pocket selection, two-molecule screening, history restoration, two pocket-designed products and 40 broader-search poses. The two-molecule screen took 3.02 s in the engine and 6.85 s in the browser. Broad Erlotinib search took 40.62 s in the engine and 42.89 s in the browser. Another live check ran the related-ligand route and returned 13 poses in 12.89 s of browser time with automatic display, Surface/Ribbon switching and clear/history restoration. PTEN returned the three control predictions, displayed the known C124S error and rejected the invalid sequence position. Both public domains returned the same SHA-256-verified frontend bundle and all 11 gallery images. The laptop loopback instance's frontend was synchronized after its health endpoint confirmed the active application path. Its workbench retains a separate local study store.

This pass updates interaction, presentation and evidence. Phase 5 retains the six entries in the gap register. The current priorities are valid first-pose ranking across fresh pockets and states, independent affinity and selectivity gains, functional threshold qualification, and matched flexible GPU performance. Pocket assembly and the GPU/CPU experimental branches should keep their independent receipts. Prospective wet-lab work remains deferred.

## November 10 follow-up on pose ranking, public comparators and deployment

### Distinguish search, scoring and assay endpoints

The original untouched 12-case unknown-pocket run returned at least one valid pose for 4/12 and selected a valid first pose for 1/12. A three-pocket replay increased those counts to 7/12 and 2/12. Even an oracle ranker limited to the replay pools could reach only 7/12 (58.3%), below a 60% requirement. The original 12-case run recorded 1,294.91 cumulative case-seconds. Searching extra sites in the replay added 1,685.43 cumulative case-seconds. Their sum is about 49.7 minutes of case work, versus 40.62 seconds for the live one-ligand EGFR search. These are different job scales. CPU, wall time, peak memory, hardware, queue time, and warm/cold caches should be recorded separately on each matched run.

Schrödinger Glide automates conformer generation, search, optimization and scoring after input preparation and grid setup. Users choose the biological state and inspect output. Mitsukeru automates the search after receptor, pocket and compound selection. A completed run provides calculated poses and geometry. It does not measure activity. [Schrödinger Glide API](https://learn.schrodinger.com/public/python_api/current/glide.html)

### New CPU development work

A compact candidate pool ranker used six features: negative native Vina energy, heavy-atom contact coverage, N/O proximity, C/S proximity, a continuous steric penalty, and directional enclosure. A cKDTree limits the atom lookup to 5 Å. Features were standardized within each candidate pool. A case-balanced pairwise logistic loss with L2 coefficient 0.2 was solved using L-BFGS. All saved pose inputs were verified against their digests. Leave-PDB-out evaluation used the 16 already-open validation and test cases from the historic multisite replay, classified solely as development for this purpose. It did not open any new holdout cases.

On 854 poses, the ranker recovered 3/16 first poses versus 2/16 by native Vina ordering, with 7/16 cases having a qualifying pose anywhere in their candidate pools. It rescued 2V7W/5FD and lost neither baseline success. Seven complexes supplied usable positive/negative pairs, and the total diagnostic took 21.45 s. These small development gains have not been promoted. The complete model weights, chosen ranks and errors are in the replay-development evidence.

Two distinct-scaffold PIM1 noncognate development cross-docks used an experimentally deposited template site and recorded the predictions before opening their development reference coordinates. Observed-sequence alignment verified the local Cα pairing and independent PoseBusters checks passed for 40/40 returned poses against the prepared fixed receptors. The 3DCV/2OBJ case excludes deposited phosphoserine in the ATOM-only receptor preparation. The 5TOE/5TUR alignment resolves conflicting source DBREF offsets by direct sequence alignment.

| Development query into receptor | Vina first | Best sampled, native rank | Frozen generic reranker first | Noncognate template contacts first |
| --- | ---: | --- | ---: | ---: |
| 3DCV into 2OBJ, PIM1 | 5.797 Å | 1.227 Å, rank 6 | 5.980 Å | 3.710 Å |
| 5TOE into 5TUR, PIM1 | 6.386 Å | 1.602 Å, rank 8 | 7.337 Å | 1.602 Å |

The generic ranker recovered 0/2 on this transfer. Maximizing 4 Å contact-set Tanimoto to the distinct deposited ligand, with ties resolved by native Vina rank, selected one valid first pose from the two open development cases. Its chosen native ranks were 9 and 8, with contact similarities 0.846 and 0.769, respectively. Query ligand coordinates were used only to evaluate the selected poses. The 5TOE result motivates a state-aware template arm. The 3DCV miss and the small number of cases preclude promotion or a gallery claim of competitive superiority.

### Cohorts, literature, and comparator limits

The Exa and Firecrawl primary-source register is in research/oncology-benchmark-2026-11-09/literature/primary-evidence.json. It documents kinase cross-docking, learned rescoring, physical validity, pocket search, measured HIT endpoints, matched resistance mutations, experimental kinase kinetics and reaction-aware molecular generation. Template selection is worth testing for a supplied-site arm, separately from receptor-only pocket discovery. The published 70.4% POSIT result used a highest-MCS template selection protocol. It is not a local result. [Kinase cross-docking study](https://doi.org/10.1021/acs.jcim.4c00905) [GNINA](https://doi.org/10.1186/s13321-021-00522-2) [PoseBusters](https://doi.org/10.1039/D3SC04185A)

The 589-complex source spans ten kinase names. Metadata filtering excluded 51 historical PDB hits and yielded 260 candidate records. The selected candidate inventory contains 20 development and ten proposed holdout complexes with distinct scaffolds across six shared kinase families. It supports within-family transfer after genotype, receptor conformation, missing residues, cofactors and ligands are verified. It cannot represent 30 distinct targets. Two development queries were run. The ten proposed holdouts were not opened or scored. The final freeze and independent label custody remain open. Use predeclared known-site and unknown-site arms, comparable input information, an all-case denominator including failures, and valid top-1 and any-rank recovery. At a sample size of ten, 6/10 gives 60% with a Wilson 95% interval of approximately 31–83%.

The prior 5S8I control used the same ligand, receptor source and box. Mitsukeru sampled a physically passing pose at 0.292 Å (rank 4), while Protenix-Dock placed a 1.064 Å pose first. HADDOCK3's supplied neuraminidase workflow and the MeetDock and GeoDock runs provide execution evidence under their own protocols. A setup or runtime error is recorded separately from a poor scientific result. These comparisons cannot be pooled as an overall win.

Boltz 2.2.1 was prepared as a CPU comparator using EGFR 2ITY chain A, 300 observed residues and Erlotinib, with an empty MSA and no supplied reference coordinates. The public structure checkpoint (2,286,561,469 bytes) was cached. The affinity checkpoint and molecule dictionary downloads were partial at this check. Inference was not started after Windows reported approximately 1.61 GiB free physical RAM and 3.08 GiB available commit, before the model's framework and activation overhead. The workbench's CPU docking demonstration does not establish that Boltz-scale inference fits on the same machine. Boltz predicts complex coordinates and, for supplied molecules, outputs separate binder and log10(IC50 in µM) heads. These cannot be used as measured labels or directly pooled with pKd. Boltz itself is not a small-molecule identity generator. [Boltz documentation](https://github.com/jwohlwend/boltz)

Benchmark pKd and IC50 within their measured endpoints and use scaffold, target state and assay grouping. Evaluate functional HIT with average precision and predeclared top-k enrichment on real labeled actives and inactives. Benchmark kinetics with measured kon and koff, not pose scores. Validate design with reaction or assembly validity, diversity, novelty and follow-up evidence. Pocket and graph comparisons should hold receptor coordinates and cutoffs fixed, and report top-k pocket retrieval and residue-contact precision/recall before attributing a docking gain to either feature. [LIT-PCBA](https://doi.org/10.1021/acs.jcim.0c00155) [BINDKIN](https://github.com/CSB-KaracaLab/BINDKIN) [Kinome kinetics](https://doi.org/10.1021/jacs.8b08048) [AutoGrow4](https://doi.org/10.1186/s13321-020-00429-4)

### Software change and release

Opening docking history previously allowed automatic pose preview to select a different source and persist a context change. The refactor treats archive viewing as read-only. An old result remains exportable. An overlay requires matching receptor coordinates, and the UI tells the researcher which source to select. The staged browser test ran 13 real poses through Daytona and verified Clear, same-source restoration, and no context write or mismatched overlay when opening cross-receptor history. The product guide now walks through the exact workflow. Both production domains serve product-72128543f9712431.js with all 11 gallery images. Wrangler versions are 8bbcc47a-de31-486a-8486-541afbe77f1a for the main domain and 169fed65-c3d4-4f33-a24c-2a727aa47685 for the subdomain.
