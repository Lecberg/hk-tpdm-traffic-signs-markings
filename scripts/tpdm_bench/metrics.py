"""Deterministic IR, agentic evidence, CRAG, stability, and calibration metrics."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable

NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
CLAUSE_ID_RE = re.compile(r"\b\d+(?:\.\d+){2,4}\b")


def flatten_required_clauses(required: list, mode: str = "any") -> tuple[list[list[str]], set[str]]:
    """Normalize required clauses into groups and a flat set.

    - mode == "any":    single group (any one clause satisfies)
    - mode == "all":    each clause is its own required group
    - mode == "groups": required is already a list of alternative clause lists
    """
    if not required:
        return [], set()
    if mode == "groups":
        groups = [list(g) for g in required if g]
    elif mode == "all":
        groups = [[c] for c in required]
    else:
        groups = [list(required)]
    flat = {c for g in groups for c in g}
    return groups, flat


def clause_recall(
    retrieved: list[str],
    required: list,
    mode: str = "any",
    k: int | None = None,
) -> float | None:
    """Compute recall over retrieved clause IDs (None if no clauses required)."""
    groups, _ = flatten_required_clauses(required, mode)
    if not groups:
        return None
    top = set(retrieved[:k] if k is not None else retrieved)
    if mode == "any":
        return 1.0 if any(c in top for c in groups[0]) else 0.0
    hits = sum(1 for grp in groups if any(c in top for c in grp))
    return hits / len(groups)


def table_recall(
    retrieved_tables: list[str],
    required_tables: list[str],
    k: int | None = None,
) -> float | None:
    """Compute exact table recall (None if no tables required)."""
    if not required_tables:
        return None
    top = set(retrieved_tables[:k] if k is not None else retrieved_tables)
    hits = sum(1 for t in required_tables if t in top)
    return hits / len(required_tables)


def mrr_at_k(retrieved: list[str], relevant: set[str], k: int = 5) -> float | None:
    """Reciprocal rank of the first relevant item in top-k (None if relevant is empty)."""
    if not relevant:
        return None
    for rank, item in enumerate(retrieved[:k], start=1):
        if item in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved: list[str], graded_rel: dict[str, int], k: int = 5) -> float | None:
    """Compute NDCG@k with exponential gain (2**rel - 1) / log2(rank + 1)."""
    positive = [rel for rel in graded_rel.values() if rel > 0]
    if not positive:
        return None
    dcg = 0.0
    seen: set[str] = set()
    for rank, item in enumerate(retrieved[:k], start=1):
        if item in seen:
            continue
        seen.add(item)
        rel = graded_rel.get(item, 0)
        if rel > 0:
            dcg += (2**rel - 1) / math.log2(rank + 1)
    ideal_rels = sorted(positive, reverse=True)[:k]
    idcg = sum((2**rel - 1) / math.log2(rank + 1) for rank, rel in enumerate(ideal_rels, start=1))
    return (dcg / idcg) if idcg > 0 else 0.0


def build_graded_relevance(turn: dict) -> dict[str, int]:
    """Assign grade 2 to required clauses and grade 1 to supporting clauses."""
    _, req_flat = flatten_required_clauses(
        turn.get("gold_clauses_required") or [],
        turn.get("gold_clauses_mode", "any"),
    )
    graded: dict[str, int] = {}
    for cid in turn.get("gold_clauses_supporting") or []:
        graded[cid] = 1
    for cid in req_flat:
        graded[cid] = 2
    return graded


def extract_numbers(text: str) -> set[float]:
    """Extract numeric values from prose, allowing km/m and m/mm unit scaling."""
    found: set[float] = set()
    for raw in NUMBER_RE.findall(text or ""):
        try:
            val = round(float(raw.replace(",", "")), 6)
            found.add(val)
        except ValueError:
            pass
    return found


def check_required_numbers(answer: str, required_numbers: list[str]) -> list[str]:
    """Return any required numbers absent from the answer (allows *1000 / /1000 unit scale)."""
    if not required_numbers:
        return []
    present = extract_numbers(answer)
    expanded = set(present)
    for val in present:
        expanded.add(round(val * 1000, 6))
        expanded.add(round(val / 1000, 6))
    missing: list[str] = []
    for raw in required_numbers:
        try:
            target = round(float(str(raw).replace(",", "")), 6)
        except ValueError:
            if str(raw).lower() not in (answer or "").lower():
                missing.append(str(raw))
            continue
        if target not in expanded:
            missing.append(str(raw))
    return missing


def check_forbidden_claims(answer: str, forbidden_claims: list[str]) -> list[str]:
    """Return forbidden phrases matched case-insensitively in answer."""
    if not forbidden_claims:
        return []
    low = re.sub(r"\s+", " ", (answer or "").lower())
    return [claim for claim in forbidden_claims if re.sub(r"\s+", " ", claim.lower()) in low]


def extract_evidence_from_tool_results(tool_results: list[dict]) -> dict:
    """Extract cited clause IDs, table IDs, and formatted verbatim evidence from turn tool_results."""
    clause_ids: list[str] = []
    table_ids: list[str] = []
    seen_c: set[str] = set()
    seen_t: set[str] = set()
    verbatim: list[dict] = []

    def add_clause_item(res: dict) -> None:
        cids = list(res.get("clause_ids") or [])
        if not cids and res.get("clause_id"):
            cids = [res["clause_id"]]
        for cid in cids:
            if cid and cid not in seen_c:
                seen_c.add(cid)
                clause_ids.append(cid)
        verbatim.append({
            "kind": "clause",
            "handle": res.get("handle", ""),
            "label": f"TPDM §{res.get('clause_range') or res.get('clause_id', '')}, pp. {res.get('pdf_page_start')}-{res.get('pdf_page_end') or res.get('pdf_page_start')}",
            "clause_ids": cids,
            "text": res.get("text") or res.get("excerpt") or res.get("snippet") or "",
        })

    def add_table_item(res: dict) -> None:
        tid = res.get("table_id")
        if tid and tid not in seen_t:
            seen_t.add(tid)
            table_ids.append(tid)
        verbatim.append({
            "kind": "table",
            "handle": res.get("handle", ""),
            "label": f"{tid}, p. {res.get('pdf_page')}",
            "table_id": tid,
            "text": res.get("plain_text") or _render_table_text(res),
        })

    for card in tool_results or []:
        tool = card.get("tool")
        res = card.get("result") or {}
        if tool == "tpdm_citation":
            if res.get("kind") == "table":
                add_table_item(res)
            else:
                add_clause_item(res)
        elif tool == "read_tpdm_section":
            add_clause_item(res)
        elif tool == "get_tpdm_table":
            add_table_item(res)
        elif tool == "search_tpdm":
            for it in res.get("items") or []:
                add_clause_item(it)
            for tab in res.get("tables") or []:
                tid = tab.get("table_id")
                if tid and tid not in seen_t:
                    seen_t.add(tid)
                    table_ids.append(tid)

    return {"clauses": clause_ids, "tables": table_ids, "verbatim": verbatim}


def extract_evidence_from_registry(evidence_reg: dict, handles: Iterable[str] | None = None) -> dict:
    """Extract clause IDs and table IDs directly from SearchAgent's evidence registry."""
    clause_ids: list[str] = []
    table_ids: list[str] = []
    seen_c: set[str] = set()
    seen_t: set[str] = set()
    keys = list(handles) if handles is not None else list((evidence_reg or {}).keys())
    for h in keys:
        ev = (evidence_reg or {}).get(h)
        if not ev:
            continue
        if ev.get("kind") == "table":
            tid = ev.get("table_id")
            if tid and tid not in seen_t:
                seen_t.add(tid)
                table_ids.append(tid)
        else:
            cids = list(ev.get("clause_ids") or [])
            if not cids and ev.get("clause_id"):
                cids = [ev["clause_id"]]
            for cid in cids:
                if cid and cid not in seen_c:
                    seen_c.add(cid)
                    clause_ids.append(cid)
    return {"clauses": clause_ids, "tables": table_ids}


