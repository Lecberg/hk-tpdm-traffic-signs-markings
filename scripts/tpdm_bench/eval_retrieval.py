"""Layer 2: Offline pluggable pure-retriever IR benchmark ($0)."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Protocol

from svg2dxf.server.tpdm import TpdmIndex

from .metrics import (
    build_graded_relevance,
    clause_recall,
    flatten_required_clauses,
    mean_or_none,
    mrr_at_k,
    ndcg_at_k,
    table_recall,
)


class Retriever(Protocol):
    """Pluggable retriever interface so FTS5 and future hybrid/vector models share one harness."""

    name: str

    def retrieve(self, query: str, limit: int = 5) -> dict:
        """Return {'clauses': list[str], 'tables': list[str], 'matched_total': int}."""
        ...


class SqliteFtsRetriever:
    """Default zero-dependency SQLite FTS5 + exact code retriever (no oracle hints)."""

    def __init__(self, index: TpdmIndex, name: str = "sqlite_fts5_default"):
        self.index = index
        self.name = name

    def retrieve(self, query: str, limit: int = 5) -> dict:
        res = self.index.search(query, chapter="ALL", code="", limit=limit)
        return {
            "clauses": [c["clause_id"] for c in res["results"]],
            "tables": [t["table_id"] for t in res["tables"]],
            "matched_total": res["matched_total"],
        }


def evaluate_retriever(
    cases: list[dict],
    retriever: Retriever,
    k: int = 5,
) -> dict:
    """Evaluate a Retriever on raw user text AND clean English paraphrases (zero oracle hints)."""
    turn_records = []

    for case in cases:
        cid = case["id"]
        split = case["split"]
        stratum = case["stratum"]
        language = case["language"]
        for t_idx, turn in enumerate(case["turns"]):
            # Skip pure map-only follow-up turns with no TPDM target and not abstain
            if turn.get("expect_map") and not turn.get("gold_clauses_required") and not turn.get("gold_tables_required") and not turn.get("should_abstain"):
                continue

            raw_res = retriever.retrieve(turn["message"], limit=k)
            para_q = turn.get("paraphrased_en") or turn["message"]
            para_res = retriever.retrieve(para_q, limit=k)

            mode = turn.get("gold_clauses_mode", "any")
            req_clauses = turn.get("gold_clauses_required") or []
            req_tables = turn.get("gold_tables_required") or []
            _, req_flat = flatten_required_clauses(req_clauses, mode)
            supp_set = set(turn.get("gold_clauses_supporting") or [])
            relevant_set = req_flat | supp_set
            graded = build_graded_relevance(turn)
            abstain = bool(turn.get("should_abstain"))

            def score_one(res: dict) -> dict:
                got_c = res["clauses"]
                got_t = res["tables"]
                if abstain:
                    fp = (res["matched_total"] > 0) or bool(got_t)
                    return {
                        "false_positive": fp,
                        "matched_total": res["matched_total"],
                        "got_clauses": got_c[:k],
                        "got_tables": got_t[:3],
                    }
                r1 = clause_recall(got_c, req_clauses, mode, k=1)
                r3 = clause_recall(got_c, req_clauses, mode, k=3)
                r5 = clause_recall(got_c, req_clauses, mode, k=k)
                tr3 = table_recall(got_t, req_tables, k=3)
                mrr = mrr_at_k(got_c, relevant_set, k=k)
                ndcg = ndcg_at_k(got_c, graded, k=k)
                # Combined Top-k hit: all applicable clause and table targets satisfied
                parts = [x for x in (r5, tr3) if x is not None]
                full_hit = bool(parts) and all(x >= 1.0 for x in parts)
                return {
                    "recall_at_1": r1,
                    "recall_at_3": r3,
                    "recall_at_5": r5,
                    "table_recall_at_3": tr3,
                    "mrr_at_5": mrr,
                    "ndcg_at_5": ndcg,
                    "full_hit": full_hit,
                    "matched_total": res["matched_total"],
                    "got_clauses": got_c[:k],
                    "got_tables": got_t[:3],
                }

            turn_records.append({
                "case_id": cid,
                "turn_index": t_idx,
                "split": split,
                "stratum": stratum,
                "language": language,
                "should_abstain": abstain,
                "message": turn["message"],
                "paraphrased_en": para_q,
                "raw": score_one(raw_res),
                "paraphrased_en_eval": score_one(para_res),
            })

    def summarize(records: list[dict], key: str) -> dict:
        in_scope = [r[key] for r in records if not r["should_abstain"]]
        abstain_recs = [r[key] for r in records if r["should_abstain"]]
        out = {
            "in_scope_turns": len(in_scope),
            "abstain_turns": len(abstain_recs),
            "recall_at_1": _r4(mean_or_none(x["recall_at_1"] for x in in_scope)),
            "recall_at_3": _r4(mean_or_none(x["recall_at_3"] for x in in_scope)),
            "recall_at_5": _r4(mean_or_none(x["recall_at_5"] for x in in_scope)),
            "table_recall_at_3": _r4(mean_or_none(x["table_recall_at_3"] for x in in_scope)),
            "mrr_at_5": _r4(mean_or_none(x["mrr_at_5"] for x in in_scope)),
            "ndcg_at_5": _r4(mean_or_none(x["ndcg_at_5"] for x in in_scope)),
            "combined_full_hit_rate": _r4(
                sum(1 for x in in_scope if x["full_hit"]) / len(in_scope) if in_scope else None
            ),
            "near_miss_fpr": _r4(
                sum(1 for x in abstain_recs if x["false_positive"]) / len(abstain_recs)
                if abstain_recs else None
            ),
            "near_miss_mean_hits": _r4(
                mean_or_none(x["matched_total"] for x in abstain_recs)
            ),
        }
        return out

    by_stratum = {}
    grouped_stratum: dict[str, list[dict]] = defaultdict(list)
    grouped_split: dict[str, list[dict]] = defaultdict(list)
    grouped_lang: dict[str, list[dict]] = defaultdict(list)
    for rec in turn_records:
        grouped_stratum[rec["stratum"]].append(rec)
        grouped_split[rec["split"]].append(rec)
        grouped_lang[rec["language"]].append(rec)

    for name, grp in sorted(grouped_stratum.items()):
        by_stratum[name] = {
            "raw": summarize(grp, "raw"),
            "paraphrased_en": summarize(grp, "paraphrased_en_eval"),
        }

    by_split = {
        name: {
            "raw": summarize(grp, "raw"),
            "paraphrased_en": summarize(grp, "paraphrased_en_eval"),
        }
        for name, grp in sorted(grouped_split.items())
    }

    by_language = {
        name: {
            "raw": summarize(grp, "raw"),
            "paraphrased_en": summarize(grp, "paraphrased_en_eval"),
        }
        for name, grp in sorted(grouped_lang.items())
    }

    return {
        "layer": 2,
        "retriever": retriever.name,
        "k": k,
        "overall": {
            "raw": summarize(turn_records, "raw"),
            "paraphrased_en": summarize(turn_records, "paraphrased_en_eval"),
        },
        "by_split": by_split,
        "by_stratum": by_stratum,
        "by_language": by_language,
        "turns": turn_records,
    }


def _r4(val: float | None) -> float | None:
    return round(val, 4) if val is not None else None


def run_retrieval_layer(cases: list[dict], db_path: Path, k: int = 5) -> dict:
    idx = TpdmIndex(db_path)
    return evaluate_retriever(cases, SqliteFtsRetriever(idx), k=k)
