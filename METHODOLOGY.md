# Research methodology

## Existing proof of concept

The original workbench uses explicit target, variant, structure and assay context; it records source identities, candidate molecules and study revisions. The implementation includes source-mapped pocket geometry, reference-condition electrostatics, supported biochemical predictions, docking and constrained fragment enumeration.

A variant annotation does not generate a mutant structure. The existing electrostatics calculations use pH 7.4, 0.15 M salt and 298.15 K; they do not model the acidic tumor microenvironment. Prediction coverage and docking support are narrower than the structural target panel.

[Architecture](PRODUCT-AND-ARCHITECTURE.md) · [Historical validation](DEVELOPMENT-AND-VALIDATION.md)

## Next build — research direction

| Track | Research question | Evaluation |
|---|---|---|
| Resistant small molecules | Can molecular comparisons distinguish resistance-associated mutant states from wild type? | Paired state and assay comparisons, selectivity evidence, independent resistance-aware evaluation. |
| Covalent engine | Can reversible recognition, covalent engagement and nonspecific reactivity be distinguished? | Separate engagement, kinetic and selectivity endpoints; matched controls. |
| Acidic tumor physics | How sensitive are molecular hypotheses to environmental conditions? | Condition-matched evidence, protonation and electrostatic uncertainty, sensitivity analysis. |
| Antibody design | Can sequence and structure inform antigen recognition and specificity? | Antigen-state evidence, specificity and developability assessments. |
| mRNA behaviour | How do sequence, structure and context relate to stability and translation? | Separate endpoint-specific data and independent sequence-family evaluation. |

These are intended research tracks, not results of the current build.

## Evidence

Define the biological state, endpoint and comparison before evaluation. Preserve data and model provenance. Keep experimental observations distinct from predictions and assess against appropriate baselines, held-out data, uncertainty and failure cases. Do not conflate binding with functional activity, or computational ranking with prospective efficacy.
