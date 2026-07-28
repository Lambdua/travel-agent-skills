# inventory — 火车 / 航班 / 酒店 / 美食景点

原子取数直达本域。完整请求字段与响应 schema 以 `references/core/tool-catalog.json`（离线快照）或 live `{BASE}/openapi.json` / `{BASE}/docs` 为准；**不要**在会话中手抄全表。调用经 Travel MCP（已配时优先）或 HTTP（`references/core/client.py` / 等价请求）。证据语言见 `references/core/evidence.md`。

价格、余票、库存、可订信号：**永远**标「以平台详情为准」。`items[]` 是候选，不是保证可订库存。12306 **只查不订**（不占座、不候补、不代下单）。

## 工具选择

| Tool | 何时用 | 何时不用 |
|---|---|---|
| `search_trains` | 查火车车次与参考余票/票价 | 要订票/占座；要完整跨平台比价定案 |
| `search_flights` | 查机票航班与参考票价 | 要代购/支付；要完整比价定案 |
| `search_hotels` | 查酒店与参考房价 | 要代订；要完整比价定案 |
| `search_food_attractions` | 查美食/景点候选（可含报价线索） | 只要精确坐标/路线（→ `domains/geo.md`）；要口碑定案（→ `intents/vet.md`） |
| `ask_meituan` | 需要美团酒旅 Agent 的自然语言导购原文 | 要结构化可比字段；要单独支撑关键决策 |
| `ask_ctrip` | 需要携程问道 Agent 的自然语言导购原文 | 同上 |

入参要点（细节以 catalog/OpenAPI 为准）：

- `search_trains`：`from_station` / `to_station` / `date`（`YYYY-MM-DD`）；可选 `purpose_codes`（默认 `ADULT`）。
- `search_flights`：`origin` / `destination` / `date`；可选 `back_date`、`max_price`、`sort_type` 等。
- `search_hotels`：`dest_name` / `check_in_date` / `check_out_date`；可选 `key_words`、`poi_name`、`hotel_stars`、`max_price`、`sort`。
- `search_food_attractions`：`city_name`；可选 `keyword`、`category`、`poi_level`。
- `ask_meituan` / `ask_ctrip`：自包含自然语言 `prompt`（勿注入 JSON schema 或固定标题模板）。

结构化 `search_*` 通常为 **L2**（平台展示信息）。`ask_*` 返回的 `raw_markdown` 为 **L4** 线索，不能单独定案。

## 瀑布 vs fan-out

默认**省略** `mode`：服务端走瀑布，返回**单份** envelope（发现候选够用时优先）。

仅在下列情况再开多源：

1. 请求者明确要比价 / 多源核验；
2. 明确指定多个 `providers[]`（≥2 自动 fan-out）；
3. 显式 `mode=fanout`。

fan-out 返回 `envelopes[]`（`FanOutResult`）：并列观测，**不是**已完成可比性裁定。客户端与本域**不得**发明 `lowest_price` / `best_deal`。完整跨平台比价与购买平台推荐 → `intents/compare.md`。

各工具默认瀑布与可选提供方（以服务端/catalog 描述为准）：

| Tool | 默认瀑布（示意） | fan-out 可选 providers |
|---|---|---|
| `search_trains` | 12306 → 飞猪 | `12306` / `fliggy` |
| `search_flights` | 飞猪 → 携程问道 | `fliggy` / `ctrip` |
| `search_hotels` | 飞猪 → 高德发现 → 美团 ask | `fliggy` / `amap` / `meituan` |
| `search_food_attractions` | 飞猪 → 美团 ask → 高德发现 | `fliggy` / `meituan` / `amap` |

## 域内串联（常见组合）

1. **单点库存查询**  
   选定对应 `search_*`（默认瀑布）→ 呈现候选与 `captured_at` / `notices` → 价格库存标「以平台详情为准」。
2. **地点消歧后再查库存**  
   目的地/车站含糊时先读 `domains/geo.md`（`geo_geocode` / `geo_search_poi`）确认城市或 POI，再填 `dest_name` / 站名 / `city_name`。
3. **结构化候选 + L4 线索**  
   `search_*` 得候选后，若请求者要平台 Agent 叙事补充，可再 `ask_meituan` / `ask_ctrip`；向请求者标明 L4，勿与 L2 字段混称「已核实报价」。
4. **需要多源并列时**  
   `mode=fanout` 或 `providers`≥2 → 并列披露各 envelope；冲突显式说明；定案级比价仍交 `intents/compare.md`。

串联时每步保留 `captured_at` / `notices`；任一步 `degraded` 或空 `items` 则停止假装「已可订/已比完价」，并说明缺口。

## 证据与降级表达

- 成功结构化结果：通常 **L2**；对请求者可用「平台展示的结构化信息」表述；报价/余票仍「以平台详情为准」。
- `ask_*` 的 `raw_markdown`：**L4**；只作发现与待核实线索。
- `degraded=true` 或空 `items`：保留 notices；说明证据缺口；可稍后重试或换合规能力，**不要**伪造班次、房价或可订状态。
- fan-out 多 envelope：披露各 `provider` 与时效差异；不要静默合并成单一「最优」。

## 示例（示意，字段以 schema 为准）

**1. 火车（默认瀑布）**

```text
call search_trains {
  "from_station":"上海虹桥",
  "to_station":"杭州东",
  "date":"2026-08-15"
}
→ 呈现车次与参考余票/票价；标明以平台详情为准；不代订
```

**2. 酒店候选 → 可选 L4 线索**

```text
call search_hotels {
  "dest_name":"杭州",
  "check_in_date":"2026-08-15",
  "check_out_date":"2026-08-17",
  "key_words":"西湖"
}
→ 列出 items[] 与跳转字段（若有）；价格以平台详情为准
→ 若请求者还要美团叙事：call ask_meituan {"prompt":"2026-08-15 至 17 杭州西湖附近酒店推荐"}
→ 标明 ask 结果为汇总线索（L4），不单独定案
```

**3. 机票多源并列（fan-out，非比价定案）**

```text
call search_flights {
  "origin":"上海",
  "destination":"北京",
  "date":"2026-08-20",
  "mode":"fanout"
}
→ 并列 envelopes[]；披露各 provider 与冲突；不输出 lowest_price
→ 完整比价定案 → intents/compare.md
```

## 边界

- 完整跨平台比价 / 购买平台推荐 → `intents/compare.md`。
- 多日行程 / 路书编排 → `intents/plan.md`；本域只提供库存原子能力。
- 口碑避雷定案 → `intents/vet.md`（可先用本域取候选，再用 `domains/ugc.md` 取 UGC 原料）。
- 坐标、路线、距离 → `domains/geo.md`。
- 鉴权、setup、Envelope 字段语义分别见 `core/setup.md`、`core/evidence.md`、`core/client.py`。