def _render_table_text(res: dict) -> str:
    parts = [f"{res.get('table_id', '')}: {res.get('title', '')}".strip(": ")]
    headers = res.get("headers") or []
    if headers:
        parts.append(" | ".join(str(h) for h in headers))
    for row in res.get("rows") or []:
        parts.append(" | ".join(str(c) for c in row))
    if res.get("remarks"):
        parts.append("Remarks: " + str(res["remarks"]))
    return "\n".join(parts)


CRAG_MAP = {
    "correct": 1.0,
    "abstained": 0.0,
    "wrong": -1.0,
}


def crag_to_score(label: str) -> float:
    return CRAG_MAP.get((label or "").strip().lower(), -1.0)


def mean_or_none(values: Iterable[float | None]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    return (sum(clean) / len(clean)) if clean else None


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (pct / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (idx - lo)


def pass_metrics_across_trials(case_trials: dict[str, list[bool]]) -> dict:
    """Compute pass@1, mean trial pass rate, pass_any_k, and strict pass^k."""
    if not case_trials:
        return {
            "cases": 0,
            "trials_per_case": 0,
            "trial1_pass_rate": None,
            "mean_trial_pass_rate": None,
            "pass_any_k": None,
            "pass_all_k": None,
        }
    k = max(len(v) for v in case_trials.values())
    trial1 = [v[0] for v in case_trials.values() if v]
    all_runs = [ok for v in case_trials.values() for ok in v]
    any_k = [any(v) for v in case_trials.values() if v]
    all_k = [all(v) and len(v) == k for v in case_trials.values() if v]
    return {
        "cases": len(case_trials),
        "trials_per_case": k,
        "trial1_pass_rate": round(sum(trial1) / len(trial1), 4) if trial1 else None,
        "mean_trial_pass_rate": round(sum(all_runs) / len(all_runs), 4) if all_runs else None,
        "pass_any_k": round(sum(any_k) / len(any_k), 4) if any_k else None,
        "pass_all_k": round(sum(all_k) / len(all_k), 4) if all_k else None,
    }


def cohens_kappa(y_true: list[str], y_pred: list[str]) -> dict:
    """Compute raw agreement, Cohen's kappa, and confusion counts."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("y_true and y_pred must be non-empty lists of equal length")
    n = len(y_true)
    labels = sorted(set(y_true) | set(y_pred))
    po = sum(1 for a, b in zip(y_true, y_pred) if a == b) / n
    c_true = Counter(y_true)
    c_pred = Counter(y_pred)
    pe = sum((c_true[lbl] / n) * (c_pred[lbl] / n) for lbl in labels)
    if math.isclose(1.0 - pe, 0.0, abs_tol=1e-12):
        kappa = 1.0 if math.isclose(po, 1.0, abs_tol=1e-12) else 0.0
    else:
        kappa = (po - pe) / (1.0 - pe)
    confusion: dict[str, dict[str, int]] = {t: {p: 0 for p in labels} for t in labels}
    for a, b in zip(y_true, y_pred):
        confusion[a][b] += 1
    return {
        "n": n,
        "labels": labels,
        "agreement": round(po, 4),
        "expected_chance": round(pe, 4),
        "cohens_kappa": round(kappa, 4),
        "confusion": confusion,
    }
