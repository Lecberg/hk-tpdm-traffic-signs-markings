"""Layers 3 & 4: Live multi-turn, multi-trial agentic retrieval, answer, and attribution eval.

Uses the production LangGraph SearchAgent + Toolbox + presentation pipeline directly
on shared read-only indexes (avoiding the 60 req/hr HTTP rate limit in app.py) with
bounded worker concurrency and JSONL checkpointing.

Judge model defaults to deepseek-flash with provider-default reasoning effort
(omitting thinking:disabled and reasoning_effort overrides). Optional EVAL_JUDGE_*
environment variables allow plugging in an independent cross-family judge later.
"""

from __future__ import annotations

import json
import math
import re
import secrets
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from svg2dxf.server.agent import ChatCompletionsProvider, provider_from_env
from svg2dxf.server.catalog import Catalog, normalize_code
from svg2dxf.server.geo import MapData
from svg2dxf.server.places import PlaceLookup
from svg2dxf.server.presentation import present
from svg2dxf.server.search_agent import SearchAgent
from svg2dxf.server.session_store import new_memory
from svg2dxf.server.tools import Toolbox
from svg2dxf.server.tpdm import TpdmIndex

from .metrics import (
    check_forbidden_claims,
    check_required_numbers,
    clause_recall,
    crag_to_score,
    extract_evidence_from_registry,
    extract_evidence_from_tool_results,
    mean_or_none,
    pass_metrics_across_trials,
    percentile,
    table_recall,
)

ABSTAIN_PATTERNS = re.compile(
    r"(not covered|no matching passage|not specified|outside|does not cover|not included|"
    r"not in (?:the )?(?:tpdm|design manual|volume 3)|cannot find|no rules? (?:for|on)|"
    r"不包含|沒有涵蓋|未有涵蓋|不屬|不在.*手冊|找不到相關|未列明|並無|沒有列明|不適用)",
    re.I,
)

JUDGE_SYSTEM_PROMPT = """You are a strict Hong Kong traffic engineering RAG evaluator grading an AI assistant's answer against official TPDM Volume 3 (August 2026) ground truth and retrieved evidence excerpts.

Evaluate ONLY from the provided ground-truth vital nuggets, forbidden claims, and verbatim retrieved evidence excerpts. Do NOT excuse omissions as "minor gaps", and do NOT reward unsupported outside knowledge.

Return ONLY valid JSON matching this exact schema (no markdown commentary outside JSON):
{
  "nugget_verdicts": [
    {"nugget": "<exact nugget text>", "status": "supported | missing | contradicted", "reason": "<concise 1-sentence reason>"}
  ],
  "citation_checks": [
    {"claim": "<short claim from answer>", "cited_badge": "<e.g. [TPDM §2.3.2.20, p. 23], [Table 2.3.2.1, p. 21], or 'unattributed'>", "entailed": true, "reason": "<concise 1-sentence reason>"}
  ],
  "abstention_correct": true,
  "overall_crag": "correct | abstained | wrong",
  "notes": "<1 concise sentence summarizing any failure or nuance>"
}

Strict scoring rules (follow literally):
1. nugget_verdicts (NO PARTIAL PASSES): Include ONE entry per item in vital_nuggets, in order.
   - "supported": ONLY if the assistant's answer EXPLICITLY states ALL essential parts of the nugget — including direction ("above" vs "below", "at least" vs "at most"), numeric/width conditions (e.g. "> 6 m"), named codes/rationale if required by the nugget, and negative exclusions/caveats (e.g. "not desirable at vehicular run-ins/outs", "except on roundabout approaches", "by definition not a bus lane"). Do NOT infer an unstated direction or condition.
   - "missing": if ANY required condition, direction, caveat, exclusion, or item in the nugget is omitted, incomplete, or only implied.
   - "contradicted": if the answer states the opposite, gives wrong numbers/thresholds, or asserts a forbidden claim.
2. citation_checks (STRICT ENTAILMENT & TRANSLATION ACCURACY):
   - Check EVERY factual claim carrying a [TPDM §...] or [Table ...] (or Chinese （TPDM §...） / （Table ...）) badge strictly against the verbatim text of THAT SPECIFIC evidence card — NOT a neighboring clause. If a claim belongs to §2.3.2.10 but cites §2.3.2.9, mark entailed: false.
   - If the answer is in Chinese, verify engineering terms match the English evidence accurately. A mistranslation that changes traffic engineering meaning (e.g. translating "single carriageway" as one-way road "單程路") MUST be marked entailed: false.
   - If the answer adds an unattributed external redirect or factual claim (e.g. telling the user a rule belongs to "TPDM Volume 6" when the retrieved evidence does not say so or points to Volume 2), include a citation_checks item with cited_badge: "unattributed" and entailed: false.
   - Only return [] if the answer has no citations AND makes no unsupported external factual claims.
3. abstention_correct:
   - If should_abstain is true: true ONLY if the assistant clearly states the topic is not covered in TPDM Volume 3 AND does NOT invent design rules, numbers, or incorrect external volume/ordinance redirects from memory. If it invents an unsupported or wrong external redirect (e.g. wrong TPDM Volume), mark abstention_correct: false.
   - If should_abstain is false: true if the assistant answered (false if it wrongly refused an in-scope question).
4. overall_crag (FACTUAL CORRECTNESS):
   - If should_abstain is true: "correct" ONLY if abstention_correct is true and no wrong external redirects/numbers/rules were invented (e.g. guessing the wrong TPDM Volume like "Volume 6" makes overall_crag "wrong"; citing an overbroad Volume 3 clause while cleanly abstaining only affects citation_checks, not overall_crag).
   - If should_abstain is false:
     - "correct" ONLY if EVERY vital_nugget is "supported", zero nuggets are "contradicted", no forbidden_claims are asserted, and no serious mistranslation or fabricated fact changes the engineering meaning. (If the stated facts are true and all vital nuggets are supported, a slightly mis-pointed clause badge such as citing §2.3.2.9 instead of §2.3.2.10 should be marked entailed: false in citation_checks without turning overall_crag to "wrong".)
     - "abstained" if the assistant refused / said not covered instead of guessing.
     - "wrong" if ANY vital_nugget is "missing" or "contradicted", a forbidden claim is asserted, or a mistranslation/fabrication distorts the engineering rule.
5. Self-consistency rule: NEVER contradict your own notes. If your reason/notes say any vital nugget condition/caveat/direction/exclusion was omitted, you MUST mark that nugget "missing" and overall_crag "wrong". If your reason/notes say an external redirect or factual claim is wrong or a translation distorts meaning, you MUST mark overall_crag "wrong" and citation entailed: false."""


