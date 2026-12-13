# Mitsukeru V2

A structure-guided computational oncology research workbench for target exploration, molecular screening, binding and affinity assessment, docking, and evidence-driven hit discovery.

[Web workbench](https://mitsukeru.metastability.tech) · [Product and architecture](PRODUCT-AND-ARCHITECTURE.md) · [Validation and development](DEVELOPMENT-AND-VALIDATION.md) · [Known limitations](CURRENT-GAPS.md)

## Capabilities

- Explore ten oncology target families, reference structures, variants, residues, pockets and molecular geometry.
- Import and inspect candidate molecules; review supported binding and affinity estimates and matched experimental evidence.
- Run supported molecular docking, pose analysis and constrained fragment-based design.
- Explore assay-specific functional models and experimental screening workflows.
- Record research decisions and export source-bound study results.

Mitsukeru is a research prototype, not a clinical decision system. Computational rankings are not experimentally confirmed hits, and supported endpoints and validation limits vary by target.

## Repository map

| Path | Purpose |
| --- | --- |
| `app/mitsukeru/` | Python scientific engine, API and job execution |
| `app/web/` | Browser workbench and visualization |
| `app/scripts/` | Scientific computation scripts |
| `app/models/` | Model assets |
| `app/data/` | Reference structures and scientific data |
| `app/deployment/` | Native runtime assets |
| `deployment/daytona/` | Reusable Linux container build and startup |
| `development/` | Tests, research tools, validation evidence and development records |
| `media/` | Project media |
| `EXTERNAL-ARTIFACTS.json` | External runtime artifact inventory and checksums |

## Running and building

The complete Windows distribution includes a bundled runtime. Extract the matching clean-build package and run `Open Mitsukeru.cmd`. This source checkout intentionally excludes portions of that runtime.

The root `Dockerfile` and `deployment/daytona/requirements-linux.lock` describe the hosted Linux environment. Restore omitted native binaries using `EXTERNAL-ARTIFACTS.json` before attempting a container build. A complete source-only rebuild and fresh developer onboarding have not yet been verified.

The release manifest describes the packaged distribution, not the exact contents of this checkout. Full runtime and research handoff archives are distributed separately by the owner.

## Security and collaboration

Keep service credentials, cloud account configuration, private studies and session data outside version control. See [SECURITY.md](SECURITY.md). The deployment directory contains reusable infrastructure, not an invitation to access any existing account or service.

Use branches and pull requests for development. Preserve held-out datasets and qualify scientific changes against matched evaluation protocols.

## Scientific status

See [CURRENT-GAPS.md](CURRENT-GAPS.md) for open work on transfer docking, calibration, selectivity, generation, kinetics and production readiness. A successful software test or retrospective benchmark does not establish prospective efficacy, safety or clinical suitability.
