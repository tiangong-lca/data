---
title: data Validation Guide
docType: guide
scope: repo
status: active
authoritative: true
owner: data
language: en
whenToUse:
  - when selecting validation for data, schema, stylesheet, release-note, or documentation-governance changes
  - when recording proof for repository-local docpact governance changes
whenToUpdate:
  - when a canonical validation command is added
  - when data or asset validation expectations change
  - when docpact governance rules or CI behavior change
checkPaths:
  - AGENTS.md
  - README.md
  - README_CN.md
  - .docpact/config.yaml
  - .github/workflows/publish.yml
  - .github/workflows/ai-doc-lint.yml
  - .github/workflows/attest-merged-pr.yml
  - .github/scripts/attest_merged_pr.py
  - .github/scripts/test_attest_merged_pr.py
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
lastReviewedCommit: 9b45e864524069c799e327d3e3224bb54d0ecd90
lastReviewedNote: "Reviewed Data #53: fixed Radioactivity flow property shortDescription (Mass -> Radioactivity on refObjectId 93a60a56-a3c8-17da-a746-0800200c9a66) in 3 local radioactive waste product-flow XMLs (8df3d2af, a60b91d7, f0aeeb00); validated all 3 changed XMLs offline with xmllint (0 errors); validation tooling and governance rules remain unchanged."
related:
  - AGENTS.md
  - .docpact/config.yaml
  - docs/agents/repo-architecture.md
---

# data Validation Guide

This repository is content-oriented and retains its historical dataset snapshot without mass-rewriting legacy payloads. Validation is change-scoped and covers touched XML files, bundled offline schemas/stylesheets, automation/scripts, and documentation governance.

## Required Validation Shape

- Data payload changes require direct review of the touched files under `tiangong_lca_data/**` plus running `scripts/validate-changed-xml.py --base origin/main`.
- Schema and stylesheet changes require reviewing the affected bundled assets and verifying offline XSD/XSLT behavior against representative XML files.
- Release metadata changes require checking that `release.json`, `release_notes/v<version>.md`, and the archived data snapshot agree. GitHub Release publishing must remain disabled.
- Automation, hook, and script changes require `actionlint -pyflakes=`, `shellcheck`, `bash scripts/test-docpact-scripts.sh`, and Python unit tests in `.github/scripts` and `tests`.
- Documentation-governance changes require docpact validation.

## Change-Scoped XML and Offline XSD Validation

The read-only `.github/workflows/validate-xml.yml` job runs for main-target changes to dataset payloads, schemas, the validator, its tests or the workflow. It verifies the PR head, checks the positive and negative fixtures, then compares that head with its merge base against the event base SHA. Hosted runs require `xmllint` and the bundled offline schemas. A pre-existing error in a touched file still fails validation. Unchanged historical files remain available as reference targets and are never bulk validated. Deletions alone do not prove the absence of inbound links.

The checked-in historical dataset snapshot preserves legacy payloads as archived and contains known broken relative references and older schema/formatting quirks. Do not mass-edit historical dataset files; validate only touched XML files when making targeted changes:

```bash
scripts/validate-changed-xml.py --base origin/main
```

The zero-dependency Python validator inspects added or modified `.xml` files (or explicitly passed file paths) and checks:

1. XML well-formedness
2. Existence of relative `uri` targets within the repository (rejecting missing targets and path traversal while ignoring external URLs)
3. ILCD lowercase UUID format on `refObjectId` attributes and `<common:UUID>` elements
4. Offline XSD conformance via `xmllint --nonet` when `xmllint` is installed on `PATH` (pass `--require-xmllint` to fail if `xmllint` is absent)

Offline XSD validation uses the bundled checksum-verified W3C `schemas/xml.xsd` (`SHA-256: 61960fb3131e38022caad5360e2f33a3382578ab3c80cd58bd74320ede61b20c`) and static OASIS catalog `schemas/catalog.xml`, which maps `http://www.w3.org/2001/xml.xsd` to local `xml.xsd`. Direct offline invocation works out of the box:

```bash
XML_CATALOG_FILES=schemas/catalog.xml xmllint --nonet --noout \
  --schema schemas/ILCD_SourceDataSet.xsd \
  tiangong_lca_data/sources/4bc9807c-8f71-409d-91a0-b6e84199aa78.xml
```

`schemas/ILCD_Documentation.xsd` is an unused upstream documentation-annotation schema referencing W3C `XMLSchema.xsd` and is not imported by any ILCD dataset schema. `tiangong_lca_data/ILCDLCIAMethodologies.xml` includes `Environmental Footprint` to match the bundled LCIA methods checked by `xsltproc stylesheets/validate.xsl`.

