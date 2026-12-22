# ADR-002: Bounded LangGraph State Machine with Opaque Handles & Verify Gate

- **Status:** Accepted
- **Scope:** `src/svg2dxf/server/search_agent.py`, `src/svg2dxf/server/tools.py`, `src/svg2dxf/server/agent.py`

## Context

Traffic engineering queries combine multi-step lookups (resolving ambiguous places, comparing two districts, looking up paired signs and road markings across multiple TPDM chapters) with strict zero-hallucination requirements: invented coordinates, wrong counts, fabricated PDF page numbers, or answering out-of-scope questions from model memory destroy user trust.

## Decision

Implement a single bounded **LangGraph `StateGraph`** (`START → model ⇄ tools (⇄ choose) → verify → finish → END`) enforcing three invariants:

1. **Opaque Session Handles:** The LLM never touches raw coordinates or PDF page numbers. `resolve_place` issues handles (`p1`, `p2`); TPDM tools issue evidence handles (`c1`, `t1`). Only registered handles are accepted by downstream tools and expanded deterministically into authoritative badges in `_finish()`.
2. **Hard Runtime Budgets:** Cap every turn at `MAX_MODEL_CALLS = 10`, `MAX_TOOL_CALLS = 12`, `MAX_CALLS_PER_STEP = 5`, `MAX_REPAIR_ATTEMPTS = 1`, and `TURN_SECONDS = 90`, with HITL `interrupt()` suspending execution cleanly without counting human wait time against the timer.
3. **Deterministic `_verify()` Gate + Bounded 1× Repair:** Every draft is verified against trusted sources for valid handles, mandatory citations, numeric grounding (`unsupported_numbers()`), clean abstention (`ABSTAIN_REPLY_RE`), and concise length. Failed drafts are never added to the trusted number pool; persistent failures fall back to deterministic bilingual `_summary()`.

## Consequences

- **Positive:** Eliminates fabricated coordinates and page numbers structurally; achieves `97.1%` deterministic `pass@1`, `0.0%` fallback summary rate, `0.0%` vital contradictions, and `100.0%` near-miss abstention on the 68-case v2.0 benchmark.
- **Negative / Trade-offs:** Adds an average `16.0%` single-repair pass rate when drafts omit a handle, emit a computed percentage, or exceed soft brevity thresholds; requires maintaining explicit number-exemption rules (`km`/`m` conversions, verified catalog codes, `Volume 3` literal).

## Rejected Alternatives

- **Single-Shot Fixed Query Pipeline:** Cannot handle multi-hop cross-chapter lookups, multi-place comparisons, or mid-turn disambiguation.
- **Multi-Agent Swarm (Planner + Researcher + Critic LLMs):** Multiplies token latency and cost (`2–3×`) while still requiring a deterministic verification gate for numeric/citation guarantees.
