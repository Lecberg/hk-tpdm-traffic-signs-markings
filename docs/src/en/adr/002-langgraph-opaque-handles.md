# Why Step-by-Step Verification

## The Challenge

Real traffic-engineering questions often take several steps — clearing up an ambiguous place name, comparing two Hong Kong districts, or checking signs in Chapter 2 alongside road markings in Chapter 5. At the same time, even one invented coordinate, wrong sign count, fake PDF page number, or confident guess on an out-of-scope question destroys trust.

## What We Chose

We run the AI inside a **bounded step-by-step workflow with reference codes and automatic fact-checking**:

1. **Short reference codes instead of raw coordinates or pages:** The AI receives safe short IDs (`p1` for a verified place, `c1` for a manual clause, `t1` for a table). It never types raw GPS coordinates or PDF page numbers from memory; the server fills in exact official citations automatically.
2. **Hard step and time limits:** Every turn is capped at 10 AI steps, 12 lookups, 1 automatic fix retry, and 90 seconds of active processing — pausing cleanly without running down the clock whenever it asks you to pick a match.
3. **Automatic fact-check before display:** Checks that every citation is real, every number matches verified tool data (or your prompt), out-of-scope refusals stay clean, and summaries stay concise. If a retry still has a factual error, the app falls back to a safe data-generated summary.

## Benefits & Trade-Offs

- **Benefits:** Makes invented coordinates and fake page numbers structurally impossible; reached **0.0%** factual contradictions, **100.0%** out-of-scope refusal accuracy, and **0.0%** template fallbacks in our 68-question test.
- **Trade-offs:** Roughly **16%** of answers trigger the quick 1-retry check (for example, when a draft forgets a citation tag or runs slightly over the concise length cap), and we maintain explicit number rules (such as allowing `km` ↔ `m` conversions).

## Other Options We Considered

- **Fixed one-step search pipeline:** Cannot compare two places, follow cross-chapter links, or pause to ask you which Tuen Mun location you meant.
- **Multiple competing AI agents (planner + researcher + critic):** Doubles or triples wait time and API cost while still needing an automatic number and citation check at the end.

??? info "Technical details: ADR-002 record & source scope"

    - **Status:** Accepted (`ADR-002: Bounded LangGraph State Machine with Opaque Handles & Verify Gate`)
    - **Scope:** `src/svg2dxf/server/search_agent.py`, `src/svg2dxf/server/tools.py`, `src/svg2dxf/server/agent.py`
    - **Implementation summary:** Single LangGraph `StateGraph` (`START → model ⇄ tools (⇄ choose) → verify → finish → END`), constants `MAX_MODEL_CALLS = 10`, `MAX_TOOL_CALLS = 12`, `MAX_CALLS_PER_STEP = 5`, `MAX_REPAIR_ATTEMPTS = 1`, `TURN_SECONDS = 90`, HITL `interrupt()`, `_verify()` (`unsupported_numbers()`, `ABSTAIN_REPLY_RE`), and deterministic `_summary()` fallback. Achieves `97.1%` deterministic `pass@1` on benchmark v2.0.
