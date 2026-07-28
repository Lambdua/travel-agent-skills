# setup — 通道预检与凭证引导

本文件是单包路由器**第零步**的执行细则。每次命中 `travel-skills`、开始办事前由路由器触发；完成后继续**原始出行请求**，不要要求请求者重述需求。

不负责：记忆初始化、安装其它 skills、业务取数、数据源健康检查、真实价格/库存验证。

## 能力谓词（平台无关）

正文只写动作与谓词，不写死某一 harness 的工具名。执行时按当前会话实际能力判断：

| 谓词 | 含义 |
|---|---|
| Travel MCP 可发现 | 当前会话已暴露已配置的 Travel MCP 工具（结构锚点如 `geo_geocode` 等稳定 tool **可被列出**即可；**不要**为探测而调用） |
| HTTP 可执行 | 能经 `python`（`client.py`）或 `curl` / harness 原生 HTTP 发带 Bearer 与 JSON body 的 HTTPS 请求 |
| HTTP Key 可解析 | 显式参数 / `TRAVEL_API_KEY` / harness 安全持久 / `~/.travel-skills/credentials.json` 之一已有有效 Key |
| 原生搜索等可选能力 | 不参与本文件成功门槛；业务侧按需轻量探测 |

成功门槛：至少一个通道达到 `configured`（MCP 可发现，或 HTTP 可执行且 Key 可解析）。MCP 已就绪时**不索取、不强制**再配 HTTP Key；可说明 HTTP 为可选回退。

## 第零步入口（幂等）

1. **读取文件** `~/.travel-skills/setup.json`（Windows 上 `~` 为当前用户目录）。文件不存在 = 尚未配置。
2. 若 `status` 已是 `configured` 或 `verified`，且已选通道的**静态条件仍在**（见下「重复运行」）→ 快速返回，进入任务地图；**不要**重写时间戳，**不要**重复索取 Key。
3. 若文件缺失、`status` 为 `invalid`、或静态条件已失效 → 按本文完成探测与写入，再继续原任务。
4. `schema_version` 主版本未知时：停止覆盖，提示升级本 skill；保留原文件供诊断。

## 通道探测顺序

1. 请求者明确指定 MCP 或 HTTP → 遵从，仍须验证静态运行条件。
2. 否则：若 Travel MCP 可发现 → 选 `channel: mcp`。
3. 否则：探测 HTTP 执行能力，按 transport 选第一个可用：
   - `python`：能**运行 shell**，且能调用兼容随包标准库客户端的 Python；优先 `references/core/client.py`。
   - `curl`：无可用 Python，但 shell 有支持 HTTPS、JSON body、Bearer 的 `curl`；按 `client.py` 契约发等价请求（**无**包内 `curl.md`）。
   - `native`：无上述命令路径，但 harness 能发带自定义 header 与 JSON body 的 HTTPS 请求；同样遵循 `client.py` 契约。
4. MCP 与 HTTP 都不可用 → 停止，说明缺少什么与可执行下一步；**不要**写入「已配置」。

`python` / `curl` / `native` 是 HTTP **transport**，不是与 MCP / HTTP 并列的第三业务通道。不维护平台版本矩阵。

## HTTP 缺 Key：注册与粘贴

仅当走 HTTP 分支且 Key 尚不可解析时引导：

