# Metastability Onco

A very small proof of concept for computational oncology research. Originally developed as Mitsukeru V2, the next build will be called **Metastability Onco**.

### In development

**Drug resistance. Selectivity. Tumor-context physics.**

- **Small-molecule & covalent engine:** oncology drug resistance, mutant versus wild-type selectivity, and acidic tumor microenvironment physics.
- **Antibody design:** antigen recognition, specificity and developability.
- **mRNA behaviour:** sequence–structure relationships, stability and translation.

The existing proof of concept explores molecular structures, assay-specific predictions, docking and constrained molecular design. The new research directions are not yet validated features.

### Repository

| | |
|---|---|
| [Methodology](METHODOLOGY.md) | Scientific approach and evaluation |
| [Current gaps](CURRENT-GAPS.md) | Existing limitations and research priorities |
| [Architecture](PRODUCT-AND-ARCHITECTURE.md) | Legacy engine and workbench |
| [Validation](DEVELOPMENT-AND-VALIDATION.md) | Historical measurements and experiments |
| `app/` | Engine, frontend, models and data |
| `development/` | Research and tests |
| `deployment/container/` | Optional Linux container |

The original Windows distribution uses a bundled runtime. This source checkout omits some native runtime artifacts; see [EXTERNAL-ARTIFACTS.json](EXTERNAL-ARTIFACTS.json). A clean source-only rebuild has not been verified.

Research use only; computational hypotheses are not experimentally established drug activity or clinical evidence.
