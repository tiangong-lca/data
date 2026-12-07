---
title: 天工 LCA 数据库 README
docType: repo-landing
scope: repo
status: active
authoritative: true
owner: data
language: zh-CN
whenToUse:
  - when users need Chinese human-facing repository context, maintenance status, or data access guidance
whenToUpdate:
  - when repository maintenance status, data access channels, public resource links, or README.md content change
checkPaths:
  - README_CN.md
  - README.md
  - AGENTS.md
  - .docpact/config.yaml
  - .github/workflows/publish.yml
  - release.json
  - release_notes/**
lastReviewedAt: 2026-12-07
lastReviewedCommit: 3c0f38a591f4a13bda4cfe4b8ead5944866ef6e7
lastReviewedNote: "Data #47：补充历史快照已知遗留失效引用说明以及内置离线 XSD 目录与变更范围 XML 校验脚本说明；维护状态、规范链接与归档发布声明保持不变。"
related:
  - README.md
  - AGENTS.md
  - .docpact/config.yaml
  - docs/agents/repo-architecture.md
---

# 天工 LCA 数据库

[English](README.md)

[天工 LCA 数据库](https://www.tiangong.earth/zh-CN/lca-database) | [天工 LCA 知识库](https://prism.tiangong.earth/) | [TIDAS 数据系统](https://tidas.tiangong.earth/) | [天工生命周期数据网络 (LCDN)](https://lcdn.tiangong.earth/)

> **维护说明**
>
> 本仓库作为历史快照保留，自 2026 年 6 月 21 日起不再维护，也不再通过 GitHub Release 发布下载文件。如需获取最新的天工 LCA 数据，请访问 [天工 LCA 平台](https://lca.tiangong.earth/)，打开所需数据集后使用平台中的 **Export** 按钮导出。
>
> **历史快照说明与本地校验：** 仓库中保留的历史 XML 数据集按归档原貌存放，包含已知的遗留失效相对引用及早期结构/格式差异，不作批量改写。针对定向维护变更，仓库提供内置离线 XSD 解析目录（`schemas/catalog.xml` 与 `schemas/xml.xsd`）及变更范围校验脚本（`scripts/validate-changed-xml.py --base origin/main`），仅校验受影响的 XML 文件。

欢迎访问 **天工 LCA 数据库**的历史仓库。天工 LCA 数据库由行业专家社区共同建设，汇集了中国本土单元过程数据，并将其作为开放参考数据集提供使用。

- **开放免费**：我们的数据库面向所有用户开放并免费使用，推动可持续发展数据的普惠化，促进全球协作与创新。
- **可追溯、可信赖**：数据库以透明性和可靠性为基础，确保每一条数据都经过严谨核验并清晰标注来源，为准确评估提供可信信息。
- **历史快照**：本仓库保存了天工 LCA 数据的公开历史快照。当前数据更新和导出请通过天工 LCA 平台完成。

为便于用户理解并使用天工 LCA 数据开展生命周期评价，本仓库继续作为历史参考资料保留。如需使用当前有效的数据集，请通过平台导出流程获取。

此外，我们建立了国际通用的生命周期数据共享节点 Soda4LCA，具备与联合国全球 LCA 数据访问网络 Global LCA Data Access (GLAD)、欧盟生命周期数据网络 Life Cycle Data Network (LCDN) 等国际数据平台对接的技术基础。更多信息请访问：[天工生命周期数据网络 (LCDN)](https://lcdn.tiangong.earth/)。

## 资源列表

### 基本信息

- [天工 LCA 数据库（门户）](https://www.tiangong.earth/zh-CN/lca-database)：浏览公开的天工 LCA 数据库指南与数据目录。
- [天工 LCA 平台](https://lca.tiangong.earth/)：访问最新的天工 LCA 数据，并通过平台中的 **Export** 按钮导出数据集。
- [天工 LCA 知识库（Prism）](https://prism.tiangong.earth/)：浏览 LCA 动态知识库、核心概念与背景数据库指南。
- [TIDAS 数据系统](https://tidas.tiangong.earth/)：查阅 TIDAS 规范与 JSON/ILCD 数据格式文档。
- [天工生命周期数据网络 (LCDN)](https://lcdn.tiangong.earth/)：访问公开的 ILCD / Soda4LCA 生命周期数据共享节点。
- [天工 LCA 文档](https://docs.tiangong.earth/)：查阅平台、API、CLI 与集成使用文档。
- [天工团队](https://www.tiangong.earth/zh-CN/team)

### 数据获取

- 最新数据：[天工 LCA 平台](https://lca.tiangong.earth/)
- 本仓库保留归档的 release notes 作为历史参考；本仓库不再发布新的 GitHub Release 下载文件。

### 导出当前数据

1. 打开[天工 LCA 平台](https://lca.tiangong.earth/)。
2. 查找并打开所需的数据集。
3. 点击平台中的 **Export** 按钮。
4. 根据平台提供的导出选项完成选择，并下载生成的文件。
5. 将导出的文件用于你的 LCA 软件或数据工作流。

### 使用导出数据

- 在导入 LCA 工作流前，请先从[天工 LCA 平台](https://lca.tiangong.earth/)导出当前数据集。
- 请根据项目需求和平台提供的导出选项，选择合适的数据格式和后续使用的软件。
- 具体软件的导入步骤，请参考你所使用的 LCA 工具或数据工作流文档。

### 联系我们

  欢迎与我们共同建设开放、可追溯、可信赖的生命周期数据。如有任何问题，请通过 contact@tiangong.earth 联系我们。

#### 微信公众号

  请扫描原文档中的二维码获取微信公众号信息。

  ![微信公众号](wechat.jpg)
