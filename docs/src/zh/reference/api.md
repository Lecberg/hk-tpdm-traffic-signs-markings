# HTTP API 接口参考

本地 Docker 与开发后端（`src/svg2dxf/server/app.py`）在 `/api/*` 下提供 **18 个 HTTP 接口**。所有请求必须满足 `Host: localhost` 或 `127.0.0.1`；所有变更类方法（`POST`、`PUT`、`PATCH`、`DELETE`）强制校验同源 `Origin`；所有响应统一设置 `Cache-Control: no-store` 与 `X-Content-Type-Options: nosniff`。

---

## 接口总览

| 方法 | 路径 | 分类 | 功能说明 |
| --- | --- | --- | --- |
| `GET` | `/api/health` | 系统 | 容器健康探针（`{"status": "ok"}`） |
| `GET` | `/api/capabilities` | 系统 | 返回模型服务商、功能开关、TPDM 索引规模、智能体上限与元数据覆盖度 |
| `GET` | `/api/tpdm/search` | TPDM RAG | 直接查询只读 SQLite FTS5 TPDM 第三卷索引 |
| `GET` | `/api/tpdm/tables/<table_id>` | TPDM RAG | 按表号获取结构化 TPDM 表格（如 `Table 2.3.2.1` 或 `2.3.2.1`） |
| `GET` | `/api/signs` | 图纸目录 | 按图纸编号或已审双语名称检索标准图纸 |
| `GET` | `/api/signs/<code>` | 图纸目录 | 获取单张图纸详情、viewBox 尺寸与 SVG/DXF 下载路径 |
| `GET` | `/api/places` | 空间定位 | 通过本地地名库与地政总署 API 解析香港地点 |
| `POST` | `/api/map/query` | 空间定位 | 按圆形半径或矩形边界框统计实测交通标志 |
| `GET` | `/api/agent/history` | 智能体 | 获取当前 `svgcad_session` Cookie 对应的公开对话轮次 |
| `POST` | `/api/agent/search` | 智能体 | 发起新一轮有界 LangGraph 助手问答 |
| `POST` | `/api/agent/resume` | 智能体 | 提交用户选择的 `choice_id`，恢复处于 `waiting` 的 HITL 中断轮次 |
| `POST` | `/api/agent/cancel` | 智能体 | 取消处于 `waiting` 的中断轮次并清理检查点 |
| `GET` | `/api/sessions` | 会话管理 | 列出已保存会话（支持 `?q=` 按标题或用户消息过滤） |
| `GET` | `/api/sessions/<session_id>` | 会话管理 | 加载指定历史会话并切换 `svgcad_session` Cookie |
| `PATCH` | `/api/sessions/<session_id>` | 会话管理 | 重命名指定历史会话（`1–120` 字符） |
| `DELETE` | `/api/sessions/<session_id>` | 会话管理 | 删除指定会话及其全部轮次 |
| `DELETE` | `/api/sessions` | 会话管理 | 清空所有非活跃占用中的历史会话 |
| `POST` | `/api/session/reset` | 会话管理 | 归档并解绑当前会话 Cookie（`+ New chat`），自动取消挂起轮次 |

---

## 核心接口契约

### `GET /api/capabilities`

由 `assistant.js` 在页面加载时调用，用于能力探测：

```json
{
  "api_version": 1,
  "version": "0.4.0",
  "provider": "deepseek",
  "configured_provider": "deepseek",
  "model": "deepseek-flash",
  "features": {
    "search": true,
    "map_query": true,
    "search_agent": true,
    "tpdm_qa": true
  },
  "tpdm": {
    "edition": "TPDM Volume 3, August 2026",
    "source_url": "https://www.td.gov.hk/filemanager/en/content_5055/V3_08_2026.pdf",
    "revision": "35a0e4405897",
    "clauses": 1690,
    "tables": 76,
    "diagrams": 436
  },
  "agent": {
    "framework": "LangGraph",
    "loop": "tool-calling",
    "max_model_calls": 10,
    "max_tool_calls": 12,
    "storage": "sqlite",
    "survives_restart": true
  },
  "metadata_coverage": {
    "total_drawings": 1327,
    "verified_bilingual": 100,
    "source_checked_bilingual": 0,
    "code_only": 1227
  },
  "places": 26,
  "session_ttl_seconds": 3600
}
```

---

### `POST /api/agent/search`

启动一轮有界 LangGraph 推理，并签发或续期 `svgcad_session` Cookie（`HttpOnly; SameSite=Strict; Path=/api; Max-Age=3600`）。

