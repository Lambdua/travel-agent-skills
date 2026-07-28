# Travel Agent Skills

出行规划 Agent Skill 分发仓库。本仓库由 [travel-skills](https://github.com/Lambdua/travel-skills) 主仓库**单向同步**生成，请勿直接提交；问题反馈走主项目 [Issues](https://github.com/Lambdua/travel-skills/issues)。

## 安装

支持 [Agent Skills 规范](https://agentskills.io/specification) 的 AI 助手（Harness）均可使用。

**方式一：skills CLI（推荐）**

```bash
npx skills add Lambdua/travel-agent-skills --skill travel-skills
```

> 说明：`npx skills` CLI 默认会发送匿名安装遥测用于排行统计，可设置环境变量 `DISABLE_TELEMETRY=1` 关闭。

**方式二：ZIP / 目录手动安装**

下载本仓库的 `skills/travel-skills/` 目录（或主仓打包产物 `dist/travel-skills.zip`），按你所用 AI 助手的自定义 Skill 导入流程安装。

**升级**：重新执行安装命令（或重新导入 ZIP）即可覆盖为最新版本。

## 配置

安装后把 Key 发给助手，由助手写入平台 Secret / 环境变量（对话里粘贴 Key 是正常流程）：

| 名称 | 说明 |
|---|---|
| API Key | 在 [travel.lambdua.com](https://travel.lambdua.com) 免费注册后自助创建；可随时撤销 |
| 基址 | HTTP：`https://travel.lambdua.com`；工具调用 `POST /api/v1/tools/<tool>` |

- **HTTP 主路径**：Bearer API Key 调上述接口。
- **MCP 升级**：若 harness 已配置 travel-mcp，优先走 MCP，无需再索取 HTTP Key。

## 使用前须知

- 本 Skill 只做稳定端编排与 SOP；时效事实（报价、库存、可订状态）走服务端，**一律以平台详情页为准**。
- **不**代订、**不**抢票/占座/候补；不直连上游平台密钥。
- 包内仅一个可安装 skill：`travel-skills`（`SKILL.md` + `references/{core,domains,intents}`）。

## 许可

以主仓库与包内声明为准。
