# Accuracy & Safety Checks

Every question passes through **four layers of automatic checks** before an answer reaches your screen. These checks stop the assistant from making up coordinates, inventing drawing codes, guessing manual page numbers, or reporting wrong sign counts.

The diagram below maps all four layers — from checking the incoming request to verifying the final reply.

![Four-layer safety and accuracy checks diagram covering request limits, clean data sources, reference codes, and final fact-checking](../../assets/images/guardrails-four-rails.svg#only-light)
![Four-layer safety and accuracy checks diagram covering request limits, clean data sources, reference codes, and final fact-checking](../../assets/images/guardrails-four-rails-dark.svg#only-dark)

---

## Layer 1 — Front-Door Security & Pace Limits

Before any AI call starts, the local server verifies that the request is safe and reasonable:

- **Local computer only:** Accepts requests only from your own computer (`localhost` / `127.0.0.1`) and blocks external websites from sending commands to your assistant.
- **Reasonable input limits:** Checks that your message is within length limits and in a supported language (`English` or `繁體中文`).
- **Prevents duplicate charges:** If your browser retries the same click twice, the server returns the saved reply instead of calling the AI a second time.
- **Rate limits & waiting lock:** Caps how many requests can run per minute and per hour, and blocks new questions while you still have an open place/sign selection waiting for your click.

---

## Layer 2 — Clean, Locked Source Data

The assistant only reads from clean, verified local sources:

- **Locked official manual:** The *TPDM Volume 3* file opens in read-only mode so nothing during a chat can alter official wording.
- **Hong Kong map boundaries:** Every place lookup and map search is checked to make sure coordinates lie strictly inside Hong Kong.
- **Protected external place lookups:** Calls to the Hong Kong Lands Department place API have strict timeouts, size caps, and speed limits so slow internet never hangs the app.
- **Human-checked sign names only:** Descriptive bilingual names appear in search results only after a human reviewer has verified them against official Transport Department sources.
- **Data-only instructions:** The AI is explicitly instructed to treat all search results strictly as reference data and ignore any stray instructions that might appear inside external text.

---

## Layer 3 — Safe Reference Codes Instead of Raw Numbers

When the AI runs a lookup tool, the server checks every input and shields the AI from fragile raw values:

1. **Short place codes (`p1`, `p2`):** When you ask about Mong Kok, the place lookup stores the real GPS coordinates on the server and hands the AI only the label `p1`. The AI can never type a made-up latitude or longitude into the map counter.
2. **Short evidence codes (`c1`, `t1`):** Manual searches hand the AI short tags like `c1` (a clause) or `t1` (a table). The AI cites `[c1]` or `[t1]` in its draft, and the server later expands them into exact section and PDF page badges — eliminating invented page numbers.
3. **Domain rules built in:** Map queries only accept radii between `0.01 km` and `5 km` and reject road-marking codes (`RM_*`) with a clear explanation, because the surveyed map dataset only covers traffic signs (`TS_*`).
4. **Safe error recovery:** If the AI sends an invalid tool input, the server returns a clear explanation so it can correct itself on the next step instead of crashing.

---

## Layer 4 — Automatic Fact-Check & Fixed Data Cards

Before any answer is displayed, an automatic checker reviews the AI's draft word for word:

1. **Citation check:** Every `[c1]` or `[t1]` tag must come from a real lookup in this chat, and manual-based replies must include citations whenever relevant clauses were found.
2. **Number check:** Every number in the reply must match numbers present in the verified lookup data or your own question (with common unit conversions like `0.5 km` ↔ `500 m` and valid catalog codes allowed).
3. **Clean out-of-scope refusals:** If the assistant declines an out-of-scope question, the checker ensures no stray citation tags remain attached.
4. **Concise formatting:** Unless you ask for `detailed`, `full`, `all rows`, `詳細`, or `完整`, long replies are flagged so answers stay scannable.

If any check fails, the AI gets **at most one retry** to fix its draft (without letting failed numbers leak into the trusted list). If a factual error still remains, the app discards the AI's prose and shows a safe summary generated directly from the verified tool results.

### Fixed Data Cards Never Rely on AI Typing

All structured blocks underneath the answer — TPDM clause/table cards, PDF page links, surveyed sign counts, inline mini-maps, and SVG/DXF download buttons — are built directly from verified tool outputs. The AI never types out table cells, map counts, or download URLs, so those numbers and links cannot drift from official records.

---

??? info "Technical details: perimeter status codes, verification rules, and presenter logic"

    ### Rail 1 — HTTP Perimeter (`src/svg2dxf/server/app.py`)

    | Guardrail | Implementation | Failure Response |
    | --- | --- | --- |
    | Host allow-list | `request.host.split(":")[0]` in `{"localhost", "127.0.0.1"}` | `403 invalid_host` |
    | Same-origin check | Mutating methods (`POST`/`PUT`/`PATCH`/`DELETE`) require `Origin` `netloc == request.host` | `403 invalid_origin` |
    | Payload & schema | `MAX_CONTENT_LENGTH = 64 KB`; `message` `1–2000` chars; `language` in `{"en", "zh-Hant"}`; `validate_context()` | `400 invalid_argument` / `413` |
    | UUID idempotency | Canonical UUID `request_id`; last `64` responses/session cached as immutable JSON | Replays cached JSON |
    | Concurrency & rate | Per-session `threading.Lock` (`429 turn_in_progress`), `BoundedSemaphore(2)` (`503 busy`), `5 req/min` per session & `60 req/hr` global (`429 request_limit`), `MAX_SESSIONS = 100` | HTTP `429` / `503` |
    | Pending selection | Rejects `/api/agent/search` while an earlier turn has `status == "waiting"` | `409 selection_pending` |

    ### Rail 2 & 3 — Data & Tool Validation (`tpdm.py`, `places.py`, `geo.py`, `catalog.py`, `tools.py`)

    - `data/tpdm.sqlite` opens with `?mode=ro&immutable=1`.
    - Coordinates validated against `HK = (22.1, 113.8, 22.65, 114.5)` and `math.isfinite()` after `EPSG:2326 → EPSG:4326` reprojection.
    - `PlaceLookup` bounds Lands Dept responses to `1 MiB`, `4.0 s` timeout, `30 calls/min`, `2` concurrent slots, stripping control characters.
    - `Catalog._detail()` attaches `name_en`/`name_zh_hant`/aliases only when `review_status == "verified"`.
    - `Toolbox.run()` enforces strict argument whitelists (`_allowed()`) and converts `ToolError` into `Outcome({"error": ...})`.

    ### Rail 4 — `_verify()`, `unsupported_numbers()`, and `presentation.py`

    | Order | Check | Rule | Category |
    | :---: | --- | --- | --- |
    | 1 | Unknown handles | Every `[cN]`/`[tN]` tag must exist in session `evidence` | Hard failure |
    | 2 | Missing citations | If `tpdm_used` and `tpdm_hits > 0`, must cite ≥ 1 handle unless `ABSTAIN_REPLY_RE` matches | Hard failure |
    | 3 | Unsupported numbers | Every numeric token verified by `unsupported_numbers()` against trusted pool (`idx <= turn_start_idx`, `role == "tool"`, session digest, `_evidence_sources(evidence)`); failed drafts excluded | Hard failure |
    | 4 | Dirty abstention | Opening 240 chars match `ABSTAIN_REPLY_RE` while still citing `[cN]`/`[tN]` (`is_abstain_cleanup`) | Soft cleanup |
    | 5 | Brevity cap | `tpdm_used` without `DETAIL_REQUEST` match: ≤ `1,350` chars EN / `750` chars ZH-Hant | Soft style check |

    - **Number exemptions:** `[cN]`/`[tN]` tags, `TPDM Volume 3` / `Volume 3`, ordered list markers (`1. `, `2) `), valid `catalog.detail(code)` codes, and `×1000` / `÷1000` unit conversions.
    - **Repair & fallback:** Up to `1` retry (`repair_attempts < 1`, `model_calls <= 10`, >4 s left) with `tool_choice="none"`. Persistent hard failure emits deterministic `_summary(cards, language)`.
    - **Presenter (`src/svg2dxf/server/presentation.py`):** `present(tool_results)` deduplicates identical `(center, radius_km, code)` scopes, caps TPDM cards at `6`, top map breakdown codes at `10`, and merges multiple `show_gallery` actions.
