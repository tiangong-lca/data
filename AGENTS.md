---
title: data AI Working Guide
docType: contract
scope: repo
status: active
authoritative: true
owner: data
language: en
whenToUse:
  - when a task may change checked-in TianGong LCA dataset content, bundled schemas, bundled stylesheets, or release-note content
  - when routing work from the workspace root into tiangong-lca-data
  - when deciding whether a change belongs here, in tidas-tools, in tiangong-lca-next-docs, or in lca-workspace
whenToUpdate:
  - when repo ownership or source-of-truth boundaries change
  - when the repo gains a canonical validation workflow or packaging rule
  - when repo-local docpact governance or source docs change
checkPaths:
  - AGENTS.md
  - README.md
  - README_CN.md
  - .docpact/config.yaml
  - docs/agents/**
  - release.json
  - schemas/**
  - stylesheets/**
  - release_notes/**
  - tiangong_lca_data/**
  - wechat.jpg
  - .github/workflows/publish.yml
  - .github/workflows/ai-doc-lint.yml
  - .github/workflows/attest-merged-pr.yml
  - .github/workflows/dependency-pr.yml
  - .github/dependabot.yml
  - .github/scripts/attest_merged_pr.py
  - .github/scripts/test_attest_merged_pr.py
  - .githooks/**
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
lastReviewedCommit: c9c4e724f85bb420357981c2e9800245864799ca
lastReviewedNote: "Reviewed Data #59: surgically synced upstream linancn/EF-reference-package-3.1-Correction PR #13 (EF-17, 2d747d01f..b1f0c84e4) across 46,187 flow XMLs and 10 LCIA method XMLs (50,462 surgical line replacements, 0 LCIA meanValue changes, 100% xml:lang='zh' preserved, completing 100% field-level parity with ef@78846dc82 across all 49,385 checked-in flows and 11 LCIA methods); repository ownership, branch policy, validation tooling, and retired release boundaries remain unchanged."
related:
  - .docpact/config.yaml
  - docs/agents/repo-architecture.md
  - docs/agents/repo-validation.md
  - README.md
---

# AGENTS.md — data AI Working Guide

`tiangong-lca-data` owns checked-in TianGong LCA dataset content plus bundled reference assets that ship with the dataset package. Start here when the task may change data files, schema assets, or release-note content.

## AI Load Order

Load docs in this order:

1. `AGENTS.md`
2. `.docpact/config.yaml`
3. `docs/agents/repo-architecture.md`
4. `docs/agents/repo-validation.md`
5. `README.md` and `README_CN.md` only when you need human-facing product or download context

Do not start by inferring ownership from the workspace root or from downstream consumers.

## Repo Ownership

This repo owns:

- `tiangong_lca_data/**` for checked-in dataset payloads and bundled data-package content
- `schemas/**` for bundled schema reference files that travel with the dataset repository
- `stylesheets/**` for bundled transformation or presentation assets that ship with the data package
- `release.json` for the historical dataset release version retained with archived release metadata
- `release_notes/**` for archived versioned data release notes
- `README.md`, `README_CN.md`, and `wechat.jpg` for human-facing repository context

This repo does not own:

- application UI, workflow behavior, or frontend routing
- TIDAS specification truth, conversion logic, or export tooling implementation
- root workspace integration and submodule pointer updates

Route those tasks to:

- `tiangong-lca-next` for frontend product behavior
- `tidas` for TIDAS specification truth
- `tidas-tools` for conversion, validation, and export tooling logic
- `lca-workspace` for root integration after merge

## Branch Facts

- GitHub default branch: `main`
- True daily trunk: `main`
- Routine branch base: `main`
- Routine PR base: `main`

## Runtime Facts

- On main-target pull requests, `.github/workflows/validate-xml.yml` requires offline validation of changed XML at the PR head. The separate dependency and attestation workflows keep their existing scopes.
- This repo is content-oriented and retains historical dataset payloads untouched; use `scripts/validate-changed-xml.py --base origin/main` for change-scoped XML validation (well-formedness, diff-scoped relative `uri` checks, ILCD UUID checks, strict CAS check-digit validation, and schema-batched offline `xmllint --nonet` via `schemas/catalog.xml` + `schemas/xml.xsd` when `xmllint` is installed)
- Validation is change-scoped: review touched data assets directly and verify structural expectations against bundled offline schema/style assets without mass-rewriting the historical snapshot
- GitHub Release publishing is retired as of 2026-06-21. `release.json` and `release_notes/**` are retained as historical release metadata only; current data access is through the TianGong LCA Platform export flow at https://lca.tiangong.earth/.
- `.github/workflows/publish.yml` is intentionally a retired notice workflow. It must not create tags, archives, GitHub Releases, or release assets.
- Repo-local documentation governance is encoded in `.docpact/config.yaml` and enforced locally by the pre-push docpact gate; `.github/workflows/ai-doc-lint.yml` is manual-dispatch fallback
- `.github/workflows/attest-merged-pr.yml` is a manually dispatched, exact-head qualification path for an already merged same-repository PR. Its read-only job uses sparse-checkout for trusted main tooling, checks the immutable PR identities and complete original Docpact diff; a separate status-only job with `pull-requests: read` and `statuses: write` attests success only after authenticated PR identity verification. It does not replace data-science review, run candidate scripts, or publish dataset content.
- `.github/workflows/dependency-pr.yml` separately validates automation, hook, script, schema, and test PRs using sparse-checkout, `actionlint` (with `shellcheck`), direct `shellcheck`, shell regression tests (`scripts/test-docpact-scripts.sh`), and Python unit tests (`.github/scripts` and `tests`). Actions-only monitoring and tool pins follow `docs/agents/dependency-updates.md`; these checks do not dispatch attestation or qualify dataset content.
- For documentation-governance changes, run `scripts/docpact validate-config --root . --strict` and `scripts/docpact lint --root . --base origin/main --head HEAD --mode enforce`

## Hard Boundaries

- Do not invent app behavior, API behavior, or solver semantics in this repo.
- Do not move dataset-package ownership into `tidas`, `tidas-tools`, or `tiangong-lca-next`.
- Do not treat a merged child PR here as workspace-delivery complete if the root repo still needs a submodule bump.

## Workspace Integration

A merged PR in `tiangong-lca-data` is repo-complete, not delivery-complete.

If the data change must ship through the workspace:

1. merge the child PR into `tiangong-lca-data`
2. update the `lca-workspace` submodule pointer deliberately
3. run any later workspace-level validation that depends on the new data snapshot

## Local Docpact Push Gate

Install the versioned local hook once per checkout:

```bash
./scripts/install-git-hooks.sh
```

The `pre-push` hook runs `scripts/docpact-gate.sh` (without forwarding raw Git hook arguments), which delegates CLI lookup to `scripts/docpact` and performs strict config validation plus enforced lint before the push leaves the machine. The wrapper checks `DOCPACT_BIN` first and then the deterministic cached patched 0.1.9 binary produced by `scripts/build-docpact-0.1.9.sh`, refusing to fall back silently to unpatched stock 0.1.9 binaries that fail with `E2BIG` on this repository. The default comparison base is `origin/main`. Override it for unusual stacks with `DOCPACT_BASE_REF=<ref>` or `scripts/docpact-gate.sh --base <ref>` / `--base=<ref>`; unknown flags fail closed with exit status 2. The gate writes its detailed report to a temporary file so normal pushes do not create `.docpact/runs/` artifacts.

The full dataset exceeds the OS argument limit in the published Docpact 0.1.9 Git freshness query. Build and cache the exact-source, checksum-verified 0.1.9 patch once per machine (stored under `${XDG_CACHE_HOME:-$HOME/.cache}/tiangong-data-docpact/` keyed by source commit and patch SHA-256, with automatic cleanup of temporary build directories):

```bash
scripts/build-docpact-0.1.9.sh
scripts/docpact-gate.sh --base origin/main
```

The manual `ai-doc-lint` fallback uses that same build and gate. The patch sends the complete path set to one Git history query through stdin; it does not narrow dataset coverage or skip any governance finding.
