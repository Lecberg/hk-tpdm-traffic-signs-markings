# TPDM Volume 3 Hybrid RAG Engine

Rather than running an external vector database or runtime embedding model, the assistant's regulatory Q&A engine is engineered as a **two-stage, zero-dependency SQLite FTS5 hybrid retriever** tailored specifically to the numbered clause structure of Hong Kong Transport Department's *TPDM Volume 3 (August 2026)*.

![Two-stage SQLite FTS5 RAG pipeline](../../assets/images/tpdm-rag-pipeline.svg#only-light)
![Two-stage SQLite FTS5 RAG pipeline](../../assets/images/tpdm-rag-pipeline-dark.svg#only-dark)

---

## 1. Stage 1 — Offline Structure-Preserving Indexing (`scripts/build_tpdm_index.py`)

The indexer parses the 764-page official PDF (`tmp/pdfs/TPDM_V3_2026.pdf`) via PyMuPDF (`fitz`) and writes an atomic, vacuumed `data/tpdm.sqlite` (`3,817,472` bytes / `3.8 MB`) alongside an audit report (`data/tpdm-index-report.json`).

### Indexed Corpus Snapshot (`rev 35a0e4405897`)

| Metric | Count | Chapter Breakdown (Clauses) |
| --- | ---: | --- |
| **Pages parsed** | 764 | Ch 1 General: `27` · Ch 2 Regulatory: `405` · Ch 3 Warning: `522` |
| **Numbered clauses** | **1,690** | Ch 4 Informatory: `97` · Ch 5 Road Markings: `416` |
| **Structured tables** | **76** | Ch 6 Traffic Signs on Expressways / Tunnels: `148` · Ch 7 Other: `75` |
| **Diagram references** | **436** | — |
| **Linked catalog codes (`TS`/`RM`)** | **452** | Validated against `site/index.json` |

### Key Domain Parsing Mechanisms

1. **Clause Hierarchy & Governing `topic_code`:** Tracks chapter (`1–7`), subsection (`2.3.2`), exact clause ID (`2.3.2.6`), start/end PDF page numbers, and the governing sign/marking `topic_code` (propagated onto continuation clauses such as `2.3.2.7–2.3.2.17` under `TS_101` so every sub-rule remains retrievable by code).
2. **Code Disambiguation (`TS`/`RM` vs. `TC`):** `extract_codes()` separates downloadable TPDM drawing codes (`T.S. 101` → `TS_101`, `R.M. 1013` → `RM_1013`) from statutory *Road Traffic (Traffic Control) Regulations* figure numbers (`T.C. 101` → stored separately in `tc_codes_json`), preventing false collisions between the two numbering systems.
3. **Borderless Multiline Table Normalization (`normalize_table_rows()`):** Many TPDM tables stack multiple speed/visibility pairs inside a single borderless PDF cell (e.g., `Table 2.3.2.1`'s five approach-speed rows). The normalizer splits stacked lines into clean relational rows while preserving spanning remarks intact.
4. **Cross-Reference Graph (`clause_refs`):** Extracts explicit references to `Table X.Y.Z`, `Diagram X.Y.Z`, `paragraph/section/clause X.Y.Z`, and `Chapter 1–7`, enabling both forward navigation in `read_tpdm_section` and reverse table-to-clause boosting during search.
5. **Verified Bilingual Tagging:** Joins linked `TS`/`RM` codes against `data/sign-metadata.json` (`review_status == "verified"`) to populate `bilingual_terms` (English + Traditional Chinese names & aliases) in `clauses_fts`.
6. **Built-in Spot Checks:** After `ANALYZE` and `VACUUM`, `build_report()` fails the build automatically if any chapter is empty, `2.3.2.6` is missing, `Table 2.3.2.1` does not contain all 5 rows (`50` / `30` + `"3m back"` remark), or `2.3.2.20` fails to link `RM_1013`, `RM_1115`, and `TS_102`.

---

## 2. Stage 2 — Runtime Read-Only Hybrid Retriever (`src/svg2dxf/server/tpdm.py`)

At runtime, `TpdmIndex` opens `data/tpdm.sqlite` per thread via SQLite URI:

```python
self._uri = f"{self.db_path.as_uri()}?mode=ro&immutable=1"
```

Using `mode=ro&immutable=1` avoids all lock/journal writes, guaranteeing full compatibility with Docker's `read_only: true` root filesystem.

### Multi-Signal Clause Ranking Formula

`TpdmIndex.search(query, chapter="ALL", code="", limit=8)` fuses five deterministic ranking signals before breaking ties by manual document order (`seq`):

```mermaid
flowchart TD
    Q["Query + Optional Chapter / Code"] --> S1["1. Exact Clause ID Match\n+1000.0"]
    Q --> S2["2. Cantonese/CJK Glossary\n(50+ HK traffic terms -> EN tokens + TS/RM codes)"]
    Q --> S3["3. Explicit or Glossary Code Match\nTopic clause: +240 / +175\nOther mention: +110 / +80"]
    S2 --> S3
    S2 --> S4["4. SQLite FTS5 Weighted BM25\n(porter unicode61)\nStrict AND (+90 + BM25)\nSelective OR fallback (+30 + BM25, min_token_hits>=2)"]
    Q --> S5["5. Reverse Table Reference Boost\nTable ID in query -> referencing clauses (+140)"]
    S1 & S3 & S4 & S5 --> Rank["Sum Scores -> Top-K Clauses\n+ Enriched Codes, Tables, Diagrams & Refs"]
```

#### Signal Details

1. **Exact Clause ID (`+1000.0`):** Regex `\b(\d+(?:\.\d+){1,4})\b` matches direct lookups like `2.3.2.6`.
2. **Hong Kong Cantonese / Traditional Chinese Glossary (`CANTONESE_GLOSSARY`):** Longest-match-first expansion maps 50+ colloquial and official HK terms to English engineering tokens and optional `TS`/`RM` codes — for example:
    - `雙白線` → `double white line` + `RM_1001`
    - `黃格路口` / `黃格` → `box junction` + `RM_1038`
    - `讓路牌` / `讓路標誌` → `give way sign` + `TS_102`
    - `讓路線` → `give way dotted line` + `RM_1013`
    - `鋸齒線` → `zig-zag zebra controlled area`
    - `禁區燈柱` → `no stopping sign post colour`
    - `無人陪同` / `細路` → `unsupervised children` / `children age`
3. **Code Boost (`clause_codes` join):** Explicit `TS`/`RM` codes receive `+240.0` on clauses where `topic_code == code` and `+110.0` elsewhere (`+175.0` / `+80.0` for glossary-inferred codes), with gentle decay `-min(idx * 0.5, 20.0)` favoring introductory definition clauses.
4. **Weighted SQLite FTS5 BM25 (`clauses_fts`):**
    - Uses `porter unicode61` stemming with column weights:
      ```sql
      bm25(clauses_fts, 0.0, 2.0, 1.5, 3.0, 2.5)
      -- columns: clause_id(0), title(2.0), text(1.5), codes(3.0), bilingual_terms(2.5)
      ```
    - Runs strict **`AND`** first (`weight=90.0`, `cap=25`).
    - If `and_hits < limit`, runs selective **`OR`** fallback (`weight=30.0`, `cap=30`) over `specific_tokens` (stripping stop words and boilerplate `FALLBACK_GENERIC_WORDS` like `tpdm`, `manual`, `rule`, `hong`, `kong`, `guideline`) and requiring **`min_token_hits = 2`** whenever ≥ 3 specific tokens exist. This suppresses noisy single-word hits and enables clean zero-hit abstention on out-of-scope questions.
5. **Reverse `clause_refs` Table Boost (`+140.0`):** When a query names `Table 2.3.2.1`, clauses referencing that table are boosted alongside the table itself so the agent reads the governing applicability conditions (road type, frontage access, carriageway width), not just raw numbers.

### Parallel Table Retrieval

Tables are scored independently in `tables_fts` (`bm25(tables_fts, 0.0, 2.5, 1.0)`), combining:

- Exact `Table X.Y.Z` match (`+1000.0`)
- Forward propagation from top-3 matched clauses' `referenced_tables` (`+60.0`)
- FTS5 `AND` (`+80.0`) and selective `OR` (`+25.0`, `min_hits=2` for 3+ tokens)

Returns up to the top 3 matching table summaries (`table_id`, `title`, `chapter`, `pdf_page`, `source_url`) so the agent can call `get_tpdm_table` for exact structured rows.

---

## 3. Neighbor-Aware Section Expansion (`read_section`)

Because TPDM rules frequently span 4–10 consecutive numbered clauses (criteria, exceptions, siting geometry, and paired markings), `read_tpdm_section(section_id, include_neighbors=True)` expands context cleanly within a `4,500`-character budget:

- **When `topic_code` is set:** Fetches all sibling clauses sharing `(chapter, subsection, topic_code)` in manual `seq` order.
- **When `topic_code` is null:** Fetches a local window `[seq - 2, seq + 4]` within the same `(chapter, subsection)`.
- **Centered trimming (`_trim_around`):** Expands outward symmetrically from the target clause without splitting mid-clause, setting `truncated: true` if sibling clauses exceed `max_chars`.
- **Prefix mode:** Passing a subsection (`2.3.2`, `6.3`) or chapter (`5`) returns clauses in order up to `max_chars`.
