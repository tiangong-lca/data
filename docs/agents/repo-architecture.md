---
title: data Repo Architecture
docType: reference
scope: repo
status: active
authoritative: true
owner: data
language: en
whenToUse:
  - when determining whether a data, schema, stylesheet, or release-note change belongs in this repository
  - when checking source-of-truth boundaries between data, TIDAS, tooling, product UI, and workspace integration
whenToUpdate:
  - when dataset payload ownership changes
  - when bundled schema or stylesheet assets are reorganized
  - when cross-repo ownership boundaries change
checkPaths:
  - AGENTS.md
  - README.md
  - README_CN.md
  - .docpact/config.yaml
  - release.json
  - tiangong_lca_data/**
  - schemas/**
  - stylesheets/**
  - release_notes/**
  - .githooks/pre-push
  - scripts/docpact
  - scripts/docpact-gate.sh
  - scripts/build-docpact-0.1.9.sh
  - scripts/patches/docpact-0.1.9-rev-list-stdin.patch
  - scripts/install-git-hooks.sh
  - scripts/test-docpact-scripts.sh
  - .github/workflows/validate-xml.yml
  - scripts/validate-changed-xml.py
  - tests/test_validate_changed_xml.py
lastReviewedAt: 2026-12-12
lastReviewedCommit: 4b837a1af3fe9a6ad94e1c76f5a5eac57945d43e
lastReviewedNote: "Reviewed Data #57: surgically synced upstream linancn/EF-reference-package-3.1-Correction PR #10 (EF-13/14/15) and Track A PR #11 (EF-12A/12B/03A/03C/03D) across 3,681 flow XMLs and 5 LCIA method XMLs (100% xml:lang='zh' preserved); repository ownership and retired release architecture remain unchanged."
related:
  - AGENTS.md
  - .docpact/config.yaml
  - docs/agents/repo-validation.md
---

# data Repo Architecture

`tiangong-lca-data` owns checked-in TianGong LCA dataset content and bundled reference assets that ship with the dataset package.

## Owned Surfaces

- `tiangong_lca_data/**` is the checked-in dataset payload and bundled package content.
- `schemas/**` contains schema reference files that travel with the data repository, including bundled `schemas/xml.xsd` and `schemas/catalog.xml` for offline XSD validation.
- `stylesheets/**` contains transformation or presentation assets that ship with the data repository.
- `.github/workflows/validate-xml.yml` checks out the full candidate so relative links resolve. Only changed XML files enter the validator.
- `scripts/validate-changed-xml.py` and `tests/test_validate_changed_xml.py` provide zero-dependency, change-scoped XML well-formedness, relative URI, UUID, and offline XSD validation without mutating the historical snapshot.
- `release.json` records the historical dataset release version retained with archived release metadata.
- `release_notes/**` records archived versioned data release notes and release history.
- `README.md`, `README_CN.md`, and `wechat.jpg` are human-facing repository context and assets.

## Release Architecture

GitHub Release publishing is retired as of 2026-06-21. `.github/workflows/publish.yml` is retained only as a manual notice workflow and must not create tags, zip dataset payloads, publish GitHub Releases, or upload release assets.

Current TianGong LCA data access belongs to the TianGong LCA Platform at https://lca.tiangong.earth/, where users export the needed data through the platform export flow. `release.json` and `release_notes/**` remain in this repository only to preserve the historical release record.

## Non-Owner Boundaries

- `tiangong-lca-next` owns application UI and product workflow behavior.
- `tidas` owns TIDAS specification truth.
- `tidas-tools` owns conversion, validation, and export tooling implementation.
- `lca-workspace` owns root integration state and submodule pointer updates.

Do not infer app behavior, TIDAS semantics, conversion logic, or workspace delivery completion from this repository alone.

## Integration Semantics

A merged PR in this repository is repo-complete only. If the dataset snapshot must ship through the workspace, the root workspace must deliberately update the `tiangong-lca-data` submodule pointer after merge.

## Local Docpact Push Gate

This repository has a versioned local `pre-push` hook under `.githooks/pre-push` that delegates to `scripts/docpact-gate.sh` without forwarding raw Git hook arguments. The gate resolves the cached patched 0.1.9 CLI through `scripts/docpact` (built once by `scripts/build-docpact-0.1.9.sh`), refusing to fall back silently to unpatched stock binaries that hit `E2BIG`. The hook is a local developer guard for docpact config validation and enforced doc-governance linting; ordinary PRs and pushes rely on the local gate; `.github/workflows/ai-doc-lint.yml` is manual-dispatch fallback for remote reproduction.

The temporary Docpact 0.1.9 build patch is governance tooling only. It does not change data package content or the retired release workflow.

The separate read-only dependency workflow checks automation, hook, script, schema, and test PRs using sparse-checkout, workflow/shell lint, shell regression tests, and Python unit tests. It executes no attestation, publication or dataset generation workflow; [the dependency guide](dependency-updates.md) owns its monitoring and validation details.
