# LangGraph Agent Loop

The core reasoning engine (`src/svg2dxf/server/search_agent.py`) models the LLM as a **probabilistic planner inside a deterministic LangGraph state machine**. Rather than letting the model emit unverified prose or execute unbounded tool loops, every turn transitions through five explicit nodes with hard runtime budgets.

![Plain-language Assistant Agent Loop flowchart](../../assets/images/agent-loop.svg#only-light)
![Plain-language Assistant Agent Loop flowchart](../../assets/images/agent-loop-dark.svg#only-dark)

---

## 1. State Graph Topology

`SearchAgent.__init__()` compiles a five-node `StateGraph(AgentState)` backed by `InMemorySaver`:

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">SG</div>
<div>
<div class="hk-diagram-card__title">State Graph Topology (LangGraph StateGraph)</div>
<div class="hk-diagram-card__sub">Formal state transitions color-matched to the plain-language Agent Loop SVG above</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>AI Model</span>
<span><i class="hk-dot hk-dot--teal"></i>Tools</span>
<span><i class="hk-dot hk-dot--purple"></i>HITL Pause</span>
<span><i class="hk-dot hk-dot--amber"></i>Verify</span>
<span><i class="hk-dot hk-dot--green"></i>Finish</span>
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

    state "model — LLM Planner" as model
    state "tools — 8-Tool Executor" as tools
    state "choose — HITL interrupt()" as choose
    state "verify — Deterministic Check" as verify
    state "finish — Expand & Format UI" as finish

    [*] --> model
    model --> tools: calls non-empty
    model --> verify: no tool calls (draft ready)
    tools --> choose: outcome.pending set (HITL)
    tools --> verify: model_calls >= MAX_MODEL_CALLS (10)
    tools --> model: more tool steps allowed
    choose --> tools: Command(resume=choice_id)
    verify --> model: verify_error (<= 1 bounded repair)
    verify --> finish: verified or repair exhausted
    finish --> [*]

    class model ai
    class tools tool
    class choose hitl
    class verify check
    class finish done
```

</div>
</div>

### Node Responsibilities

| Node | Function | Exact Behavior |
| --- | --- | --- |
| **`model`** | `_model(state)` | Enforces remaining turn time (caps single HTTP call at `min(45, remaining)` seconds). Sets `final=True` (`tool_choice="none"`) when repairing, at `model_calls >= 9` (`MAX_MODEL_CALLS - 1`), or when `tool_calls >= 12`. Truncates emitted tool calls to `MAX_CALLS_PER_STEP = 5`. Preserves `reasoning_content` on assistant tool-call messages when returned by DeepSeek. |
| **`tools`** | `_tools(state)` | Iterates through `calls[cursor:]` sequentially. Enforces `MAX_TOOL_CALLS = 12` (excess calls return an error observation instead of crashing). Calls `Toolbox.run()`, appends trace lines, updates `places` / `evidence` / `turn_evidence` / `tpdm_hits`, and pauses immediately if `outcome.pending` is returned. |
| **`choose`** | `_choose(state)` | Invokes LangGraph `interrupt({"kind", "question", "choices"})`, suspending the graph until the user clicks a candidate. On resume, calls `Toolbox.chosen()`, injects the synthetic `role: "tool"` observation for `calls[cursor]`, advances `cursor`, and loops back to `tools` to finish any remaining tool calls in the batch. |
| **`verify`** | `_verify(state)` | Runs deterministic citation, number, abstention, and brevity checks. On first failure (with >4 s remaining), appends a targeted correction message and routes back to `model` with `final=True` (`repair_attempts += 1`). |
| **`finish`** | `_finish(state)` | Expands `[c1]`/`[t1]` handles to formatted badges (`_expand_handles()`), suppresses TPDM cards on clean abstentions, falls back to deterministic bilingual `_summary()` if unverified, caps reply length (`2,400` chars TPDM / `600` chars map-only), and assembles final card order. |

---

## 2. `AgentState` Schema & Execution Budgets

Every graph invocation maintains an explicit `AgentState` (`TypedDict`):

| State Field | Type | Purpose |
| --- | --- | --- |
| `messages` | `list[dict]` | OpenAI-format message transcript (`system`, prior 4 turns, user message, assistant/tool exchanges, optional repair instruction) |
| `calls`, `cursor` | `list`, `int` | Pending tool calls from the latest `model` turn and current execution index (enables resuming mid-batch after `choose`) |
| `places`, `evidence` | `dict`, `dict` | Session-scoped registries mapping opaque handles (`p1`, `current`, `map_point`; `c1`, `t1`) to verified server objects |
| `turn_evidence` | `list[str]` | Ordered list of TPDM handles fetched during the *current* turn (fallback card pool if reply used standard summary) |
| `tpdm_used`, `tpdm_hits` | `bool`, `int` | Tracks whether TPDM tools ran and whether any clauses/tables matched (drives mandatory citation checks) |
| `results`, `trace` | `list`, `list` | Full tool card payloads for `presentation.py` and step-by-step execution trace shown in **How it ran** |
| `model_calls`, `tool_calls`, `repair_attempts` | `int` | Hard budget counters enforced across nodes |
| `turn_start_idx` | `int` | Index in `messages` where the current user turn starts — ensures `_verify()` never reads failed draft messages as trusted number sources |
| `started` | `float` | Monotonic timestamp; reset on `resume()` so human thinking time never penalizes the post-resume budget |

### Hard Runtime Limits (`search_agent.py`)

| Constant | Value | Rationale |
| --- | --- | --- |
| `MAX_MODEL_CALLS` | `10` | Allows multi-hop cross-chapter TPDM retrieval + catalog lookup + synthesis + 1 reserved repair call (`final=True` on call 10) |
| `MAX_TOOL_CALLS` | `12` | Caps external/index fan-out per turn while supporting multi-place comparisons and multi-clause expansions |
| `MAX_CALLS_PER_STEP` | `5` | Prevents single-turn tool spam |
| `MAX_REPAIR_ATTEMPTS` | `1` | Strictly bounds self-correction to prevent infinite verification loops |
| `TURN_SECONDS` | `90` | Fits comfortably inside Gunicorn's `100s` worker timeout and Nginx's `105s` `proxy_read_timeout` |
| `recursion_limit` | `64` | LangGraph safety ceiling well above the maximum reachable node transitions |
| `MEMORY_PLACES` / `MEMORY_EVIDENCE` / `MEMORY_TURNS` | `12` / `12` / `4` | Keeps session digest compact across multi-turn chats |

---

## 3. Human-in-the-Loop (HITL) Interrupt & Resume Sequence

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">SQ</div>
<div>
<div class="hk-diagram-card__title">Human-in-the-Loop (HITL) Interrupt &amp; Resume Sequence</div>
<div class="hk-diagram-card__sub">Autonumbered two-phase protocol with shaded interrupt vs. resume bands</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--purple"></i>Phase 1 · Search &amp; Interrupt</span>
<span><i class="hk-dot hk-dot--green"></i>Phase 2 · User Pick &amp; Resume</span>
<span><i class="hk-dot hk-dot--amber"></i>UI / State Note</span>
</div>
</div>
<div class="hk-diagram-card__body" markdown="1">

```mermaid
sequenceDiagram
    autonumber
    participant UI as assistant.js
    participant API as Flask app.py
    participant LG as LangGraph SearchAgent
    participant Store as SessionStore (SQLite)

    rect rgba(124, 58, 237, 0.08)
        UI->>API: POST /api/agent/search (request_id, message)
        API->>LG: start(thread_id, message, memory, context)
        LG->>LG: model -> tools (resolve_place "Tuen Mun")
        Note over LG: Multiple candidates -> choose node calls interrupt()
        LG-->>API: result["__interrupt__"] (status="waiting")
        API->>Store: save_turn(status="waiting", pending=choices)
        API-->>UI: 200 OK {turn: {status: "waiting", pending: {interrupt_id, choices}}}
    end

    Note over UI: Renders numbered pins on inline mini-map + choice buttons

    rect rgba(24, 134, 75, 0.08)
        UI->>API: POST /api/agent/resume (request_id, turn_id, interrupt_id, choice_id)
        API->>LG: resume(thread_id, interrupt_id, choice_id)
        Note over LG: Resets started=time.monotonic(), invokes Command(resume=choice_id)
        LG->>LG: choose -> tools -> model -> verify -> finish
        LG-->>API: status="complete", verified answer + cards
        API->>Store: save_turn(status="complete") + updated agent_memory
        API-->>UI: 200 OK {turn, session}
    end
```

</div>
</div>

If the backend restarts while a turn is `waiting`, the RAM `InMemorySaver` checkpoint is lost. On startup, `SessionStore.cleanup_orphaned_waiting()` automatically converts any stale `waiting` rows to `cancelled` with a clear bilingual explanation so dead selection buttons never appear in history.

---

## 4. Provider Adapter & DeepSeek High-Reasoning Support (`agent.py`)

`ChatCompletionsProvider` wraps the official OpenAI Python SDK (`max_retries=0`, timeouts managed by the agent loop) with provider-specific parameter shaping:

| Provider (`AI_PROVIDER`) | Default Model | Base URL | Token / Reasoning Configuration |
| --- | --- | --- | --- |
| `deepseek` *(default)* | `deepseek-flash` | `https://api.deepseek.com` | `max_tokens=4096`, `reasoning_effort="high"`, `extra_body={"thinking": {"type": "enabled"}}`; preserves `reasoning_content` on assistant messages with `tool_calls` |
| `openai` | `gpt-4.1-mini` | OpenAI default | `max_completion_tokens=800`, `parallel_tool_calls=False`; strips `reasoning_content` |
| `vercel` | *(required `provider/model`)* | `https://ai-gateway.vercel.sh/v1` | `max_completion_tokens=800`, `parallel_tool_calls=False` |
| `custom` | *(required)* | `CUSTOM_API_BASE_URL` | `max_tokens=800`; validates HTTP(S) base URL without `/chat/completions` |

Tool-call arguments are deliberately passed through as **raw JSON strings** into `Toolbox.run()` rather than raising an unhandled exception in the provider wrapper: if a model emits malformed JSON, it receives a structured `{"error": "Arguments must be a JSON object."}` observation and self-corrects on the next step.
