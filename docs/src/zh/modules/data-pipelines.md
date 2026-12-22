# 数据构建与维护流水线

本操作手册面向项目维护者，涵盖离线重建 `data/tpdm.sqlite`、再生画廊与地图切片资产、人工核验双语标志元数据以及本地预览双语文档的完整流程。

---

## 1. 重建 TPDM 第三卷 SQLite 索引

当香港运输署发布新版 *TPDM Volume 3* 时，将官方 PDF 放入 `tmp/pdfs/TPDM_V3_2026.pdf`（已加入 `.gitignore`），执行：

```bash
pip install -e ".[tpdm]"
python scripts/build_tpdm_index.py \
  --pdf tmp/pdfs/TPDM_V3_2026.pdf \
  --out data/tpdm.sqlite \
  --report data/tpdm-index-report.json
```

脚本会通过临时文件原子替换（`tpdm.sqlite.tmp` → `tpdm.sqlite`）、执行 `ANALYZE` 与 `VACUUM`，并自动运行内置冒烟抽检（全部 7 章非空、`2.3.2.6`、5 行 `Table 2.3.2.1`、`2.3.2.20` 编码关联）。构建完成后立即运行零费用一、二层审计与测试：

```bash
python scripts/run_tpdm_benchmark.py --layers 1,2 --split all
python -m pytest tests/test_tpdm_index.py tests/test_tpdm_agent.py -q
```

---

## 2. 再生画廊、缩略图、Gzip DXF 与地图分片

当源 SVG 图纸（`svgs/`）或运输署开放数据 KML（`DTAD_TS_ABV_PT.kmz`）更新时，按顺序执行：

```bash
# 1. 批量将 svgs/ 转为 site/dxfs/，拷贝 SVG 并生成 site/index.json
python scripts/build_site.py

# 2. 为 GitHub Pages 生成压缩率约 8x 的 .dxf.gz 伴随文件
python scripts/build_dxf_gz.py

# 3. 批量生成 WebP 缩略图（需先安装 pip install -e ".[site]"）
python scripts/build_thumbs.py

# 4. 生成紧致裁切的 Leaflet 地图标志牌图标
python scripts/build_map_icons.py

# 5. 将运输署 KML 流式切分为自适应 0.05° 空间网格
python scripts/build_map_data.py path/to/doc.kml site/map-data

# 6. 重建派生前端索引（places.json, sign-names.json, map-codes.json, survey-counts.json）
python scripts/build_site_indexes.py

# 7. 校验全部前端索引一致性
python -m pytest tests/test_site_indexes.py -q
```

---

## 3. 人工核验双语标志元数据流程

公开语义搜索（`search_signs`）**仅**使用 `data/sign-metadata.json` 中 `review_status: "verified"` 的条目。当前前 **100** 个高频标志已完成人工审定（覆盖全港 `157,372` 条实测记录中的 `135,660` 条），其余 `1,227` 张图纸保持仅按编号检索。

从待审队列 `data/sign-review-queue.json` 批准新条目（详见 `docs/metadata-review.md`）：

1. 核对预览图、TPDM 第三卷官方 PDF 英文名称与运输署中文来源，切勿仅凭大模型猜测直接批准。
2. 携带精确审核名称运行批准脚本：

   ```bash
   python scripts/approve_sign.py \
     --approve TS_115 \
     --name-en "No entry" \
     --name-zh-hant "不准駛入" \
     --reviewer "Your Name"
   ```

3. 同步更新前端派生索引并运行回归测试：

   ```bash
   python scripts/build_site_indexes.py
   python -m pytest tests/ -q
   ```

---

## 4. 本地构建与预览双语技术文档

```bash
pip install -e ".[docs]"

# 方式 A：热重载实时预览
mkdocs serve

# 方式 B：严格构建至 site/docs（已 gitignore）并与本地产品主页/助手联合联调
mkdocs build --strict -d site/docs
python scripts/run_agent_prototype.py --port 8518
# 访问 http://localhost:8518/ 与 http://localhost:8518/docs/zh/
```

---

## 5. 接入与评测新大模型服务商

1. 在 `.env` 中配置 `AI_PROVIDER=custom` 及 `CUSTOM_API_BASE_URL`、`CUSTOM_MODEL`、`CUSTOM_API_KEY`（或在 `src/svg2dxf/server/agent.py` 的 `settings` 中新增预设）。
2. 运行工具调用与规范评测验证多步规划与拒答能力：

   ```bash
   python scripts/eval_agent.py
   python scripts/eval_tpdm_rag.py --live
   python scripts/run_tpdm_benchmark.py --layers 3,4 --split dev --trials 1 --judge
   ```
