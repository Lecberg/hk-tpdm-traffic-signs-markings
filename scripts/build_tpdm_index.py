r"""Build the read-only SQLite RAG index for Hong Kong TPDM Volume 3.

Parses ``tmp/pdfs/TPDM_V3_2026.pdf`` with PyMuPDF into structured clauses,
layout-preserved tables, diagram references, normalized TS/RM sign codes
(keeping statutory T.C. numbers separate), cross-references, and SQLite FTS5
full-text search indexes.

Usage:
    .\.venv\Scripts\python.exe scripts\build_tpdm_index.py
    .\.venv\Scripts\python.exe scripts\build_tpdm_index.py --pdf tmp\pdfs\TPDM_V3_2026.pdf --out data\tpdm.sqlite
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PDF = ROOT / "tmp" / "pdfs" / "TPDM_V3_2026.pdf"
DEFAULT_OUT = ROOT / "data" / "tpdm.sqlite"
DEFAULT_REPORT = ROOT / "data" / "tpdm-index-report.json"

EDITION = "TPDM Volume 3, August 2026"
SOURCE_URL = "https://www.td.gov.hk/filemanager/en/content_5055/V3_08_2026.pdf"

CHAPTER_RE = re.compile(r"^TPDM\s+Volume\s+3\s+Chapter\s+(\d+)\s*[–\-:]\s*(.+)$", re.I)
APPENDIX_RE = re.compile(r"^Appendix\s+([A-Z0-9]+)(?:\s*[–\-:]\s*(.*))?$", re.I)
TABLE_HDR_RE = re.compile(r"^Table\s+(\d+(?:\.\d+)+)\b(.*)$", re.I)
DIAGRAM_HDR_RE = re.compile(r"^DIAGRAM\s+(\d+(?:\.\d+)+)\s*[:\-–]?\s*(.*)$", re.I)
CLAUSE_START_RE = re.compile(r"^(\d+(?:\.\d+){1,4})\s+(.+)$", re.S)
EDITION_HDR_RE = re.compile(r"^August\s+2026\s+Edition$", re.I)
PAGE_NUM_RE = re.compile(r"^\d{1,3}$")

TS_EXPLICIT_RE = re.compile(r"\bT\.?\s*S\.?\s*(\d{2,4}[A-Z]?)\b")
RM_EXPLICIT_RE = re.compile(r"\bR\.?\s*M\.?\s*(\d{3,4}[A-Z]?)\b")
TC_EXPLICIT_RE = re.compile(r"\bT\.?\s*C\.?\s*(\d{2,4}[A-Z]?)\b")
TS_PROSE_RE = re.compile(
    r"\b(?:traffic\s+signs?|supplementary\s+plates?|sign\s+no\.?)\s+(\d{3,4}[A-Z]?)"
    r"(?:\s*(?:,|and|or|/)\s*(\d{3,4}[A-Z]?))?",
    re.I,
)
RM_PROSE_RE = re.compile(
    r"\b(?:road\s+markings?|marking\s+no\.?)\s+(\d{4}[A-Z]?)"
    r"(?:\s*(?:,|and|or|/)\s*(\d{4}[A-Z]?))?",
    re.I,
)
SIGN_CAPTION_RE = re.compile(
    r"^(?:(?:T\.?\s*S\.?|R\.?\s*M\.?|T\.?\s*C\.?)\s*\d{2,4}[A-Z]?|\(\s*T\.?\s*C\.?\s*\d{2,4}[A-Z]?\s*\)|"
    r"[\s,/&()]+)+$"
)

REF_TABLE_RE = re.compile(r"\bTables?\s+(\d+(?:\.\d+)+)(?:\s*(?:,|and|&)\s*(\d+(?:\.\d+)+))?", re.I)
REF_DIAGRAM_RE = re.compile(r"\bDiagrams?\s+(\d+(?:\.\d+)+)(?:\s*(?:,|and|&)\s*(\d+(?:\.\d+)+))?", re.I)
REF_SECTION_RE = re.compile(
    r"\b(?:paragraphs?|sections?|clauses?)\s+(\d+(?:\.\d+)+)(?:\s*(?:,|and|to)\s*(\d+(?:\.\d+)+))?", re.I
)
REF_CHAPTER_RE = re.compile(r"\bChapter\s+([1-7])\b", re.I)


def clean_inline(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip()


def clean_multiline(text: str) -> str:
    lines = [clean_inline(line) for line in (text or "").splitlines()]
    return "\n".join(line for line in lines if line)


def normalize_code(prefix: str, number: str) -> str:
    return f"{prefix}_{number.upper()}"


def extract_codes(text: str, catalog_codes: set[str]) -> tuple[list[str], list[str]]:
    """Return sorted (ts_rm_codes, tc_codes) extracted from prose or captions."""
    found: set[str] = set()
    tc: set[str] = set()

    for m in TS_EXPLICIT_RE.finditer(text):
        found.add(normalize_code("TS", m.group(1)))
    for m in RM_EXPLICIT_RE.finditer(text):
        found.add(normalize_code("RM", m.group(1)))
    for m in TC_EXPLICIT_RE.finditer(text):
        tc.add(normalize_code("TC", m.group(1)))

    for m in TS_PROSE_RE.finditer(text):
        for grp in (m.group(1), m.group(2)):
            if not grp:
                continue
            code = normalize_code("TS", grp)
            if code in catalog_codes or len(grp) >= 3:
                found.add(code)

    for m in RM_PROSE_RE.finditer(text):
        for grp in (m.group(1), m.group(2)):
            if not grp:
                continue
            code = normalize_code("RM", grp)
            if code in catalog_codes or len(grp) == 4:
                found.add(code)

    return sorted(found), sorted(tc)


def extract_references(text: str, own_id: str = "") -> list[tuple[str, str]]:
    """Extract (ref_kind, ref_target) tuples from clause prose."""
    refs: set[tuple[str, str]] = set()
    for m in REF_TABLE_RE.finditer(text):
        for grp in (m.group(1), m.group(2)):
            if grp:
                refs.add(("table", f"Table {grp}"))
    for m in REF_DIAGRAM_RE.finditer(text):
        for grp in (m.group(1), m.group(2)):
            if grp:
                refs.add(("diagram", f"Diagram {grp}"))
    for m in REF_SECTION_RE.finditer(text):
        for grp in (m.group(1), m.group(2)):
            if grp and grp != own_id:
                refs.add(("section", grp))
    for m in REF_CHAPTER_RE.finditer(text):
        refs.add(("chapter", f"Chapter {m.group(1)}"))
    return sorted(refs)


def _cell_lines(cell: str | None) -> list[str]:
    if not cell:
        return []
    return [clean_inline(line) for line in str(cell).splitlines() if clean_inline(line)]


def normalize_table_rows(raw_rows: list[list[str | None]]) -> tuple[list[str], list[list[str]], list[str]]:
    """Clean extracted PDF table rows and expand stacked-line value cells.

    Example: in TPDM Table 2.3.2.1, PyMuPDF groups 5 speed/visibility pairs into
    one row with newline-separated values alongside a single spanning Remarks cell.
    This expands those into 5 crisp rows while preserving the shared remarks intact.
    """
    cleaned_raw = [[(c or "").strip() for c in row] for row in raw_rows if any((c or "").strip() for c in row)]
    if not cleaned_raw:
        return [], [], []

    # Drop completely empty leading/trailing columns
    num_cols = max(len(r) for r in cleaned_raw)
    padded = [r + [""] * (num_cols - len(r)) for r in cleaned_raw]
    keep_cols = [c for c in range(num_cols) if any(r[c] for r in padded)]
    padded = [[r[c] for c in keep_cols] for r in padded]
    if not padded:
        return [], [], []

    headers = [clean_inline(c) for c in padded[0]]
    body = padded[1:]
    remarks_idx = [i for i, h in enumerate(headers) if "remark" in h.lower() or "note" in h.lower()]

    expanded_rows: list[list[str]] = []
    shared_remarks: list[str] = []

    for row in body:
        col_lines = [_cell_lines(cell) for cell in row]
        # Check if multiple non-remarks columns contain stacked short rows of identical height N >= 2
        candidate_counts = [
            len(lines)
            for idx, lines in enumerate(col_lines)
            if idx not in remarks_idx and len(lines) >= 2 and all(len(x) <= 45 for x in lines)
        ]
        expand_n = 0
        if len(candidate_counts) >= 2 and len(set(candidate_counts)) == 1:
            expand_n = candidate_counts[0]

        if expand_n >= 2:
            # Pull spanning remarks cells into shared_remarks instead of repeating them N times
            for idx in remarks_idx:
                rem = clean_inline(row[idx])
                if rem and rem not in shared_remarks:
                    shared_remarks.append(rem)
            non_rem_indices = [i for i in range(len(headers)) if i not in remarks_idx]
            for r_i in range(expand_n):
                out_row = []
                for idx in range(len(headers)):
                    if idx in remarks_idx:
                        out_row.append("")
                    elif len(col_lines[idx]) == expand_n:
                        out_row.append(col_lines[idx][r_i])
                    elif len(col_lines[idx]) == 1:
                        out_row.append(col_lines[idx][0])
                    else:
                        out_row.append(clean_inline(row[idx]) if r_i == 0 else "")
                if any(out_row[i] for i in non_rem_indices):
                    expanded_rows.append(out_row)
        else:
            expanded_rows.append([clean_inline(c) for c in row])

    # If a remarks column is now empty in every expanded row because it moved to shared_remarks, drop it
    if shared_remarks and remarks_idx:
        drop = {i for i in remarks_idx if all(not r[i] for r in expanded_rows)}
        if drop:
            headers = [h for i, h in enumerate(headers) if i not in drop]
            expanded_rows = [[c for i, c in enumerate(r) if i not in drop] for r in expanded_rows]

    # Guard against 1-row-only or pictogram-only PDF grids (e.g. Table 3.5.5.2 Wingdings arrows)
    if not expanded_rows and headers:
        has_pua = any(re.search(r"[\uf000-\uf8ff]", h) for h in headers)
        if has_pua:
            headers = ["Arrow Layout"]
            expanded_rows = [["Graphical arrow staggering symbols — refer to official TPDM Volume 3 PDF"]]
        else:
            expanded_rows = [headers]
            headers = [f"Column {i + 1}" for i in range(len(headers))]

    return headers, expanded_rows, shared_remarks


def table_plain_text(table_id: str, title: str, headers: list[str], rows: list[list[str]], remarks: str) -> str:
    parts = [f"{table_id}: {title}".strip(": ")]
    if headers:
        parts.append(" | ".join(headers))
    for row in rows:
        if headers and len(row) == len(headers):
            pairs = [f"{h}: {v}" for h, v in zip(headers, row) if v]
            if pairs:
                parts.append("; ".join(pairs))
        else:
            line = " | ".join(v for v in row if v)
            if line:
                parts.append(line)
    if remarks:
        parts.append("Remarks: " + remarks)
    return "\n".join(parts)


def _overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    iy = max(0.0, min(ay1, by1) - max(ay0, by0))
    area_a = max(1.0, (ax1 - ax0) * (ay1 - ay0))
    return (ix * iy) / area_a > 0.35


def _is_heading_clause(clause_id: str, rest: str) -> bool:
    """Distinguish a section/subsection title (e.g. '2.3.2 Regulatory Signs') from a body clause."""
    depth = clause_id.count(".") + 1
    if depth >= 4:
        return False
    # 2-part or 3-part numbering: title if short and doesn't look like a prose sentence
    cleaned = clean_inline(rest)
    if len(cleaned) <= 110 and not cleaned.endswith(".") and "\n" not in rest.strip():
        return True
    if depth == 2 and len(cleaned) <= 140 and "." not in cleaned[:-1]:
        return True
    return False


SPLIT_CLAUSE_LINE_RE = re.compile(r"^(\d+(?:\.\d+){2,4})(?:\s+(.*))?$")
SPLIT_TABLE_LINE_RE = re.compile(r"^Table\s+(\d+(?:\.\d+)+)\b(.*)$", re.I)


def _split_merged_blocks(
    blocks: list[tuple[float, float, float, float, str]],
    chapter: int,
) -> list[tuple[float, float, float, float, str]]:
    """Split PyMuPDF text blocks where a table bottom row got merged with a new clause or Table title."""
    out: list[tuple[float, float, float, float, str]] = []
    for x0, y0, x1, y1, raw in blocks:
        lines = raw.splitlines()
        if len(lines) <= 1:
            out.append((x0, y0, x1, y1, raw))
            continue
        split_starts = [0]
        for li in range(1, len(lines)):
            s = clean_inline(lines[li])
            if not s:
                continue
            m_tab = SPLIT_TABLE_LINE_RE.match(s)
            if m_tab and not s.endswith("."):
                rest = clean_inline(m_tab.group(2))
                if not re.match(r"^(?:gives|shows|lists|sets|summarises|summarizes|provides|is|are|indicates)\b", rest, re.I):
                    split_starts.append(li)
                    continue
            if chapter > 0:
                m_cl = SPLIT_CLAUSE_LINE_RE.match(s)
                if m_cl and m_cl.group(1).split(".")[0] == str(chapter):
                    # Avoid splitting inline numeric references unless line starts cleanly with clause ID
                    # and either stands alone on the line or starts a sentence/heading
                    tail = (m_cl.group(2) or "").strip()
                    if not tail or tail[0].isupper() or tail[0] in '“"(':
                        split_starts.append(li)
        if len(split_starts) == 1:
            out.append((x0, y0, x1, y1, raw))
            continue
        n = len(lines)
        span_y = max(1.0, y1 - y0)
        for idx, start_li in enumerate(split_starts):
            end_li = split_starts[idx + 1] if idx + 1 < len(split_starts) else n
            chunk = "\n".join(lines[start_li:end_li]).strip()
            if not chunk:
                continue
            sub_y0 = y0 + span_y * (start_li / n)
            sub_y1 = y0 + span_y * (end_li / n)
            out.append((x0, sub_y0, x1, sub_y1, chunk))
    return out


def extract_pdf(pdf_path: Path, catalog_codes: set[str], sign_metadata: dict[str, dict]) -> dict:
    """Parse TPDM Volume 3 PDF into clauses, tables, diagrams, and links."""
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    chapter = 0
    chapter_title = "General Note & Contents"
    subsection = "0"
    subsection_title = "General Note"
    active_topic_code: str | None = None

    clauses: list[dict] = []
    clause_by_id: dict[str, dict] = {}
    tables_by_id: dict[str, dict] = {}
    diagrams_by_id: dict[str, dict] = {}
    warnings: list[str] = []
    last_table_id: str | None = None
    pending_table_header: tuple[str, str, int, int, str] | None = None
    in_toc = True

    def finish_clause_text(item: dict) -> None:
        item["text"] = clean_multiline(item["text"])

    for page_idx, page in enumerate(doc):
        pdf_page = page_idx + 1
        raw_blocks = page.get_text("blocks")
        # Sort top-to-bottom, left-to-right (small y tolerance)
        text_blocks = [
            (b[0], b[1], b[2], b[3], b[4])
            for b in raw_blocks
            if len(b) >= 5 and isinstance(b[4], str) and b[4].strip()
        ]
        text_blocks.sort(key=lambda b: (round(b[1] / 6), b[0]))

        # Skip repeated top header and standalone page numbers
        filtered: list[tuple[float, float, float, float, str]] = []
        for x0, y0, x1, y1, raw in text_blocks:
            line = clean_inline(raw)
            if y1 < 45 and EDITION_HDR_RE.match(line):
                continue
            if y0 > page.rect.height - 45 and PAGE_NUM_RE.match(line):
                continue
            filtered.append((x0, y0, x1, y1, raw))

        # Check chapter header first so table/diagram tags get the right chapter
        for _, _, _, _, raw in filtered:
            first_line = clean_inline(raw)
            m_chap = CHAPTER_RE.match(first_line)
            if m_chap:
                in_toc = False
                chapter = int(m_chap.group(1))
                chapter_title = clean_inline(m_chap.group(2))
                subsection = str(chapter)
                subsection_title = chapter_title
                active_topic_code = None
                pending_table_header = None
                break

        # Skip TOC pages (pages 1–3) so TOC listings aren't treated as clauses
        if in_toc and pdf_page <= 3:
            continue

        # Split merged blocks where PyMuPDF glued a table bottom line with a new clause or Table heading
        filtered = _split_merged_blocks(filtered, chapter)

        # Identify Table title blocks on this page (and detect possible multi-page continuations)
        table_title_blocks: list[tuple[int, str, str, float, float]] = []
        for bi, (x0, y0, x1, y1, raw) in enumerate(filtered):
            line = clean_inline(raw)
            m_tab = TABLE_HDR_RE.match(line)
            if m_tab and not line.endswith("."):
                # Avoid narrative sentences starting with "Table 2.3.2.1 gives ..."
                rest = clean_inline(m_tab.group(2))
                if re.match(r"^(?:gives|shows|lists|sets|summarises|summarizes|provides|is|are|indicates)\b", rest, re.I):
                    continue
                table_title_blocks.append((bi, f"Table {m_tab.group(1)}", rest, y0, y1))

        has_cont = any("cont" in clean_inline(b[4]).lower() and b[1] < 120 for b in filtered)
        excluded_bboxes: list[tuple[float, float, float, float]] = []
        excluded_block_indices: set[int] = set()

        if table_title_blocks or (has_cont and last_table_id) or pending_table_header:
            found_tabs = page.find_tables().tables
            used_tabs: set[int] = set()

            # Pair a table heading carried over from the bottom of the previous page (e.g. Table 2.3.3.2 p.66->67)
            if pending_table_header and found_tabs:
                p_tid, p_title, _p_page, p_chap, p_sub = pending_table_header
                first_title_y = table_title_blocks[0][3] if table_title_blocks else page.rect.height + 10
                if found_tabs[0].bbox[1] < min(180, first_title_y):
                    used_tabs.add(0)
                    tab = found_tabs[0]
                    tbbox = tuple(tab.bbox)
                    excluded_bboxes.append(tbbox)
                    headers, rows, shared_remarks = normalize_table_rows(tab.extract())
                    footnotes = []
                    for bj, (bx0, by0, bx1, by1, braw) in enumerate(filtered):
                        if bj in excluded_block_indices:
                            continue
                        if tbbox[3] - 2 <= by0 <= min(tbbox[3] + 75, first_title_y):
                            btxt = clean_inline(braw)
                            if re.match(r"^(?:\*|Notes?:)", btxt, re.I) and not CLAUSE_START_RE.match(btxt):
                                footnotes.append(btxt)
                                excluded_block_indices.add(bj)
                    all_remarks = clean_inline(" ".join(shared_remarks + footnotes))
                    tables_by_id[p_tid] = {
                        "table_id": p_tid,
                        "chapter": p_chap,
                        "subsection": p_sub,
                        "title": p_title,
                        "pdf_page": pdf_page,
                        "headers": headers,
                        "rows": rows,
                        "remarks": all_remarks,
                        "plain_text": table_plain_text(p_tid, p_title, headers, rows, all_remarks),
                    }
                    last_table_id = p_tid
            pending_table_header = None

            for ti_pos, (bi, tid, title_rest, ty0, ty1) in enumerate(table_title_blocks):
                next_title_y = (
                    table_title_blocks[ti_pos + 1][3]
                    if ti_pos + 1 < len(table_title_blocks)
                    else page.rect.height + 10
                )
                # Find the first extracted table directly below this title block
                matched_tab_idx = None
                for k, tab in enumerate(found_tabs):
                    if k in used_tabs:
                        continue
                    if tab.bbox[1] >= ty0 - 4 and tab.bbox[1] < next_title_y:
                        matched_tab_idx = k
                        break

                if matched_tab_idx is None:
                    # Case A: Table heading sits near the bottom of the page; grid starts on the next page
                    if ty0 > page.rect.height - 140 and ti_pos == len(table_title_blocks) - 1:
                        pending_table_header = (tid, title_rest, pdf_page, chapter, subsection)
                        excluded_block_indices.add(bi)
                        continue
                    # Case B: Borderless list table (e.g. Table 7.3.2.5 / 7.3.2.7 layer hierarchy lists)
                    list_lines: list[str] = []
                    list_indices: list[int] = []
                    for bj, (bx0, by0, bx1, by1, braw) in enumerate(filtered):
                        if bj <= bi or bj in excluded_block_indices:
                            continue
                        if by0 >= next_title_y:
                            break
                        btxt = clean_inline(braw)
                        if not btxt:
                            continue
                        if (
                            CLAUSE_START_RE.match(braw.strip())
                            or DIAGRAM_HDR_RE.match(btxt)
                            or TABLE_HDR_RE.match(btxt)
                            or CHAPTER_RE.match(btxt)
                        ):
                            break
                        list_indices.append(bj)
                        for ln in braw.splitlines():
                            cln = clean_inline(ln)
                            if cln:
                                list_lines.append(cln)
                    if list_lines and tid not in tables_by_id:
                        excluded_block_indices.add(bi)
                        excluded_block_indices.update(list_indices)
                        headers = ["Item"]
                        rows = [[ln] for ln in list_lines]
                        tables_by_id[tid] = {
                            "table_id": tid,
                            "chapter": chapter,
                            "subsection": subsection,
                            "title": title_rest,
                            "pdf_page": pdf_page,
                            "headers": headers,
                            "rows": rows,
                            "remarks": "",
                            "plain_text": table_plain_text(tid, title_rest, headers, rows, ""),
                        }
                        last_table_id = tid
                    continue

                used_tabs.add(matched_tab_idx)
                tab = found_tabs[matched_tab_idx]
                tbbox = tuple(tab.bbox)
                excluded_bboxes.append(tbbox)
                excluded_block_indices.add(bi)

                # Gather multi-block table title lines between ty1 and tbbox[1]
                title_parts = [title_rest] if title_rest else []
                for bj, (bx0, by0, bx1, by1, braw) in enumerate(filtered):
                    if bj <= bi or bj in excluded_block_indices:
                        continue
                    if by0 >= ty0 and by1 <= tbbox[1] + 2:
                        btxt = clean_inline(braw)
                        if not CLAUSE_START_RE.match(btxt):
                            title_parts.append(btxt)
                            excluded_block_indices.add(bj)
                full_title = clean_inline(" ".join(title_parts))
                is_continuation = bool(re.search(r"\bcont(?:'d|inued)?\b", full_title, re.I))
                full_title = re.sub(r"\(\s*cont(?:'d|inued)?\.?\s*\)", "", full_title, flags=re.I).strip()

                headers, rows, shared_remarks = normalize_table_rows(tab.extract())

                # Gather short footnotes right below the table (* or Note:)
                footnotes: list[str] = []
                for bj, (bx0, by0, bx1, by1, braw) in enumerate(filtered):
                    if bj in excluded_block_indices:
                        continue
                    if tbbox[3] - 2 <= by0 <= min(tbbox[3] + 75, next_title_y):
                        btxt = clean_inline(braw)
                        if re.match(r"^(?:\*|Notes?:)", btxt, re.I) and not CLAUSE_START_RE.match(btxt):
                            footnotes.append(btxt)
                            excluded_block_indices.add(bj)

                all_remarks = clean_inline(" ".join(shared_remarks + footnotes))

                if tid in tables_by_id and (is_continuation or rows):
                    existing = tables_by_id[tid]
                    # Append continuation rows (skip duplicate header row if repeated)
                    if headers and headers == existing["headers"]:
                        existing["rows"].extend(rows)
                    elif rows:
                        existing["rows"].extend(rows)
                    if all_remarks and all_remarks not in existing["remarks"]:
                        existing["remarks"] = clean_inline(existing["remarks"] + " " + all_remarks)
                    existing["plain_text"] = table_plain_text(
                        tid, existing["title"], existing["headers"], existing["rows"], existing["remarks"]
                    )
                else:
                    tables_by_id[tid] = {
                        "table_id": tid,
                        "chapter": chapter,
                        "subsection": subsection,
                        "title": full_title,
                        "pdf_page": pdf_page,
                        "headers": headers,
                        "rows": rows,
                        "remarks": all_remarks,
                        "plain_text": table_plain_text(tid, full_title, headers, rows, all_remarks),
                    }
                last_table_id = tid

            # Handle unlabelled continuation table right at top of page
            if not table_title_blocks and has_cont and last_table_id and found_tabs:
                tab = found_tabs[0]
                if tab.bbox[1] < 160 and last_table_id in tables_by_id:
                    excluded_bboxes.append(tuple(tab.bbox))
                    headers, rows, shared_remarks = normalize_table_rows(tab.extract())
                    existing = tables_by_id[last_table_id]
                    if rows:
                        existing["rows"].extend(rows)
                    if shared_remarks:
                        rem = clean_inline(" ".join(shared_remarks))
                        if rem not in existing["remarks"]:
                            existing["remarks"] = clean_inline(existing["remarks"] + " " + rem)
                    existing["plain_text"] = table_plain_text(
                        last_table_id, existing["title"], existing["headers"], existing["rows"], existing["remarks"]
                    )
        else:
            last_table_id = None

        # Process remaining prose blocks into clauses, headings, sign captions, and diagrams
        for bi, (x0, y0, x1, y1, raw) in enumerate(filtered):
            if bi in excluded_block_indices:
                continue
            bbox = (x0, y0, x1, y1)
            if any(_overlap(bbox, tb) for tb in excluded_bboxes):
                continue

            text_clean = clean_inline(raw)
            if not text_clean:
                continue

            if CHAPTER_RE.match(text_clean):
                continue

            # Appendix heading
            m_app = APPENDIX_RE.match(text_clean)
            if m_app and len(text_clean) <= 120:
                app_id = m_app.group(1)
                app_title = clean_inline(m_app.group(2) or f"Appendix {app_id}")
                subsection = f"{chapter}.app{app_id}"
                subsection_title = f"Appendix {app_id}: {app_title}" if app_title != f"Appendix {app_id}" else app_title
                active_topic_code = None
                continue

            # Diagram caption
            m_diag = DIAGRAM_HDR_RE.match(text_clean)
            if m_diag and len(text_clean) <= 220:
                did = f"Diagram {m_diag.group(1)}"
                dtitle = clean_inline(m_diag.group(2))
                if did not in diagrams_by_id:
                    diagrams_by_id[did] = {
                        "diagram_id": did,
                        "chapter": chapter,
                        "subsection": subsection,
                        "title": dtitle,
                        "pdf_page": pdf_page,
                    }
                continue

            # Standalone sign/marking figure caption (e.g. "T.S. 101 \n (T.C. 101)")
            if SIGN_CAPTION_RE.match(text_clean) and len(text_clean) <= 80:
                cap_codes, cap_tc = extract_codes(text_clean, catalog_codes)
                if cap_codes:
                    active_topic_code = cap_codes[0]
                    if clauses and clauses[-1]["chapter"] == chapter and clauses[-1]["subsection"] == subsection:
                        clauses[-1]["extra_codes"].update(cap_codes)
                        clauses[-1]["extra_tc"].update(cap_tc)
                        if not clauses[-1]["topic_code"]:
                            clauses[-1]["topic_code"] = active_topic_code
                continue

            # Numbered heading or clause
            m_cl = CLAUSE_START_RE.match(raw.strip())
            if m_cl:
                cid = m_cl.group(1)
                crest = m_cl.group(2).strip()
                # Sanity check: clause number should match current chapter
                if chapter > 0 and cid.split(".")[0] == str(chapter):
                    if _is_heading_clause(cid, crest):
                        subsection = cid
                        subsection_title = clean_inline(crest)
                        active_topic_code = None
                        continue

                    # Start a new clause (handle rare duplicate IDs cleanly)
                    unique_id = cid
                    if unique_id in clause_by_id:
                        suffix = 2
                        while f"{cid}#{suffix}" in clause_by_id:
                            suffix += 1
                        unique_id = f"{cid}#{suffix}"

                    # Update governing topic_code if this clause introduces a specific TS/RM code
                    inline_codes, _ = extract_codes(crest, catalog_codes)
                    if inline_codes and re.match(
                        r"^(?:The\s+)?(?:traffic\s+sign|road\s+marking|supplementary\s+plate|T\.?S\.?|R\.?M\.?)\b",
                        clean_inline(crest),
                        re.I,
                    ):
                        active_topic_code = inline_codes[0]

                    clause = {
                        "id": unique_id,
                        "seq": len(clauses) + 1,
                        "chapter": chapter,
                        "chapter_title": chapter_title,
                        "subsection": subsection if subsection.startswith(f"{chapter}.") else ".".join(cid.split(".")[:3]),
                        "subsection_title": subsection_title,
                        "topic_code": active_topic_code,
                        "pdf_page_start": pdf_page,
                        "pdf_page_end": pdf_page,
                        "text": f"{cid} {clean_inline(crest)}",
                        "extra_codes": set(),
                        "extra_tc": set(),
                    }
                    clauses.append(clause)
                    clause_by_id[unique_id] = clause
                    continue

            # Continuation line/sub-bullet belonging to the current clause
            if clauses and clauses[-1]["chapter"] == chapter:
                clauses[-1]["text"] += "\n" + text_clean
                clauses[-1]["pdf_page_end"] = pdf_page

    # Finalize clauses: extract normalized codes, T.C. numbers, refs, and bilingual terms
    for clause in clauses:
        finish_clause_text(clause)
        codes, tc_codes = extract_codes(clause["text"], catalog_codes)
        all_codes = sorted(set(codes) | clause.pop("extra_codes"))
        all_tc = sorted(set(tc_codes) | clause.pop("extra_tc"))
        if clause["topic_code"] and clause["topic_code"] not in all_codes:
            # Keep topic_code searchable on continuation clauses (e.g. 2.3.2.7–2.3.2.17 under TS_101)
            all_codes = sorted(set(all_codes) | {clause["topic_code"]})

        bilingual: list[str] = []
        for code in all_codes:
            meta = sign_metadata.get(code)
            if meta and meta.get("review_status") == "verified":
                for val in (meta.get("name_en"), meta.get("name_zh_hant"),
                            *meta.get("aliases_en", []), *meta.get("aliases_zh_hant", [])):
                    if val and val not in bilingual:
                        bilingual.append(val)

        clause["codes"] = [(c, 1 if c in catalog_codes else 0) for c in all_codes]
        clause["tc_codes"] = all_tc
        clause["refs"] = extract_references(clause["text"], own_id=clause["id"])
        clause["bilingual_terms"] = " | ".join(bilingual)

    return {
        "clauses": clauses,
        "tables": list(tables_by_id.values()),
        "diagrams": list(diagrams_by_id.values()),
        "warnings": warnings,
        "page_count": len(doc),
    }


SCHEMA_SQL = """
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE clauses (
    id TEXT PRIMARY KEY,
    seq INTEGER NOT NULL UNIQUE,
    chapter INTEGER NOT NULL,
    chapter_title TEXT NOT NULL,
    subsection TEXT NOT NULL,
    subsection_title TEXT NOT NULL,
    topic_code TEXT,
    pdf_page_start INTEGER NOT NULL,
    pdf_page_end INTEGER NOT NULL,
    text TEXT NOT NULL,
    tc_codes_json TEXT NOT NULL,
    bilingual_terms TEXT NOT NULL
);

