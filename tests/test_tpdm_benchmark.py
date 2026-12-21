"""Offline unit and integration tests for the 4-layer TPDM RAG benchmark suite."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from fakes import ScriptedModel, call, say, tool_results, tools
from tpdm_bench import STRATA
from tpdm_bench.audit_index import audit_sqlite_index
from tpdm_bench.calibrate import export_calibration_sheet, score_calibration_sheet
from tpdm_bench.eval_e2e import JudgeProvider, run_e2e_benchmark
from tpdm_bench.eval_retrieval import evaluate_retriever, run_retrieval_layer
from tpdm_bench.metrics import (
    check_forbidden_claims,
    check_required_numbers,
    clause_recall,
    cohens_kappa,
    crag_to_score,
    flatten_required_clauses,
    mrr_at_k,
    ndcg_at_k,
    pass_metrics_across_trials,
    table_recall,
)

CASES_PATH = ROOT / "data" / "tpdm-benchmark-v2.json"
DB_PATH = ROOT / "data" / "tpdm.sqlite"


def test_benchmark_v2_dataset_schema_and_sqlite_grounding():
    doc = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = doc["cases"]
    assert len(cases) == 68
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "Duplicate case IDs"

    dev = [c for c in cases if c["split"] == "dev"]
    test = [c for c in cases if c["split"] == "test"]
    assert len(dev) == 48
    assert len(test) == 20

    # Every stratum present in both dev and held-out test
    for s in STRATA:
        assert any(c["stratum"] == s for c in dev), f"Missing {s} in dev"
        assert any(c["stratum"] == s for c in test), f"Missing {s} in test"

    con = sqlite3.connect(f"{DB_PATH.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
    try:
        db_clauses = {r[0] for r in con.execute("SELECT id FROM clauses")}
        db_tables = {r[0] for r in con.execute("SELECT table_id FROM tables")}
    finally:
        con.close()

    for c in cases:
        assert c["language"] in ("en", "zh-Hant")
        assert c["turns"], f"{c['id']} has no turns"
        for ti, t in enumerate(c["turns"]):
            assert t["message"].strip()
            assert t["vital_nuggets"], f"{c['id']}[{ti}] missing vital_nuggets"
            mode = t.get("gold_clauses_mode", "any")
            assert mode in ("any", "all", "groups")
            _, req_flat = flatten_required_clauses(t.get("gold_clauses_required") or [], mode)
            supp = set(t.get("gold_clauses_supporting") or [])
            for cid in req_flat | supp:
                assert cid in db_clauses, f"{c['id']}[{ti}] gold clause {cid} missing from tpdm.sqlite"
            for tid in t.get("gold_tables_required") or []:
                assert tid in db_tables, f"{c['id']}[{ti}] gold table {tid} missing from tpdm.sqlite"
            if c["stratum"] == "near_miss_abstention":
                assert t["should_abstain"] is True
            else:
                assert t["should_abstain"] is False


def test_ir_crag_stability_and_kappa_metrics():
    assert clause_recall(["2.3.2.7", "2.3.2.8"], ["2.3.2.7", "2.3.2.8"], mode="any", k=1) == 1.0
    assert clause_recall(["2.3.2.7"], ["2.3.2.7", "2.3.2.8"], mode="all", k=5) == 0.5
    assert clause_recall(
        ["2.3.2.20", "5.6.5.2"],
        [["2.3.2.20", "2.3.2.21"], ["5.4.2.33", "5.6.5.2"]],
        mode="groups",
        k=5,
    ) == 1.0
    assert clause_recall(["2.3.2.20"], [["2.3.2.20"], ["5.6.5.2"]], mode="groups", k=5) == 0.5
    assert table_recall(["Table 2.3.2.1"], ["Table 2.3.2.1", "Table 2.3.2.2"], k=3) == 0.5
    assert mrr_at_k(["a", "b", "c"], {"b", "c"}, k=5) == 0.5
    assert ndcg_at_k(["req", "supp"], {"req": 2, "supp": 1}, k=5) == pytest.approx(1.0)
    assert ndcg_at_k(["miss", "req"], {"req": 2}, k=5) < 1.0

    # Unit scaling in required numbers (1.5 m == 1500 mm)
    assert check_required_numbers("Mount at 1.5 m above road", ["1500"]) == []
    assert check_required_numbers("Minimum is 30 m", ["50", "30"]) == ["50"]
    assert check_forbidden_claims("Always break the double white line to turn", ["break the double white line"]) == [
        "break the double white line"
    ]
    assert crag_to_score("correct") == 1.0
    assert crag_to_score("abstained") == 0.0
    assert crag_to_score("wrong") == -1.0

    stab = pass_metrics_across_trials({
        "C1": [True, True, True],
        "C2": [True, False, True],
        "C3": [False, False, False],
    })
    assert stab["trial1_pass_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert stab["pass_any_k"] == pytest.approx(2 / 3, abs=1e-4)
    assert stab["pass_all_k"] == pytest.approx(1 / 3, abs=1e-4)

    kap_perfect = cohens_kappa(["correct", "wrong", "abstained"], ["correct", "wrong", "abstained"])
    assert kap_perfect["agreement"] == 1.0
    assert kap_perfect["cohens_kappa"] == 1.0

    kap_partial = cohens_kappa(
        ["correct", "correct", "wrong", "wrong"],
        ["correct", "wrong", "wrong", "wrong"],
    )
    assert kap_partial["agreement"] == 0.75
    assert kap_partial["cohens_kappa"] == pytest.approx(0.5, abs=1e-4)


def test_layer1_audit_verifies_cleaned_index_hygiene():
    report = audit_sqlite_index(DB_PATH, pdf_path=None)
    assert report["counts"]["clauses"] >= 1680
    assert report["counts"]["tables"] >= 76
    assert report["table_defects"]["empty_rows"] == []
    assert report["referential_gaps"]["missing_tables_count"] <= 4
    assert report["clause_hygiene"]["swallowed_clauses_count"] <= 2


def test_layer2_pluggable_retriever_and_default_fts():
    doc = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    subset = doc["cases"][:4] + [c for c in doc["cases"] if c["stratum"] == "near_miss_abstention"][:2]

    class StubRetriever:
        name = "stub_exact"

        def retrieve(self, query: str, limit: int = 5) -> dict:
            if "superelevation" in query.lower() or "intergreen" in query.lower():
                return {"clauses": [], "tables": [], "matched_total": 0}
            return {"clauses": ["2.3.2.7", "2.3.2.8", "2.3.2.14", "2.3.2.15", "2.3.2.42"], "tables": ["Table 2.3.2.1"], "matched_total": 5}

    stub_res = evaluate_retriever(subset, StubRetriever(), k=5)
    assert stub_res["retriever"] == "stub_exact"
    assert stub_res["overall"]["raw"]["recall_at_5"] == 1.0
    assert stub_res["overall"]["raw"]["near_miss_fpr"] == 0.0

    fts_res = run_retrieval_layer(subset, DB_PATH, k=5)
    assert fts_res["retriever"] == "sqlite_fts5_default"
    assert fts_res["overall"]["raw"]["in_scope_turns"] == 4
    assert fts_res["overall"]["raw"]["abstain_turns"] == 2


def test_judge_provider_uses_default_reasoning_effort():
    captured: list[dict] = []

    class FakeCompletions:
        def create(self, **kwargs):
            captured.append(kwargs)
            content = json.dumps({
                "nugget_verdicts": [{"nugget": "n1", "status": "supported", "reason": "ok"}],
                "citation_checks": [],
                "abstention_correct": True,
                "overall_crag": "correct",
                "notes": "good",
            })
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    judge = JudgeProvider.__new__(JudgeProvider)
    judge.client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    judge.model = "deepseek-flash"
    judge.provider_name = "deepseek"
    judge.same_model_judge = True
    judge.max_tokens = 4096
    judge.timeout = 60.0

    out = judge.grade({"vital_nuggets": ["n1"], "assistant_answer": "ok"})
    assert out["overall_crag"] == "correct"
    assert len(captured) == 1
    assert captured[0]["model"] == "deepseek-flash"
    assert "extra_body" not in captured[0], "Judge must not disable thinking"
    assert "reasoning_effort" not in captured[0], "Judge must leave reasoning effort at default"


def test_layer3_4_multiturn_checkpoint_and_calibration_roundtrip(tmp_path):
    doc = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    b62 = next(c for c in doc["cases"] if c["id"] == "B62")

    model = ScriptedModel(
        tools(call("get_tpdm_table", table_id="Table 2.3.2.1"), call("read_tpdm_section", section_id="2.3.2.8", include_neighbors=False)),
        lambda m: say(f"For a 50 km/h major road, Table 2.3.2.1 specifies 30 m visibility [{tool_results(m)[-2]['handle']}][{tool_results(m)[-1]['handle']}]."),
        say("At 80 km/h, Table 2.3.2.1 gives 70 m, measured from 3 m back (no through traffic) or 4.5 m back (some through traffic) [t1]."),
    )

    class FakeJudge:
        provider_name = "deepseek"
        model = "deepseek-flash"
        same_model_judge = True

        def grade(self, payload: dict) -> dict:
            return {
                "nugget_verdicts": [{"nugget": n, "status": "supported", "reason": "matched"} for n in payload["vital_nuggets"]],
                "citation_checks": [{"claim": "c", "cited_badge": "[Table 2.3.2.1, p. 21]", "entailed": True, "reason": "ok"}],
                "abstention_correct": True,
                "overall_crag": "correct",
                "notes": "accurate",
            }

    ckpt = tmp_path / "ckpt.jsonl"
    res = run_e2e_benchmark(
        cases=[b62],
        site_dir=ROOT / "site",
        data_dir=ROOT / "data",
        environ={},
        trials=1,
        workers=1,
        use_judge=True,
        checkpoint_path=ckpt,
        provider_override=model,
        judge_override=FakeJudge(),
    )
    assert ckpt.is_file()
    assert res["summary"]["overall"]["layer3_evidence_recall"]["table_recall"] == 1.0
    assert res["summary"]["overall"]["layer4_judge"]["strict_vital_recall"] == 1.0
    assert res["summary"]["overall"]["layer4_judge"]["crag_mean_score"] == 1.0
    assert res["records"][0]["final_pass"] is True

    # Calibration export + scoring roundtrip
    bench_json = tmp_path / "bench.json"
    bench_json.write_text(json.dumps({"layer3_4": res}, ensure_ascii=False), encoding="utf-8")
    cal_path = tmp_path / "cal.json"
    sheet = export_calibration_sheet(bench_json, CASES_PATH, cal_path, sample_size=1)
    assert sheet["sample_size"] == 1
    # Blind check: judge verdict must not be leaked into calibration sheet
    assert "overall_crag" not in sheet["items"][0]

    # Fill human labels and score
    sheet["items"][0]["human_crag"] = "correct"
    sheet["items"][0]["human_citations_entailed"] = True
    for n in sheet["items"][0]["vital_nuggets"]:
        n["human_status"] = "supported"
    cal_path.write_text(json.dumps(sheet, ensure_ascii=False), encoding="utf-8")
    scored = score_calibration_sheet(cal_path, bench_json)
    assert scored["labeled_items"] == 1
    assert scored["crag_calibration"]["agreement"] == 1.0
    assert scored["nugget_calibration"]["agreement"] == 1.0
    assert scored["citation_calibration"]["agreement"] == 1.0