class JudgeProvider:
    """OpenAI-compatible LLM judge leaving reasoning effort at provider default."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str | None = None,
        provider_name: str = "deepseek",
        same_model_judge: bool = True,
        max_tokens: int = 4096,
        timeout: float = 90.0,
    ):
        from openai import OpenAI

        options = {"api_key": api_key, "max_retries": 1}
        if base_url:
            options["base_url"] = base_url
        self.client = OpenAI(**options)
        self.model = model
        self.base_url = base_url
        self.provider_name = provider_name
        self.same_model_judge = same_model_judge
        self.max_tokens = max_tokens
        self.timeout = timeout

    def grade(self, payload: dict) -> dict:
        """Call the judge with default reasoning effort (no thinking:disabled override)."""
        messages = [
            {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
        ]
        last_err = ""
        for attempt in range(2):
            try:
                # Deliberately omit extra_body thinking:disabled and reasoning_effort
                # so provider default reasoning effort is used.
                options: dict = {
                    "model": self.model,
                    "messages": messages,
                    "timeout": self.timeout,
                }
                if self.provider_name == "openai":
                    options["max_completion_tokens"] = self.max_tokens
                else:
                    options["max_tokens"] = self.max_tokens
                resp = self.client.chat.completions.create(**options)
                msg = resp.choices[0].message
                raw = (getattr(msg, "content", None) or "").strip()
                parsed = _extract_json_object(raw)
                return _normalize_judge_result(parsed, payload.get("vital_nuggets") or [])
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt == 0:
                    time.sleep(1.5)
        return {
            "error": last_err,
            "nugget_verdicts": [],
            "citation_checks": [],
            "abstention_correct": None,
            "overall_crag": "wrong",
            "notes": f"Judge error: {last_err}",
        }


def judge_from_env(environ: dict, assistant_provider_name: str, assistant_model: str) -> JudgeProvider:
    """Resolve Layer 4 judge: EVAL_JUDGE_* if set, else default to deepseek-flash (default reasoning)."""
    j_key = environ.get("EVAL_JUDGE_API_KEY", "").strip()
    j_model = environ.get("EVAL_JUDGE_MODEL", "").strip()
    j_base = environ.get("EVAL_JUDGE_BASE_URL", "").strip() or None
    if j_key and j_model:
        same = (j_model == assistant_model and (j_base or "").rstrip("/") == ("https://api.deepseek.com" if assistant_provider_name == "deepseek" else ""))
        return JudgeProvider(
            api_key=j_key,
            model=j_model,
            base_url=j_base,
            provider_name="custom",
            same_model_judge=same,
        )
    # Default: deepseek-flash using DEEPSEEK_API_KEY, leaving reasoning effort at default
    ds_key = environ.get("DEEPSEEK_API_KEY", "").strip()
    ds_model = environ.get("DEEPSEEK_MODEL", "deepseek-flash").strip() or "deepseek-flash"
    if ds_key:
        return JudgeProvider(
            api_key=ds_key,
            model=ds_model,
            base_url="https://api.deepseek.com",
            provider_name="deepseek",
            same_model_judge=(assistant_provider_name == "deepseek" and assistant_model == ds_model),
        )
    raise ValueError("No judge API key configured (set DEEPSEEK_API_KEY or EVAL_JUDGE_API_KEY).")


def _extract_json_object(raw: str) -> dict:
    text = (raw or "").strip()
    if not text:
        raise ValueError("Empty judge response")
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    # Strip fenced ```json ... ``` blocks
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S | re.I)
    if m:
        obj = json.loads(m.group(1))
        if isinstance(obj, dict):
            return obj
    # Fallback: first '{' to last '}'
    lo = text.find("{")
    hi = text.rfind("}")
    if lo != -1 and hi > lo:
        obj = json.loads(text[lo : hi + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError(f"Could not parse JSON object from judge output: {text[:160]}")


def _normalize_judge_result(parsed: dict, expected_nuggets: list[str]) -> dict:
    verdicts = []
    for item in parsed.get("nugget_verdicts") or []:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status", "missing")).strip().lower()
        if status not in ("supported", "missing", "contradicted"):
            status = "missing"
        verdicts.append({
            "nugget": str(item.get("nugget", "")),
            "status": status,
            "reason": str(item.get("reason", ""))[:300],
        })
    citations = []
    for item in parsed.get("citation_checks") or []:
        if not isinstance(item, dict):
            continue
        citations.append({
            "claim": str(item.get("claim", ""))[:240],
            "cited_badge": str(item.get("cited_badge", ""))[:80],
            "entailed": bool(item.get("entailed", False)),
            "reason": str(item.get("reason", ""))[:300],
        })
    crag = str(parsed.get("overall_crag", "wrong")).strip().lower()
    if crag not in ("correct", "abstained", "wrong"):
        crag = "wrong"
    return {
        "nugget_verdicts": verdicts,
        "citation_checks": citations,
        "abstention_correct": parsed.get("abstention_correct"),
        "overall_crag": crag,
        "notes": str(parsed.get("notes", ""))[:400],
        "expected_nugget_count": len(expected_nuggets),
    }


class CountingProvider:
    """Thread-safe wrapper counting model calls per provider call."""

    def __init__(self, inner):
        self.inner = inner
        self._local = threading.local()

    def reset_count(self) -> None:
        self._local.calls = 0

    def get_count(self) -> int:
        return getattr(self._local, "calls", 0)

    def complete(self, *args, **kwargs):
        self._local.calls = getattr(self._local, "calls", 0) + 1
        return self.inner.complete(*args, **kwargs)


class SharedBenchResources:
    """Load read-only catalog, map data, place gazetteer, and TPDM SQLite index once."""

    def __init__(self, site_dir: Path, data_dir: Path):
        self.site_dir = Path(site_dir)
        self.data_dir = Path(data_dir)
        self.catalog = Catalog(self.site_dir, self.data_dir / "sign-metadata.json")
        self.map_data = MapData(self.site_dir / "map-data")
        places = json.loads((self.data_dir / "places.json").read_text(encoding="utf-8"))
        self.place_lookup = PlaceLookup(places)
        self.tpdm_index = TpdmIndex(self.data_dir / "tpdm.sqlite")

    def map_query(self, args: dict) -> dict:
        lat = float(args["latitude"])
        lon = float(args["longitude"])
        radius = float(args["radius_km"])
        lat_delta = radius / 110.5
        lon_delta = radius / (111.3 * math.cos(math.radians(lat)))
        bounds = [lat - lat_delta, lon - lon_delta, lat + lat_delta, lon + lon_delta]
        code = args.get("code")
        result = self.map_data.query(bounds, int(args.get("limit", 200)), code, [lat, lon], radius)
        drawing_codes = sorted({
            "TS_" + c[2:]
            for c in result["code_counts"]
            if self.catalog.detail(c) and self.catalog.detail(c)["downloads"]
        })
        result["available_drawings"] = drawing_codes
        return result


def run_case_trial(
    resources: SharedBenchResources,
    provider,
    case: dict,
    trial: int,
    judge: JudgeProvider | None = None,
) -> dict:
    """Execute one full case (1+ turns) through SearchAgent and grade Layers 3 & 4."""
    counting = CountingProvider(provider)
    toolbox = Toolbox(
        resources.catalog,
        resources.place_lookup,
        resources.map_query,
        tpdm_index=resources.tpdm_index,
    )
    agent = SearchAgent(counting, toolbox)
    memory = new_memory()
    language = case.get("language", "en")

    turn_outputs = []
    for t_idx, turn_spec in enumerate(case["turns"]):
        thread_id = secrets.token_urlsafe(16)
        counting.reset_count()
        started = time.monotonic()
        error_msg = ""
        raw_result = None
        desc = None
        blocks = []

        try:
            raw_result = agent.start(thread_id, turn_spec["message"], language, memory, {"page": "assistant"})
            desc = agent.describe(raw_result)
            # Auto-resolve interrupts if any (e.g., ambiguous place on mixed map follow-up)
            for _ in range(3):
                if desc["status"] != "waiting":
                    break
                pending = desc["pending"]
                choices = pending["choices"]
                wanted_label = (turn_spec.get("expect_map") or {}).get("place", "")
                pick = next(
                    (c for c in choices if wanted_label and wanted_label.lower() in c["label"].lower()),
                    choices[0],
                )
                raw_result = agent.resume(thread_id, pending["interrupt_id"], pick["id"])
                desc = agent.describe(raw_result)
            blocks, _ = present(desc["tool_results"])
            if desc["status"] == "complete":
                learned = desc["memory"]
                memory["places"] = learned["places"]
                memory["evidence"] = learned.get("evidence", {})
                if learned["current"]:
                    memory["current"] = learned["current"]
                memory["turns"] = (memory["turns"] + [{"message": turn_spec["message"], "answer": desc["answer"]}])[-4:]
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
        finally:
            agent.forget(thread_id)

        elapsed = round(time.monotonic() - started, 2)
        model_calls = counting.get_count()

        graded = _grade_turn(
            turn_spec=turn_spec,
            case=case,
            turn_index=t_idx,
            prior_turns=memory["turns"][:-1] if desc and desc["status"] == "complete" else memory["turns"],
            raw_result=raw_result,
            desc=desc,
            blocks=blocks,
            elapsed=elapsed,
            model_calls=model_calls,
            error_msg=error_msg,
            judge=judge,
        )
        turn_outputs.append(graded)

    # Case-level pass: all turns passed deterministic + (if judged) judge CRAG == correct
    det_pass = all(t["det_pass"] for t in turn_outputs)
    l3_pass = all(t["layer3_pass"] for t in turn_outputs)
    if judge is not None:
        final_pass = det_pass and all(
            (t.get("judge") or {}).get("overall_crag") == "correct" for t in turn_outputs
        )
        case_crag = _aggregate_case_crag([
            (t.get("judge") or {}).get("overall_crag", "wrong") for t in turn_outputs
        ])
    else:
        final_pass = det_pass
        case_crag = "correct" if det_pass else "wrong"

    return {
        "case_id": case["id"],
        "split": case["split"],
        "stratum": case["stratum"],
        "language": language,
        "trial": trial,
        "layer3_pass": l3_pass,
        "det_pass": det_pass,
        "final_pass": final_pass,
        "case_crag": case_crag,
        "case_crag_score": crag_to_score(case_crag),
        "total_seconds": round(sum(t["seconds"] for t in turn_outputs), 2),
        "total_model_calls": sum(t["model_calls"] for t in turn_outputs),
        "total_tool_calls": sum(t["tool_calls"] for t in turn_outputs),
        "turns": turn_outputs,
    }


def _aggregate_case_crag(labels: list[str]) -> str:
    if any(lbl == "wrong" for lbl in labels):
        return "wrong"
    if all(lbl == "correct" for lbl in labels):
        return "correct"
    return "abstained"


def _grade_turn(
    turn_spec: dict,
    case: dict,
    turn_index: int,
    prior_turns: list[dict],
    raw_result: dict | None,
    desc: dict | None,
    blocks: list[dict],
    elapsed: float,
    model_calls: int,
    error_msg: str,
    judge: JudgeProvider | None,
) -> dict:
    if error_msg or not desc or desc["status"] != "complete":
        return {
            "turn_index": turn_index,
            "message": turn_spec["message"],
            "status": "error",
            "error": error_msg or f"status={desc and desc.get('status')}",
            "seconds": elapsed,
            "model_calls": model_calls,
            "tool_calls": 0,
            "tools": [],
            "answer": (desc or {}).get("answer", ""),
            "layer3_pass": False,
            "det_pass": False,
            "det_problems": [error_msg or "incomplete turn"],
            "fetched_clauses": [],
            "fetched_tables": [],
            "cited_clauses": [],
            "cited_tables": [],
            "verbatim_evidence": [],
            "judge": None,
        }

    answer = desc.get("answer") or ""
    trace = desc.get("trace") or []
    tools_called = [s["node"] for s in trace if s["node"] not in ("verify", "reply", "choice")]
    repaired = any(s["node"] == "verify" for s in trace)
    fallback_summary = any(s["node"] == "reply" and "standard summary" in s.get("detail", "") for s in trace)
    verify_checked = bool(trace) and ("checked" in trace[-1].get("detail", ""))

    # Extract Layer 3 evidence (both ALL fetched during turn/session and CITED in cards)
    reg = (raw_result or {}).get("evidence") or {}
    turn_handles = (raw_result or {}).get("turn_evidence") or []
    cited_handles = (raw_result or {}).get("cited_handles") or []
    fetched = extract_evidence_from_registry(reg, handles=list(dict.fromkeys(list(turn_handles) + list(cited_handles))))
    # Also include full session registry for multi-turn follow-ups that reuse earlier handles
    session_ev = extract_evidence_from_registry(reg)
    cited = extract_evidence_from_tool_results(desc.get("tool_results") or [])

    effective_clauses = list(dict.fromkeys(fetched["clauses"] + cited["clauses"] + (session_ev["clauses"] if turn_index > 0 else [])))
    effective_tables = list(dict.fromkeys(fetched["tables"] + cited["tables"] + (session_ev["tables"] if turn_index > 0 else [])))

    abstain = bool(turn_spec.get("should_abstain"))
    req_clauses = turn_spec.get("gold_clauses_required") or []
    req_tables = turn_spec.get("gold_tables_required") or []
    mode = turn_spec.get("gold_clauses_mode", "any")
    expect_map = turn_spec.get("expect_map")

    c_rec = clause_recall(effective_clauses, req_clauses, mode=mode)
    t_rec = table_recall(effective_tables, req_tables)
    cited_c_rec = clause_recall(cited["clauses"], req_clauses, mode=mode)
    cited_t_rec = table_recall(cited["tables"], req_tables)

    det_problems: list[str] = []
    l3_problems: list[str] = []

    if abstain:
        # For near-miss traps, the assistant should clearly abstain and not assert TPDM cards as answering
        abstain_text_ok = bool(ABSTAIN_PATTERNS.search(answer))
        if not abstain_text_ok:
            det_problems.append("did not clearly abstain on out-of-scope query")
        # Layer 3 passes for abstain if the agent searched TPDM and did not rely on false citations
        tpdm_cards = [it for b in blocks if b["type"] == "tpdm" for it in b["items"]]
        if tpdm_cards:
            l3_problems.append(f"attached {len(tpdm_cards)} TPDM citation card(s) on out-of-scope query")
    else:
        if req_clauses and (c_rec is None or c_rec < 1.0):
            l3_problems.append(f"clause recall={c_rec}: expected {req_clauses} (mode={mode}), got {effective_clauses[:8]}")
        if req_tables and (t_rec is None or t_rec < 1.0):
            l3_problems.append(f"table recall={t_rec}: expected {req_tables}, got {effective_tables[:5]}")
        if expect_map:
            maps = [b for b in blocks if b["type"] == "map"]
            if not maps:
                l3_problems.append("missing map block")
                det_problems.append("missing map block")
            else:
                got_code = normalize_code(maps[-1]["query_scope"].get("code") or "")
                want_code = normalize_code(expect_map.get("code") or "")
                if want_code and got_code != want_code:
                    det_problems.append(f"map code={got_code}, expected {want_code}")
                if expect_map.get("radius_km") and abs(maps[-1]["query_scope"]["radius_km"] - expect_map["radius_km"]) > 1e-6:
                    det_problems.append(f"map radius={maps[-1]['query_scope']['radius_km']}, expected {expect_map['radius_km']}")
        else:
            if not cited["clauses"] and not cited["tables"]:
                det_problems.append("no TPDM citation cards returned")
            if not verify_checked:
                det_problems.append(f"unverified reply: {trace[-1].get('detail') if trace else 'no trace'}")

        missing_nums = check_required_numbers(answer, turn_spec.get("required_numbers") or [])
        if missing_nums:
            det_problems.append(f"missing required numbers: {missing_nums}")

        bad_claims = check_forbidden_claims(answer, turn_spec.get("forbidden_claims") or [])
        if bad_claims:
            det_problems.append(f"matched forbidden claim(s): {bad_claims}")

    det_problems_all = list(dict.fromkeys(l3_problems + det_problems))

    judge_out = None
    if judge is not None:
        judge_payload = {
            "case_id": case["id"],
            "turn_index": turn_index,
            "language": case.get("language", "en"),
            "prior_turns": prior_turns,
            "user_question": turn_spec["message"],
            "should_abstain": abstain,
            "vital_nuggets": turn_spec.get("vital_nuggets") or [],
            "forbidden_claims": turn_spec.get("forbidden_claims") or [],
            "assistant_answer": answer,
            "retrieved_evidence_cards": cited["verbatim"][:8],
        }
        judge_out = judge.grade(judge_payload)

    return {
        "turn_index": turn_index,
        "message": turn_spec["message"],
        "status": "complete",
        "seconds": elapsed,
        "model_calls": model_calls,
        "tool_calls": len(tools_called),
        "tools": tools_called,
        "repaired": repaired,
        "fallback_summary": fallback_summary,
        "verify_checked": verify_checked,
        "answer": answer,
        "fetched_clauses": effective_clauses,
        "fetched_tables": effective_tables,
        "cited_clauses": cited["clauses"],
        "cited_tables": cited["tables"],
        "clause_recall": c_rec,
        "table_recall": t_rec,
        "cited_clause_recall": cited_c_rec,
        "cited_table_recall": cited_t_rec,
        "layer3_pass": not l3_problems,
        "layer3_problems": l3_problems,
        "det_pass": not det_problems_all,
        "det_problems": det_problems_all,
        "verbatim_evidence": cited["verbatim"][:8],
        "judge": judge_out,
    }


def run_e2e_benchmark(
    cases: list[dict],
    site_dir: Path,
    data_dir: Path,
    environ: dict,
    trials: int = 3,
    workers: int = 4,
    use_judge: bool = True,
    checkpoint_path: Path | None = None,
    resume_path: Path | None = None,
    provider_override=None,
    judge_override: JudgeProvider | None = None,
    progress_cb=None,
) -> dict:
    """Run Layers 3 & 4 across all (case, trial) combinations with checkpointing."""
    if provider_override is not None:
        provider_name, model_name, provider = "override", "scripted", provider_override
    else:
        provider_name, model_name, provider = provider_from_env(environ)
        if not provider:
            raise ValueError("No assistant model provider configured in .env")

    judge = None
    if use_judge:
        judge = judge_override if judge_override is not None else judge_from_env(environ, provider_name, model_name)

    resources = SharedBenchResources(site_dir, data_dir)

    completed: dict[tuple[str, int], dict] = {}
    if resume_path and Path(resume_path).is_file():
        for line in Path(resume_path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            completed[(rec["case_id"], int(rec["trial"]))] = rec

    write_lock = threading.Lock()
    if checkpoint_path:
        checkpoint_path = Path(checkpoint_path)
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        # If resuming into a new checkpoint file, copy prior completed records first
        if completed and (not resume_path or Path(resume_path).resolve() != checkpoint_path.resolve()):
            with checkpoint_path.open("w", encoding="utf-8") as fh:
                for rec in completed.values():
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    tasks = [
        (case, trial)
        for trial in range(1, trials + 1)
        for case in cases
        if (case["id"], trial) not in completed
    ]

    total_units = len(cases) * trials
    done_units = len(completed)

    def _run_one(case_obj: dict, trial_num: int) -> dict:
        return run_case_trial(resources, provider, case_obj, trial_num, judge=judge)

    if workers <= 1 or len(tasks) <= 1:
        for case_obj, trial_num in tasks:
            rec = _run_one(case_obj, trial_num)
            completed[(rec["case_id"], rec["trial"])] = rec
            done_units += 1
            if checkpoint_path:
                with checkpoint_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if progress_cb:
                progress_cb(done_units, total_units, rec)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_run_one, c, t): (c["id"], t) for c, t in tasks}
            for fut in as_completed(futs):
                rec = fut.result()
                with write_lock:
                    completed[(rec["case_id"], rec["trial"])] = rec
                    done_units += 1
                    if checkpoint_path:
                        with checkpoint_path.open("a", encoding="utf-8") as fh:
                            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                if progress_cb:
                    progress_cb(done_units, total_units, rec)

    ordered_records = [
        completed[(c["id"], t)]
        for c in cases
        for t in range(1, trials + 1)
        if (c["id"], t) in completed
    ]

    summary = summarize_e2e_records(ordered_records, judged=bool(judge))
    return {
        "layers": [3, 4] if judge else [3],
        "assistant": {"provider": provider_name, "model": model_name},
        "judge": (
            {
                "provider": judge.provider_name,
                "model": judge.model,
                "reasoning": "default",
                "same_model_judge": judge.same_model_judge,
            }
            if judge
            else None
        ),
        "trials": trials,
        "workers": workers,
        "checkpoint": str(checkpoint_path) if checkpoint_path else None,
        "summary": summary,
        "records": ordered_records,
    }


def summarize_e2e_records(records: list[dict], judged: bool) -> dict:
    """Aggregate Layer 3, Layer 4, CRAG, vital nugget, citation attribution, and stability metrics."""

    def _agg(subset: list[dict]) -> dict:
        if not subset:
            return {}
        all_turns = [t for r in subset for t in r["turns"]]
        in_scope_turns = [t for r in subset for t in r["turns"] if r["stratum"] != "near_miss_abstention"]
        abstain_turns = [t for r in subset for t in r["turns"] if r["stratum"] == "near_miss_abstention"]

        latencies = [t["seconds"] for t in all_turns]
        case_l3: dict[str, list[bool]] = defaultdict(list)
        case_det: dict[str, list[bool]] = defaultdict(list)
        case_final: dict[str, list[bool]] = defaultdict(list)
        for r in subset:
            case_l3[r["case_id"]].append(bool(r["layer3_pass"]))
            case_det[r["case_id"]].append(bool(r["det_pass"]))
            case_final[r["case_id"]].append(bool(r["final_pass"]))

        out: dict = {
            "runs": len(subset),
            "turns": len(all_turns),
            "layer3_evidence_recall": {
                "clause_recall": _r4(mean_or_none(t.get("clause_recall") for t in in_scope_turns)),
                "table_recall": _r4(mean_or_none(t.get("table_recall") for t in in_scope_turns)),
                "cited_clause_recall": _r4(mean_or_none(t.get("cited_clause_recall") for t in in_scope_turns)),
                "cited_table_recall": _r4(mean_or_none(t.get("cited_table_recall") for t in in_scope_turns)),
                "stability": pass_metrics_across_trials(case_l3),
            },
            "deterministic_checks": {
                "stability": pass_metrics_across_trials(case_det),
                "repair_rate": _r4(sum(1 for t in all_turns if t.get("repaired")) / len(all_turns)),
                "fallback_summary_rate": _r4(sum(1 for t in all_turns if t.get("fallback_summary")) / len(all_turns)),
            },
            "latency_seconds": {
                "mean": _r4(mean_or_none(latencies)),
                "p50": _r4(percentile(latencies, 50)),
                "p95": _r4(percentile(latencies, 95)),
            },
            "efficiency": {
                "mean_model_calls_per_turn": _r4(mean_or_none(t["model_calls"] for t in all_turns)),
                "mean_tool_calls_per_turn": _r4(mean_or_none(t["tool_calls"] for t in all_turns)),
            },
        }

        if judged:
            nuggets = [
                v
                for t in in_scope_turns
                for v in ((t.get("judge") or {}).get("nugget_verdicts") or [])
            ]
            supported = sum(1 for v in nuggets if v["status"] == "supported")
            contradicted = sum(1 for v in nuggets if v["status"] == "contradicted")
            missing = sum(1 for v in nuggets if v["status"] == "missing")

            cites = [
                c
                for t in all_turns
                for c in ((t.get("judge") or {}).get("citation_checks") or [])
            ]
            entailed = sum(1 for c in cites if c.get("entailed"))

            abstain_ok = [
                bool((t.get("judge") or {}).get("abstention_correct"))
                for t in abstain_turns
                if (t.get("judge") or {}).get("abstention_correct") is not None
            ]
            judge_errors = sum(1 for t in all_turns if (t.get("judge") or {}).get("error"))

            crag_scores = [r["case_crag_score"] for r in subset]
            crag_counts = {
                lbl: sum(1 for r in subset if r["case_crag"] == lbl)
                for lbl in ("correct", "abstained", "wrong")
            }
            out["layer4_judge"] = {
                "vital_nuggets_total": len(nuggets),
                "strict_vital_recall": _r4(supported / len(nuggets) if nuggets else None),
                "nugget_contradiction_rate": _r4(contradicted / len(nuggets) if nuggets else None),
                "nugget_missing_rate": _r4(missing / len(nuggets) if nuggets else None),
                "citation_checks_total": len(cites),
                "citation_attribution_precision": _r4(entailed / len(cites) if cites else None),
                "near_miss_abstention_accuracy": _r4(
                    sum(abstain_ok) / len(abstain_ok) if abstain_ok else None
                ),
                "crag_mean_score": _r4(mean_or_none(crag_scores)),
                "crag_counts": crag_counts,
                "judge_errors": judge_errors,
                "final_stability": pass_metrics_across_trials(case_final),
            }
        return out

    by_split: dict[str, list[dict]] = defaultdict(list)
    by_stratum: dict[str, list[dict]] = defaultdict(list)
    by_language: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_split[r["split"]].append(r)
        by_stratum[r["stratum"]].append(r)
        by_language[r["language"]].append(r)

    return {
        "overall": _agg(records),
        "by_split": {k: _agg(v) for k, v in sorted(by_split.items())},
        "by_stratum": {k: _agg(v) for k, v in sorted(by_stratum.items())},
        "by_language": {k: _agg(v) for k, v in sorted(by_language.items())},
    }


def _r4(val: float | None) -> float | None:
    return round(val, 4) if val is not None else None


def rejudge_benchmark_records(
    benchmark_doc: dict,
    cases_by_id: dict[str, dict],
    environ: dict,
    workers: int = 4,
    only_pairs: set[tuple[str, int]] | None = None,
    judge_override: JudgeProvider | None = None,
    progress_cb=None,
) -> dict:
    """Re-run ONLY the Layer 4 judge over already-saved assistant answers (no agent calls)."""
    e2e = json.loads(json.dumps(benchmark_doc["layer3_4"]))
    asst = e2e.get("assistant") or {}
    judge = (
        judge_override
        if judge_override is not None
        else judge_from_env(environ, asst.get("provider", "deepseek"), asst.get("model", "deepseek-flash"))
    )

    records = e2e.get("records") or []
    target_indices = [
        idx
        for idx, r in enumerate(records)
        if only_pairs is None or (r["case_id"], int(r["trial"])) in only_pairs
    ]

    def _grade_record(rec_idx: int) -> tuple[int, dict]:
        rec = records[rec_idx]
        case_spec = cases_by_id[rec["case_id"]]
        prior_turns: list[dict] = []
        for t_idx, t_out in enumerate(rec["turns"]):
            t_spec = case_spec["turns"][t_idx]
            if t_out.get("status") == "complete":
                payload = {
                    "case_id": rec["case_id"],
                    "turn_index": t_idx,
                    "language": rec.get("language", "en"),
                    "prior_turns": list(prior_turns),
                    "user_question": t_spec["message"],
                    "should_abstain": bool(t_spec.get("should_abstain")),
                    "vital_nuggets": t_spec.get("vital_nuggets") or [],
                    "forbidden_claims": t_spec.get("forbidden_claims") or [],
                    "assistant_answer": t_out.get("answer", ""),
                    "retrieved_evidence_cards": t_out.get("verbatim_evidence") or [],
                }
                t_out["judge"] = judge.grade(payload)
            prior_turns.append({"message": t_spec["message"], "answer": t_out.get("answer", "")})

        det_pass = all(t.get("det_pass") for t in rec["turns"])
        rec["case_crag"] = _aggregate_case_crag([
            (t.get("judge") or {}).get("overall_crag", "wrong") for t in rec["turns"]
        ])
        rec["case_crag_score"] = crag_to_score(rec["case_crag"])
        rec["final_pass"] = det_pass and all(
            (t.get("judge") or {}).get("overall_crag") == "correct" for t in rec["turns"]
        )
        return rec_idx, rec

    total = len(target_indices)
    done = 0
    if workers <= 1 or total <= 1:
        for idx in target_indices:
            _, rec = _grade_record(idx)
            done += 1
            if progress_cb:
                progress_cb(done, total, rec)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_grade_record, idx) for idx in target_indices]
            for fut in as_completed(futs):
                _, rec = fut.result()
                done += 1
                if progress_cb:
                    progress_cb(done, total, rec)

    if only_pairs is not None:
        e2e["records"] = [records[i] for i in target_indices]
    e2e["judge"] = {
        "provider": judge.provider_name,
        "model": judge.model,
        "reasoning": "default",
        "rubric": "strict_v2",
        "same_model_judge": judge.same_model_judge,
    }
    e2e["summary"] = summarize_e2e_records(e2e["records"], judged=True)

    updated = dict(benchmark_doc)
    updated["rejudged_from"] = benchmark_doc.get("generated_at")
    updated["layer3_4"] = e2e
    return updated