CREATE TABLE tables (
    table_id TEXT PRIMARY KEY,
    chapter INTEGER NOT NULL,
    subsection TEXT NOT NULL,
    title TEXT NOT NULL,
    pdf_page INTEGER NOT NULL,
    headers_json TEXT NOT NULL,
    rows_json TEXT NOT NULL,
    remarks TEXT NOT NULL,
    plain_text TEXT NOT NULL
);

CREATE TABLE diagrams (
    diagram_id TEXT PRIMARY KEY,
    chapter INTEGER NOT NULL,
    subsection TEXT NOT NULL,
    title TEXT NOT NULL,
    pdf_page INTEGER NOT NULL
);

CREATE TABLE clause_codes (
    clause_id TEXT NOT NULL,
    code TEXT NOT NULL,
    in_catalog INTEGER NOT NULL,
    PRIMARY KEY (clause_id, code)
);

CREATE TABLE clause_refs (
    clause_id TEXT NOT NULL,
    ref_kind TEXT NOT NULL,
    ref_target TEXT NOT NULL,
    PRIMARY KEY (clause_id, ref_kind, ref_target)
);

CREATE INDEX idx_clauses_chapter ON clauses(chapter);
CREATE INDEX idx_clauses_subsection ON clauses(subsection);
CREATE INDEX idx_clauses_topic ON clauses(topic_code);
CREATE INDEX idx_clause_codes_code ON clause_codes(code);
CREATE INDEX idx_clause_refs_target ON clause_refs(ref_kind, ref_target);

