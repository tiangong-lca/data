---
title: TianGong LCA Database README
docType: repo-landing
scope: repo
status: active
authoritative: true
owner: data
language: en
whenToUse:
  - when users need human-facing repository context, maintenance status, or data access guidance
whenToUpdate:
  - when repository maintenance status, data access channels, or public resource links change
checkPaths:
  - README.md
  - README_CN.md
  - AGENTS.md
  - .docpact/config.yaml
  - .github/workflows/publish.yml
  - release.json
  - release_notes/**
lastReviewedAt: 2026-12-07
lastReviewedCommit: 3c0f38a591f4a13bda4cfe4b8ead5944866ef6e7
lastReviewedNote: "Data #47: documented historical snapshot legacy broken-reference caveat alongside the bundled offline XSD catalog and change-scoped XML validator; maintenance status, links, and retired release claims remain unchanged."
related:
  - README_CN.md
  - AGENTS.md
  - .docpact/config.yaml
  - docs/agents/repo-architecture.md
---

# TianGong LCA Database

[简体中文](README_CN.md)

[TianGong LCA Database](https://www.tiangong.earth/en/lca-database) | [TianGong LCA Knowledge Base](https://prism.tiangong.earth/en/) | [TIDAS Specification](https://tidas.tiangong.earth/en/) | [TianGong LCDN](https://lcdn.tiangong.earth/)

> **Maintenance notice**
>
> This repository is retained as a historical snapshot and is no longer maintained as of June 21, 2026. GitHub Release downloads are no longer published from this repository. For the latest TianGong LCA data, go to the [TianGong LCA Platform](https://lca.tiangong.earth/), open the dataset you need, and use the **Export** button to download it.
>
> **Historical snapshot scope & local validation:** Checked-in historical XML files are preserved as archived and include known legacy broken relative references and older schema/formatting quirks that are intentionally not mass-rewritten. For targeted repository maintenance, bundled offline XSD resolution (`schemas/catalog.xml` + `schemas/xml.xsd`) and the change-scoped validator (`scripts/validate-changed-xml.py --base origin/main`) validate touched XML files locally without scanning the full historical snapshot.

Welcome to the historical repository of **TianGong LCA Database**. Constructed by a community of industry experts, the TianGong LCA database brought together unit process data in China and made it available as an open reference dataset.

- **Open & Free**: Our database is openly accessible and free for all, promoting the democratization of sustainability data to foster global collaboration and innovation.
- **Traceable & Credible**: Built on a foundation of transparency and reliability, our database ensures every piece of data is meticulously verified and clearly sourced, offering trusted information for accurate assessments.
- **Historical Snapshot**: This repository preserves a public snapshot of TianGong LCA data. Current data updates and exports are available through the TianGong LCA Platform.

To make it easier for you to understand and conduct LCA using TianGong LCA data, this repository remains available as supplemental historical reference material. For active datasets, use the platform export flow.

Besides, we have established an internationally universal life cycle data sharing node, the Soda4LCA, which possesses the technical foundation to connect with international data platforms such as the Global LCA Data Access (GLAD) of the United Nations and the Life Cycle Data Network (LCDN) of the European Union. For more information, please see: [TianGong Life Cycle Data Network (LCDN)](https://lcdn.tiangong.earth/).

## List of Resources
### Basic information
- [TianGong LCA Database (Portal)](https://www.tiangong.earth/en/lca-database): Browse public TianGong LCA database guides and dataset catalog pages.
- [TianGong LCA Platform](https://lca.tiangong.earth/): Access the latest TianGong LCA data and export datasets with the platform's **Export** button.
- [TianGong LCA Knowledge Base (Prism)](https://prism.tiangong.earth/en/): Explore the living LCA knowledge base, concepts, and background-database guides.
- [TIDAS Specification](https://tidas.tiangong.earth/en/): Read the TianGong Data System specification and JSON/ILCD schema documentation.
- [TianGong Life Cycle Data Network (LCDN)](https://lcdn.tiangong.earth/): Access the public ILCD / Soda4LCA life cycle data distribution node.
- [TianGong LCA Docs](https://docs.tiangong.earth/en/): Read platform, API, CLI, and integration documentation.
- [TianGong Team](https://www.tiangong.earth/en/team)

### Data access

- Latest data: [TianGong LCA Platform](https://lca.tiangong.earth/)
- Archived release notes are kept in this repository for historical reference. New GitHub Release downloads are no longer published from this repository.

### Export current data

1. Open the [TianGong LCA Platform](https://lca.tiangong.earth/).
2. Find and open the dataset you need.
3. Click the platform's **Export** button.
4. Select the available export options and download the generated file.
5. Use the exported file in your LCA software or data workflow.

### Using exported data

- Export current datasets from the [TianGong LCA Platform](https://lca.tiangong.earth/) before importing them into your LCA workflow.
- Choose the export format and downstream software according to your project requirements and the options available on the platform.
- For software-specific import steps, refer to the documentation of the LCA tool or data workflow you use.


### Contact us

  Join us in building open, traceable, and credible life cycle data. If you have any questions, please feel free to contact us at contact@tiangong.earth.

#### WeChat Official Account

  Please scan the QR code in the original document for WeChat Official Account information.
  
  ![WeChat Official Account](wechat.jpg)
