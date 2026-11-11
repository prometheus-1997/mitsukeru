# Mitsukeru V2
Private development handoff for the oncology research prototype. This repository contains the Mitsukeru application, engine code, saved models, structural data, tests, development tools and technical history. The parent MetaStability website is outside this repository.

## Start here
1. Read PRODUCT-AND-ARCHITECTURE.md for capabilities, scientific contracts and model architecture.
2. Read DEVELOPMENT-AND-VALIDATION.md for experiments, measured results, decisions and migration details.
3. Read CURRENT-GAPS.md before planning V3. Working software does not establish broad scientific validation.
4. Development tests and research tools are in development/. Application code is in app/mitsukeru and app/web; model assets are in app/models.

## Run and build
For the existing Windows application, extract the full clean-build ZIP and run Open Mitsukeru.cmd. This source checkout intentionally excludes its bundled runtime. The Dockerfile and deployment/daytona/requirements-linux.lock describe the hosted Linux environment. Restore omitted native binaries from the matching full clean-build ZIP before building Docker: paths and checksums are listed in EXTERNAL-ARTIFACTS.json. Docker setup has not been freshly rebuilt from this checkout.

## Full handoff artifacts
The owner separately provides Mitsukeru-v2-clean-build.zip and Mitsukeru-v2-research-evidence.zip with SHA256 sidecars. The first contains the complete packaged runtime; the second contains available experimental data, raw logs and results, with EVIDENCE-INDEX.json documenting scope and omissions. They are not uploaded as ordinary Git files. The release-manifest.json describes the packaged distribution, not the contents of this source checkout.

## Credentials and collaboration
Provide deployment credentials separately through your team's secret manager. Never commit service keys, private studies or tokens. Use branches and pull requests for V3. Preserve held-out datasets; testing on a set and then training on it turns that set into development data. Retain prior benchmark results and qualify replacements on matched evaluation protocols.

## Status
This is a research prototype, not a production-qualified drug discovery or clinical system. Refer to the gap document for docking transfer, calibration, selectivity, generation, kinetics and production work. A new developer-machine onboarding and complete source-only rebuild remain to be verified.