**请求体：**

```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "When is a Stop sign justified over Give Way?",
  "language": "en",
  "context": {
    "page": "assistant"
  }
}
```

| 字段 | 校验约束 |
| --- | --- |
| `request_id` | 标准小写 UUID（用于 64 条会话内幂等重放缓存） |
| `message` | 裁剪后 `1–2000` 字符非空文本 |
| `language` | `"en"`（默认）或 `"zh-Hant"` |
| `context` | 可选对象：`page` 须为 `gallery`/`map`/`assistant`；`map_point` 与 `scope` 仅在 `page == "map"` 时允许传入 |

**响应体（`200 OK`）：**

```json
{
  "turn": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "message": "When is a Stop sign justified over Give Way?",
    "language": "en",
    "created_at": 1766320000.0,
    "status": "complete",
    "answer": "A Stop sign (TS_101) is only justified where visibility is severely restricted [TPDM §2.3.2.6–2.3.2.18, pp. 20–22]...",
    "blocks": [{"type": "tpdm", "items": ["..."]}],
    "actions": [{"type": "show_gallery", "codes": ["TS_101", "TS_102"]}],
    "pending": null,
    "trace": [{"node": "search_tpdm", "detail": "..."}],
    "search": {}
  },
  "session": {
    "id": "...",
    "title": "When is a Stop sign justified over Give Way?",
    "language": "en",
    "created_at": 1766320000.0,
    "updated_at": 1766320004.2,
    "turn_count": 1
  }
}
```

---

### `POST /api/agent/resume` 与 `POST /api/agent/cancel`

仅当上一轮返回 `status: "waiting"` 与 `pending: {kind, question, choices, interrupt_id}` 时调用：

```json
{
  "request_id": "660e8400-e29b-41d4-a716-446655440001",
  "turn_id": "550e8400-e29b-41d4-a716-446655440000",
  "interrupt_id": "<pending.interrupt_id>",
  "choice_id": "0"
}
```

- `/resume` 必须提供合法的 `choice_id`；`/cancel` 省略 `choice_id`，且不消耗模型并发槽与限流配额。

---

### 直接数据平面接口

- **`GET /api/tpdm/search?q=<query>&chapter=ALL&code=&limit=8`**：`q` 长度 `1–160`；`chapter` 为 `ALL|1..7`；`limit` `1–20`。
- **`GET /api/tpdm/tables/<table_id>`**：支持 `Table 2.3.2.1` 或 `2.3.2.1`；缺失返回 `404 not_found`。
- **`GET /api/signs?q=<query>&limit=20`**：`q` 长度 `1–120`；`limit` `1–50`。
- **`GET /api/signs/<code>`**：归一化匹配（`TS101`、`TS_101`、`RM 1001`）。
- **`GET /api/places?q=<query>`**：`q` 长度 `1–120`；返回 `{query, results, matched_total, ambiguous, truncated, lookup_status}`。
- **`POST /api/map/query`**：支持圆形 `{latitude, longitude, radius_km (0.01..5), code?, limit? (1..500)}` 或矩形 `{south, west, north, east (单边 ≤ 0.1°), code?, limit?}`，所有坐标均须位于香港边界框内。

---

## 错误契约（`ApiError`）

所有错误统一返回 `{"error": {"code": "<machine_code>", "message": "<human_message>"}}`：

| HTTP 状态码 | 错误码 | 触发条件 |
| :---: | --- | --- |
| `400` | `invalid_json`、`invalid_argument` | 非法 JSON、越界坐标/半径/数量限制、非法 UUID 或 `session_id` |
| `403` | `invalid_host`、`invalid_origin` | 非本机 `Host` 或跨源变更请求 |
| `404` | `not_found` | 图纸编号、TPDM 表格或会话 ID 不存在 |
| `409` | `selection_pending`、`stale_selection`、`turn_in_progress` | 挂起待选未处理即发起新问、恢复已过期中断，或重置/删除执行中的会话 |
| `413` | `request_too_large` | 请求体超过 `64 KB` |
| `429` | `turn_in_progress`、`request_limit` | 同一会话并发提问、超过 `5 次/分钟/会话` 或 `60 次/小时/全局` |
| `503` | `provider_unavailable`、`tpdm_unavailable`、`busy` | 未配置 API Key、缺少 `tpdm.sqlite`、2 个模型并发槽占满或活跃会话超过 100 |