Run the validator unit tests with:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py' -v
```

## Docpact Validation

Run these commands for governance changes:

```bash
scripts/build-docpact-0.1.9.sh
scripts/docpact validate-config --root . --strict
scripts/docpact lint --root . --base origin/main --head HEAD --mode enforce
```

The pinned build checks the Docpact 0.1.9 source commit, source-file and lockfile SHA-256 values, the reviewed patch SHA-256, and the patched source SHA-256. It runs the upstream Rust tests and a locked release build, caches the compiled binary under `${XDG_CACHE_HOME:-$HOME/.cache}/tiangong-data-docpact/` keyed by commit and patch SHA-256, and cleans temporary build directories on exit or failure. Repeated invocations reuse the cached binary immediately. The patch changes only the Git freshness query transport: all tracked paths go to one `git rev-list --stdin` invocation, retaining merge-history semantics while avoiding OS argument limits. A newline-containing path fails closed. The manual `ai-doc-lint` workflow delegates to the same build and gate when remote reproduction is needed; it does not add a baseline, waiver, or dataset exclusion.

## Exact-Head Qualification for an Already Merged PR

`.github/workflows/attest-merged-pr.yml` is a manual `workflow_dispatch` workflow on `main`. Supply the PR number and exact original `baseRefOid`, `headRefOid`, and `mergeCommit` SHA values from GitHub's PR record. The read-only job validates the merged same-repository PR and main target against GitHub GraphQL, checks out trusted main tooling via sparse-checkout (`scripts`, `.github/scripts`, `schemas`) and the historical head separately without persisted credentials, proves the original base is an ancestor of the head and the merge commit is reachable from the dispatched main commit, then runs the trusted checksum-pinned Docpact binary directly against that exact base/head diff. It validates strict config and uses enforced lint without a baseline, waiver, narrowed file set, or candidate-provided script.

Only after every validation step succeeds does a separate publisher job run with `pull-requests: read` and `statuses: write`. It performs an authenticated fresh PR identity read, never checks out or executes historical code, and posts `data/merged-pr-exact-docpact` SUCCESS to the exact head with a link to the validating run. This context attests the listed checks only; scientific acceptance, platform operations, and workspace integration remain separately governed. Review the run, posted commit status, and target PR's status rollup after dispatch. The workflow is not automatic PR CI and does not justify bypassing failed checks.

## Future Automation

If this repository expands its validation wrappers later, update this file, `AGENTS.md`, and `.docpact/config.yaml` in the same change. The current publish workflow is a retired release notice, not release automation or a general data validation wrapper.

## Dependency Workflow PR Checks

`.github/workflows/dependency-pr.yml` is scoped to main-target automation, hook, script, schema, and test PRs plus manual validation, using sparse-checkout (`.github`, `.githooks`, `scripts`, `schemas`, `tests`) with read-only repository permission. It runs checksum-pinned `actionlint -pyflakes=` (with `shellcheck` enabled), direct `shellcheck` over `.githooks/pre-push` and repository shell scripts, `bash scripts/test-docpact-scripts.sh`, and Python unit tests in `.github/scripts` and `tests`. It does not invoke the manual attestation workflow or its status publisher, regenerate data, or qualify scientific content. Monitoring, local commands and tool-update requirements live in [dependency-updates.md](dependency-updates.md).

## Local Docpact Push Gate

Install the versioned local hook once per checkout:

```bash
./scripts/install-git-hooks.sh
```

The `pre-push` hook runs `scripts/docpact-gate.sh` without forwarding raw Git hook arguments. `scripts/docpact-gate.sh` supports `--base <ref>` / `--base=<ref>` and `--head <ref>` / `--head=<ref>`, fails fast with exit status 2 on unknown flags or missing values, delegates CLI lookup to `scripts/docpact`, and performs strict config validation plus enforced lint before the push leaves the machine. `scripts/docpact` checks `DOCPACT_BIN` first and then the deterministic cached patched binary from `scripts/build-docpact-0.1.9.sh`, refusing to fall back silently to unpatched stock 0.1.9 binaries that hit `E2BIG`. The default comparison base is `origin/main` (override with `DOCPACT_BASE_REF=<ref>` or `--base`). The gate writes its detailed report to a temporary file so normal pushes do not create `.docpact/runs/` artifacts.

Run the local shell regression suite for the Docpact wrapper, cache builder, gate, and hooks with:

```bash
bash scripts/test-docpact-scripts.sh
```