1. 说明需要有效 Travel API Key 才能走 HTTP。
2. 已有账号：[登录](https://travel.lambdua.com/web/login)；新用户：[注册](https://travel.lambdua.com/web/register)。
3. 登录后进入 Account Hub（`/web`），复制**任意有效** Key，或按需新建命名 Key。
4. 请请求者把 Key 提供给当前 harness；不要附带账号密码或验证码。
5. 保存后继续原始任务，不要求重新发起。

禁止：声称 harness 会自动获取/创建/选择默认 Key；索取上游平台账号、Cookie 或非 Travel 的 API Key；在用户可见回复中复述完整 Key。

## 凭证优先级与落盘

### 写入与「已配置」判定顺序

1. 当前调用显式提供；
2. 环境变量 `TRAVEL_API_KEY`；
3. harness 安全持久配置；
4. `~/.travel-skills/credentials.json`。

收到粘贴的 Key 后：

- 优先写入 harness 安全持久配置；
- 无此能力则**写入或覆盖文件** `~/.travel-skills/credentials.json`；
- 平台允许时收紧该文件权限。

通用凭证文件形态（仅用户目录，**不得**写入 skill 包、项目仓库、普通记忆或诊断日志）：

```json
{
  "api_key": "<secret>",
  "base_url": "https://travel.lambdua.com"
}
```

`client.py` 只解析显式参数 / `TRAVEL_API_KEY` / 通用凭证文件，不读 harness 私有路径。若 Key 仅在 harness 安全存储，调用 `client.py` 前须注入环境变量、写入通用凭证文件，或以显式参数传入。

不修改 shell profile。若 Key 仅会话级，须向请求者说明。

## `setup.json`（无 secret）

跨 harness 状态真源：`~/.travel-skills/setup.json`。最小结构：

```json
{
  "schema_version": 1,
  "base_url": "https://travel.lambdua.com",
  "channel": "http",
  "http_transport": "python",
  "credential_source": "harness",
  "status": "configured",
  "configured_at": "2026-07-20T12:00:00Z",
  "verified_at": null
}
```

| 字段 | 约定 |
|---|---|
| `channel` | `mcp` \| `http` |
| `http_transport` | 仅 HTTP：`python` \| `curl` \| `native` |
| `credential_source` | `explicit` \| `env` \| `harness` \| `file`（只记类别，不记 secret）；MCP 分支可省略 |
| `status` | `configured` \| `verified` \| `invalid` |
| `verified_at` | 仅真实业务调用通过鉴权后填写 |
| `base_url` | 可由 `TRAVEL_BASE_URL` 覆盖；默认 `https://travel.lambdua.com` |

写入用原子替换；时间 UTC ISO 8601；未知字段向前兼容。

**不得**写入：完整 Key、Key 名称、请求 payload、业务结果、聊天内容、harness 私有路径。

## 状态机：configured → verified

### 不发合成探活

静态检查通过后写 `status: configured`，反馈通道已配置、将用**第一次真实 Travel 查询**完成验证。不要调用固定地址的 `geo_geocode`，不要伪造探活 payload。

### 第一次真实调用后（domains / intents 任一路径）

| 观察 | 更新 |
|---|---|
| 通过鉴权且正常结果 | `verified` + 填写 `verified_at` |
| 通过鉴权但 `degraded` / 空结果 / 业务软失败 | 仍升 `verified`；业务侧按 `evidence.md` 披露降级 |
| HTTP `401` | `invalid`，清空 `verified_at`，进入 HTTP 重配 |
| MCP 未认证 / 授权失效 / 工具消失 | `invalid`，引导 harness 重连 MCP / OAuth |
| 网络不可达或超时 | 保持 `configured`；说明尚未验证；**不要**误判 Key 失效 |

`verified` 首次达成时可说明一次；随后不重复播报。上游降级不是配置失败。

## 401 / MCP 失效恢复

### HTTP Key 失效（401）

1. 标 `invalid`，不自动反复重试。
2. 说明 Key 无效或已吊销；请请求者提供另一把有效 Key。
3. 新 Key 按凭证优先级保存后回 `configured`，用**原始真实 case**再验证。
4. 不自动吊销旧 Key；不在错误/日志中输出 Key。

### MCP 失效

1. 优先引导当前 harness 的 MCP 重连 / OAuth。
2. **仅当**已解析到 HTTP Key 时，可单次回退 HTTP，并披露切换。
3. 不得把 MCP OAuth 凭证当成可导出的 HTTP Key。
4. MCP 已返回业务软失败（`degraded` / 空结果等）时，不要用 HTTP 重复同一 Dispatch（见 `client.py`）。

失败反馈须保留原始任务；修复后自动继续。

## 重复运行（已配置快回）

1. 读 `setup.json`。
2. 只做静态能力复核，不发业务请求。
3. 已选通道仍可发现、所需凭证仍可解析 → 快速返回；不重写 `configured_at` / `verified_at`，不重复索取 Key。
4. 仅当请求者显式要求换通道 / Key / base URL 时才更新。
5. 文件损坏：保留原文件，报告字段问题后再重建。

## 反馈话术（最小）

| 状态 | 对请求者 |
|---|---|
| MCP configured | Travel MCP 已发现；将用第一次真实查询完成验证 |
| HTTP configured | Travel HTTP 与凭证已配置；将用第一次真实查询完成验证 |
| verified | 首次验证时说明通道已验证；随后不重复播报 |
| verified + degraded | 通道与鉴权正常；当前上游数据源降级 |
| invalid HTTP | Travel API Key 无效或已吊销，请提供另一把有效 Key |
| invalid MCP | Travel MCP 授权或连接已失效，请在当前 harness 重新连接 |
| 无执行能力 | 明确缺少 MCP 与可用 HTTP transport，并给出可执行的下一步 |

## 秘密边界（硬约束）

- Secret / 凭证只落在**用户目录**（`~/.travel-skills/credentials.json`）或 harness 安全存储 / 环境变量。
- **禁止**写入 skill 包、仓库、prompt 模板、对话日志、普通记忆文件或诊断输出。
- `setup.json` 只记通道与状态元数据，永不存 Key。