CREATE VIRTUAL TABLE clauses_fts USING fts5(
    clause_id UNINDEXED,
    title,
    text,
    codes,
    bilingual_terms,
    tokenize = 'porter unicode61'
);

CREATE VIRTUAL TABLE tables_fts USING fts5(
    table_id UNINDEXED,
    title,
    plain_text,
    tokenize = 'porter unicode61'
);
"""


def write_sqlite(extracted: dict, out_path: Path, pdf_sha256: str, catalog_codes: set[str] | None = None) -> str:
    """Write extracted TPDM records into a compact, read-only-ready SQLite file."""
    catalog_codes = catalog_codes or set()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".sqlite.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    con = sqlite3.connect(str(tmp_path))
    try:
        con.executescript(SCHEMA_SQL)
        revision = hashlib.sha256(
            f"{pdf_sha256}:{len(extracted['clauses'])}:{len(extracted['tables'])}:{len(extracted['diagrams'])}".encode()
        ).hexdigest()[:12]

        meta_rows = [
            ("edition", EDITION),
            ("source_url", SOURCE_URL),
            ("pdf_sha256", pdf_sha256),
            ("page_count", str(extracted["page_count"])),
            ("built_at", datetime.now(timezone.utc).isoformat()),
            ("revision", revision),
        ]
        con.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", meta_rows)

        for cl in extracted["clauses"]:
            con.execute(
                """INSERT INTO clauses(id, seq, chapter, chapter_title, subsection, subsection_title,
                   topic_code, pdf_page_start, pdf_page_end, text, tc_codes_json, bilingual_terms)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    cl["id"], cl["seq"], cl["chapter"], cl["chapter_title"],
                    cl["subsection"], cl["subsection_title"], cl["topic_code"],
                    cl["pdf_page_start"], cl["pdf_page_end"], cl["text"],
                    json.dumps(cl["tc_codes"], ensure_ascii=False),
                    cl["bilingual_terms"],
                ),
            )
            for code, in_cat in cl["codes"]:
                con.execute(
                    "INSERT OR IGNORE INTO clause_codes(clause_id, code, in_catalog) VALUES (?, ?, ?)",
                    (cl["id"], code, in_cat),
                )
            for kind, target in cl["refs"]:
                con.execute(
                    "INSERT OR IGNORE INTO clause_refs(clause_id, ref_kind, ref_target) VALUES (?, ?, ?)",
                    (cl["id"], kind, target),
                )
            codes_str = " ".join(
                f"{c} {c.replace('_', ' ')} {c.replace('_', '')}" for c, _ in cl["codes"]
            )
            con.execute(
                "INSERT INTO clauses_fts(clause_id, title, text, codes, bilingual_terms) VALUES (?, ?, ?, ?, ?)",
                (
                    cl["id"],
                    f"{cl['chapter_title']} {cl['subsection_title']}",
                    cl["text"],
                    codes_str,
                    cl["bilingual_terms"],
                ),
            )

        for tab in extracted["tables"]:
            tab_codes, _ = extract_codes(tab["plain_text"], catalog_codes)
            tab_codes_str = " ".join(f"{c} {c.replace('_', ' ')} {c.replace('_', '')}" for c in tab_codes)
            con.execute(
                """INSERT INTO tables(table_id, chapter, subsection, title, pdf_page,
                   headers_json, rows_json, remarks, plain_text)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    tab["table_id"], tab["chapter"], tab["subsection"], tab["title"], tab["pdf_page"],
                    json.dumps(tab["headers"], ensure_ascii=False),
                    json.dumps(tab["rows"], ensure_ascii=False),
                    tab["remarks"], tab["plain_text"],
                ),
            )
            con.execute(
                "INSERT INTO tables_fts(table_id, title, plain_text) VALUES (?, ?, ?)",
                (tab["table_id"], f"{tab['table_id']} {tab['title']}", f"{tab['plain_text']}\n{tab_codes_str}".strip()),
            )

        for diag in extracted["diagrams"]:
            con.execute(
                "INSERT INTO diagrams(diagram_id, chapter, subsection, title, pdf_page) VALUES (?, ?, ?, ?, ?)",
                (diag["diagram_id"], diag["chapter"], diag["subsection"], diag["title"], diag["pdf_page"]),
            )

        con.commit()
        con.execute("ANALYZE")
        con.execute("VACUUM")
    finally:
        con.close()

    tmp_path.replace(out_path)
    return revision


def build_report(extracted: dict, out_path: Path, revision: str) -> dict:
    by_chapter = Counter(cl["chapter"] for cl in extracted["clauses"])
    tables_by_id = {t["table_id"]: t for t in extracted["tables"]}
    clauses_by_id = {c["id"]: c for c in extracted["clauses"]}

    t2321 = tables_by_id.get("Table 2.3.2.1")
    c23220 = clauses_by_id.get("2.3.2.20")
    spot_checks = {
        "all_7_chapters_present": all(by_chapter.get(ch, 0) > 0 for ch in range(1, 8)),
        "stop_clause_2_3_2_6_present": "2.3.2.6" in clauses_by_id,
        "table_2_3_2_1_present": t2321 is not None,
        "table_2_3_2_1_row_count": len(t2321["rows"]) if t2321 else 0,
        "table_2_3_2_1_has_50_30": bool(t2321 and any("50" in r and "30" in r for r in t2321["rows"])),
        "table_2_3_2_1_has_remarks": bool(t2321 and "3m back" in t2321["remarks"]),
        "give_way_2_3_2_20_links_rm": sorted(c for c, _ in (c23220["codes"] if c23220 else [])),
    }

    all_catalog_links = {c for cl in extracted["clauses"] for c, inc in cl["codes"] if inc}
    return {
        "edition": EDITION,
        "revision": revision,
        "sqlite_bytes": out_path.stat().st_size,
        "page_count": extracted["page_count"],
        "clauses": len(extracted["clauses"]),
        "tables": len(extracted["tables"]),
        "diagrams": len(extracted["diagrams"]),
        "linked_catalog_codes": len(all_catalog_links),
        "clauses_by_chapter": {str(k): v for k, v in sorted(by_chapter.items())},
        "spot_checks": spot_checks,
        "warnings": extracted["warnings"][:50],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--site", type=Path, default=ROOT / "site")
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    args = parser.parse_args()

    if not args.pdf.is_file():
        raise SystemExit(f"Source PDF not found: {args.pdf}")

    index_entries = json.loads((args.site / "index.json").read_text(encoding="utf-8"))
    catalog_codes = {entry["code"] for entry in index_entries}
    metadata_rows = json.loads((args.data / "sign-metadata.json").read_text(encoding="utf-8"))
    sign_metadata = {row["code"]: row for row in metadata_rows}

    pdf_sha256 = hashlib.sha256(args.pdf.read_bytes()).hexdigest()
    extracted = extract_pdf(args.pdf, catalog_codes, sign_metadata)
    revision = write_sqlite(extracted, args.out, pdf_sha256, catalog_codes)
    report = build_report(extracted, args.out, revision)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2))
    failed = [k for k, v in report["spot_checks"].items() if v is False]
    if failed:
        raise SystemExit(f"Spot checks failed: {failed}")


if __name__ == "__main__":
    main()
