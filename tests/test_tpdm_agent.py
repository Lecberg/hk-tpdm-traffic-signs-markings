"""Offline agent-loop tests for citation-backed TPDM Volume 3 RAG."""

import uuid

from fakes import ScriptedModel, call, say, tool_results, tools
from svg2dxf.server import create_app


def client_for(*steps):
    model = ScriptedModel(*steps)
    app = create_app(provider=model)
    app.testing = True
    return app.test_client(), model


def start(client, message, **extra):
    return client.post("/api/agent/search", json={
        "request_id": str(uuid.uuid4()), "message": message, **extra,
    })


def select(client, turn, choice_id="0"):
    return client.post("/api/agent/resume", json={
        "request_id": str(uuid.uuid4()), "turn_id": turn["id"],
        "interrupt_id": turn["pending"]["interrupt_id"], "choice_id": choice_id,
    })


def tpdm_blocks(turn):
    return [b for b in turn["blocks"] if b["type"] == "tpdm"]


def sign_codes(turn):
    return [item["code"] for b in turn["blocks"] if b["type"] == "signs" for item in b["items"]]


def test_multihop_tpdm_qa_expands_citations_and_attaches_cards():
    client, model = client_for(
        tools(
            call("search_tpdm", query="Stop sign visibility justification", chapter="ALL", code="TS101"),
            call("search_tpdm", query="Give Way road markings", chapter="ALL", code="TS102"),
        ),
        tools(
            call("read_tpdm_section", section_id="2.3.2.6", include_neighbors=True),
            call("get_tpdm_table", table_id="Table 2.3.2.1"),
            call("get_sign", code="RM1013"),
            call("get_sign", code="RM1115"),
        ),
        lambda m: say(
            f"Use Stop (TS 101) only where visibility is below Table 2.3.2.1 limits such as 30 m at 50 km/h "
            f"[{tool_results(m)[-4]['handle']}][{tool_results(m)[-3]['handle']}]. "
            f"Give Way (TS 102) should be accompanied by RM 1013; RM 1115 is optional."
        ),
    )
    turn = start(client, "When is a Stop sign justified over Give Way and what markings pair with Give Way?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 3
    # Opaque handles [cN]/[tN] were expanded deterministically into authoritative TPDM badges
    assert "[TPDM §2.3.2.6" in turn["answer"]
    assert "[Table 2.3.2.1, p. 21]" in turn["answer"]
    assert "[c" not in turn["answer"] and "[t" not in turn["answer"]
    assert "citations and numbers checked" in turn["trace"][-1]["detail"]

    # Deterministic TPDM citation cards (clause + structured table) + CAD download cards
    blocks = tpdm_blocks(turn)
    assert len(blocks) == 1
    items = blocks[0]["items"]
    assert [it["kind"] for it in items] == ["clause", "table"]
    assert items[1]["table_id"] == "Table 2.3.2.1"
    assert ["50", "30"] in items[1]["rows"]
    assert set(sign_codes(turn)) == {"RM_1013", "RM_1115"}


def test_verify_catches_invented_table_number_and_repairs_once():
    client, model = client_for(
        tools(call("get_tpdm_table", table_id="Table 2.3.2.1")),
        say("For a 50 km/h major road, the visibility threshold is 45 m [t1]."),
        say("For a 50 km/h major road, Table 2.3.2.1 gives 30 m visibility [t1]."),
    )
    turn = start(client, "What visibility distance in Table 2.3.2.1 applies at 50 km/h?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 3
    assert "45" not in turn["answer"]
    assert "30 m" in turn["answer"]
    assert "[Table 2.3.2.1, p. 21]" in turn["answer"]
    assert any(s["node"] == "verify" and "45" in s["detail"] for s in turn["trace"])
    assert "after 1 repair" in turn["trace"][-1]["detail"]
    # Repair call forced tool_choice="none" (final=True)
    assert model.requests[-1]["final"] is True


def test_verify_rejects_invalid_handle_and_missing_citation():
    # Invalid handle [c99] on first try -> missing citation on retry -> deterministic fallback
    client, model = client_for(
        tools(call("read_tpdm_section", section_id="2.3.2.6", include_neighbors=False)),
        say("Stop signs go on minor roads [c99]."),
        say("Stop signs go on minor roads with no citation handle."),
    )
    turn = start(client, "Where should a Stop sign be placed?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 3
    assert "Design manual §2.3.2.6" in turn["answer"]
    assert "used the standard summary" in turn["trace"][-1]["detail"]
    # Fallback still attaches the real fetched TPDM card
    assert tpdm_blocks(turn)[0]["items"][0]["clause_id"] == "2.3.2.6"


def test_zero_hit_tpdm_search_allows_clean_abstention():
    client, model = client_for(
        tools(call("search_tpdm", query="helicopter landing pad clearance", chapter="ALL", code="")),
        say("Helicopter landing pad rules are not covered in the design manual."),
    )
    turn = start(client, "What are the TPDM rules for helicopter landing pads?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 2
    assert "not covered in the design manual" in turn["answer"]
    assert "numbers checked" in turn["trace"][-1]["detail"]


def test_combined_tpdm_and_map_query_with_interrupt_and_followup():
    client, model = client_for(
        tools(
            call("read_tpdm_section", section_id="2.3.2.6", include_neighbors=False),
            call("resolve_place", query="Tuen Mun"),
        ),
        tools(call("find_nearby_signs", place_id="p1", radius_km=0.5, code="TS101")),
        lambda m: say(
            f"Stop (TS 101) may pair with Dual Carriageway plate TS 736 [c1]. "
            f"There are {tool_results(m)[-1]['matched_total']} surveyed TS 101 records within 500 m."
        ),
        # Follow-up references remembered evidence handle c1 without re-searching
        say("That section mentions Dual Carriageway plate TS 736 [c1]."),
    )
    first = start(client, "What pairs with TS 101 and how many TS 101 signs are in Tuen Mun?").json["turn"]
    assert first["status"] == "waiting"
    assert first["pending"]["kind"] == "place"

    done = select(client, first, choice_id="0").json["turn"]
    assert done["status"] == "complete"
    assert "[TPDM §2.3.2.6, p. 20]" in done["answer"]
    assert any(b["type"] == "tpdm" for b in done["blocks"])
    assert any(b["type"] == "map" for b in done["blocks"])

    followup = start(client, "Which supplementary plate was mentioned in that section?").json["turn"]
    assert followup["status"] == "complete"
    assert "Known TPDM evidence handles: c1 = TPDM §2.3.2.6" in model.requests[-1]["messages"][0]["content"]
    assert "[TPDM §2.3.2.6, p. 20]" in followup["answer"]


def test_traditional_chinese_tpdm_citation_formatting():
    client, _ = client_for(
        tools(call("read_tpdm_section", section_id="2.3.2.20", include_neighbors=False)),
        say("讓路標誌（TS 102）應配合虛線讓路線 RM 1013 [c1]。"),
    )
    turn = start(client, "讓路標誌要配咩路面標記？", language="zh-Hant").json["turn"]
    assert turn["status"] == "complete"
    assert "（TPDM §2.3.2.20，第 23 頁）" in turn["answer"]
    assert tpdm_blocks(turn)[0]["items"][0]["clause_id"] == "2.3.2.20"


def test_verbose_tpdm_draft_triggers_one_compression_pass():
    verbose = (
        "Under TPDM Volume 3, the Stop sign is placed on a minor road at its junction with a major road "
        * 16
        + "[c1]."
    )
    client, model = client_for(
        tools(call("read_tpdm_section", section_id="2.3.2.6", include_neighbors=False)),
        say(verbose),
        say("Use Stop (TS 101) only where visibility is severely restricted [c1].\n- Pair with TS 736 for dual carriageways."),
    )
    turn = start(client, "When is a Stop sign justified?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 3
    assert any(s["node"] == "verify" and "too long" in s["detail"] for s in turn["trace"])
    assert len(turn["answer"]) < 220
    assert "[TPDM §2.3.2.6, p. 20]" in turn["answer"]


def test_clean_abstention_with_noisy_hits_omits_tpdm_cards():
    client, model = client_for(
        tools(call("search_tpdm", query="signalized junction intergreen timing", chapter="ALL", code="")),
        say("Minimum intergreen times and signal phase durations are not covered in TPDM Volume 3."),
    )
    turn = start(client, "What are the minimum intergreen times in TPDM Volume 3?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 2
    assert "not covered in TPDM Volume 3" in turn["answer"]
    assert "checked" in turn["trace"][-1]["detail"]
    # Clean abstention must not leak leftover noisy search cards onto the UI
    assert tpdm_blocks(turn) == []


def test_abstention_with_voluntary_citation_triggers_cleanup_and_omits_cards():
    client, model = client_for(
        tools(call("search_tpdm", query="horizontal curve radius superelevation", chapter="ALL", code="")),
        say("That isn't covered in TPDM Volume 3. The closest match concerns sign siting near curves [c1]."),
        say("Minimum horizontal curve radius and superelevation are not covered in TPDM Volume 3."),
    )
    turn = start(client, "What is the minimum horizontal curve radius for an 80 km/h road in TPDM Volume 3?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 3
    assert any(s["node"] == "verify" and "Abstention reply cited unrelated" in s["detail"] for s in turn["trace"])
    assert "after 1 repair" in turn["trace"][-1]["detail"]
    assert "[TPDM" not in turn["answer"] and "[c1]" not in turn["answer"]
    assert tpdm_blocks(turn) == []


def test_stubborn_abstention_after_repair_still_omits_cards_and_strips_handles():
    client, model = client_for(
        tools(call("search_tpdm", query="bridge parapet collision load kN", chapter="ALL", code="")),
        say("TPDM Volume 3 並冇列明行車天橋護欄的防撞負荷，只提及邊線標記 [c1]。"),
        say("TPDM Volume 3 沒有列明防撞負荷，只提及邊線標記 [c1]。"),
    )
    turn = start(client, "TPDM Volume 3 有冇列明行車天橋護欄防撞負荷？", language="zh-Hant").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 3
    assert "沒有列明防撞負荷" in turn["answer"]
    assert "[c1]" not in turn["answer"] and "TPDM §" not in turn["answer"]
    assert tpdm_blocks(turn) == []


def test_zero_tool_abstention_mentioning_volume_3_passes_number_check():
    # "TPDM Volume 3" must not trigger an unsupported-number failure for digit 3
    client, model = client_for(
        say("Fixed-penalty fines and driving-offence points are not covered in TPDM Volume 3."),
    )
    turn = start(client, "How much is the HKD fine for stopping on double yellow lines?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 1
    assert "not covered in TPDM Volume 3" in turn["answer"]
    assert "numbers checked" in turn["trace"][-1]["detail"]

    # Meanwhile an invented external volume number like "Volume 6" must STILL be caught
    client_bad, model_bad = client_for(
        say("Horizontal curve radius is not covered in TPDM Volume 3; see TPDM Volume 6 instead."),
        say("Horizontal curve radius is not covered in TPDM Volume 3."),
    )
    repaired = start(client_bad, "What is the minimum curve radius for an urban road?").json["turn"]
    assert model_bad.calls == 2
    assert "Volume 6" not in repaired["answer"]
    assert any(s["node"] == "verify" and "6" in s["detail"] for s in repaired["trace"])


def test_multihop_answer_avoids_premature_compression_and_truncation():
    # ~1150 raw chars with 3 citations expanding beyond old 1500-char cap should pass without
    # triggering destructive brevity compression or mid-sentence truncation.
    body = (
        "Give Way junction signing and road-marking rules combine Chapter 2 and Chapter 5 [c1][c2][c3].\n"
        "- **Core pairing:** TS 102 should always be accompanied by dotted give way markings RM 1013 [c1]. "
        + ("This requirement ensures priority control is clearly conveyed at junctions. " * 6)
        + "\n- **Triangular symbol RM 1115:** Where TS 102 is erected, RM 1115 must always be used except on "
        "approaches to roundabouts [c2][c3]. "
        + ("Additional emphasis is important on major-road junctions with through traffic. " * 5)
        + "\n- **Minor urban junctions:** Without TS 102, RM 1013 alone may suffice on very minor junctions [c2]."
    )
    assert 950 < len(body) < 1350
    client, model = client_for(
        tools(
            call("read_tpdm_section", section_id="2.3.2.20", include_neighbors=True),
            call("read_tpdm_section", section_id="5.6.2.14", include_neighbors=True),
            call("read_tpdm_section", section_id="5.6.5.2", include_neighbors=True),
        ),
        say(body),
    )
    turn = start(client, "Explain Give Way signing and road-marking pairing rules and the roundabout exception.").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 2  # no unnecessary compression repair pass
    assert not any(s["node"] == "verify" for s in turn["trace"])
    assert not turn["answer"].endswith("…")
    assert "RM 1013 alone may suffice on very minor junctions" in turn["answer"]


def test_reasoning_content_forwarded_within_turn_and_never_leaked_to_output():
    step1 = {
        "content": "",
        "reasoning_content": "PRIVATE_COT: check section 2.3.2.6 first",
        "tool_calls": [call("read_tpdm_section", section_id="2.3.2.6", include_neighbors=False)],
    }
    step2 = {
        "content": "Use Stop (TS 101) only where visibility is severely restricted [c1].",
        "reasoning_content": "PRIVATE_COT: summarize cleanly with citation",
        "tool_calls": [],
    }
    client, model = client_for(step1, step2)
    turn = start(client, "When is a Stop sign justified?").json["turn"]
    assert turn["status"] == "complete"
    assert model.calls == 2
    # Step 2 request must include step 1's reasoning_content on the assistant tool_calls message
    step2_msgs = model.requests[1]["messages"]
    asst_tool_msg = next(m for m in step2_msgs if m["role"] == "assistant" and m.get("tool_calls"))
    assert asst_tool_msg["reasoning_content"] == "PRIVATE_COT: check section 2.3.2.6 first"
    # Private reasoning text must never appear in user-facing output
    assert "PRIVATE_COT" not in str(turn)
