"""Systematic 4-layer RAG benchmark package for Hong Kong TPDM Volume 3.

Layers:
    1. audit_index   — Offline PDF/SQLite parser & table integrity audit ($0).
    2. eval_retrieval — Offline pluggable pure-retriever IR metrics ($0).
    3. eval_e2e      — Live multi-turn, multi-trial agentic retrieval + answer eval.
    4. calibrate     — Blind human judge calibration export & Cohen's kappa scorer.
"""

BENCHMARK_VERSION = "2.0"
STRATA = (
    "direct_rule_table",
    "vocab_mismatch_cantonese",
    "multihop_cross_chapter",
    "scenario_decision",
    "near_miss_abstention",
    "multiturn_followup",
)
