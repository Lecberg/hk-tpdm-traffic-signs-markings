r"""Unified 4-layer RAG benchmark runner for Hong Kong TPDM Volume 3.

Layers:
    1  Offline parser, table, referential, and PDF cross-audit ($0)
    2  Offline pure-retriever IR metrics on raw + paraphrased queries ($0)
    3  Live agentic retrieval recall across multi-turn sessions
    4  Live answer correctness (deterministic + TREC vital nuggets + attribution + CRAG)

Usage:
    .\.venv\Scripts\python.exe scripts\run_tpdm_benchmark.py --layers 1,2 --split all
    .\.venv\Scripts\python.exe scripts\run_tpdm_benchmark.py --layers 1,2,3,4 --split all --trials 3 --workers 4 --judge
    .\.venv\Scripts\python.exe scripts\run_tpdm_benchmark.py --export-calibration docs\evaluations\benchmark-v2-<ts>.json
    .\.venv\Scripts\python.exe scripts\run_tpdm_benchmark.py --score-calibration docs\evaluations\calibration-sheet.json --against docs\evaluations\benchmark-v2-<ts>.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from tpdm_bench import BENCHMARK_VERSION
from tpdm_bench.audit_index import audit_sqlite_index
from tpdm_bench.calibrate import export_calibration_sheet, score_calibration_sheet
from tpdm_bench.eval_e2e import rejudge_benchmark_records, run_e2e_benchmark
from tpdm_bench.eval_retrieval import run_retrieval_layer

DEFAULT_CASES = ROOT / "data" / "tpdm-benchmark-v2.json"
DEFAULT_DB = ROOT / "data" / "tpdm.sqlite"
DEFAULT_PDF = ROOT / "tmp" / "pdfs" / "TPDM_V3_2026.pdf"
DEFAULT_SITE = ROOT / "site"
DEFAULT_DATA = ROOT / "data"
DEFAULT_OUT_DIR = ROOT / "docs" / "evaluations"


def load_env(env_path: Path = ROOT / ".env") -> None:
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def filter_cases(
    cases: list[dict],
    split: str = "all",
    strata: set[str] | None = None,
    only_ids: set[str] | None = None,
) -> list[dict]:
    selected = []
    for c in cases:
        if split != "all" and c["split"] != split:
            continue
        if strata and c["stratum"] not in strata:
            continue
        if only_ids and c["id"] not in only_ids:
            continue
        selected.append(c)
    return selected


def _fmt_pct(val: float | None) -> str:
    return f"{val * 100:.1f}%" if val is not None else "—"


def _fmt_num(val: float | None, digits: int = 3) -> str:
    return f"{val:.{digits}f}" if val is not None else "—"


def render_markdown_report(report: dict) -> str:
    """Render a scannable Markdown benchmark scorecard from the structured JSON output."""
    lines = [
        f"# TPDM Volume 3 RAG Benchmark Report (v{report.get('benchmark_version', BENCHMARK_VERSION)})",
        "",
        f"- **Generated (UTC):** `{report['generated_at']}`",
        f"- **Dataset:** `{report['dataset']}` ({report['case_count']} cases, split=`{report['split']}`)",
        f"- **Layers executed:** `{report['layers']}`",
        "",
    ]

    l1 = report.get("layer1")
    if l1:
        cnt = l1["counts"]
        td = l1["table_defects"]
        rg = l1["referential_gaps"]
        ch = l1["clause_hygiene"]
        lines += [
            "## Layer 1 — Parser & Index Integrity Audit",
            "",
            f"- **Index:** {l1.get('edition', '')} (rev `{l1.get('revision', '')}`) — "
            f"**{cnt['clauses']}** clauses, **{cnt['tables']}** tables, **{cnt['diagrams']}** diagrams, "
            f"**{cnt['catalog_codes']}** catalog codes, bilingual clause tagging **{_fmt_pct(cnt['bilingual_coverage_ratio'])}**.",
            f"- **Table defects:** {len(td['empty_rows'])} empty-row table(s), {len(td['empty_headers'])} empty-header, "
            f"{len(td['ragged_rows'])} ragged-row, {len(td['single_row_tables'])} single-row table(s).",
            f"- **Referential gaps:** {rg['missing_tables_count']} missing referenced table(s) out of {cnt['referenced_tables']}, "
            f"{rg['missing_diagrams_count']} missing diagram(s) out of {cnt['referenced_diagrams']}, "
            f"{rg['missing_sections_count']} unresolved section ref(s).",
            f"- **Clause hygiene:** {ch['duplicate_suffix_count']} `#N` duplicate IDs, "
            f"{ch['swallowed_clauses_count']} suspected swallowed sequential clause(s).",
            "",
        ]
        if td["empty_rows"]:
            lines.append("**Empty-row tables:** " + ", ".join(f"`{t['table_id']}` (p. {t['pdf_page']})" for t in td["empty_rows"]))
            lines.append("")
        if rg["missing_tables"]:
            lines.append("**Missing referenced tables:** " + ", ".join(f"`{t['table_id']}`" for t in rg["missing_tables"]))
            lines.append("")

    l2 = report.get("layer2")
    if l2:
        ov_raw = l2["overall"]["raw"]
        ov_par = l2["overall"]["paraphrased_en"]
        lines += [
            f"## Layer 2 — Pure Retriever Benchmark (`{l2['retriever']}`, Top-{l2['k']}, zero oracle hints)",
            "",
            "| Query Mode | Recall@1 | Recall@3 | Recall@5 | Table R@3 | MRR@5 | NDCG@5 | Full Hit | Near-Miss FPR | Near-Miss Avg Hits |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            f"| **Raw `message`** | {_fmt_pct(ov_raw['recall_at_1'])} | {_fmt_pct(ov_raw['recall_at_3'])} | {_fmt_pct(ov_raw['recall_at_5'])} | {_fmt_pct(ov_raw['table_recall_at_3'])} | {_fmt_num(ov_raw['mrr_at_5'])} | {_fmt_num(ov_raw['ndcg_at_5'])} | {_fmt_pct(ov_raw['combined_full_hit_rate'])} | {_fmt_pct(ov_raw['near_miss_fpr'])} | {_fmt_num(ov_raw['near_miss_mean_hits'], 2)} |",
            f"| **Clean `paraphrased_en`** | {_fmt_pct(ov_par['recall_at_1'])} | {_fmt_pct(ov_par['recall_at_3'])} | {_fmt_pct(ov_par['recall_at_5'])} | {_fmt_pct(ov_par['table_recall_at_3'])} | {_fmt_num(ov_par['mrr_at_5'])} | {_fmt_num(ov_par['ndcg_at_5'])} | {_fmt_pct(ov_par['combined_full_hit_rate'])} | {_fmt_pct(ov_par['near_miss_fpr'])} | {_fmt_num(ov_par['near_miss_mean_hits'], 2)} |",
            "",
            "### Layer 2 Breakdown by Stratum (Raw vs. Clean EN)",
            "",
            "| Stratum | Raw R@5 | Clean EN R@5 | Raw Table R@3 | Raw NDCG@5 | Clean EN NDCG@5 | Raw Near-Miss FPR |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for st, vals in l2["by_stratum"].items():
            rw, pr = vals["raw"], vals["paraphrased_en"]
            lines.append(
                f"| `{st}` | {_fmt_pct(rw['recall_at_5'])} | {_fmt_pct(pr['recall_at_5'])} | "
                f"{_fmt_pct(rw['table_recall_at_3'])} | {_fmt_num(rw['ndcg_at_5'])} | {_fmt_num(pr['ndcg_at_5'])} | "
                f"{_fmt_pct(rw['near_miss_fpr'])} |"
            )
        lines.append("")

    e2e = report.get("layer3_4")
    if e2e:
        ov = e2e["summary"]["overall"]
        l3 = ov["layer3_evidence_recall"]
        det = ov["deterministic_checks"]
        lat = ov["latency_seconds"]
        eff = ov["efficiency"]
        jmeta = e2e.get("judge")
        lines += [
            f"## Layers 3 & 4 — Live Agentic Retrieval, Answer & Attribution (`{e2e['assistant']['model']}`, {e2e['trials']} trial(s))",
            "",
            f"- **Assistant:** `{e2e['assistant']['provider']}/{e2e['assistant']['model']}`",
        ]
        if jmeta:
            lines.append(
                f"- **Judge:** `{jmeta['provider']}/{jmeta['model']}` "
                f"(reasoning=`{jmeta['reasoning']}`, same_model_judge=`{jmeta['same_model_judge']}`)"
            )
        lines += [
            f"- **Layer 3 Evidence Recall:** Clause **{_fmt_pct(l3['clause_recall'])}** "
            f"(cited {_fmt_pct(l3['cited_clause_recall'])}), Table **{_fmt_pct(l3['table_recall'])}** "
            f"(cited {_fmt_pct(l3['cited_table_recall'])}), "
            f"pass@1 **{_fmt_pct(l3['stability']['trial1_pass_rate'])}**, "
            f"pass^{l3['stability']['trials_per_case']} **{_fmt_pct(l3['stability']['pass_all_k'])}**.",
            f"- **Deterministic Checks:** pass@1 **{_fmt_pct(det['stability']['trial1_pass_rate'])}**, "
            f"mean trial **{_fmt_pct(det['stability']['mean_trial_pass_rate'])}**, "
            f"pass^{det['stability']['trials_per_case']} **{_fmt_pct(det['stability']['pass_all_k'])}**, "
            f"repair rate {_fmt_pct(det['repair_rate'])}, fallback summary rate {_fmt_pct(det['fallback_summary_rate'])}.",
            f"- **Efficiency:** mean latency **{lat['mean']}s** (p50 {lat['p50']}s, p95 {lat['p95']}s), "
            f"mean **{eff['mean_model_calls_per_turn']}** model calls & **{eff['mean_tool_calls_per_turn']}** tool calls/turn.",
            "",
        ]
        l4 = ov.get("layer4_judge")
        if l4:
            fs = l4["final_stability"]
            lines += [
                f"- **Layer 4 Judge (TREC + CRAG):** Strict Vital Recall **{_fmt_pct(l4['strict_vital_recall'])}** "
                f"(contradiction {_fmt_pct(l4['nugget_contradiction_rate'])}, missing {_fmt_pct(l4['nugget_missing_rate'])}), "
                f"Citation Attribution Precision **{_fmt_pct(l4['citation_attribution_precision'])}**, "
                f"Near-Miss Abstention **{_fmt_pct(l4['near_miss_abstention_accuracy'])}**, "
                f"**CRAG Mean Score `{_fmt_num(l4['crag_mean_score'])}`** "
                f"(`correct={l4['crag_counts']['correct']}`, `abstained={l4['crag_counts']['abstained']}`, `wrong={l4['crag_counts']['wrong']}`), "
                f"judge errors={l4['judge_errors']}.",
                f"- **Final Stability (Det + Judge):** pass@1 **{_fmt_pct(fs['trial1_pass_rate'])}**, "
                f"mean trial **{_fmt_pct(fs['mean_trial_pass_rate'])}**, "
                f"pass_any_{fs['trials_per_case']} **{_fmt_pct(fs['pass_any_k'])}**, "
                f"**pass^{fs['trials_per_case']} {_fmt_pct(fs['pass_all_k'])}**.",
                "",
                "### Layers 3 & 4 Breakdown by Split & Stratum",
                "",
                "| Bucket | L3 Clause R | L3 Table R | Vital Recall | Citation Attr | CRAG Score | Mean Trial Pass | pass^k |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
            for label, grp in (
                [(f"split:`{k}`", v) for k, v in e2e["summary"]["by_split"].items()]
                + [(f"stratum:`{k}`", v) for k, v in e2e["summary"]["by_stratum"].items()]
                + [(f"lang:`{k}`", v) for k, v in e2e["summary"]["by_language"].items()]
            ):
                gl3 = grp["layer3_evidence_recall"]
                gl4 = grp.get("layer4_judge") or {}
                gfs = gl4.get("final_stability") or {}
                lines.append(
                    f"| {label} | {_fmt_pct(gl3['clause_recall'])} | {_fmt_pct(gl3['table_recall'])} | "
                    f"{_fmt_pct(gl4.get('strict_vital_recall'))} | {_fmt_pct(gl4.get('citation_attribution_precision'))} | "
                    f"{_fmt_num(gl4.get('crag_mean_score'))} | {_fmt_pct(gfs.get('mean_trial_pass_rate'))} | "
                    f"{_fmt_pct(gfs.get('pass_all_k'))} |"
                )
            lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layers", default="1,2", help="Comma-separated layers from 1,2,3,4")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--site", type=Path, default=DEFAULT_SITE)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--split", choices=("all", "dev", "test"), default="all")
    parser.add_argument("--stratum", help="Comma-separated strata to filter")
    parser.add_argument("--only", help="Comma-separated case IDs (e.g. B01,B18,B53)")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--judge", action="store_true", help="Enable Layer 4 LLM judge (deepseek-flash default reasoning)")
    parser.add_argument("--resume", type=Path, help="Resume live run from existing JSONL checkpoint")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--export-calibration", type=Path, help="Export blind 18-case human calibration sheet from benchmark JSON")
    parser.add_argument("--calibration-out", type=Path, default=DEFAULT_OUT_DIR / "calibration-sheet.json")
    parser.add_argument("--calibration-size", type=int, default=18)
    parser.add_argument("--score-calibration", type=Path, help="Score labeled human calibration sheet")
    parser.add_argument("--against", type=Path, help="Benchmark JSON file to compare against for --score-calibration")
    parser.add_argument("--rejudge", type=Path, help="Re-run Layer 4 judge only on an existing benchmark JSON")
    parser.add_argument("--only-calibration", type=Path, help="With --rejudge, only re-judge items listed in this calibration sheet")
    args = parser.parse_args()

    # Step 3 calibration actions
    if args.export_calibration:
        sheet = export_calibration_sheet(args.export_calibration, args.cases, args.calibration_out, sample_size=args.calibration_size)
        print(f"Exported blind calibration sheet ({sheet['sample_size']} items) -> {args.calibration_out}")
        return

    if args.score_calibration:
        if not args.against:
            raise SystemExit("--score-calibration requires --against <benchmark-v2-*.json>")
        res = score_calibration_sheet(args.score_calibration, args.against)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.rejudge:
        load_env()
        bench_doc = json.loads(args.rejudge.read_text(encoding="utf-8"))
        raw_doc = json.loads(args.cases.read_text(encoding="utf-8"))
        cases_by_id = {c["id"]: c for c in raw_doc["cases"]}
        only_pairs = None
        if args.only_calibration:
            cal_doc = json.loads(args.only_calibration.read_text(encoding="utf-8"))
            only_pairs = {(it["case_id"], int(it.get("trial", 1))) for it in cal_doc["items"]}
        print(
            f"=== Re-judging {args.rejudge.name} "
            f"({'calibration subset: ' + str(len(only_pairs)) if only_pairs else 'all records'}, workers={args.workers}) ===",
            flush=True,
        )

        def _on_rj(done: int, total: int, rec: dict) -> None:
            print(f"  [{done:>3}/{total}] {rec['case_id']} t{rec['trial']} -> crag={rec['case_crag']} pass={rec['final_pass']}", flush=True)

        updated = rejudge_benchmark_records(
            bench_doc,
            cases_by_id,
            os.environ,
            workers=args.workers,
            only_pairs=only_pairs,
            progress_cb=_on_rj,
        )
        updated["generated_at"] = datetime.now(timezone.utc).isoformat()
        out_dir = args.out_dir.resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        suffix = "cal18" if only_pairs else "strict-baseline"
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        j_out = out_dir / f"benchmark-v2-rejudged-{suffix}-{ts}.json"
        m_out = out_dir / f"benchmark-v2-rejudged-{suffix}-{ts}.md"
        j_out.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        m_out.write_text(render_markdown_report(updated) + "\n", encoding="utf-8")
        print(f"\nSaved JSON -> {j_out.relative_to(ROOT) if j_out.is_relative_to(ROOT) else j_out}")
        print(f"Saved MD   -> {m_out.relative_to(ROOT) if m_out.is_relative_to(ROOT) else m_out}")
        if args.only_calibration:
            cal_score = score_calibration_sheet(args.only_calibration, j_out)
            print("\n=== Calibration Score Against Human Labels ===")
            print(json.dumps(cal_score, ensure_ascii=False, indent=2))
        return

    load_env()
    wanted_layers = {int(x.strip()) for x in args.layers.split(",") if x.strip()}
    raw_doc = json.loads(args.cases.read_text(encoding="utf-8"))
    strata = {x.strip() for x in args.stratum.split(",") if x.strip()} if args.stratum else None
    only_ids = {x.strip().upper() for x in args.only.split(",") if x.strip()} if args.only else None
    cases = filter_cases(raw_doc["cases"], split=args.split, strata=strata, only_ids=only_ids)
    if not cases:
        raise SystemExit("No benchmark cases matched the given filters.")

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    report: dict = {
        "benchmark_version": BENCHMARK_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.cases.relative_to(ROOT)) if args.cases.is_relative_to(ROOT) else str(args.cases),
        "split": args.split,
        "strata": sorted(strata) if strata else "all",
        "case_count": len(cases),
        "layers": sorted(wanted_layers),
    }

    if 1 in wanted_layers:
        print("=== Layer 1: Index & PDF Parser Audit ===", flush=True)
        l1 = audit_sqlite_index(args.db, pdf_path=args.pdf if args.pdf.is_file() else None)
        report["layer1"] = l1
        print(
            f"  clauses={l1['counts']['clauses']} tables={l1['counts']['tables']} "
            f"empty_rows={len(l1['table_defects']['empty_rows'])} "
            f"missing_ref_tables={l1['referential_gaps']['missing_tables_count']} "
            f"swallowed_clauses={l1['clause_hygiene']['swallowed_clauses_count']}",
            flush=True,
        )

    if 2 in wanted_layers:
        print("=== Layer 2: Pure Retriever IR Benchmark (offline, $0) ===", flush=True)
        l2 = run_retrieval_layer(cases, args.db, k=5)
        report["layer2"] = l2
        rw = l2["overall"]["raw"]
        pr = l2["overall"]["paraphrased_en"]
        print(
            f"  RAW       R@5={_fmt_pct(rw['recall_at_5'])} TableR@3={_fmt_pct(rw['table_recall_at_3'])} "
            f"MRR@5={_fmt_num(rw['mrr_at_5'])} NDCG@5={_fmt_num(rw['ndcg_at_5'])} FPR={_fmt_pct(rw['near_miss_fpr'])}",
            flush=True,
        )
        print(
            f"  CLEAN EN  R@5={_fmt_pct(pr['recall_at_5'])} TableR@3={_fmt_pct(pr['table_recall_at_3'])} "
            f"MRR@5={_fmt_num(pr['mrr_at_5'])} NDCG@5={_fmt_num(pr['ndcg_at_5'])} FPR={_fmt_pct(pr['near_miss_fpr'])}",
            flush=True,
        )

    if 3 in wanted_layers or 4 in wanted_layers:
        use_judge = args.judge or (4 in wanted_layers)
        ckpt = args.resume if args.resume else (args.out_dir / "checkpoints" / f"benchmark-v2-{ts}.jsonl")
        print(
            f"=== Layers 3{' & 4' if use_judge else ''}: Live Eval "
            f"({len(cases)} cases x {args.trials} trials, workers={args.workers}, judge={use_judge}) ===",
            flush=True,
        )

        def _on_progress(done: int, total: int, rec: dict) -> None:
            tag = "PASS" if rec["final_pass"] else f"FAIL({rec['case_crag']})"
            print(
                f"  [{done:>3}/{total}] {rec['case_id']} t{rec['trial']} [{rec['stratum']:<24}] "
                f"{tag:<14} {rec['total_seconds']:>5.1f}s calls={rec['total_model_calls']}",
                flush=True,
            )

        e2e = run_e2e_benchmark(
            cases=cases,
            site_dir=args.site,
            data_dir=args.data,
            environ=os.environ,
            trials=args.trials,
            workers=args.workers,
            use_judge=use_judge,
            checkpoint_path=ckpt,
            resume_path=args.resume,
            progress_cb=_on_progress,
        )
        report["layer3_4"] = e2e

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"benchmark-v2-{ts}.json"
    md_path = out_dir / f"benchmark-v2-{ts}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown_report(report) + "\n", encoding="utf-8")
    print(f"\nSaved JSON -> {json_path.relative_to(ROOT) if json_path.is_relative_to(ROOT) else json_path}")
    print(f"Saved MD   -> {md_path.relative_to(ROOT) if md_path.is_relative_to(ROOT) else md_path}")


if __name__ == "__main__":
    main()
