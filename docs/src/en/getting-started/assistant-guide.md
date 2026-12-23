# How to Use the Assistant

The Assistant (`assistant.html`) is a bilingual workspace (`English` / `繁體中文`) where you can ask plain-language questions about **Hong Kong design rules (TPDM Volume 3)**, **surveyed traffic signs near any location**, and **standard CAD drawings** — all in one saved chat thread.

---

## 1. Count Signs by Location & View Inline Maps

Ask location questions in everyday language and refine them naturally in follow-up messages:

- *"Stop signs near Mong Kok within 500 metres"*
- *"Make it 1 kilometre"* (automatically keeps Mong Kok and Stop signs `TS_101` from your previous question)
- *"Compare Stop signs near Mong Kok and Tsim Sha Tsui"* (checks both areas in one reply)
- *"Which sign is most common near Causeway Bay?"*

![Assistant showing saved chat sidebar, Mong Kok 1 km Stop sign follow-up, interactive inline mini-map, and TS_101 CAD downloads](../../assets/images/assistant-inline-map.png)

### Using the Inline Mini-Map

Click **Show on map** on any location reply to open an interactive mini-map right inside the chat without losing your place:

- **Automatic detail by zoom level:** Shows grouped counts when zoomed out, colored dots at district zoom, and rotated traffic sign icons at street level.
- **Quick controls:** **Re-center** jumps back to your search circle; **Expand / Compact** makes the map taller or shorter; **Open in Map tab ↗** opens the same place, radius, and sign filter in the full-screen map.
- **Important note on counts:** Numbers come from Transport Department's surveyed traffic sign dataset, which counts surveyed sign records rather than unique physical sign posts. Road markings (`RM_*`) are not recorded in this survey dataset, so the assistant tells you directly instead of guessing.

---

## 2. Ask Official Design Rules Questions (TPDM Volume 3)

Ask about sign justification, sight distances, placement, materials, or paired road markings in English, Traditional Chinese, or everyday Hong Kong Cantonese:

- *"When is a Stop sign justified over Give Way?"*
- *"What road markings pair with TS 102?"*
- *"讓路標誌要配咩路面標記？"*
- *"雙白線同黃格路口嘅設置條件有咩分別？"*

![Assistant answering a Stop vs Give Way visibility rule question with concise bullets, verified clause card, and full Table 2.3.2.1](../../assets/images/assistant-tpdm-qa.png)

### What You Get in Every Design-Rule Answer

1. **Short Summary with Verified Citations:** A clear opening takeaway followed by brief bullet points. Every citation tag is filled in automatically from the official manual (for example, `[TPDM §2.3.2.6–2.3.2.18, pp. 20–22]` or `[Table 2.3.2.1, p. 21]`).
2. **Exact Manual & Table Cards:** Built straight from the official manual database — never retyped by the AI. You can expand full clause text, open related diagrams, or jump straight to the matching page in Transport Department's official PDF.
3. **One-Click CAD Downloads:** Whenever standard `TS_*` (Traffic Sign) or `RM_*` (Road Marking) codes apply, **SVG** and AutoCAD-ready **DXF** download buttons appear right beneath the answer.
4. **Honest "Out of Scope" Replies:** If you ask about something outside *TPDM Volume 3* (such as traffic signal timings, fixed-penalty fines, road curve design, or bridge loads), the assistant says so plainly in 1–2 sentences with no misleading citations attached.

!!! tip "Want the Full Detailed Text?"
    Replies are kept short and scannable by default. Add words like `detailed`, `full`, `all rows`, `詳細`, or `完整` to your question whenever you want a longer, fuller breakdown.

---

## 3. Picking a Match When a Name Is Ambiguous

Sometimes a Hong Kong place name matches more than one spot (for example, *Tuen Mun* town vs. district centre), or a short phrase fits several sign drawings. Instead of guessing, the assistant pauses and asks you to choose:

- For **places**, you see a numbered list next to a mini-map with matching numbered pins.
- For **drawings**, you see preview cards of the matching signs.
- Click the option you meant to continue right where you left off, or click **Cancel** to stop that question.

---

## 4. Saved Chat History & Checking How an Answer Was Built

Your chats are saved privately on your computer so they survive browser reloads and restarts:

- **Sidebar tools:** Click `+ New chat` to start fresh (your old chat stays saved), search past chats by title or keyword, **Rename** or **Delete** individual chats, or **Clear all**.
- **Seamless follow-ups next day:** Reopening an earlier chat restores both the visible messages and the assistant's recent context (places, manual sections, and active map filter), so follow-up questions keep working.
- **How it ran:** Open the collapsible **How it ran** strip under any answer to see every lookup, choice, and automatic fact-check that ran behind the scenes.
- **Jump from Map or Gallery:** Typing a full question into the search bar on the Interactive Map or Drawing Gallery shows an **Ask assistant →** button that opens a new chat with your question ready to run.

??? info "Technical details: underlying limits, endpoints, and storage"

    - **Default brevity limits:** `1,350` characters (English) / `750` characters (Traditional Chinese) before the automatic verify gate flags an overly long TPDM reply unless detail keywords are present.
    - **Survey dataset identifier:** Transport Department `DTAD_TS_ABV_PT` (traffic signs only; `RM_*` codes are excluded).
    - **Pause/resume endpoints:** Ambiguous selections suspend the LangGraph `choose` node and resume via `POST /api/agent/resume` (resetting the 90-second turn timer) or abort via `POST /api/agent/cancel`.
    - **Session persistence:** Stored in `sessions.sqlite` on Docker volume `assistant_history`; sidebar operations use `GET /api/sessions?q=...`, `PATCH /api/sessions/<id>`, and `DELETE /api/sessions/<id>`. Reopening restores up to `20` visible turns and server-side `agent_memory` (recent places, evidence handles, current scope, and last `4` turns).
    - **Cross-tab hand-off URL:** `assistant.html?ask=...` (cleaned via `history.replaceState` after starting the turn).
