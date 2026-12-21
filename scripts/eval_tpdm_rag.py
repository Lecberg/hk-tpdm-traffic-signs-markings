r"""Two-stage evaluation for the citation-backed TPDM Volume 3 RAG system.

Stage 1 (--retrieval-only, offline, $0):
    Measures Top-5 retrieval hit rate directly against data/tpdm.sqlite using
    data/tpdm-eval-cases.json.

Stage 2 (--live, uses model service in .env):
    Runs questions end-to-end through the LangGraph agent and verifies tool use,
    grounded citations, numeric accuracy, and abstention on out-of-scope queries.

Usage:
    .\.venv\Scripts\python.exe scripts\eval_tpdm_rag.py --retrieval-only
    .\.venv\Scripts\python.exe scripts\eval_tpdm_rag.py --live --only 1,2,3,22,24,25
"""

from __future__ import annotations

import argparse
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from svg2dxf.server import create_app
from svg2dxf.server.agent import provider_from_env
from svg2dxf.server.tpdm import TpdmIndex

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "data" / "tpdm-eval-cases.json"
DEFAULT_DB = ROOT / "data" / "tpdm.sqlite"


def load_env():
    path = ROOT / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def run_retrieval_eval(cases: list[dict], db_path: Path, wanted: set[int] | None) -> int:
    idx = TpdmIndex(db_path)
    passed = 0
    total = 0

    for case in cases:
        cid = case["id"]
        if wanted and cid not in wanted:
            continue
        total += 1
        r = case["retrieval"]
        res = idx.search(r["query"], chapter=r.get("chapter", "ALL"), code=r.get("code", ""), limit=5)
        got_clauses = [c["clause_id"] for c in res["results"]]
        got_tables = [t["table_id"] for t in res["tables"]]
        problems = []

        if case.get("expect_zero_hits"):
            if res["matched_total"] != 0 or got_tables:
                problems.append(f"expected 0 hits, got clauses={got_clauses} tables={got_tables}")
        else:
            exp_clauses = case.get("expect_clauses_any") or []
            if exp_clauses and not any(c in got_clauses for c in exp_clauses):
                problems.append(f"clauses miss: expected any of {exp_clauses}, got {got_clauses}")

            exp_tables = case.get("expect_tables_any") or []
            if exp_tables and not any(t in got_tables for t in exp_tables):
                problems.append(f"tables miss: expected any of {exp_tables}, got {got_tables}")

            if case.get("expect_table_values") and exp_tables:
                tab = idx.get_table(exp_tables[0])
                flat = tab["plain_text"] if tab else ""
                missing = [v for v in case["expect_table_values"] if v not in flat]
                if missing:
                    problems.append(f"table values missing {missing} in {exp_tables[0]}")

        ok = not problems
        if ok:
            passed += 1
        mark = "PASS" if ok else "FAIL " + "; ".join(problems)
        print(f"{cid:>2} [{case['kind']:<14}] {mark}")

    rate = (100.0 * passed / total) if total else 0.0
    print(f"\nOffline Top-5 Retrieval Recall: {passed}/{total} ({rate:.1f}%)")
    return 0 if rate >= 90.0 else 1


