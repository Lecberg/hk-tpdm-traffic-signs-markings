"""Read-only SQLite + FTS5 retrieval layer for Hong Kong TPDM Volume 3.

Opens ``data/tpdm.sqlite`` in read-only immutable mode so it works inside the
read-only Docker backend container with zero external dependencies.
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from pathlib import Path

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "how", "i", "if", "in", "into", "is", "it", "its", "may", "must",
    "of", "on", "or", "should", "that", "the", "their", "there", "these", "this",
    "to", "use", "used", "using", "what", "when", "where", "which", "who", "why",
    "will", "with", "would",
}

# Meta-query boilerplate that carries no TPDM engineering topic; ignored only during loose OR fallback
FALLBACK_GENERIC_WORDS = {
    "tpdm", "volume", "vol", "manual", "rule", "rules", "guideline", "guidelines",
    "standard", "standards", "requirement", "requirements", "under", "hong", "kong", "hk",
    "apply", "applies", "instead", "about", "much", "many", "need", "needed",
}

# Compact Hong Kong Cantonese / Traditional Chinese -> English engineering keywords (+ optional TS/RM code)
CANTONESE_GLOSSARY: list[tuple[str, str, str]] = [
    ("雙白線", "double white line", "RM_1001"),
    ("雙黃線", "double yellow line no stopping", "RM_1040"),
    ("單黃線", "single yellow line no stopping", "RM_1041"),
    ("黃線", "yellow line no stopping", ""),
    ("黃色斜格", "box junction", "RM_1038"),
    ("黃格路口", "box junction", "RM_1038"),
    ("黃格", "box junction", "RM_1038"),
    ("斑馬線", "zebra crossing", ""),
    ("鋸齒線", "zig-zag zebra controlled area", ""),
    ("迴旋處", "roundabout", ""),
    ("讓路三角形", "give way symbol triangular", "RM_1115"),
    ("三角形讓路", "give way symbol triangular", "RM_1115"),
    ("讓路標誌", "give way sign", "TS_102"),
    ("讓路牌", "give way sign", "TS_102"),
    ("讓路線", "give way dotted line", "RM_1013"),
    ("讓路", "give way", "TS_102"),
    ("停車標誌", "stop sign", "TS_101"),
    ("停車牌", "stop sign", "TS_101"),
    ("停車線", "stop line", "RM_1012"),
    ("巴士專線", "bus lane", ""),
    ("巴士線", "bus lane", ""),
    ("單車徑", "cycle track cyclist", ""),
    ("單車", "cycle cyclist", ""),
    ("禁區燈柱", "no stopping sign post colour", ""),
    ("不准停車", "no stopping", ""),
    ("禁區", "no stopping restriction zone", ""),
    ("不准泊車", "no parking", ""),
    ("泊車位", "parking space", ""),
    ("禁止駛入", "no entry", "TS_115"),
    ("不准駛入", "no entry", "TS_115"),
    ("矩陣訊號", "matrix signal tunnel", ""),
    ("隧道", "tunnel signal", ""),
    ("反光路釘", "reflective road stud", ""),
    ("路釘", "road stud", ""),
    ("高度限制", "height restriction headroom", ""),
    ("限高", "height restriction headroom", ""),
    ("限速", "speed limit", ""),
    ("速度限制", "speed limit", ""),
    ("方向指示標誌", "directional sign", ""),
    ("指路牌", "directional sign", ""),
    ("非訂明", "non-prescribed", ""),
    ("行人過路處", "pedestrian crossing", ""),
    ("過路處", "pedestrian crossing", ""),
    ("路面標記", "road marking", ""),
    ("視距", "visibility distance", ""),
    ("闊度", "width carriageway", ""),
    ("背板", "backing board", ""),
    ("附牌", "supplementary plate", ""),
    ("優先路口", "priority junction", ""),
    ("無人陪同", "unsupervised children", ""),
    ("細路", "children age", ""),
]

CLAUSE_ID_RE = re.compile(r"\b(\d+(?:\.\d+){1,4})\b")
TABLE_ID_RE = re.compile(r"\bTable\s+(\d+(?:\.\d+)+)\b", re.I)
CODE_RE = re.compile(r"\b(TS|RM)[\s._-]?(\d{2,4}[A-Z]?)\b", re.I)
TOKEN_RE = re.compile(r"[A-Za-z0-9]+|[\u4e00-\u9fff]+")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _expand_cjk_glossary(query: str) -> tuple[list[str], list[str]]:
    """Map Hong Kong Cantonese/Chinese traffic terms to English keywords and optional TS/RM codes."""
    if not query or not CJK_RE.search(query):
        return [], []
    matched_spans: list[str] = []
    extra_en: list[str] = []
    extra_codes: list[str] = []
    # Match longest phrases first and avoid duplicate sub-phrase matches
    for zh, en, code in sorted(CANTONESE_GLOSSARY, key=lambda x: -len(x[0])):
        if zh in query and not any(zh in prev for prev in matched_spans):
            matched_spans.append(zh)
            for tok in re.findall(r"[A-Za-z0-9]+", en.lower()):
                if tok not in STOP_WORDS and len(tok) >= 2 and tok not in extra_en:
                    extra_en.append(tok)
            if code and code not in extra_codes:
                extra_codes.append(code)
    return extra_en, extra_codes


def normalize_tpdm_code(raw: str | None) -> str:
    if not raw:
        return ""
    m = CODE_RE.fullmatch(raw.strip())
    if not m:
        return ""
    return f"{m.group(1).upper()}_{m.group(2).upper()}"


def normalize_table_id(raw: str | None) -> str:
    if not raw:
        return ""
    text = raw.strip()
    m = re.fullmatch(r"(?:Table\s+)?(\d+(?:\.\d+)+)", text, re.I)
    return f"Table {m.group(1)}" if m else ""


def _tokenize(text: str) -> list[str]:
    raw_tokens = TOKEN_RE.findall(text or "")
    seen: set[str] = set()
    kept: list[str] = []
    for tok in raw_tokens:
        low = tok.lower()
        if low in STOP_WORDS or len(low) < 2 and not ("\u4e00" <= low <= "\u9fff"):
            continue
        if low not in seen:
            seen.add(low)
            kept.append(low)
    if not kept:
        kept = [tok.lower() for tok in raw_tokens if tok.strip()][:6]
    return kept[:12]


def _fts_expr(tokens: list[str], operator: str) -> str:
    if not tokens:
        return ""
    escaped = ['"' + tok.replace('"', "") + '"' for tok in tokens if tok.replace('"', "")]
    return f" {operator} ".join(escaped)


def _snippet(text: str, limit: int = 280) -> str:
    compact = re.sub(r"\s+", " ", (text or "")).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


class TpdmIndex:
    """Thread-safe read-only query interface over ``data/tpdm.sqlite``."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path).resolve()
        if not self.db_path.is_file():
            raise FileNotFoundError(f"TPDM index not found: {self.db_path}")
        self._uri = f"{self.db_path.as_uri()}?mode=ro&immutable=1"
        self._local = threading.local()
        con = self._conn()
        self.meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
        self.edition = self.meta.get("edition", "TPDM Volume 3")
        self.source_url = self.meta.get(
            "source_url", "https://www.td.gov.hk/filemanager/en/content_5055/V3_08_2026.pdf"
        )
        self.revision = self.meta.get("revision", "")
        self.counts = {
            "clauses": con.execute("SELECT COUNT(*) FROM clauses").fetchone()[0],
            "tables": con.execute("SELECT COUNT(*) FROM tables").fetchone()[0],
            "diagrams": con.execute("SELECT COUNT(*) FROM diagrams").fetchone()[0],
        }

    @classmethod
    def open_optional(cls, db_path: Path) -> TpdmIndex | None:
        path = Path(db_path)
        return cls(path) if path.is_file() else None

    def _conn(self) -> sqlite3.Connection:
        con = getattr(self._local, "con", None)
        if con is None:
            con = sqlite3.connect(self._uri, uri=True, check_same_thread=False)
            con.row_factory = sqlite3.Row
            self._local.con = con
        return con

    def page_url(self, page: int) -> str:
        return f"{self.source_url}#page={page}" if page else self.source_url

    def info(self) -> dict:
        return {
            "edition": self.edition,
            "source_url": self.source_url,
            "revision": self.revision,
            **self.counts,
        }

    # -- enrichment helpers ---------------------------------------------------

    def _enrich_clause(self, con: sqlite3.Connection, row: sqlite3.Row) -> dict:
        cid = row["id"]
        codes = [
            {"code": r["code"], "in_catalog": bool(r["in_catalog"])}
            for r in con.execute(
                "SELECT code, in_catalog FROM clause_codes WHERE clause_id=? ORDER BY code",
                (cid,),
            )
        ]
        refs = con.execute(
            "SELECT ref_kind, ref_target FROM clause_refs WHERE clause_id=? ORDER BY ref_kind, ref_target",
            (cid,),
        ).fetchall()
        ref_tables = [r["ref_target"] for r in refs if r["ref_kind"] == "table"]
        ref_sections = [r["ref_target"] for r in refs if r["ref_kind"] == "section"]
        ref_chapters = [r["ref_target"] for r in refs if r["ref_kind"] == "chapter"]
        ref_diagrams = []
        for r in refs:
            if r["ref_kind"] != "diagram":
                continue
            drow = con.execute(
                "SELECT diagram_id, title, pdf_page FROM diagrams WHERE diagram_id=?",
                (r["ref_target"],),
            ).fetchone()
            if drow:
                ref_diagrams.append({
                    "diagram_id": drow["diagram_id"],
                    "title": drow["title"],
                    "pdf_page": drow["pdf_page"],
                    "source_url": self.page_url(drow["pdf_page"]),
                })
            else:
                ref_diagrams.append({"diagram_id": r["ref_target"]})

        return {
            "clause_id": cid,
            "seq": row["seq"],
            "chapter": row["chapter"],
            "chapter_title": row["chapter_title"],
            "subsection": row["subsection"],
            "subsection_title": row["subsection_title"],
            "topic_code": row["topic_code"],
            "pdf_page_start": row["pdf_page_start"],
            "pdf_page_end": row["pdf_page_end"],
            "edition": self.edition,
            "source_url": self.page_url(row["pdf_page_start"]),
            "snippet": _snippet(row["text"]),
            "text": row["text"],
            "codes": [c["code"] for c in codes],
            "catalog_codes": [c["code"] for c in codes if c["in_catalog"]],
            "tc_codes": json.loads(row["tc_codes_json"] or "[]"),
            "referenced_tables": ref_tables,
            "referenced_diagrams": ref_diagrams,
            "section_refs": ref_sections,
            "chapter_refs": ref_chapters,
        }

    def _format_table(self, row: sqlite3.Row) -> dict:
        return {
            "table_id": row["table_id"],
            "chapter": row["chapter"],
            "subsection": row["subsection"],
            "title": row["title"],
            "pdf_page": row["pdf_page"],
            "edition": self.edition,
            "source_url": self.page_url(row["pdf_page"]),
            "headers": json.loads(row["headers_json"] or "[]"),
            "rows": json.loads(row["rows_json"] or "[]"),
            "remarks": row["remarks"] or "",
            "plain_text": row["plain_text"] or "",
        }

    # -- public queries -------------------------------------------------------

    def get_table(self, table_id: str) -> dict | None:
        tid = normalize_table_id(table_id)
        if not tid:
            return None
        row = self._conn().execute("SELECT * FROM tables WHERE table_id=?", (tid,)).fetchone()
        return self._format_table(row) if row else None

    def read_section(self, section_id: str, include_neighbors: bool = True, max_chars: int = 4500) -> dict | None:
        con = self._conn()
        sid = re.sub(r"^(?:section|paragraph|clause|§)\s*", "", (section_id or "").strip(), flags=re.I)
        if not re.fullmatch(r"\d+(?:\.\d+){0,4}", sid):
            return None

        # 1. Exact clause ID
        exact = con.execute("SELECT * FROM clauses WHERE id=?", (sid,)).fetchone()
        if exact is not None:
            selected_rows = [exact]
            if include_neighbors:
                if exact["topic_code"]:
                    siblings = con.execute(
                        """SELECT * FROM clauses
                           WHERE chapter=? AND subsection=? AND topic_code=?
                           ORDER BY seq""",
                        (exact["chapter"], exact["subsection"], exact["topic_code"]),
                    ).fetchall()
                else:
                    siblings = con.execute(
                        """SELECT * FROM clauses
                           WHERE chapter=? AND subsection=? AND seq BETWEEN ? AND ?
                           ORDER BY seq""",
                        (exact["chapter"], exact["subsection"], exact["seq"] - 2, exact["seq"] + 4),
                    ).fetchall()
                # Keep exact clause centered while staying inside max_chars
                selected_rows = self._trim_around(siblings, exact["seq"], max_chars)
            return self._bundle_section(con, sid, selected_rows, total=len(selected_rows))

        # 2. Subsection or chapter prefix (e.g. "2.3.2" or "6.3" or "5")
        if "." not in sid:
            rows = con.execute("SELECT * FROM clauses WHERE chapter=? ORDER BY seq", (int(sid),)).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM clauses WHERE subsection=? OR id LIKE ? ORDER BY seq",
                (sid, sid + ".%"),
            ).fetchall()
        if not rows:
            return None

        kept = []
        used = 0
        for row in rows:
            length = len(row["text"]) + 2
            if kept and used + length > max_chars:
                break
            kept.append(row)
            used += length
        return self._bundle_section(con, sid, kept, total=len(rows))

    @staticmethod
    def _trim_around(rows: list[sqlite3.Row], target_seq: int, max_chars: int) -> list[sqlite3.Row]:
        idx = next((i for i, r in enumerate(rows) if r["seq"] == target_seq), 0)
        lo = hi = idx
        used = len(rows[idx]["text"])
        while True:
            grew = False
            if hi + 1 < len(rows) and used + len(rows[hi + 1]["text"]) + 2 <= max_chars:
                hi += 1
                used += len(rows[hi]["text"]) + 2
                grew = True
            if lo - 1 >= 0 and used + len(rows[lo - 1]["text"]) + 2 <= max_chars:
                lo -= 1
                used += len(rows[lo]["text"]) + 2
                grew = True
            if not grew:
                break
        return rows[lo : hi + 1]

    def _bundle_section(self, con: sqlite3.Connection, requested_id: str, rows: list[sqlite3.Row], total: int) -> dict:
        enriched = [self._enrich_clause(con, row) for row in rows]
        first, last = enriched[0], enriched[-1]
        clause_ids = [c["clause_id"] for c in enriched]
        label = clause_ids[0] if len(clause_ids) == 1 else f"{clause_ids[0]}–{clause_ids[-1]}"

        codes = sorted({c for item in enriched for c in item["codes"]})
        catalog_codes = sorted({c for item in enriched for c in item["catalog_codes"]})
        tc_codes = sorted({c for item in enriched for c in item["tc_codes"]})
        ref_tables = sorted({t for item in enriched for t in item["referenced_tables"]})
        ref_sections = sorted({s for item in enriched for s in item["section_refs"] if s not in clause_ids})
        ref_chapters = sorted({ch for item in enriched for ch in item["chapter_refs"]})

        seen_diags: set[str] = set()
        ref_diagrams = []
        for item in enriched:
            for diag in item["referenced_diagrams"]:
                if diag["diagram_id"] not in seen_diags:
                    seen_diags.add(diag["diagram_id"])
                    ref_diagrams.append(diag)

        combined_text = "\n\n".join(item["text"] for item in enriched)
        return {
            "section_id": requested_id,
            "clause_range": label,
            "clause_ids": clause_ids,
            "chapter": first["chapter"],
            "chapter_title": first["chapter_title"],
            "subsection": first["subsection"],
            "subsection_title": first["subsection_title"],
            "topic_code": first["topic_code"],
            "pdf_page_start": min(c["pdf_page_start"] for c in enriched),
            "pdf_page_end": max(c["pdf_page_end"] for c in enriched),
            "edition": self.edition,
            "source_url": self.page_url(min(c["pdf_page_start"] for c in enriched)),
            "text": combined_text,
            "snippet": _snippet(combined_text, 320),
            "truncated": len(enriched) < total,
            "total_clauses": total,
            "codes": codes,
            "catalog_codes": catalog_codes,
            "tc_codes": tc_codes,
            "referenced_tables": ref_tables,
            "referenced_diagrams": ref_diagrams,
            "section_refs": ref_sections,
            "chapter_refs": ref_chapters,
        }

    def search(self, query: str, chapter: str | int = "ALL", code: str = "", limit: int = 8) -> dict:
        con = self._conn()
        chapter_filter = None
        if str(chapter).upper() != "ALL":
            chapter_filter = int(chapter)
        limit = max(1, min(int(limit), 20))

        norm_code = normalize_tpdm_code(code)
        if not norm_code:
            # Also detect explicit TS/RM code inside the query text
            m_code = CODE_RE.search(query or "")
            if m_code:
                norm_code = f"{m_code.group(1).upper()}_{m_code.group(2).upper()}"

        scores: dict[str, float] = {}
        rows_cache: dict[str, sqlite3.Row] = {}

        def add_score(row: sqlite3.Row, delta: float) -> None:
            if chapter_filter is not None and row["chapter"] != chapter_filter:
                return
            cid = row["id"]
            rows_cache[cid] = row
            scores[cid] = scores.get(cid, 0.0) + delta

        # 1. Exact clause IDs mentioned in query
        for m in CLAUSE_ID_RE.finditer(query or ""):
            cid = m.group(1)
            row = con.execute("SELECT * FROM clauses WHERE id=?", (cid,)).fetchone()
            if row is not None:
                add_score(row, 1000.0)

        # 2. Exact normalized TS/RM code matches (plus Cantonese glossary codes when no explicit code given)
        cjk_en_tokens, cjk_codes = _expand_cjk_glossary(query or "")
        code_targets: list[tuple[str, float, float]] = []
        if norm_code:
            code_targets.append((norm_code, 240.0, 110.0))
        elif cjk_codes:
            for gc in cjk_codes[:2]:
                code_targets.append((gc, 175.0, 80.0))

        for target_code, topic_wt, other_wt in code_targets:
            code_rows = con.execute(
                """SELECT c.* FROM clauses c
                   JOIN clause_codes cc ON cc.clause_id = c.id
                   WHERE cc.code = ?
                   ORDER BY c.seq""",
                (target_code,),
            ).fetchall()
            for idx, row in enumerate(code_rows):
                base = topic_wt if row["topic_code"] == target_code else other_wt
                add_score(row, base - min(idx * 0.5, 20.0))

        # 3. FTS5 BM25 lexical search (strict AND first, then selective OR fallback)
        raw_tokens = _tokenize(query)
        if cjk_en_tokens:
            # Replace long unsegmented CJK sentences with glossary English tokens while keeping ASCII/numbers
            tokens = [t for t in raw_tokens if not CJK_RE.search(t)]
            for et in cjk_en_tokens:
                if et not in tokens:
                    tokens.append(et)
            tokens = tokens[:12]
        else:
            tokens = raw_tokens

        specific_tokens = [
            t for t in tokens
            if t not in FALLBACK_GENERIC_WORDS and not (t.isdigit() and len(t) == 1)
        ]
        fts_and = _fts_expr(tokens, "AND")
        fts_or = _fts_expr(specific_tokens, "OR")

        def run_fts(
            expr: str,
            weight: float,
            cap: int,
            min_token_hits: int = 1,
            hit_tokens: list[str] | None = None,
            min_abs_bm25: float = 0.0,
        ) -> int:
            if not expr:
                return 0
            sql = """
                SELECT c.*, bm25(clauses_fts, 0.0, 2.0, 1.5, 3.0, 2.5) AS rank
                FROM clauses_fts
                JOIN clauses c ON c.id = clauses_fts.clause_id
                WHERE clauses_fts MATCH ?
            """
            params: list = [expr]
            if chapter_filter is not None:
                sql += " AND c.chapter = ?"
                params.append(chapter_filter)
            sql += " ORDER BY rank LIMIT ?"
            params.append(cap)
            try:
                hits = con.execute(sql, params).fetchall()
            except sqlite3.OperationalError:
                return 0
            check_tokens = hit_tokens if hit_tokens is not None else tokens
            kept = 0
            for rank_pos, row in enumerate(hits):
                abs_bm25 = -float(row["rank"])
                if min_abs_bm25 > 0.0 and abs_bm25 < min_abs_bm25:
                    continue
                if min_token_hits > 1:
                    haystack = (
                        f"{row['chapter_title']} {row['subsection_title']} "
                        f"{row['text']} {row['bilingual_terms']}"
                    ).lower()
                    matched = sum(1 for tok in check_tokens if tok in haystack)
                    if matched < min_token_hits:
                        continue
                bm25_boost = min(80.0, max(5.0, abs_bm25 * 6.0))
                add_score(row, weight + bm25_boost - rank_pos * 1.2)
                kept += 1
            return kept

        and_hits = run_fts(fts_and, weight=90.0, cap=25)
        if and_hits < limit and len(specific_tokens) > 1:
            min_hits = 2 if len(specific_tokens) >= 3 else 1
            run_fts(
                fts_or,
                weight=30.0,
                cap=30,
                min_token_hits=min_hits,
                hit_tokens=specific_tokens,
            )

        # Boost clauses that explicitly reference a Table ID named in the query (reverse clause_refs edge)
        for m in TABLE_ID_RE.finditer(query or ""):
            tid = f"Table {m.group(1)}"
            ref_rows = con.execute(
                """SELECT c.* FROM clauses c
                   JOIN clause_refs cr ON cr.clause_id = c.id
                   WHERE cr.ref_kind = 'table' AND cr.ref_target = ?
                   ORDER BY c.seq""",
                (tid,),
            ).fetchall()
            for idx, row in enumerate(ref_rows):
                add_score(row, 140.0 - min(idx * 5.0, 25.0))

        # Rank clauses: highest score first, break ties by manual order (seq)
        ranked_ids = sorted(scores, key=lambda cid: (-scores[cid], rows_cache[cid]["seq"]))
        clauses = [self._enrich_clause(con, rows_cache[cid]) for cid in ranked_ids[:limit]]

        # 4. Matching tables (exact Table ID in query + FTS5 tables_fts)
        table_scores: dict[str, float] = {}
        table_rows: dict[str, sqlite3.Row] = {}

        def add_table(row: sqlite3.Row, delta: float) -> None:
            if chapter_filter is not None and row["chapter"] != chapter_filter:
                return
            tid = row["table_id"]
            table_rows[tid] = row
            table_scores[tid] = table_scores.get(tid, 0.0) + delta

        for m in TABLE_ID_RE.finditer(query or ""):
            row = con.execute("SELECT * FROM tables WHERE table_id=?", (f"Table {m.group(1)}",)).fetchone()
            if row is not None:
                add_table(row, 1000.0)

        # Also boost tables referenced by the top matched clauses
        for cl in clauses[:3]:
            for tid in cl["referenced_tables"]:
                row = con.execute("SELECT * FROM tables WHERE table_id=?", (tid,)).fetchone()
                if row is not None:
                    add_table(row, 60.0)

        tab_or_min = 2 if len(specific_tokens) >= 3 else 1
        for expr, wt, min_hits, check_toks in (
            (fts_and, 80.0, 1, tokens),
            (fts_or, 25.0, tab_or_min, specific_tokens),
        ):
            if not expr or (wt == 25.0 and (len(table_rows) >= 3 or len(specific_tokens) < 2)):
                continue
            sql = """
                SELECT t.*, bm25(tables_fts, 0.0, 2.5, 1.0) AS rank
                FROM tables_fts
                JOIN tables t ON t.table_id = tables_fts.table_id
                WHERE tables_fts MATCH ?
            """
            params = [expr]
            if chapter_filter is not None:
                sql += " AND t.chapter = ?"
                params.append(chapter_filter)
            sql += " ORDER BY rank LIMIT 6"
            try:
                for pos, row in enumerate(con.execute(sql, params).fetchall()):
                    abs_bm25 = -float(row["rank"])
                    if min_hits > 1:
                        haystack = f"{row['table_id']} {row['title']} {row['plain_text']}".lower()
                        if sum(1 for tok in check_toks if tok in haystack) < min_hits:
                            continue
                    add_table(row, wt + min(50.0, max(5.0, abs_bm25 * 5.0)) - pos * 2.0)
            except sqlite3.OperationalError:
                pass

        top_tids = sorted(table_scores, key=lambda tid: (-table_scores[tid], table_rows[tid]["pdf_page"]))[:3]
        tables = [
            {
                "table_id": table_rows[tid]["table_id"],
                "title": table_rows[tid]["title"],
                "chapter": table_rows[tid]["chapter"],
                "pdf_page": table_rows[tid]["pdf_page"],
                "source_url": self.page_url(table_rows[tid]["pdf_page"]),
            }
            for tid in top_tids
        ]

        return {
            "query": query,
            "chapter": str(chapter),
            "code": norm_code or None,
            "edition": self.edition,
            "matched_total": len(ranked_ids),
            "results": clauses,
            "tables": tables,
        }
