# How the AI Plans & Checks Answers

Instead of letting an AI answer freely from memory, the assistant runs inside a **step-by-step workflow with strict limits**. Every question follows five clear stages — plan, look up official data, pause for your confirmation if needed, fact-check the draft, and build the final answer cards.

![Plain-language Assistant Workflow flowchart: Start to AI Thinks, Look Up Data, Ask User, Fact Check with 1 retry max, and Build Answer](../../assets/images/agent-loop.svg#only-light)
![Plain-language Assistant Workflow flowchart: Start to AI Thinks, Look Up Data, Ask User, Fact Check with 1 retry max, and Build Answer](../../assets/images/agent-loop-dark.svg#only-dark)

---

## 1. The Five Stages of Every Answer

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">WF</div>
<div>
<div class="hk-diagram-card__title">Step-by-Step Answer Workflow</div>
<div class="hk-diagram-card__sub">How every question moves from planning to lookup, optional user choice, automatic fact-check, and final display</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>AI Planner</span>
<span><i class="hk-dot hk-dot--teal"></i>Data Lookup</span>
<span><i class="hk-dot hk-dot--purple"></i>Ask You</span>
<span><i class="hk-dot hk-dot--amber"></i>Fact-Check</span>
<span><i class="hk-dot hk-dot--green"></i>Final Reply</span>
</div>
</div>
<div class="hk-diagram-card__body" markdown="1">

```mermaid
stateDiagram-v2
    classDef ai fill:#2563eb24,stroke:#3b82f6,stroke-width:2px,font-weight:bold
    classDef tool fill:#0e8a7d26,stroke:#14b8a6,stroke-width:2px,font-weight:bold
    classDef hitl fill:#7c3aed26,stroke:#8b5cf6,stroke-width:2px,font-weight:bold
    classDef check fill:#d9770626,stroke:#f59e0b,stroke-width:2px,font-weight:bold
    classDef done fill:#16a34a26,stroke:#22c55e,stroke-width:2px,font-weight:bold

    state "1. Plan — AI decides next lookup or writes draft" as model
    state "2. Look Up — Runs official data searches" as tools
    state "3. Ask You — Pauses when matches are ambiguous" as choose
    state "4. Fact-Check — Verifies numbers & citations" as verify
    state "5. Format — Adds verified badges & cards" as finish

    [*] --> model
    model --> tools: needs more data
    model --> verify: draft ready
    tools --> choose: multiple matches found
    tools --> verify: step limit reached (10 max)
    tools --> model: return data to AI
    choose --> tools: you pick a choice
    verify --> model: issue found (1 fix retry max)
    verify --> finish: passed or retry used
    finish --> [*]

    class model ai
    class tools tool
    class choose hitl
    class verify check
    class finish done
```

</div>
</div>

### What Each Stage Does

1. **Plan:** The AI reads your question and decides whether to look up the manual, check a place, count nearby signs, or write its draft answer.
2. **Look Up:** Runs the chosen official searches (up to **12 lookups** per question) and saves short reference codes (`p1` for places, `c1` for clauses, `t1` for tables) so the AI never handles raw coordinates or page numbers.
3. **Ask You (only when needed):** If a place name or sign description matches multiple items, the workflow pauses and lets you pick the exact one you meant.
4. **Fact-Check:** Automatically verifies that every citation code exists, every number comes from verified tool data (or your own question), out-of-scope refusals stay clean, and replies stay concise. If something fails, the AI gets **at most one retry** to fix its wording.
5. **Format:** Replaces short codes like `[c1]` with official badges like `[TPDM §2.3.2.6–2.3.2.18, pp. 20–22]`, attaches fixed data cards and download links, and falls back to a safe data-generated summary if a retry still fails.

---

## 2. Built-In Time and Step Limits

To keep responses fast, predictable, and affordable, every turn has hard safety caps:

- **Maximum 10 AI thinking steps** and **12 data lookups** per question (enough for cross-chapter rules or comparing two Hong Kong districts, without endless loops).
- **Maximum 1 automatic fix attempt** if the fact-check spots a problem.
- **90-second active time limit** per question — and if the assistant pauses to ask you to pick a place or sign, **your thinking time never counts against that 90 seconds**.

---

## 3. How Pausing and Resuming Works

When a name like *Tuen Mun* matches several places, the assistant saves its exact place in the workflow, shows you numbered pins on a mini-map, and waits for your click:

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">PR</div>
<div>
<div class="hk-diagram-card__title">Pausing for Your Choice &amp; Resuming</div>
<div class="hk-diagram-card__sub">Two-step flow showing how the app pauses when a place is ambiguous and resumes cleanly after your click</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--purple"></i>Phase 1 · Search &amp; Pause</span>
<span><i class="hk-dot hk-dot--green"></i>Phase 2 · Your Click &amp; Finish</span>
<span><i class="hk-dot hk-dot--amber"></i>Screen Note</span>
</div>
</div>
<div class="hk-diagram-card__body" markdown="1">

```mermaid
sequenceDiagram
    autonumber
    participant UI as Your Browser
    participant API as Local Server
    participant WF as AI Workflow
    participant DB as Saved Chats

    rect rgba(124, 58, 237, 0.08)
        UI->>API: Send question ("Stop signs near Tuen Mun")
        API->>WF: Start workflow
        WF->>WF: Look up place "Tuen Mun"
        Note over WF: Multiple places match -> pause for user choice
        WF-->>API: Return candidate list (waiting)
        API->>DB: Save waiting question & choices
        API-->>UI: Show numbered choices + mini-map pins
    end

    Note over UI: You inspect the pins and click the location you want

    rect rgba(24, 134, 75, 0.08)
        UI->>API: Send your selected option
        API->>WF: Resume workflow with fresh 90 s timer
        WF->>WF: Count signs -> write draft -> fact-check -> format
        WF-->>API: Verified answer + map & download cards
        API->>DB: Save completed turn & updated chat memory
        API-->>UI: Display final answer
    end
```

</div>
</div>

If you restart the app while a choice prompt is still open, the assistant automatically marks that unfinished question as cancelled with a clear note on startup so you never get stuck with dead buttons.

---

## 4. Supported AI Providers

The assistant works with multiple AI providers configured in `.env`:

- **DeepSeek (default):** Uses high-reasoning mode automatically for multi-step design-rule questions.
- **OpenAI:** Standard OpenAI chat models such as `gpt-4.1-mini`.
- **Vercel AI Gateway:** Routes to models via `provider/model` format.
- **Custom / Local Server:** Any OpenAI-compatible service (such as local Ollama or vLLM) that supports multi-step tool calls.

If an AI model occasionally produces malformed tool arguments, the assistant sends back a gentle correction message instead of crashing so the AI can try again cleanly.

---

??? info "Technical details: LangGraph StateGraph schema, constants, and provider config"

    ### Node Implementation (`src/svg2dxf/server/search_agent.py`)

    `SearchAgent.__init__()` compiles a 5-node LangGraph `StateGraph(AgentState)` backed by `InMemorySaver`:

    | Node | Function | Exact Behavior |
    | --- | --- | --- |
    | `model` | `_model(state)` | Caps single HTTP call at `min(45, remaining)` s. Sets `final=True` (`tool_choice="none"`) during repair, when `model_calls >= MAX_MODEL_CALLS - 1` (`9`), or when `tool_calls >= 12`. Caps tool calls per step at `MAX_CALLS_PER_STEP = 5`. Preserves DeepSeek `reasoning_content`. |
    | `tools` | `_tools(state)` | Iterates `calls[cursor:]` sequentially via `Toolbox.run()`, enforces `MAX_TOOL_CALLS = 12`, updates `places`/`evidence`/`turn_evidence`/`tpdm_hits`, and routes to `choose` immediately if `outcome.pending` is set. |
    | `choose` | `_choose(state)` | Calls LangGraph `interrupt({"kind", "question", "choices"})`. On `Command(resume=choice_id)`, calls `Toolbox.chosen()`, injects the `role: "tool"` observation for `calls[cursor]`, advances `cursor`, and loops back to `tools`. |
    | `verify` | `_verify(state)` | Runs deterministic citation, number, abstention, and brevity checks. On first failure (with >4 s left), appends a targeted correction message and routes back to `model` with `final=True` (`repair_attempts += 1`). |
    | `finish` | `_finish(state)` | Expands `[c1]`/`[t1]` via `_expand_handles()`, suppresses TPDM cards on clean abstentions, falls back to deterministic bilingual `_summary()` if unverified, caps reply length (`2,400` chars TPDM / `600` chars map-only), and orders UI cards. |

    ### `AgentState` Fields & Hard Limits

    | Constant / Field | Value / Type | Role |
    | --- | --- | --- |
    | `MAX_MODEL_CALLS` / `MAX_TOOL_CALLS` / `MAX_CALLS_PER_STEP` | `10` / `12` / `5` | Per-turn planner & tool budgets |
    | `MAX_REPAIR_ATTEMPTS` / `TURN_SECONDS` / `recursion_limit` | `1` / `90` / `64` | Bounded self-repair, turn timeout (fits Gunicorn `100s` & Nginx `105s`), and graph safety ceiling |
    | `MEMORY_PLACES` / `MEMORY_EVIDENCE` / `MEMORY_TURNS` | `12` / `12` / `4` | Rolling session context limits |
    | `turn_start_idx` | `int` | Ensures `_verify()` never reads failed draft turns into the trusted number pool |
    | `started` | `float` | Monotonic clock reset inside `resume()` so HITL wait time is excluded |
    | Orphan recovery | `SessionStore.cleanup_orphaned_waiting()` | Transitions stale `waiting` rows to `cancelled` on restart when RAM `InMemorySaver` clears |

    ### Provider Adapter Parameters (`src/svg2dxf/server/agent.py`)

    | `AI_PROVIDER` | Default Model | Base URL | Token / Reasoning Settings |
    | --- | --- | --- | --- |
    | `deepseek` *(default)* | `deepseek-flash` | `https://api.deepseek.com` | `max_tokens=4096`, `reasoning_effort="high"`, `extra_body={"thinking": {"type": "enabled"}}`; preserves `reasoning_content` |
    | `openai` | `gpt-4.1-mini` | OpenAI default | `max_completion_tokens=800`, `parallel_tool_calls=False`; strips `reasoning_content` |
    | `vercel` | *(required `provider/model`)* | `https://ai-gateway.vercel.sh/v1` | `max_completion_tokens=800`, `parallel_tool_calls=False` |
    | `custom` | *(required)* | `CUSTOM_API_BASE_URL` | `max_tokens=800`; validates HTTP(S) URL without `/chat/completions` |
