# 接口说明（API）

在本地运行助手时，浏览器通过 `/api/*` 下的 **18 个本地接口**与后端通信。所有接口仅响应你本机（`localhost` / `127.0.0.1`）发起的请求，并阻止外部网页越权调用。

---

## 接口按用途分组一览

| 分组 | 负责什么 | 对应路径 |
| --- | --- | --- |
| **状态与配置** | 检查本地服务是否正常启动，返回当前使用的 AI 模型、已开启功能和手册版本。 | `GET /api/health`、`GET /api/capabilities` |
| **TPDM 手册检索** | 直接检索 *TPDM 第三卷* 条文或读取完整结构化表格。 | `GET /api/tpdm/search`、`GET /api/tpdm/tables/<table_id>` |
| **图纸目录** | 按编号或已核验双语名称查找 `TS`/`RM` 标准图纸并获取 SVG/DXF 下载信息。 | `GET /api/signs`、`GET /api/signs/<code>` |
| **地名与标志地图** | 查找香港地名，并统计圆形或矩形范围内的实测交通标志。 | `GET /api/places`、`POST /api/map/query` |
| **助手对话** | 发起新提问、提交重名候选项继续回答、取消待确认选项或读取当前对话轮次。 | `GET /api/agent/history`、`POST /api/agent/search`、`POST /api/agent/resume`、`POST /api/agent/cancel` |
| **历史会话管理** | 列出、搜索、加载、重命名、删除、清空历史聊天，或归档开启新对话（`+ New chat`）。 | `GET /api/sessions`、`GET /api/sessions/<id>`、`PATCH /api/sessions/<id>`、`DELETE /api/sessions/<id>`、`DELETE /api/sessions`、`POST /api/session/reset` |

---

??? info "技术细节：完整接口清单、JSON 请求/响应示例与错误码表"

    源码路径：`src/svg2dxf/server/app.py`。所有响应均带 `Cache-Control: no-store` 与 `X-Content-Type-Options: nosniff`；`POST`/`PUT`/`PATCH`/`DELETE` 强制校验同源 `Origin`。

    ### 完整接口清单

    | 方法 | 路径 | 类别 | 用途 |
    | --- | --- | --- | --- |
    | `GET` | `/api/health` | 系统 | 容器健康探针（`{"status": "ok"}`） |
    | `GET` | `/api/capabilities` | 系统 | 模型服务商、功能开关、TPDM 索引规模、智能体上限与名称覆盖度 |
    | `GET` | `/api/tpdm/search` | 手册 | 直接 SQLite FTS5 混合检索（`q` `1–160` 字符、`chapter=ALL\|1..7`、`code`、`limit=1..20`） |
    | `GET` | `/api/tpdm/tables/<table_id>` | 手册 | 获取指定结构化表格（支持 `Table 2.3.2.1` 或 `2.3.2.1`，缺失返回 `404`） |
    | `GET` | `/api/signs` | 目录 | 搜索图纸（`q` `1–120` 字符、`limit=1..50`） |
    | `GET` | `/api/signs/<code>` | 目录 | 标准化编码直查（`TS101`、`TS_101`、`RM 1001`）与 SVG/DXF 路径 |
    | `GET` | `/api/places` | 空间 | 本地地名库 + 地政总署 API 解析香港地点（`q` `1–120` 字符） |
    | `POST` | `/api/map/query` | 空间 | 半径（`0.01..5 km`）或矩形（单边 ≤ `0.1°`）实测标志查询（香港边界内，`limit=1..500`） |
    | `GET` | `/api/agent/history` | 助手 | 读取当前 `svgcad_session` Cookie 对应的公开对话轮次 |
    | `POST` | `/api/agent/search` | 助手 | 启动一轮有界 LangGraph 助手问答 |
    | `POST` | `/api/agent/resume` | 助手 | 携带用户 `choice_id` 恢复挂起的 `waiting` HITL 轮次 |
    | `POST` | `/api/agent/cancel` | 助手 | 取消挂起的 `waiting` 轮次（不消耗模型槽位与限流配额） |
    | `GET` | `/api/sessions` | 会话 | 列出历史会话（支持 `?q=` 过滤标题或消息内容） |
    | `GET` | `/api/sessions/<session_id>` | 会话 | 载入指定历史会话并切换 `svgcad_session` Cookie |
    | `PATCH` | `/api/sessions/<session_id>` | 会话 | 重命名会话（`1–120` 字符） |
    | `DELETE` | `/api/sessions/<session_id>` | 会话 | 删除单条会话及其全部轮次 |
    | `DELETE` | `/api/sessions` | 会话 | 清空全部空闲历史会话 |
    | `POST` | `/api/session/reset` | 会话 | 分离当前 Cookie 开启新会话（`+ New chat`），并自动取消挂起轮次 |

    ### `GET /api/capabilities` 示例响应

    ```json
    {
      "api_version": 1,
      "version": "0.4.0",
      "provider": "deepseek",
      "configured_provider": "deepseek",
      "model": "deepseek-flash",
      "features": {"search": true, "map_query": true, "search_agent": true, "tpdm_qa": true},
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

    ### `POST /api/agent/search` 请求与响应示例

    ```json
    {
      "request_id": "550e8400-e29b-41d4-a716-446655440000",
      "message": "When is a Stop sign justified over Give Way?",
      "language": "en",
      "context": {"page": "assistant"}
    }
    ```

    - `request_id`：标准小写 UUID（对应 64 条幂等缓存）。
    - `message`：去空格后 `1–2000` 字符。
    - `language`：`"en"`（默认）或 `"zh-Hant"`。
    - `context`：可选 `{page: "gallery"|"map"|"assistant"}`；仅当 `page == "map"` 时允许携带 `map_point` 与 `scope`。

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

    ### `POST /api/agent/resume` 与 `POST /api/agent/cancel`

    ```json
    {
      "request_id": "660e8400-e29b-41d4-a716-446655440001",
      "turn_id": "550e8400-e29b-41d4-a716-446655440000",
      "interrupt_id": "<pending.interrupt_id>",
      "choice_id": "0"
    }
    ```

    调用 `/cancel` 时省略 `choice_id`。

    ### 错误响应契约（`ApiError`）

    所有错误均返回 `{"error": {"code": "<machine_code>", "message": "<human_message>"}}`：

    | HTTP 状态码 | 错误码 | 触发原因 |
    | :---: | --- | --- |
    | `400` | `invalid_json`、`invalid_argument` | JSON 语法错误、坐标/半径/数量越界、非法 UUID 或 `session_id` |
    | `403` | `invalid_host`、`invalid_origin` | 非本机 `Host` 头或跨源修改请求 |
    | `404` | `not_found` | 找不到图纸编码、TPDM 表格或会话 ID |
    | `409` | `selection_pending`、`stale_selection`、`turn_in_progress` | 待确认时发起新问、恢复已过期确认框或操作正在执行的会话 |
    | `413` | `request_too_large` | 请求体超过 `64 KB` |
    | `429` | `turn_in_progress`、`request_limit` | 同一会话并发提问、单会话 >5 次/分或全局 >60 次/小时 |
    | `503` | `provider_unavailable`、`tpdm_unavailable`、`busy` | 未配置 API 密钥、缺少 `tpdm.sqlite`、2 个模型槽位占满或活跃会话超 100 |
