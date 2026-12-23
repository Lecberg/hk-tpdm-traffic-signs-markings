# 自动化质量检查

每次更新上线之前，项目都会自动跑完多层质量检查——包括 **106 项离线逻辑测试**、**模拟真实访客的浏览器点击测试**、**在线 AI 模型冒烟检查**，以及 **GitHub 自动构建与发布检查**。

---

## 1. 106 项离线逻辑测试

这套自动化测试完全离线运行（不联网、不消耗 AI 额度），逐一检验核心功能：

- **助手工作流与自动核查：** 检查步骤上限、引用编号、数字核对、单次自动修正和超纲干净拒答。
- **TPDM 手册检索：** 检查条文与表格解析、`TS`/`RM` 与法例图号 `TC` 隔离、粤语词表匹配及只读打开方式。
- **地点查询与标志统计：** 检查香港边界校验、网格统计精度与已核验双语标志名称。
- **聊天记录与本机安全：** 模拟服务重启后恢复历史记录、清理未完成的旧确认框，以及仅限本机访问的安全防护。
- **CAD 转换与文档一致性：** 检查 AutoCAD DXF 输出、中英文文档一一对应、所有链接与图片有效，以及首页核心数据同步。

---

## 2. 自动化浏览器点击测试

两套自动浏览器脚本会在本地真实打开页面（并屏蔽外网请求），模拟访客操作走完全流程：

- **本地助手全流程测试：** 检查产品主页、发起地点提问、挑选重名地点（`Tuen Mun`）、展开内嵌小地图、追问扩大至 `1 公里`、单轮对比两个区域、切换历史聊天，以及从画廊/地图跳转助手。
- **公开地图测试：** 在无后端的静态模式下验证网格加载、可分享的地图链接、深色模式，以及确保本地专属的助手按钮保持隐藏。

---

## 3. 在线 AI 模型快速验证

在 `.env` 里更换新模型时，运行两条在线脚本即可验证该模型能否稳定完成多步查询、正确带出引用并在超纲时诚实拒答。

---

## 4. GitHub 自动检查与发布

每次代码提交到 GitHub 都会自动执行：

1. **自动测试流程：** 安装依赖、跑完 106 项离线测试、严格编译中英文文档（捕获任何坏链），并检验 Docker 配置。
2. **自动网站发布流程：** 组装公开主页、图纸画廊、交互地图与双语文档，自动发布到 GitHub Pages。

---

??? info "技术细节：测试模块清单、Playwright 命令与 GitHub 工作流"

    ### 离线 `pytest` 测试套件（`tests/`）

    ```bash
    pip install -e ".[dev,agent,docs]"
    python -m pytest tests/ -q
    ```

    | 测试模块 | 验证范围 |
    | --- | --- |
    | `tests/test_search_agent.py` | LangGraph 状态转移、预算上限、不透明句柄、`unsupported_numbers()`、1 次自修复与确定性回退 |
    | `tests/test_tpdm_agent.py` | TPDM 工具调用、句柄展开、干净拒答、长度校验与 DeepSeek `reasoning_content` 透传 |
    | `tests/test_tpdm_index.py` | `TS`/`RM` 与 `TC` 分离、无框多行表归一化、只读 SQLite URI、粤语词表与 `/api/tpdm/*` |
    | `tests/test_tpdm_benchmark.py` | 四层评测数学计算（Recall@K、MRR、NDCG、CRAG、`pass^k`）、第一层审计不变量与裁判解析 |
    | `tests/test_agent_workflow.py` | 多轮 `/api/agent/search`、`/resume`、`/cancel`、上下文校验与 `show_gallery` / `open_map` 卡片 |
    | `tests/test_session_history.py` | SQLite WAL 跨重启恢复、`cleanup_orphaned_waiting()`、搜索/重命名/删除/清空与清理策略 |
    | `tests/test_server.py` | 安全边界（`Host`、`Origin`、Cookie、`MAX_CONTENT_LENGTH`）、`/api/capabilities`、`/api/signs`、`/api/map/query` |
    | `tests/test_place_lookup.py` | 本地地名库、模拟地政总署 `EPSG:2326 → EPSG:4326` 转换、香港边界过滤、LRU 缓存与限流 |
    | `tests/test_site_indexes.py` | 校验 `site/*.json` 浏览器索引与生成脚本一致，且不泄露内部审核字段 |
    | `tests/test_pipeline.py` | `svg2dxf` 解析、Shapely 平面重构、缝隙吸附、遮挡剔除与 DXF R2010 实心填充 |
    | `tests/test_webapp.py` | 独立 `svg2dxf-web` Flask 上传校验与 DXF 下载响应 |
    | `tests/test_docs_structure.py` | 1:1 中英文档对等、图片与站内链接有效性、`mkdocs.yml` 导航完整性与 `README.md` 指标同步 |

    ### 离线 Playwright 与在线冒烟命令

    ```bash
    # 无头浏览器端到端检查（使用 OfflineModel 模拟器，屏蔽外部请求）
    python scripts/check_agent_ui.py
    python scripts/check_map_ui.py

    # 在线模型提供商验证
    python scripts/eval_agent.py
    python scripts/eval_tpdm_rag.py --live
    ```

    ### GitHub Actions 工作流

    - **`.github/workflows/test.yml`：** 每次 push / PR 触发 — Python 3.12 → `pip install -e '.[dev,agent,docs]'` → `pytest tests/ -q` → `mkdocs build --strict -d /tmp/docs-site` → `docker compose config --quiet`。
    - **`.github/workflows/pages.yml`：** 推送至 `main` 且涉及 `site/**`、`docs/src/**`、`mkdocs.yml` 或 `pyproject.toml`（或手动触发）— 组装 `_pages/`、严格编译双语 MkDocs 到 `_pages/docs/`、写入 `.nojekyll` 并通过 `actions/deploy-pages@v4` 发布。
