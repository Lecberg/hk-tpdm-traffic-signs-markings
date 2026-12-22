# 自动化测试与 CI

代码合入前须经过三道离线质量门禁：**Python 单元与集成测试**、**Playwright 无头浏览器 UI 校验**，以及 **严格文档构建与 Docker 配置校验**。

---

## 1. 离线自动化测试集（`tests/`）

整套 `pytest` 测试完全离线运行（无需 API Key、不发起外网请求），通过 `tests/fakes.py` 模拟模型输出，并直接挂载真实的 `data/tpdm.sqlite`、`site/index.json` 与 `site/map-data/` 索引进行回归验证。

| 测试模块 | 验证覆盖范围 |
| --- | --- |
| `tests/test_search_agent.py` | LangGraph 状态转移、调用预算、不透明句柄约束、`unsupported_numbers()`、最多 1 次自修复与兜底摘要 |
| `tests/test_tpdm_agent.py` | TPDM 工具执行、引用句柄展开、越界拒答卡片抑制、简洁度门禁与 DeepSeek `reasoning_content` 透传 |
| `tests/test_tpdm_index.py` | `TS`/`RM` 与 `TC` 隔离提取、多行无框表格归一化、只读 URI 查询、粤语词表扩展与 `/api/tpdm/*` 路由 |
| `tests/test_tpdm_benchmark.py` | 四层评测指标计算（Recall@K、MRR、NDCG、CRAG、pass^k）、第一层审计不变量与裁判 JSON 解析 |
| `tests/test_agent_workflow.py` | 多轮 `/api/agent/search`、`/resume`、`/cancel`、页面上下文校验与 `show_gallery`/`open_map` 卡片组装 |
| `tests/test_session_history.py` | 模拟重启后的 SQLite WAL 持久化恢复、`cleanup_orphaned_waiting()`、会话检索/重命名/删除/清空与淘汰 |
| `tests/test_server.py` | Flask 边界安全（`Host`/`Origin`/Cookie/`64 KB` 上限）、`/api/capabilities`、`/api/signs`、`/api/map/query` 与环境变量校验 |
| `tests/test_place_lookup.py` | 本地地名库匹配、模拟地政总署 `EPSG:2326 → EPSG:4326` 转换、香港边界框拦截、LRU 缓存与限流 |
| `tests/test_site_indexes.py` | 确保 `site/places.json`、`sign-names.json`、`map-codes.json`、`survey-counts.json` 与构建器一致且不泄露内部审核字段 |
| `tests/test_pipeline.py` | `svg2dxf` 解析器、Shapely 平面区域重构、微缝捕捉、Z 序遮挡与 DXF R2010 实体填充输出 |
| `tests/test_webapp.py` | 独立 `svg2dxf-web` Flask 上传校验与 DXF 附件响应 |
| `tests/test_docs_structure.py` | 校验英文与简体中文文档 1:1 文件对齐、相对图片链接、目录完整性、画廊迁移链接无残留及 `README.md` 指标同步 |

本地运行完整测试：

```bash
pip install -e ".[dev,agent,docs]"
python -m pytest tests/ -q
```

---

## 2. 离线 Playwright 端到端 UI 校验

两套确定性 Playwright 脚本在本地启动临时服务并拦截所有外部请求，实现零费用离线浏览器验证：

### Docker 助手与产品主页校验（`scripts/check_agent_ui.py`）

通过 `OfflineModel` 驱动真实 LangGraph 与本地数据平面，验证：

- 产品主页（`/`）在 Docker 模式下显示助手入口、顶部导航不含 `gallery.html`/`map.html` 且页脚折叠抽屉可见；
- `map.html` 展示助手导航与自然语言跳转建议；
- `assistant.html` 完整走通地点歧义选择（`Tuen Mun`）、内嵌 Leaflet 小地图、多轮半径扩展（`1 km`）、双地点对比（`Mong Kok` vs `Tsim Sha Tsui` 同轮双地图）、历史会话切换以及 `RM_1001` 道路标记说明；
- `gallery.html` 问句搜索无缝跳转 `assistant.html?ask=...`、单次发送、清理 URL 参数并在刷新后持久保留。

### GitHub Pages 静态地图校验（`scripts/check_map_ui.py`）

以 `api_enabled: false` 模式提供 `site/` 静态服务，验证地图网格懒加载、URL 参数定位（`?lat=&lng=&r=0.5&place=Mong+Kok`）、暗色模式切换，以及静态版彻底隐藏助手控件。

```bash
python scripts/check_agent_ui.py
python scripts/check_map_ui.py
```

---

## 3. 在线模型兼容性验证

接入新模型或自定义 OpenAI 兼容服务前，执行在线冒烟验证：

```bash
python scripts/eval_agent.py
python scripts/eval_tpdm_rag.py --live
```

---

## 4. GitHub Actions CI 与发布流水线

| 工作流文件 | 触发条件 | 执行步骤 / 产物 |
| --- | --- | --- |
| **`.github/workflows/test.yml`** | 每次 push 与 pull request | Python 3.12 → 安装 `.[dev,agent,docs]` → `pytest tests/ -q` → `mkdocs build --strict -d /tmp/docs-site` → `docker compose config --quiet` |
| **`.github/workflows/pages.yml`** | 推送到 `main` 且涉及 `site/**`、`docs/src/**`、`mkdocs.yml`、`pyproject.toml`（或手动触发） | 复制 `site/` 到 `_pages/`，严格编译双语文档至 `_pages/docs/`，生成 `.nojekyll` 并通过 `actions/deploy-pages@v4` 发布上线 |
