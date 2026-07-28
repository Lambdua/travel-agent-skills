# geo — 地点 / POI / 路线 / 距离

原子取数直达本域。完整请求字段与响应 schema 以 `references/core/tool-catalog.json`（离线快照）或 live `{BASE}/openapi.json` / `{BASE}/docs` 为准；**不要**在会话中手抄全表。调用经 Travel MCP（已配时优先）或 HTTP（`references/core/client.py` / 等价请求）。证据语言见 `references/core/evidence.md`。

坐标系：国内地图结果为 **GCJ-02**（`coordinate_system`）。高德结构化结果通常为 **L2**；降级时 `degraded=true`，保留 `notices`。

## 工具选择

| Tool | 何时用 | 何时不用 |
|---|---|---|
| `geo_geocode` | 地址/地名 → 坐标与行政区 | 已有可靠坐标；要找「附近有什么」 |
| `geo_reverse_geocode` | 坐标 → 行政区/格式化地址 | 只有地名文本、尚无坐标 |
| `geo_search_poi` | 关键词找 POI（景点、车站、商场等） | 只要精确地址编码；要路径规划 |
| `geo_route` | 已知起终点坐标，要路径与耗时（驾车/步行/公交/骑行） | 只要直线或驾车距离数字 |
| `geo_distance` | 测距（直线 / 驾车 / 步行）；可多起点 | 需要逐步导航或公交换乘细节 |

入参要点（细节以 catalog/OpenAPI 为准）：

- `geo_geocode`：`address`；可选 `city` 限定消歧。
- `geo_reverse_geocode`：`location` = `"经度,纬度"`。
- `geo_search_poi`：`keywords`；可选 `city`、`types`（高德类型码）。
- `geo_route`：`origin` / `destination`（GCJ-02）；`mode` ∈ `driving` \| `walking` \| `transit` \| `bicycling`；公交跨城填 `city` / `cityd`。
- `geo_distance`：`origins`（多点用 `|`）、`destination`；`distance_type`：`0` 直线 / `1` 驾车 / `3` 步行。

## 消歧与城市限定

同名地点（「西湖」「中山路」）优先：

1. 请求者已给出城市/行政区 → 传入 `city`；
2. 多候选时列出关键差异（城市、区县、类型），请请求者确认后再规划；
3. 勿在未消歧时把第一个 `items[]` 当作唯一真相。

## 域内串联（常见组合）

1. **地名 → 坐标 → 路线**  
   `geo_geocode` 或 `geo_search_poi` → 取 `location` → `geo_route`。
2. **POI 候选 → 距离比较**  
   `geo_search_poi` → 若干坐标 → `geo_distance`（多 `origins`）粗排。
3. **坐标落地文案**  
   已有坐标时用 `geo_reverse_geocode` 生成可读地址，再向请求者确认。

串联时每步保留 `captured_at` / `notices`；任一步 `degraded` 或空 `items` 则停止假装「已规划完成」，并说明缺口。

## 路线模式与测距语义

| 能力 | 语义差异 |
|---|---|
| `geo_route` + `driving` / `walking` / `bicycling` | 路径、距离、时长；可含 `steps` |
| `geo_route` + `transit` | 公交方案；跨城需城市参数；步行接驳可能出现在结果中 |
| `geo_distance` `0` | 球面/直线距离，非路网 |
| `geo_distance` `1` / `3` | 驾车 / 步行路网测距；**不是**逐步导航 |

向请求者说明：耗时受实时路况与换乘影响，本结果为平台当时估算。

## 证据与降级表达

- 成功结构化结果：通常 **L2**（平台展示信息）；对请求者可用「地图平台结构化信息」表述。
- `degraded=true` 或空 `items`：保留 notices；说明无法确认坐标/路线；可稍后重试或改用 harness 原生地图能力（若有），**不要**伪造坐标。
- 本域一般不涉及价格库存；若后续接到 inventory，价格/可订仍须「以平台详情为准」。

## 示例（示意，字段以 schema 为准）

**1. 地址编码**

```text
call geo_geocode {"address":"杭州西湖","city":"杭州"}
→ 取 items[].location，披露城市/区县；同名则消歧
```

**2. POI → 驾车路线**

```text
call geo_search_poi {"keywords":"西溪湿地","city":"杭州"}
→ 确认 POI 后
call geo_route {"origin":"<酒店坐标>","destination":"<POI坐标>","mode":"driving"}
→ 呈现距离/时长与 notices；坐标系 GCJ-02
```

**3. 多点到终点的步行距离**

```text
call geo_distance {
  "origins":"120.15,30.28|120.16,30.27",
  "destination":"120.14,30.25",
  "distance_type":3
}
→ 比较 items[] 距离；说明为步行路网估算
```

## 边界

- 多日行程 / 路书编排 → `intents/plan.md`；本域只提供地理原子能力。
- 完整比价、避雷定案不在本域。
- 鉴权、setup、Envelope 字段语义分别见 `core/setup.md`、`core/evidence.md`、`core/client.py`。
