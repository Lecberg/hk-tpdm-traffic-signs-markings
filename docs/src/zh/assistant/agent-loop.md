# AI 如何思考与核查答案

本助手并不让 AI 凭记忆自由发挥，而是把它放进一套 **带有明确步数上限的分步工作流** 里。每一个问题都会按顺序走过五个环节：规划查询、查官方资料、遇到歧义时请你确认、自动核查草稿、最后生成带依据的卡片回答。

![通俗版助手工作流程图：开始 → AI 思考 ⇄ 查询资料（⇄ 请用户选择） → 自动核查（最多修正 1 次） → 生成答案 → 结束](../../assets/images/agent-loop.svg#only-light)
![通俗版助手工作流程图：开始 → AI 思考 ⇄ 查询资料（⇄ 请用户选择） → 自动核查（最多修正 1 次） → 生成答案 → 结束](../../assets/images/agent-loop-dark.svg#only-dark)

---

## 1. 每条回答必经的五个步骤

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">WF</div>
<div>
<div class="hk-diagram-card__title">分步问答工作流</div>
<div class="hk-diagram-card__sub">每个问题如何从规划、查表、可选的人工确认，走到自动核查与最终展示</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>AI 规划</span>
<span><i class="hk-dot hk-dot--teal"></i>数据查询</span>
<span><i class="hk-dot hk-dot--purple"></i>请你确认</span>
<span><i class="hk-dot hk-dot--amber"></i>自动核查</span>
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

    state "1. 规划 — AI 决定查什么或起草回答" as model
    state "2. 查询 — 调用官方数据检索工具" as tools
    state "3. 确认 — 遇到多个匹配项时暂停询问" as choose
    state "4. 核查 — 自动检查所有数字与引用" as verify
    state "5. 排版 — 生成权威引用徽章与卡片" as finish

    [*] --> model
    model --> tools: 还需要查资料
    model --> verify: 草稿已写好
    tools --> choose: 找到多个候选项
    tools --> verify: 达到步骤上限（最多 10 步）
    tools --> model: 把查到的资料交回 AI
    choose --> tools: 你点选了确认项
    verify --> model: 发现问题（最多修正 1 次）
    verify --> finish: 核查通过或修正次数用完
    finish --> [*]

    class model ai
    class tools tool
    class choose hitl
    class verify check
    class finish done
```

</div>
</div>

### 五个步骤分别做什么

1. **规划：** AI 阅读你的问题，判断应该查手册、查地名、数附近标志，还是直接起草回答。
2. **查询：** 执行选定的官方数据检索（每问最多 **12 次**），并把查到的地点、条文和表格登记为简短引用编号（`p1`、`c1`、`t1`），AI 全程不接触原始坐标或 PDF 页码。
3. **请你确认（仅在必要时）：** 当地名或标志描述命中多项候选时，流程会暂停，由你点选准确目标。
4. **自动核查：** 检查草稿里的每个引用编号是否真实查过、每个数字是否来自核验数据（或你的原话）、超纲拒答是否干净、长度是否精炼。若有疏漏，最多给 AI **1 次自动修正机会**。
5. **排版输出：** 把 `[c1]` 这类内部编号自动替换成权威标注（如 `[TPDM §2.3.2.6–2.3.2.18, pp. 20–22]`），附上固定数据卡片和下载按钮；若修正后仍未通过事实核查，则自动改用安全的系统汇总文案。

---

## 2. 内置的时间与步数上限

为了兼顾响应速度、稳定性和费用可控，每轮提问都设有硬性上限：

- **最多 10 次 AI 思考步骤**、**12 次资料查询**（足够处理跨章节规范或双区域对比，又不会陷入死循环）。
- **最多 1 次自动修正**，防止反复重试拖慢速度。
- **每轮有效计时 90 秒**——如果中途暂停等你挑选地点或图纸，**你思考和点选的时间不会扣减这 90 秒**。

---

## 3. 暂停确认与继续回答的流程

当输入像 `Tuen Mun` 这样有多个候选点的地名时，系统会保存当前进度，在小地图上标出编号图钉等你点选：

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">PR</div>
<div>
<div class="hk-diagram-card__title">暂停请你确认并无缝继续</div>
<div class="hk-diagram-card__sub">遇到重名地点时先暂停保存进度，你点选后立即接续完成回答</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--purple"></i>阶段一 · 查找并暂停</span>
<span><i class="hk-dot hk-dot--green"></i>阶段二 · 点选并完成</span>
<span><i class="hk-dot hk-dot--amber"></i>界面说明</span>
</div>
</div>
<div class="hk-diagram-card__body" markdown="1">

```mermaid
sequenceDiagram
    autonumber
    participant UI as 你的浏览器
    participant API as 本地服务
    participant WF as AI 工作流
    participant DB as 本地聊天记录

    rect rgba(124, 58, 237, 0.08)
        UI->>API: 发送提问（“屯门附近的停车标志”）
        API->>WF: 启动分步工作流
        WF->>WF: 查询地名“Tuen Mun”
        Note over WF: 命中多个候选点 -> 暂停等你选择
        WF-->>API: 返回候选列表（等待确认）
        API->>DB: 保存待确认提问与候选项
        API-->>UI: 显示编号选项与小地图图钉
    end

    Note over UI: 你对照小地图查看位置，点击想查的那一项

    rect rgba(24, 134, 75, 0.08)
        UI->>API: 提交你的选择
        API->>WF: 重置 90 秒计时并从断点继续
        WF->>WF: 统计标志 -> 起草回答 -> 自动核查 -> 排版
        WF-->>API: 返回核验后的文字、地图与图纸卡片
        API->>DB: 保存完整回复与更新后的对话记忆
        API-->>UI: 展示最终答案
    end
```

</div>
</div>

如果你在待确认状态下重启了服务，系统在下次启动时会自动把未完成的旧选项标记为「已取消」并附带清晰说明，避免历史记录里残留点不动的按钮。

---

## 4. 支持的 AI 模型服务

助手支持在 `.env` 中切换多种主流 AI 接口：

- **DeepSeek（默认）：** 自动开启高深度思考模式，适合多条件设计规范分析。
- **OpenAI：** 支持 `gpt-4.1-mini` 等标准对话模型。
- **Vercel AI Gateway：** 通过 `provider/model` 统一路由多种模型。
- **自定义 / 本地模型服务：** 兼容 Ollama、vLLM 等任意支持多步工具调用的 OpenAI 兼容接口。

即使模型偶尔传错工具参数格式，系统也会返回一条友好的纠错提示让它自我修正，而不会让整轮对话崩溃。

---

??? info "技术细节：LangGraph 状态机、常量上限与模型适配器参数"

    ### 节点实现（`src/svg2dxf/server/search_agent.py`）

    `SearchAgent.__init__()` 编译基于 `InMemorySaver` 的 5 节点 LangGraph `StateGraph(AgentState)`：

    | 节点 | 函数 | 详细行为 |
    | --- | --- | --- |
    | `model` | `_model(state)` | 单次 HTTP 调用限时 `min(45, remaining)` 秒；处于自修复、`model_calls >= 9` 或 `tool_calls >= 12` 时设置 `final=True`（`tool_choice="none"`）；单步工具调用截断至 `MAX_CALLS_PER_STEP = 5`；保留 DeepSeek 返回的 `reasoning_content`。 |
    | `tools` | `_tools(state)` | 按 `calls[cursor:]` 顺序调用 `Toolbox.run()`，受 `MAX_TOOL_CALLS = 12` 约束，更新 `places`/`evidence`/`turn_evidence`/`tpdm_hits`；遇到 `outcome.pending` 立即转入 `choose`。 |
    | `choose` | `_choose(state)` | 调用 LangGraph `interrupt({"kind", "question", "choices"})`；恢复时执行 `Command(resume=choice_id)`，经 `Toolbox.chosen()` 注入 `role: "tool"` 结果并推进 `cursor`。 |
    | `verify` | `_verify(state)` | 执行引用、数值、拒答与长度校验；首次失败（且剩余 >4 秒）时追加定向纠错指令并返回 `model`（`repair_attempts += 1`）。 |
    | `finish` | `_finish(state)` | 经 `_expand_handles()` 展开 `[c1]`/`[t1]`，干净拒答时隐藏 TPDM 卡片，未通过硬性核查则回退至双语 `_summary()`，并截断长度（TPDM `2,400` 字符 / 纯地图 `600` 字符）。 |

    ### 状态字段与硬性常量

    | 常量 / 字段 | 数值 / 类型 | 作用 |
    | --- | --- | --- |
    | `MAX_MODEL_CALLS` / `MAX_TOOL_CALLS` / `MAX_CALLS_PER_STEP` | `10` / `12` / `5` | 单轮规划与工具调用预算 |
    | `MAX_REPAIR_ATTEMPTS` / `TURN_SECONDS` / `recursion_limit` | `1` / `90` / `64` | 有界自修复、单轮超时（匹配 Gunicorn `100s` 与 Nginx `105s`）与图递归安全上限 |
    | `MEMORY_PLACES` / `MEMORY_EVIDENCE` / `MEMORY_TURNS` | `12` / `12` / `4` | 跨轮次会话摘要窗口大小 |
    | `turn_start_idx` | `int` | 确保 `_verify()` 绝不把失败草稿中的编造数字纳入可信数字池 |
    | `started` | `float` | 单调时钟，在 `resume()` 时重置，确保人工确认不占用超时预算 |
    | 孤立状态清理 | `SessionStore.cleanup_orphaned_waiting()` | 服务重启后自动把因内存检查点失效的 `waiting` 轮次转为 `cancelled` |

    ### 模型适配器配置（`src/svg2dxf/server/agent.py`）

    | `AI_PROVIDER` | 默认模型 | 接口地址 | Token 与推理参数 |
    | --- | --- | --- | --- |
    | `deepseek` *(默认)* | `deepseek-flash` | `https://api.deepseek.com` | `max_tokens=4096`、`reasoning_effort="high"`、`extra_body={"thinking": {"type": "enabled"}}`；保留 `reasoning_content` |
    | `openai` | `gpt-4.1-mini` | OpenAI 默认 | `max_completion_tokens=800`、`parallel_tool_calls=False`；剔除 `reasoning_content` |
    | `vercel` | *(必填 `provider/model`)* | `https://ai-gateway.vercel.sh/v1` | `max_completion_tokens=800`、`parallel_tool_calls=False` |
    | `custom` | *(必填)* | `CUSTOM_API_BASE_URL` | `max_tokens=800`；校验 HTTP(S) 基础路径不含 `/chat/completions` |
