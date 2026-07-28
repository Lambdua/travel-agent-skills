---
name: travel-skills
description: >
  在规划出行、查询旅行相关信息与比选方案时使用。
  覆盖地点与路线查询，火车、机票、酒店等出行报价与可订线索，
  小红书等口碑与避雷核验，跨平台机票/酒店/火车比价，
  以及多日行程规划与行程取舍。
  适用意图：原子取数、比价、避雷/口碑、多日行程规划。
  关键词：行程、攻略、路线、POI、火车、高铁、机票、酒店、比价、避雷、口碑、小红书、景点、美食、行程规划、itinerary、hotel、flight、train。
---

# travel-skills

定向路由器：读完本文件后按任务组合 `references/`，**不是**互斥状态机。允许多文件同时加载。

## 第零步 setup

每次命中本 skill、开始办事前先做（幂等）：

1. 读 `~/.travel-skills/setup.json`。
2. 若状态已是 `configured` 或 `verified`，且通道静态条件仍在 → 跳过，进入下方任务地图。
3. 否则 → 读并执行 `references/core/setup.md`（探测顺序、凭证优先级、注册引导、401/MCP 恢复），完成后再继续**原出行请求**；**不要**要求请求者重述需求。

细节只在 `setup.md`；本文件不内联 SOP。MCP 已可用时不索取 HTTP Key。

## 任务地图（提示性，≤5 类）

| 任务 | 主要读取 |
|---|---|
| 原子取数（地点/库存/UGC） | `references/domains/`（`geo.md` / `inventory.md` / `ugc.md`） |
| 比价 | `references/intents/compare.md` |
| 避雷 / 口碑调查 | `references/intents/vet.md` |
| 多日行程 | `references/intents/plan.md` |
| 记忆维护 | `references/intents/memory.md` |

- 单点取数 / 比价 / 避雷**直达** domains / compare / vet，**不要**强制经 `plan`。
- 需要时可读多个 reference；保持本文件瘦，不把 SOP 正文塞进路由器。
- 证据语言见 `references/core/evidence.md`；HTTP 客户端见 `references/core/client.py`；离线 tool 快照见 `references/core/tool-catalog.json`。

## 接入

HTTP 主路径：`POST https://travel.lambdua.com/api/v1/tools/<tool>` + API Key。若 harness 已暴露 Travel MCP 工具，优先 MCP，勿重复索取 HTTP Key。细则见 `references/core/setup.md`。
