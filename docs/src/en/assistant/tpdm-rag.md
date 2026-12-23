# Searching the TPDM Manual

Instead of sending your questions to an external cloud search server, the assistant searches a compact, built-in **3.8 MB local file** prepared from Hong Kong Transport Department's *TPDM Volume 3 (August 2026)*. It is designed specifically around how engineering manuals are structured: numbered clauses, multi-row tables, drawing codes, and cross-references.

The diagram below illustrates the two stages: preparing the official PDF offline once (left), and searching that locked local file whenever you ask a question (right).

![Two-stage TPDM manual search pipeline: offline PDF preparation on the left and read-only runtime search on the right](../../assets/images/tpdm-rag-pipeline.svg#only-light)
![Two-stage TPDM manual search pipeline: offline PDF preparation on the left and read-only runtime search on the right](../../assets/images/tpdm-rag-pipeline-dark.svg#only-dark)

---

## 1. Stage 1 — Preparing the Official PDF Offline

An offline build script reads all **764 pages** of the official *TPDM Volume 3* PDF once and organizes it into a clean, searchable database:

| What Is Indexed | Count | Chapter Coverage (Clauses) |
| --- | ---: | --- |
| **Manual pages parsed** | 764 | Ch 1 General: `27` · Ch 2 Regulatory: `405` · Ch 3 Warning: `522` |
| **Numbered clauses** | **1,690** | Ch 4 Informatory: `97` · Ch 5 Road Markings: `416` |
| **Structured tables** | **76** | Ch 6 Expressways & Tunnels: `148` · Ch 7 Other: `75` |
| **Diagram references** | **436** | — |
| **Linked drawing codes (`TS`/`RM`)** | **452** | Matched against the 1,327-drawing catalog |

### Why Careful Manual Parsing Matters

1. **Keeps related clauses together:** Many rules span several consecutive numbered paragraphs under one sign or marking (for example, clauses `2.3.2.6` through `2.3.2.18` all cover the Stop sign `TS_101`). The parser tags continuation paragraphs with their parent code so no sub-rule gets lost.
2. **Separates drawing codes (`TS`/`RM`) from statutory figure numbers (`TC`):** In Hong Kong standards, `T.S. 101` is a TPDM drawing while `T.C. 101` is a statutory *Road Traffic (Traffic Control) Regulations* figure. Storing them separately prevents mixing up the two numbering systems.
3. **Fixes multi-line PDF tables:** Many tables in the PDF stack several speed and sight-distance rows inside one borderless box (such as `Table 2.3.2.1`). A cleanup pass separates them into clean rows while keeping shared remarks intact.
4. **Maps cross-references:** Links every mention of `Table X.Y.Z`, `Diagram X.Y.Z`, or another clause so the assistant can follow references from a rule to its supporting table and back.
5. **Adds verified Chinese sign names:** Attaches human-checked English and Traditional Chinese names so searches work cleanly in both languages.
6. **Automatic sanity checks:** Every rebuild verifies that key clauses and tables (such as `2.3.2.6`, all 5 rows of `Table 2.3.2.1`, and `2.3.2.20`'s Give Way road-marking links) parsed cleanly before saving.

---

## 2. Stage 2 — Finding the Right Rules When You Ask

When you ask a question, the assistant opens the manual database in **read-only mode** (so nothing can ever alter official text) and ranks candidate clauses using five clear signals, illustrated below:

![Five-signal clause ranking diagram showing how exact IDs, Cantonese terms, drawing codes, keyword matches, and table references combine to rank results](../../assets/images/tpdm-ranking-formula.svg#only-light)
![Five-signal clause ranking diagram showing how exact IDs, Cantonese terms, drawing codes, keyword matches, and table references combine to rank results](../../assets/images/tpdm-ranking-formula-dark.svg#only-dark)

### How the Search Understands Your Question

1. **Direct clause or table numbers come first:** Typing `2.3.2.6` or `Table 2.3.2.1` jumps straight to that exact item.
2. **Built-in Hong Kong Cantonese vocabulary (50+ everyday terms):** Automatically translates local terms into the official English wording and sign codes used inside TPDM:
   - `雙白線` → double white line (`RM_1001`)
   - `黃格路口` / `黃格` → box junction (`RM_1038`)
   - `讓路牌` / `讓路標誌` → Give Way sign (`TS_102`)
   - `讓路線` → Give Way dotted line (`RM_1013`)
   - `鋸齒線` → zig-zag zebra crossing markings
   - `禁區燈柱` → no-stopping sign post colour
   - `無人陪同` / `細路` → unsupervised children / children age rules
3. **Drawing-code priority:** Mentioning `TS 102` or `RM 1013` prioritizes the main clauses that define that sign or marking.
4. **Smart keyword matching with noise filtering:** First looks for clauses containing **all** of your key terms. If too few match, it broadens the search while filtering out generic words (like "manual", "rule", or "Hong Kong") and requiring multiple meaningful word matches — which stops unrelated clauses from sneaking in on out-of-scope questions.
5. **Table-to-rule linking:** When you ask about a table (like `Table 2.3.2.1`), the search also pulls in the surrounding clauses that explain *when* that table applies, not just the raw numbers.

---

## 3. Reading Neighboring Clauses Together

Design rules rarely fit inside a single numbered paragraph — exceptions, placement dimensions, and paired road markings often sit in the next few clauses. Once the assistant finds a promising clause, it reads the surrounding clauses on the same topic together (without cutting any paragraph in half) so you get the full rule and its exceptions.

---

??? info "Technical details: SQLite FTS5, BM25 weights, and section-trimming internals"

    - **Build script & audit:** `scripts/build_tpdm_index.py` parses `tmp/pdfs/TPDM_V3_2026.pdf` with PyMuPDF (`fitz`), writes `data/tpdm.sqlite` (`3,817,472` bytes, `rev 35a0e4405897`) atomically, runs `ANALYZE` + `VACUUM`, and emits `data/tpdm-index-report.json`. Built-in spot checks fail the build if any chapter is empty, `2.3.2.6` is missing, `Table 2.3.2.1` lacks all 5 rows (`50`/`30` + `"3m back"`), or `2.3.2.20` misses `RM_1013`/`RM_1115`/`TS_102`.
    - **Immutable runtime URI (`src/svg2dxf/server/tpdm.py`):**
      ```python
      self._uri = f"{self.db_path.as_uri()}?mode=ro&immutable=1"
      ```
      Avoids lock/journal writes so Docker `read_only: true` works with zero extra pip packages.
    - **Exact ranking weights (`TpdmIndex.search`):**
      - Exact clause ID (`\b(\d+(?:\.\d+){1,4})\b`): `+1000.0`
      - Code boost (`clause_codes`): `+240.0` (`topic_code == code`) / `+110.0` (other); glossary-inferred codes `+175.0` / `+80.0`, with `-min(idx * 0.5, 20.0)` order decay
      - `clauses_fts` (`porter unicode61`): `bm25(clauses_fts, 0.0, 2.0, 1.5, 3.0, 2.5)` over `(clause_id, title, text, codes, bilingual_terms)`. Strict `AND` (`weight=90.0`, `cap=25`), followed by selective `OR` (`weight=30.0`, `cap=30`, `min_token_hits=2` when ≥ 3 specific tokens remain after stripping `FALLBACK_GENERIC_WORDS`)
      - Reverse `clause_refs` table boost: `+140.0`
      - Tie-breaker: manual document order (`seq`)
    - **Parallel table ranking (`tables_fts`):** `bm25(tables_fts, 0.0, 2.5, 1.0)` combining exact `Table X.Y.Z` (`+1000.0`), forward propagation from top-3 matched clauses' `referenced_tables` (`+60.0`), FTS5 `AND` (`+80.0`), and selective `OR` (`+25.0`, `min_hits=2` for 3+ tokens); returns top 3 table summaries.
    - **Neighbor expansion (`read_tpdm_section`):** Expands within a `4,500`-char budget using all siblings sharing `(chapter, subsection, topic_code)` when `topic_code` is set, or `[seq - 2, seq + 4]` in the same `(chapter, subsection)` otherwise; `_trim_around()` trims symmetrically from the target clause and sets `truncated: true` if clipped.
