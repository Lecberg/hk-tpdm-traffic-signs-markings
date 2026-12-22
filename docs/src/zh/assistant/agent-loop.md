# LangGraph 智能体循环

核心推理引擎（`src/svg2dxf/server/search_agent.py`）将大语言模型严格定位为**确定性 LangGraph 状态机内的概率规划器**。每一次提问都会在五个显式节点之间流转，受硬性预算、人工中断门与确定性校验门共同约束。

![助手智能体循环流程图](../../assets/images/agent-loop.svg#only-light)
![助手智能体循环流程图](../../assets/images/agent-loop-dark.svg#only-dark)

---

## 1. 状态图拓扑

`SearchAgent.__init__()` 编译了包含五个节点的 `StateGraph(AgentState)`，并使用 `InMemorySaver` 保存进行中的中断检查点：

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">SG</div>
<div>
<div class="hk-diagram-card__title">状态图拓扑（LangGraph StateGraph）</div>
<div class="hk-diagram-card__sub">与上方通俗流程图同色系映射的正式状态转移图</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>模型规划</span>
<span><i class="hk-dot hk-dot--teal"></i>工具执行</span>
<span><i class="hk-dot hk-dot--purple"></i>人机中断</span>
<span><i class="hk-dot hk-dot--amber"></i>确定性校验</span>
<span><i class="hk-dot hk-dot--green"></i>最终输出</span>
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

    state "model — 模型规划" as model
    state "tools — 工具执行" as tools
    state "choose — 人机协同中断" as choose
    state "verify — 确定性校验" as verify
    state "finish — 组装答案与卡片" as finish

    [*] --> model
    model --> tools: 存在工具调用 calls
    model --> verify: 无工具调用（草稿就绪）
    tools --> choose: 命中 outcome.pending（HITL）
    tools --> verify: model_calls >= 10 上限
    tools --> model: 允许继续下一轮规划
    choose --> tools: Command(resume=choice_id)
    verify --> model: 校验失败（最多 1 次修复）
    verify --> finish: 校验通过或修复耗尽
    finish --> [*]

    class model ai
    class tools tool
    class choose hitl
    class verify check
    class finish done
```

</div>
</div>

### 各节点职责

| 节点 | 实现函数 | 精确行为 |
| --- | --- | --- |
| **`model`** | `_model(state)` | 检查剩余超时预算（单次 HTTP 调用上限 `min(45, remaining)` 秒）。当处于修复态、`model_calls >= 9`（`MAX_MODEL_CALLS - 1`）或 `tool_calls >= 12` 时强制 `final=True`（`tool_choice="none"`）。单步最多截断保留 `MAX_CALLS_PER_STEP = 5` 个工具调用，并在使用 DeepSeek 时完整保留 `reasoning_content`。 |
| **`tools`** | `_tools(state)` | 按顺序执行 `calls[cursor:]`。超限（`>= 12`）时返回错误观测而非抛异常；调用 `Toolbox.run()`，写入执行轨迹，更新 `places` / `evidence` / `turn_evidence` / `tpdm_hits`；若某工具返回 `outcome.pending` 则立即暂停并转交 `choose`。 |
| **`choose`** | `_choose(state)` | 调用 LangGraph `interrupt({"kind", "question", "choices"})` 挂起状态机。恢复后调用 `Toolbox.chosen()`，为 `calls[cursor]` 注入 `role: "tool"` 观测，推进 `cursor` 并返回 `tools` 节点继续执行同一批次中剩余的工具调用。 |
| **`verify`** | `_verify(state)` | 执行确定性句柄、强制引用、数值接地、越界拒答与简洁度检查。首次失败且剩余时间 >4 秒时，追加针对性修正提示并携带 `final=True` 回退到 `model`（`repair_attempts += 1`）。 |
| **`finish`** | `_finish(state)` | 通过 `_expand_handles()` 将 `[c1]`/`[t1]` 展开为权威引用徽章；在干净拒答时抑制 TPDM 卡片；若最终仍未通过硬校验则降级至确定性双语 `_summary()`；按回复类型截断长度上限（规范类 `2,400` 字符 / 地图类 `600` 字符）。 |

---

## 2. `AgentState` 状态结构与运行预算

每次图执行维护显式 `AgentState`（`TypedDict`）：

| 状态字段 | 类型 | 作用 |
| --- | --- | --- |
| `messages` | `list[dict]` | OpenAI 协议消息序列（系统提示、最近 4 轮历史、当前用户消息、助手/工具往返、可选修复指令） |
| `calls` / `cursor` | `list` / `int` | 当前模型步骤输出的工具调用列表与执行游标（保障 `choose` 恢复后无缝续跑同批次剩余调用） |
| `places` / `evidence` | `dict` / `dict` | 会话级不透明句柄注册表（地点 `p1`/`current`/`map_point`；规范条文 `c1` 与表格 `t1`） |
| `turn_evidence` | `list[str]` | 本轮检索到的规范句柄有序列表（兜底卡片池） |
| `tpdm_used` / `tpdm_hits` | `bool` / `int` | 标记本轮是否调用过 TPDM 工具及命中总数，用于触发强制引用检查 |
| `results` / `trace` | `list` / `list` | 供 `presentation.py` 使用的完整卡片数据，以及展示于 **How it ran** 的步骤追踪 |
| `model_calls` / `tool_calls` / `repair_attempts` | `int` | 跨节点硬性计数器 |
| `turn_start_idx` | `int` | 当前用户轮次在 `messages` 中的起始索引——确保 `_verify()` 绝不把失败草稿纳入可信数字来源池 |
| `started` | `float` | 单调时钟起点；调用 `resume()` 时重置，避免用户思考选择的时间挤占后续执行预算 |

### 硬性执行上限（`search_agent.py`）

| 常量 | 数值 | 设计原因 |
| --- | --- | --- |
| `MAX_MODEL_CALLS` | `10` | 覆盖多跳跨章节规范检索 + 图纸目录查询 + 汇总 + 1 次预留修复调用 |
| `MAX_TOOL_CALLS` | `12` | 约束单轮索引与外部接口扇出，同时满足多地点对比与邻接条文展开需求 |
| `MAX_CALLS_PER_STEP` | `5` | 防止单步滥发工具调用 |
| `MAX_REPAIR_ATTEMPTS` | `1` | 严格限制自修复次数，杜绝无限校验循环 |
| `TURN_SECONDS` | `90` | 与 Gunicorn `100s` 超时和 Nginx `105s` 代理超时逐级对齐 |
| `recursion_limit` | `64` | LangGraph 图递归保护上限 |
| `MEMORY_PLACES` / `MEMORY_EVIDENCE` / `MEMORY_TURNS` | `12` / `12` / `4` | 控制跨轮次会话摘要体积，保持提示词紧凑 |

---

## 3. 人机协同（HITL）中断与恢复时序

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">SQ</div>
<div>
<div class="hk-diagram-card__title">人机协同（HITL）中断与恢复时序</div>
<div class="hk-diagram-card__sub">带步骤编号与双阶段色带的完整中断恢复协议</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--purple"></i>阶段一 · 检索并挂起</span>
<span><i class="hk-dot hk-dot--green"></i>阶段二 · 确认并恢复</span>
<span><i class="hk-dot hk-dot--amber"></i>关键状态说明</span>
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
        Note over LG: 多个候选地点 -> choose 节点触发 interrupt()
        LG-->>API: result["__interrupt__"] (status="waiting")
        API->>Store: save_turn(status="waiting", pending=choices)
        API-->>UI: 200 OK {turn: {status: "waiting", pending: {interrupt_id, choices}}}
    end

    Note over UI: 在内嵌小地图上渲染编号标记与候选按钮

    rect rgba(24, 134, 75, 0.08)
        UI->>API: POST /api/agent/resume (request_id, turn_id, interrupt_id, choice_id)
        API->>LG: resume(thread_id, interrupt_id, choice_id)
        Note over LG: 重置 started=time.monotonic()，执行 Command(resume=choice_id)
        LG->>LG: choose -> tools -> model -> verify -> finish
        LG-->>API: status="complete"，返回已校验答案与卡片
        API->>Store: save_turn(status="complete") + 更新 agent_memory
        API-->>UI: 200 OK {turn, session}
    end
```

</div>
</div>

若后端在 `waiting` 期间重启，内存中的 `InMemorySaver` 检查点会失效。后端启动时，`SessionStore.cleanup_orphaned_waiting()` 会自动把所有残留 `waiting` 轮次转换为 `cancelled` 并附带中英文超时说明，避免历史面板出现失效选择按钮。

---

## 4. 模型适配层与 DeepSeek 高推理支持（`agent.py`）

`ChatCompletionsProvider` 基于官方 OpenAI Python SDK 封装（`max_retries=0`，超时由智能体循环统一调度），针对不同服务商自动调整参数：

| 服务商（`AI_PROVIDER`） | 默认模型 | Base URL | Token 与推理参数 |
| --- | --- | --- | --- |
| `deepseek` *（默认）* | `deepseek-flash` | `https://api.deepseek.com` | `max_tokens=4096`、`reasoning_effort="high"`、`extra_body={"thinking": {"type": "enabled"}}`；在含 `tool_calls` 的助手消息中保留 `reasoning_content` |
| `openai` | `gpt-4.1-mini` | OpenAI 官方默认 | `max_completion_tokens=800`、`parallel_tool_calls=False`；剥离 `reasoning_content` |
| `vercel` | *（必填 `provider/model`）* | `https://ai-gateway.vercel.sh/v1` | `max_completion_tokens=800`、`parallel_tool_calls=False` |
| `custom` | *（必填）* | `CUSTOM_API_BASE_URL` | `max_tokens=800`；强制校验 HTTP(S) 基础路径且不含 `/chat/completions` |

工具参数故意以**原始 JSON 字符串**透传给 `Toolbox.run()` 而不在适配层直接抛出异常：即使模型偶发输出畸形 JSON，也会收到结构化错误观测（`{"error": "Arguments must be a JSON object."}`），从而在下一轮自行修正。
