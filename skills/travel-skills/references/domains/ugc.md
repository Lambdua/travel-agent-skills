# ugc — 小红书笔记 / 评论 / 主页 / 点点 AI

原子取数直达本域。完整请求字段与响应 schema 以 `references/core/tool-catalog.json`（离线快照）或 live `{BASE}/openapi.json` / `{BASE}/docs` 为准；**不要**在会话中手抄全表。调用经 Travel MCP（已配时优先）或 HTTP（`references/core/client.py` / 等价请求）。证据语言见 `references/core/evidence.md`。

本域只提供 UGC **原料**（搜索命中、详情、评论、主页、点点线索）。**不**冒充完整口碑调查或定案；定案级避雷 / 口碑结论 → `intents/vet.md`。

登录态由 MCP 服务方**共享 profile** 维护；**不向请求者索取**平台账号/Cookie。共享 profile **一并发**；只读控量；失败时保留缺口，**不伪造**笔记或评论。

## 工具选择

| Tool | 何时用 | 何时不用 |
|---|---|---|
| `xhs_search_note` | 按关键词找笔记列表 | 已有可靠 `note_id` 只要详情；要定案级口碑 |
| `xhs_get_note_detail` | 取单篇标题/正文/图片/互动/发布信息 | 只要搜索列表；要整页评论树 |
| `xhs_get_note_comments` | 取一级评论与子回复 | 尚未定位到具体笔记 |
| `xhs_get_user_profile` | 看作者主页、粉丝与最近笔记 | 要把主页当成「商家已认证」硬事实 |
| `xhs_ask_ai` | 用点点 AI 快速发现线索与引用笔记 | 要单独支撑关键体验主张或定案 |

入参要点（细节以 catalog/OpenAPI 为准）：

- `xhs_search_note`：`query`；可选 `page` / `page_size` / `sort`。
- `xhs_get_note_detail`：`note_id`；建议带搜索带回的 `title_hint`（卡片找不到时兜底）。
- `xhs_get_note_comments`：`note_id`；建议保留搜索的 `xsec_token` 与 `title_hint`（不在详情页时用于导航/定位）。
- `xhs_get_user_profile`：`user_id`；可选是否带最近笔记及条数上限。
- `xhs_ask_ai`：自包含 `prompt`；连续追问可传 `conversation_id`。

可追溯到具体作者、内容与时间的笔记/评论/主页材料通常为 **L3**。点点 AI（`xhs_ask_ai`）回答为 **L4**；其引用笔记若再取详情/评论，可按实际内容升为 L3 原料，但 AI 摘要本身仍是 L4。

## 取证顺序（域内串联）

默认顺序：**搜索 → 详情 → 评论**；需要作者背景时再拉主页。

1. **关键词发现**  
   `xhs_search_note` → 从 `items[]` 取 `note_id`；**保留** `xsec_token`、标题（作 `title_hint`）与 `url`。
2. **读正文**  
   `xhs_get_note_detail`（`note_id` + `title_hint`）→ 呈现可追溯摘要；保留 `captured_at` / `notices`。
3. **读评论**  
   `xhs_get_note_comments`（带上 `xsec_token` / `title_hint` 若有）→ 评论是体验线索，不是普遍硬事实。
4. **作者背景（可选）**  
   从详情/搜索取 `user_id` → `xhs_get_user_profile`；用于判断是否值得继续取证，**不**自动等于可信背书。
5. **点点线索（可选，靠前或补充）**  
   `xhs_ask_ai` 可加速选题与引用列表；向请求者标明 L4；若要支撑体验主张，须再对引用 `note_id` 走详情/评论。

串联纪律：

- 每步只读、控量；共享 profile 一并发，避免并行狂刷。
- 任一步 `degraded` / 空 `items` / 业务软失败：保留 notices，说明缺口；**不要**用模型常识补全「笔记/评论原文」。
- 多条笔记冲突时并列披露，不在本域做 `verdict` / `leaning` 定案。

与库存/地理的衔接：候选来自 `domains/inventory.md` 或地点来自 `domains/geo.md` 时，本域只负责围绕该候选取 UGC 原料；是否达到口碑结论门槛由 `intents/vet.md` 判断。

## 证据与表达

- 具体笔记/评论/可定位主页内容：通常 **L3**；对请求者可用「可追溯到具体作者与时间的亲历内容」表述。
- `xhs_ask_ai`：**L4**；只作发现与待核实线索，不单独定案。
- `items[]` / 单条内容是证据原料，不是推荐项，也不是口碑结论强度（`verdict` / `leaning` / `clue` 见 vet）。
- `degraded=true` 或空结果：说明无法取得该笔记/评论；可稍后重试，**不要**伪造 UGC。

## 示例（示意，字段以 schema 为准）

**1. 搜索 → 详情**

```text
call xhs_search_note {"query":"杭州 西湖 避雷","sort":"pop_desc"}
→ 选定 note_id，保留 title 与 xsec_token
call xhs_get_note_detail {"note_id":"<id>","title_hint":"<标题>"}
→ 呈现正文与发布信息；标明为可追溯体验材料（L3），非定案
```

**2. 详情 → 评论**

```text
call xhs_get_note_comments {
  "note_id":"<id>",
  "title_hint":"<标题>",
  "xsec_token":"<来自搜索>"
}
→ 摘要评论中的具体主张与反方声音；保留缺口；不定案
```

**3. 点点线索 → 再取原文**

```text
call xhs_ask_ai {"prompt":"西湖附近酒店近期踩雷点有哪些？"}
→ 标明 L4；若有引用 note_id，再 get_note_detail / get_note_comments
→ 完整避雷定案 → intents/vet.md
```

## 边界

- 完整口碑调查、主张级门槛与结论强度 → `intents/vet.md`。
- 机酒火/景点结构化库存与报价 → `domains/inventory.md`。
- 地点消歧与路线 → `domains/geo.md`。
- 多日行程编排 → `intents/plan.md`。
- 鉴权、setup、Envelope 字段语义分别见 `core/setup.md`、`core/evidence.md`、`core/client.py`。
