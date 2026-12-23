# 数据更新与维护指南

如果你只是浏览网站或在本地使用助手，**完全不需要操作本页的任何步骤**——所有索引、标准图纸和地图数据都已经提前构建好并随项目提供。

本页供项目维护者参考，说明当香港运输署发布新版资料，或需要补充更多人工核验的中文标志名称时，应**何时**、**如何**更新数据。

---

## 什么情况需要运行哪项更新

| 变动内容 | 对应维护操作 |
| --- | --- |
| **运输署发布新版 *TPDM 第三卷* PDF** | 重新生成本地手册索引（`data/tpdm.sqlite`）并跑离线完整性检查。 |
| **新增 SVG 图纸或新版实测标志 KML 数据** | 重新生成 DXF 文件、缩略图、地图图标、地图网格切片与前端索引。 |
| **人工复核新的中英文标志名称** | 对照官方 PDF 与运输署中文网页确认后，用审批脚本写入并刷新索引。 |
| **修改本说明文档** | 在本地实时预览，提交前跑严格构建检查。 |
| **接入新的 AI 模型服务商** | 切换 `.env` 前先跑在线冒烟与准确度测试。 |

---

## 1. 更新 TPDM 手册检索文件

将官方新版 PDF 下载到 `tmp/pdfs/TPDM_V3_2026.pdf`（该目录已被 Git 忽略），重新生成 `data/tpdm.sqlite` 并运行零成本的离线检查，确认所有章节、关键条文和表格均解析无误。

??? info "维护命令：重新构建 `data/tpdm.sqlite`"

    ```bash
    pip install -e ".[tpdm]"
    python scripts/build_tpdm_index.py \
      --pdf tmp/pdfs/TPDM_V3_2026.pdf \
      --out data/tpdm.sqlite \
      --report data/tpdm-index-report.json

    # 零成本离线审计与单元测试
    python scripts/run_tpdm_benchmark.py --layers 1,2 --split all
    python -m pytest tests/test_tpdm_index.py tests/test_tpdm_agent.py -q
    ```

    脚本通过临时文件 `tpdm.sqlite.tmp` 原子替换写入，自动执行 `ANALYZE`、`VACUUM` 以及关键抽检（7 章非空、`2.3.2.6`、5 行 `Table 2.3.2.1` 及 `2.3.2.20` 关联编码）。

---

## 2. 刷新图纸、缩略图与地图网格

每当源 SVG 文件（`svgs/`）或运输署开放数据 KML（`DTAD_TS_ABV_PT.kmz`）更新时，按顺序运行下列脚本即可。

??? info "维护命令：重新生成画廊与地图静态资源"

    ```bash
    # 1. 将 svgs/ 转为 site/dxfs/，复制 SVG 并生成 site/index.json
    python scripts/build_site.py

    # 2. 预生成 .dxf.gz 压缩副本（GitHub Pages 下载体积缩小约 8 倍）
    python scripts/build_dxf_gz.py

    # 3. 生成 WebP 画廊缩略图（需先 pip install -e ".[site]"）
    python scripts/build_thumbs.py

    # 4. 生成地图标记专用紧凑标志牌图标
    python scripts/build_map_icons.py

    # 5. 将运输署 KML 切分为自适应 0.05 度地图网格
    python scripts/build_map_data.py path/to/doc.kml site/map-data

    # 6. 重建前端索引（places.json、sign-names.json、map-codes.json、survey-counts.json）
    python scripts/build_site_indexes.py

    # 7. 校验前端索引一致性
    python -m pytest tests/test_site_indexes.py -q
    ```

---

## 3. 人工审核并补充双语标志名称

为了避免错误命名误导查询，所有可搜索的中文/英文名称都必须经人工核对，绝不直接采纳未经核验的 AI 猜测。目前已有 **100** 个高频标志完成核验（覆盖全港 **157,372** 条实测记录中的 **135,660** 条），其余 **1,227** 份图纸在复核前保持按编号检索。

1. 对照官方 *TPDM 第三卷* PDF 和香港运输署中文资料核实该图纸的准确中英文名称。
2. 运行审批脚本写入并刷新浏览器索引。

??? info "维护命令：审核写入 `data/sign-metadata.json`"

    待审队列见 `data/sign-review-queue.json` 与 `docs/metadata-review.md`。

    ```bash
    python scripts/approve_sign.py \
      --approve TS_115 \
      --name-en "No entry" \
      --name-zh-hant "不准駛入" \
      --reviewer "Your Name"

    python scripts/build_site_indexes.py
    python -m pytest tests/ -q
    ```

---

## 4. 本地预览文档与测试新 AI 模型

??? info "维护命令：文档本地预览与在线模型评估"

    ### 本地预览双语文档

    ```bash
    pip install -e ".[docs]"

    # 实时热重载预览
    mkdocs serve

    # 严格编译至 site/docs（已被 Git 忽略）供 run_agent_prototype.py 测试
    mkdocs build --strict -d site/docs
    python scripts/run_agent_prototype.py --port 8518
    ```

    ### 评估新接入的 AI 模型

    在 `.env` 配置 `AI_PROVIDER=custom`（以及 `CUSTOM_API_BASE_URL`、`CUSTOM_MODEL`、`CUSTOM_API_KEY`），或在 `src/svg2dxf/server/agent.py` 添加预设后，运行以下脚本验证多步工具调用、引用规范与超纲拒答：

    ```bash
    python scripts/eval_agent.py
    python scripts/eval_tpdm_rag.py --live
    python scripts/run_tpdm_benchmark.py --layers 3,4 --split dev --trials 1 --judge
    ```
