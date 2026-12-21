"""Layer 1: Offline parser, schema, referential, and PDF cross-audit of tpdm.sqlite."""

from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

EMBEDDED_CLAUSE_RE = re.compile(r"\b(\d+\.\d+\.\d+\.\d+)\b")
NUMBER_TOKEN_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def audit_sqlite_index(db_path: Path, pdf_path: Path | None = None, sample_tables: int = 15) -> dict:
    """Run deterministic structural and optional PDF-backed audits on data/tpdm.sqlite."""
    db_path = Path(db_path).resolve()
    con = sqlite3.connect(f"{db_path.as_uri()}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row

    try:
        meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
        clauses = con.execute("SELECT * FROM clauses ORDER BY seq").fetchall()
        tables = con.execute("SELECT * FROM tables ORDER BY pdf_page, table_id").fetchall()
        diagrams = con.execute("SELECT * FROM diagrams ORDER BY pdf_page, diagram_id").fetchall()
        refs = con.execute("SELECT clause_id, ref_kind, ref_target FROM clause_refs").fetchall()
        codes = con.execute("SELECT clause_id, code, in_catalog FROM clause_codes").fetchall()
    finally:
        con.close()

    # -- 1. Table structural hygiene ------------------------------------------
    empty_rows = []
    empty_headers = []
    ragged_rows = []
    embedded_newlines = []
    single_row_tables = []

    table_by_id = {}
    for t in tables:
        tid = t["table_id"]
        table_by_id[tid] = t
        hdrs = json.loads(t["headers_json"] or "[]")
        rows = json.loads(t["rows_json"] or "[]")
        if not rows:
            empty_rows.append({"table_id": tid, "chapter": t["chapter"], "pdf_page": t["pdf_page"], "title": t["title"]})
        if not hdrs or all(not str(h).strip() for h in hdrs):
            empty_headers.append({"table_id": tid, "pdf_page": t["pdf_page"]})
        if any(len(r) != len(hdrs) for r in rows):
            ragged_rows.append({"table_id": tid, "pdf_page": t["pdf_page"]})
        if any("\n" in str(c) for r in rows for c in r):
            embedded_newlines.append({"table_id": tid, "pdf_page": t["pdf_page"]})
        if len(rows) == 1:
            single_row_tables.append({
                "table_id": tid,
                "chapter": t["chapter"],
                "pdf_page": t["pdf_page"],
                "cols": len(hdrs),
                "title": t["title"],
                "row0_preview": " | ".join(str(c) for c in rows[0])[:160],
            })

    # -- 2. Referential integrity ---------------------------------------------
    clause_ids = {c["id"] for c in clauses}
    subsections = {c["subsection"] for c in clauses}
    clause_page = {c["id"]: c["pdf_page_start"] for c in clauses}
    diagram_ids = {d["diagram_id"] for d in diagrams}

    ref_tables_map: dict[str, list[dict]] = defaultdict(list)
    ref_diags_map: dict[str, list[dict]] = defaultdict(list)
    ref_sections_map: dict[str, list[dict]] = defaultdict(list)

    for r in refs:
        entry = {"clause_id": r["clause_id"], "pdf_page": clause_page.get(r["clause_id"])}
        if r["ref_kind"] == "table":
            ref_tables_map[r["ref_target"]].append(entry)
        elif r["ref_kind"] == "diagram":
            ref_diags_map[r["ref_target"]].append(entry)
        elif r["ref_kind"] == "section":
            ref_sections_map[r["ref_target"]].append(entry)

    missing_tables = [
        {"table_id": tid, "cited_by": citers[:5], "cite_count": len(citers)}
        for tid, citers in sorted(ref_tables_map.items())
        if tid not in table_by_id
    ]
    missing_diagrams = [
        {"diagram_id": did, "cited_by": citers[:5], "cite_count": len(citers)}
        for did, citers in sorted(ref_diags_map.items())
        if did not in diagram_ids
    ]
    missing_sections = []
    for sid, citers in sorted(ref_sections_map.items()):
        if sid in clause_ids or sid in subsections:
            continue
        if any(cid.startswith(sid + ".") for cid in clause_ids):
            continue
        missing_sections.append({"section_id": sid, "cited_by": citers[:5], "cite_count": len(citers)})

    # -- 3. Clause hygiene & possible swallowed clauses -----------------------
    duplicate_suffix_clauses = [c["id"] for c in clauses if "#" in c["id"]]
    short_clauses = [
        {"id": c["id"], "pdf_page": c["pdf_page_start"], "len": len(c["text"]), "text": c["text"]}
        for c in clauses if len(c["text"]) < 30
    ]
    long_clauses = [
        {"id": c["id"], "pdf_page": c["pdf_page_start"], "len": len(c["text"])}
        for c in clauses if len(c["text"]) > 3000
    ]
    # Detect sequential clause IDs swallowed inside another clause (e.g., 2.3.2.80 inside 2.3.2.79)
    swallowed_clauses = []
    for c in clauses:
        cid = c["id"].split("#")[0]
        parts = cid.split(".")
        if len(parts) == 4 and all(p.isdigit() for p in parts):
            nxt = ".".join(parts[:3] + [str(int(parts[3]) + 1)])
            if nxt not in clause_ids and re.search(rf"(?<!\d){re.escape(nxt)}\s+[A-Z]", c["text"]):
                swallowed_clauses.append({
                    "parent_clause": c["id"],
                    "swallowed_id": nxt,
                    "pdf_page": c["pdf_page_start"],
                })

    bilingual_clauses = sum(1 for c in clauses if (c["bilingual_terms"] or "").strip())
    distinct_catalog_codes = {r["code"] for r in codes if r["in_catalog"]}
    distinct_all_codes = {r["code"] for r in codes}

    # -- 4. Optional PDF cross-audit ------------------------------------------
    pdf_audit = {"available": False}
    if pdf_path and Path(pdf_path).is_file():
        pdf_audit = _cross_audit_pdf(
            Path(pdf_path),
            tables=tables,
            missing_tables=missing_tables,
            flagged_tids={t["table_id"] for t in empty_rows + single_row_tables},
            sample_n=sample_tables,
        )

    return {
        "layer": 1,
        "edition": meta.get("edition", ""),
        "revision": meta.get("revision", ""),
        "counts": {
            "clauses": len(clauses),
            "tables": len(tables),
            "diagrams": len(diagrams),
            "referenced_tables": len(ref_tables_map),
            "referenced_diagrams": len(ref_diags_map),
            "distinct_codes": len(distinct_all_codes),
            "catalog_codes": len(distinct_catalog_codes),
            "bilingual_tagged_clauses": bilingual_clauses,
            "bilingual_coverage_ratio": round(bilingual_clauses / len(clauses), 4) if clauses else 0.0,
        },
        "table_defects": {
            "empty_rows": empty_rows,
            "empty_headers": empty_headers,
            "ragged_rows": ragged_rows,
            "embedded_newlines": embedded_newlines,
            "single_row_tables": single_row_tables,
        },
        "referential_gaps": {
            "missing_tables_count": len(missing_tables),
            "missing_tables": missing_tables,
            "missing_diagrams_count": len(missing_diagrams),
            "missing_diagrams": missing_diagrams[:20],
            "missing_sections_count": len(missing_sections),
            "missing_sections": missing_sections[:25],
        },
        "clause_hygiene": {
            "duplicate_suffix_count": len(duplicate_suffix_clauses),
            "duplicate_suffix_ids": duplicate_suffix_clauses[:20],
            "short_clauses_count": len(short_clauses),
            "short_clauses": short_clauses[:15],
            "long_clauses_count": len(long_clauses),
            "long_clauses": long_clauses[:15],
            "swallowed_clauses_count": len(swallowed_clauses),
            "swallowed_clauses": swallowed_clauses[:25],
        },
        "pdf_cross_audit": pdf_audit,
    }


def _cross_audit_pdf(
    pdf_path: Path,
    tables: list[sqlite3.Row],
    missing_tables: list[dict],
    flagged_tids: set[str],
    sample_n: int = 15,
) -> dict:
    """Compare SQLite tables & missing table references against tmp/pdfs/TPDM_V3_2026.pdf."""
    try:
        import pymupdf
    except ImportError:
        return {"available": False, "reason": "pymupdf not installed"}

    doc = pymupdf.open(str(pdf_path))
    try:
        # 1. Diagnose missing referenced tables in PDF
        missing_diag = []
        page_texts: dict[int, str] = {}
        for pno in range(len(doc)):
            page_texts[pno + 1] = doc[pno].get_text("text")

        for item in missing_tables:
            tid = item["table_id"]
            # Look for a standalone heading line starting with Table X.Y.Z
            heading_re = re.compile(rf"(?im)^\s*{re.escape(tid)}\b.*$")
            found_pages = []
            for pno, txt in page_texts.items():
                if pno <= 3:
                    continue
                if heading_re.search(txt):
                    found_pages.append(pno)
            pymupdf_grids = {}
            for pno in found_pages[:3]:
                tabs = doc[pno - 1].find_tables().tables
                pymupdf_grids[str(pno)] = len(tabs)
            missing_diag.append({
                "table_id": tid,
                "heading_pages_in_pdf": found_pages[:5],
                "pymupdf_bordered_grids_on_page": pymupdf_grids,
                "likely_cause": (
                    "heading_not_in_pdf_text_or_cross_volume"
                    if not found_pages
                    else "borderless_or_unmatched_grid"
                    if all(v == 0 for v in pymupdf_grids.values())
                    else "title_matching_or_layout_miss"
                ),
            })

        # 2. Stratified sample of extracted tables + all flagged tables
        by_ch: dict[int, list[sqlite3.Row]] = defaultdict(list)
        for t in tables:
            by_ch[t["chapter"]].append(t)

        chosen: list[sqlite3.Row] = [t for t in tables if t["table_id"] in flagged_tids]
        chosen_ids = {t["table_id"] for t in chosen}
        chapters = sorted(by_ch)
        per_ch = max(1, sample_n // max(1, len(chapters)))
        for ch in chapters:
            pool = [t for t in by_ch[ch] if t["table_id"] not in chosen_ids]
            step = max(1, len(pool) // per_ch) if pool else 1
            for t in pool[::step][:per_ch]:
                if len(chosen_ids) >= len(flagged_tids) + sample_n:
                    break
                chosen.append(t)
                chosen_ids.add(t["table_id"])

        table_checks = []
        for t in chosen:
            pno = t["pdf_page"]
            page = doc[pno - 1]
            found_tabs = page.find_tables().tables
            sql_nums = set(NUMBER_TOKEN_RE.findall(t["plain_text"] or ""))
            # Extract numeric tokens from the largest matching grid on that page
            pdf_grid_nums: set[str] = set()
            if found_tabs:
                for tab in found_tabs:
                    extracted = tab.extract() or []
                    flat = " ".join(str(c or "") for row in extracted for c in row)
                    pdf_grid_nums.update(NUMBER_TOKEN_RE.findall(flat))
            # Check how many numbers in SQLite table match the page text at all
            page_nums = set(NUMBER_TOKEN_RE.findall(page_texts.get(pno, "")))
            unverified_in_page = sorted(sql_nums - page_nums)
            rows = json.loads(t["rows_json"] or "[]")
            table_checks.append({
                "table_id": t["table_id"],
                "pdf_page": pno,
                "flagged": t["table_id"] in flagged_tids,
                "sqlite_rows": len(rows),
                "pdf_grids_on_page": len(found_tabs),
                "sqlite_num_count": len(sql_nums),
                "unverified_nums_vs_page": unverified_in_page[:10],
            })

        return {
            "available": True,
            "pdf_pages": len(doc),
            "missing_table_diagnosis": missing_diag,
            "sampled_table_checks": table_checks,
        }
    finally:
        doc.close()
