# Current gaps

## Next build

- **Drug resistance:** paired mutant versus wild-type selectivity and resistance-state coverage are not established.
- **Covalent engine:** covalent engagement, kinetics and selectivity are unqualified.
- **Acidic tumor physics:** existing electrostatics are reference-condition calculations; environment-aware comparisons remain research.
- **Antibody design and mRNA behaviour:** new research tracks; separate models, datasets and validation are required.

## Existing proof of concept

- Docking: 2/20 development cases completed and 0/10 proposed holdouts evaluated. The current inventory spans six shared kinase families. Receptor state, cofactors, and input provenance still need checking before a locked evaluation.
- Pose accuracy: the original unknown-pocket test recovered 1/12 valid first poses and 4/12 at any rank. Three-pocket replay reached 2/12 first and 7/12 anywhere. The CPU development reranker improved a separate open replay from 2/16 to 3/16. No new production weights shipped.
- Comparators: the 5S8I control favored the legacy engine for closest sampled pose and Protenix-Dock for first-pose ranking. A full matched comparison remains open. Boltz inference did not run on the laptop because of memory headroom.
- HIT and affinity: existing supported models run. Assay-based retraining, independent calibration, pocket-conditioned affinity gains and reliable selectivity remain open. PTEN has a known C124S model error.
- Kinetics and design: association and dissociation rate predictions are unqualified. Pocket design assembles, places and filters scaffold/fragment products. Broader de novo generation, synthesis feasibility and functional inhibition remain unverified.
- Workbench: arbitrary protein upload and receptor preparation remain open. Reported browser hangs need profiling on actual surface and electrostatics interactions. Residue-level interpretation and pocket guidance need refinement.
- Compute and validation: matched flexible GPU speed and accuracy are unqualified. Prospective wet-lab validation is deferred.

[Methodology](METHODOLOGY.md) · [Historical validation](DEVELOPMENT-AND-VALIDATION.md)