def run_live_eval(cases: list[dict], wanted: set[int] | None) -> int:
    load_env()
    name, model, provider = provider_from_env(os.environ)
    if not provider:
        raise SystemExit("No model service is configured in .env.")

    app = create_app(provider=provider)
    records = []
    for case in cases:
        cid = case["id"]
        if wanted and cid not in wanted:
            continue
        client = app.test_client()
        started = time.monotonic()
        resp = client.post("/api/agent/search", json={
            "request_id": str(uuid.uuid4()),
            "message": case["message"],
            "language": case.get("language", "en"),
        })
        turn = resp.json.get("turn") if resp.status_code == 200 else None
        problems = []
        if resp.status_code != 200 or not turn or turn["status"] != "complete":
            problems.append(f"status {resp.status_code}/{turn and turn['status']}")
        else:
            tools_called = [s["node"] for s in turn["trace"]]
            if not any(t in tools_called for t in ("search_tpdm", "read_tpdm_section", "get_tpdm_table")):
                problems.append("no TPDM tool called")
            tpdm_cards = [it for b in turn["blocks"] if b["type"] == "tpdm" for it in b["items"]]
            if case.get("expect_zero_hits"):
                if tpdm_cards:
                    problems.append("unexpected TPDM citations on out-of-scope query")
            else:
                if not tpdm_cards:
                    problems.append("no TPDM citation cards returned")
                if "checked" not in turn["trace"][-1]["detail"]:
                    problems.append(f"unverified reply: {turn['trace'][-1]['detail']}")

                got_clauses: set[str] = set()
                got_tables: set[str] = set()
                table_texts: list[str] = []
                for card in turn.get("tool_results") or []:
                    res = card.get("result") or {}
                    if res.get("kind") == "table" or card.get("tool") == "get_tpdm_table":
                        if res.get("table_id"):
                            got_tables.add(res["table_id"])
                        table_texts.append(res.get("plain_text") or json.dumps(res.get("rows") or []))
                    else:
                        for cl_id in res.get("clause_ids") or []:
                            got_clauses.add(cl_id)
                        if res.get("clause_id"):
                            got_clauses.add(res["clause_id"])

                exp_clauses = case.get("expect_clauses_any") or []
                if exp_clauses and not any(c in got_clauses for c in exp_clauses):
                    problems.append(f"clauses miss: expected any of {exp_clauses}, got {sorted(got_clauses)[:8]}")

                exp_tables = case.get("expect_tables_any") or []
                if exp_tables and not any(t in got_tables for t in exp_tables):
                    problems.append(f"tables miss: expected any of {exp_tables}, got {sorted(got_tables)}")

                exp_vals = case.get("expect_table_values") or []
                if exp_vals:
                    haystack = (turn.get("answer") or "") + "\n" + "\n".join(table_texts)
                    missing_vals = [v for v in exp_vals if v not in haystack]
                    if missing_vals:
                        problems.append(f"table values missing: {missing_vals}")
            if "expect_map" in case:
                maps = [b for b in turn["blocks"] if b["type"] == "map"]
                if not maps:
                    problems.append("missing map block")

        elapsed = round(time.monotonic() - started, 1)
        ok = not problems
        records.append({
            "id": cid, "kind": case["kind"], "pass": ok, "problems": problems,
            "seconds": elapsed, "tools": [s["node"] for s in (turn or {}).get("trace", [])],
            "answer": (turn or {}).get("answer"),
        })
        mark = "PASS" if ok else "FAIL " + "; ".join(problems)
        print(f"{cid:>2} {mark:<46} {elapsed:>5}s  {case['message'][:60]}")
        time.sleep(1)

    passed = sum(r["pass"] for r in records)
    out_dir = ROOT / "docs" / "evaluations"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"tpdm-rag-{name}-{datetime.now():%Y%m%d-%H%M%S}.json"
    out.write_text(json.dumps({
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "provider": name, "model": model,
        "summary": f"{passed}/{len(records)}", "cases": records,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nLive TPDM RAG Eval: {passed}/{len(records)} → {out.relative_to(ROOT)}")
    return 0 if passed == len(records) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval-only", action="store_true", help="Run offline Top-5 retrieval recall check")
    parser.add_argument("--live", action="store_true", help="Run end-to-end live LLM evaluation")
    parser.add_argument("--only", help="Comma-separated case IDs")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()

    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    wanted = {int(x) for x in args.only.split(",")} if args.only else None

    if args.live:
        raise SystemExit(run_live_eval(cases, wanted))
    raise SystemExit(run_retrieval_eval(cases, args.db, wanted))


if __name__ == "__main__":
    main()
