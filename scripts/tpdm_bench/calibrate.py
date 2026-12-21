"""Step 3: Blind human calibration sheet export and Cohen's kappa judge scorer."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .metrics import cohens_kappa


def export_calibration_sheet(
    benchmark_json: Path,
    cases_json: Path,
    out_path: Path,
    sample_size: int = 18,
) -> dict:
    """Export a blind stratified sample of 15-20 live answers for human labeling.

    Judge verdicts are stripped from the exported sheet so human annotation is blind.
    Mixes passing, failing, contradicted, EN/ZH, and near-miss abstention cases across strata.
    """
    run = json.loads(Path(benchmark_json).read_text(encoding="utf-8"))
    raw_cases = json.loads(Path(cases_json).read_text(encoding="utf-8"))
    case_map = {c["id"]: c for c in raw_cases["cases"]}

    e2e = run.get("layer3_4") or run
    records = [r for r in (e2e.get("records") or []) if int(r.get("trial", 1)) == 1]
    if not records:
        raise ValueError("No trial-1 Layer 3/4 records found in benchmark JSON")

    by_stratum: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        by_stratum[rec["stratum"]].append(rec)

    selected: list[dict] = []
    seen_ids: set[str] = set()
    strata = sorted(by_stratum)
    quota = max(1, sample_size // max(1, len(strata)))

    # Prefer a balanced mix of wrong/abstained and correct records within each stratum
    for stratum in strata:
        pool = by_stratum[stratum]
        wrong_first = [r for r in pool if r.get("case_crag") != "correct" or not r.get("det_pass")]
        ok_next = [r for r in pool if r not in wrong_first]
        ordered = []
        # Interleave failures and passes deterministically
        wi = oi = 0
        while wi < len(wrong_first) or oi < len(ok_next):
            if wi < len(wrong_first):
                ordered.append(wrong_first[wi])
                wi += 1
            if oi < len(ok_next):
                ordered.append(ok_next[oi])
                oi += 1
        for rec in ordered[:quota]:
            if rec["case_id"] not in seen_ids:
                selected.append(rec)
                seen_ids.add(rec["case_id"])

    # Fill up to sample_size if rounding left slots
    if len(selected) < sample_size:
        for rec in records:
            if rec["case_id"] not in seen_ids:
                selected.append(rec)
                seen_ids.add(rec["case_id"])
            if len(selected) >= sample_size:
                break

    items = []
    for rec in selected[:sample_size]:
        spec = case_map[rec["case_id"]]
        # Use the last turn (which captures follow-up context for multi-turn cases)
        t_idx = len(rec["turns"]) - 1
        t_out = rec["turns"][t_idx]
        t_spec = spec["turns"][t_idx]
        items.append({
            "case_id": rec["case_id"],
            "trial": rec["trial"],
            "turn_index": t_idx,
            "stratum": rec["stratum"],
            "split": rec["split"],
            "language": rec["language"],
            "should_abstain": bool(t_spec.get("should_abstain")),
            "question": t_spec["message"],
            "assistant_answer": t_out.get("answer", ""),
            "cited_evidence": [
                {"label": ev.get("label", ""), "text": (ev.get("text") or "")[:900]}
                for ev in (t_out.get("verbatim_evidence") or [])
            ],
            "vital_nuggets": [
                {"nugget": n, "human_status": ""}  # fill: supported | missing | contradicted
                for n in (t_spec.get("vital_nuggets") or [])
            ],
            "human_citations_entailed": None,  # fill: true | false | null (if no citations)
            "human_crag": "",  # fill: correct | abstained | wrong
            "human_notes": "",
        })

    sheet = {
        "instructions": (
            "Blind calibration sheet. For each item: fill human_status ('supported', 'missing', or "
            "'contradicted') for every vital_nugget, set human_citations_entailed (true/false/null), "
            "and set human_crag ('correct', 'abstained', or 'wrong'). Then run --score-calibration."
        ),
        "source_benchmark": str(benchmark_json),
        "sample_size": len(items),
        "items": items,
    }
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(sheet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return sheet


def score_calibration_sheet(labeled_path: Path, benchmark_json: Path) -> dict:
    """Compare completed human labels against the benchmark JSON judge verdicts."""
    sheet = json.loads(Path(labeled_path).read_text(encoding="utf-8"))
    run = json.loads(Path(benchmark_json).read_text(encoding="utf-8"))
    e2e = run.get("layer3_4") or run
    rec_map = {(r["case_id"], int(r["trial"])): r for r in (e2e.get("records") or [])}

    h_crag, j_crag = [], []
    h_nug, j_nug = [], []
    h_cite, j_cite = [], []
    disagreements = []

    for item in sheet.get("items") or []:
        key = (item["case_id"], int(item.get("trial", 1)))
        rec = rec_map.get(key)
        if not rec:
            continue
        t_out = rec["turns"][int(item.get("turn_index", 0))]
        judge = t_out.get("judge") or {}

        hc = (item.get("human_crag") or "").strip().lower()
        jc = (judge.get("overall_crag") or "").strip().lower()
        if hc in ("correct", "abstained", "wrong") and jc in ("correct", "abstained", "wrong"):
            h_crag.append(hc)
            j_crag.append(jc)
            if hc != jc:
                disagreements.append({
                    "case_id": item["case_id"],
                    "field": "overall_crag",
                    "human": hc,
                    "judge": jc,
                    "human_notes": item.get("human_notes", ""),
                    "judge_notes": judge.get("notes", ""),
                })

        h_ent = item.get("human_citations_entailed")
        j_checks = judge.get("citation_checks") or []
        if isinstance(h_ent, bool) and j_checks:
            j_ent = all(bool(c.get("entailed", False)) for c in j_checks)
            h_cite.append("entailed" if h_ent else "not_entailed")
            j_cite.append("entailed" if j_ent else "not_entailed")
            if h_ent != j_ent:
                disagreements.append({
                    "case_id": item["case_id"],
                    "field": "citations_entailed",
                    "human": h_ent,
                    "judge": j_ent,
                    "human_notes": item.get("human_notes", ""),
                    "judge_notes": judge.get("notes", ""),
                })

        j_verdicts = judge.get("nugget_verdicts") or []
        for idx, n_item in enumerate(item.get("vital_nuggets") or []):
            hs = (n_item.get("human_status") or "").strip().lower()
            js = (j_verdicts[idx].get("status") if idx < len(j_verdicts) else "").strip().lower()
            if hs in ("supported", "missing", "contradicted") and js in ("supported", "missing", "contradicted"):
                h_nug.append(hs)
                j_nug.append(js)
                if hs != js:
                    disagreements.append({
                        "case_id": item["case_id"],
                        "field": f"nugget[{idx}]",
                        "nugget": n_item["nugget"],
                        "human": hs,
                        "judge": js,
                        "judge_reason": j_verdicts[idx].get("reason", ""),
                    })

    result = {
        "labeled_items": len(h_crag),
        "labeled_nuggets": len(h_nug),
        "labeled_citations": len(h_cite),
        "crag_calibration": cohens_kappa(h_crag, j_crag) if h_crag else None,
        "nugget_calibration": cohens_kappa(h_nug, j_nug) if h_nug else None,
        "citation_calibration": cohens_kappa(h_cite, j_cite) if h_cite else None,
        "disagreements": disagreements,
    }
    return result
