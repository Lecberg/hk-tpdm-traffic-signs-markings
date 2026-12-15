"""Persistence, multi-session switching, rename/delete, and restart tests."""

import json
import threading
import time
import uuid

from svg2dxf.server import create_app
from svg2dxf.server.session_store import SessionStore


class ScriptedModel:
    """Deterministic tool-calling model for offline session history tests."""

    def __init__(self, steps):
        self.steps = list(steps)
        self.requests = []

    def complete(self, messages, tools, timeout, final=False):
        self.requests.append(messages)
        step = self.steps.pop(0)
        return step(messages) if callable(step) else step


def call(name, **arguments):
    return {
        "content": "",
        "tool_calls": [{"id": f"call_{uuid.uuid4().hex[:8]}", "name": name, "arguments": json.dumps(arguments)}],
    }


def say(text):
    return {"content": text, "tool_calls": []}


def post_search(client, message, language="en"):
    return client.post(
        "/api/agent/search",
        json={
            "request_id": str(uuid.uuid4()),
            "message": message,
            "language": language,
            "context": {"page": "assistant"},
        },
    )


MONG_KOK_FLOW = [
    call("search_signs", query="Stop", category="TS"),
    call("resolve_place", query="Mong Kok"),
    lambda msgs: call("find_nearby_signs", place_id=json.loads(msgs[-1]["content"])["place_id"], radius_km=0.5, code="TS101"),
    lambda msgs: say(f"Found {json.loads(msgs[-1]['content'])['matched_total']} surveyed Stop signs near Mong Kok."),
]


def test_session_persists_across_app_restart_and_continues_memory(tmp_path):
    db_path = tmp_path / "sessions.sqlite"

    app1 = create_app(provider=ScriptedModel(MONG_KOK_FLOW), session_db=db_path)
    cap = app1.test_client().get("/api/capabilities").json
    assert cap["agent"]["storage"] == "sqlite"
    assert cap["agent"]["survives_restart"] is True

    client1 = app1.test_client()
    r1 = post_search(client1, "Stop signs near Mong Kok within 500 metres")
    assert r1.status_code == 200
    sid = r1.json["session"]["id"]
    assert r1.json["session"]["turn_count"] == 1
    assert "Mong Kok" in r1.json["session"]["title"]

    # Simulate full backend container restart with a brand-new Flask app & fresh client (no cookie).
    follow_model = ScriptedModel([
        call("find_nearby_signs", place_id="current", radius_km=1, code="TS101"),
        lambda msgs: say(f"Expanded to 1 km: {json.loads(msgs[-1]['content'])['matched_total']} surveyed records."),
    ])
    app2 = create_app(provider=follow_model, session_db=db_path)
    client2 = app2.test_client()

    listed = client2.get("/api/sessions")
    assert listed.status_code == 200
    assert listed.json["persistent"] is True
    assert listed.json["active_id"] is None
    assert "Set-Cookie" not in listed.headers
    assert len(listed.json["sessions"]) == 1
    assert listed.json["sessions"][0]["id"] == sid

    loaded = client2.get(f"/api/sessions/{sid}")
    assert loaded.status_code == 200
    assert "Set-Cookie" in loaded.headers
    assert len(loaded.json["turns"]) == 1
    assert loaded.json["turns"][0]["status"] == "complete"

    r2 = post_search(client2, "Make it 1 kilometre")
    assert r2.status_code == 200
    assert "Current map search" in follow_model.requests[0][0]["content"]
    assert "Mong Kok" in follow_model.requests[0][0]["content"]
    assert r2.json["session"]["id"] == sid
    assert r2.json["session"]["turn_count"] == 2
    map_block = next(b for b in r2.json["turn"]["blocks"] if b["type"] == "map")
    assert map_block["query_scope"]["radius_km"] == 1
    assert map_block["place"]["name_en"] == "Mong Kok"


def test_new_chat_archives_previous_session_and_isolates_memory(tmp_path):
    db_path = tmp_path / "sessions.sqlite"
    model = ScriptedModel(
        MONG_KOK_FLOW
        + [
            call("search_signs", query="RM1001", category="RM"),
            say("RM_1001 is a road marking."),
            call("find_nearby_signs", place_id="current", radius_km=1, code="TS101"),
            lambda msgs: say(f"Count is {json.loads(msgs[-1]['content'])['matched_total']}."),
        ]
    )
    app = create_app(provider=model, session_db=db_path)
    client = app.test_client()

    a = post_search(client, "Stop signs near Mong Kok within 500 metres").json
    sid_a = a["session"]["id"]

    # "+ New chat" detaches active cookie without deleting Session A.
    assert client.post("/api/session/reset", json={}).status_code == 200
    assert client.get("/api/agent/history").json == {"turns": []}

    b = post_search(client, "Show drawing RM1001").json
    sid_b = b["session"]["id"]
    assert sid_b != sid_a
    # Session B's system prompt must NOT contain Session A's Mong Kok map memory.
    assert "Current map search" not in model.requests[4][0]["content"]

    listed = client.get("/api/sessions").json
    assert [s["id"] for s in listed["sessions"]] == [sid_b, sid_a]
    assert listed["active_id"] == sid_b

    # Switch back to Session A and verify Mong Kok memory is restored cleanly.
    restored_a = client.get(f"/api/sessions/{sid_a}")
    assert restored_a.status_code == 200
    assert len(restored_a.json["turns"]) == 1
    follow_a = post_search(client, "Make it 1 km")
    assert follow_a.status_code == 200
    assert follow_a.json["session"]["id"] == sid_a
    assert "Mong Kok" in model.requests[-2][0]["content"]


def test_rename_search_delete_and_clear_all(tmp_path):
    db_path = tmp_path / "sessions.sqlite"
    model = ScriptedModel([say("Answer one."), say("Answer two.")])
    app = create_app(provider=model, session_db=db_path)
    client = app.test_client()

    s1 = post_search(client, "Mong Kok stop signs").json["session"]["id"]
    assert client.post("/api/session/reset", json={}).status_code == 200
    s2 = post_search(client, "Give Way visibility criteria").json["session"]["id"]

    # Rename validation & persistence
    assert client.patch(f"/api/sessions/{s1}", json={"title": "   "}).status_code == 400
    assert client.patch(f"/api/sessions/{s1}", json={"title": "x" * 121}).status_code == 400
    assert client.patch("/api/sessions/nonexistent12345", json={"title": "Ok"}).status_code == 404
    renamed = client.patch(f"/api/sessions/{s1}", json={"title": "MK Stop Audit"})
    assert renamed.status_code == 200
    assert renamed.json["session"]["title"] == "MK Stop Audit"

    # Search matches title OR message, and escapes LIKE wildcards safely
    assert [s["id"] for s in client.get("/api/sessions?q=audit").json["sessions"]] == [s1]
    assert [s["id"] for s in client.get("/api/sessions?q=visibility").json["sessions"]] == [s2]
    assert client.get("/api/sessions?q=%25").json["sessions"] == []

    # Delete active session clears cookie & removes from SQLite
    deleted = client.delete(f"/api/sessions/{s2}")
    assert deleted.status_code == 200
    assert client.get(f"/api/sessions/{s2}").status_code == 404
    assert client.get("/api/agent/history").json == {"turns": []}
    assert [s["id"] for s in client.get("/api/sessions").json["sessions"]] == [s1]

    # Clear all removes remaining sessions
    cleared = client.delete("/api/sessions")
    assert cleared.status_code == 200
    assert cleared.json["deleted"] == 1
    assert client.get("/api/sessions").json["sessions"] == []


def test_orphaned_waiting_turn_cancelled_on_restart(tmp_path):
    db_path = tmp_path / "sessions.sqlite"
    app1 = create_app(
        provider=ScriptedModel([call("resolve_place", query="Tuen Mun")]),
        session_db=db_path,
    )
    client1 = app1.test_client()
    waiting_resp = post_search(client1, "Signs near Tuen Mun")
    assert waiting_resp.status_code == 200
    assert waiting_resp.json["turn"]["status"] == "waiting"
    sid = waiting_resp.json["session"]["id"]

    # Restart backend against same SQLite DB
    app2 = create_app(provider=ScriptedModel([say("Ready again.")]), session_db=db_path)
    client2 = app2.test_client()
    loaded = client2.get(f"/api/sessions/{sid}").json
    assert loaded["turns"][0]["status"] == "cancelled"
    assert loaded["turns"][0]["pending"] is None
    assert "restart" in loaded["turns"][0]["answer"].lower()

    # Follow-up works cleanly (not blocked by stale selection_pending 409)
    follow = post_search(client2, "Try again")
    assert follow.status_code == 200
    assert follow.json["turn"]["status"] == "complete"


def test_cross_origin_patch_and_delete_sessions_rejected(tmp_path):
    db_path = tmp_path / "sessions.sqlite"
    app = create_app(provider=ScriptedModel([say("Hello.")]), session_db=db_path)
    client = app.test_client()
    sid = post_search(client, "Hello").json["session"]["id"]
    evil = {"Origin": "https://evil.test"}
    assert client.patch(f"/api/sessions/{sid}", json={"title": "Hacked"}, headers=evil).status_code == 403
    assert client.delete(f"/api/sessions/{sid}", headers=evil).status_code == 403
    assert client.delete("/api/sessions", headers=evil).status_code == 403


def test_delete_refused_while_turn_in_progress(tmp_path):
    started = threading.Event()
    release = threading.Event()

    class BlockingModel:
        def complete(self, messages, tools, timeout, final=False):
            if messages[-1]["content"] == "init":
                return say("Ready.")
            started.set()
            assert release.wait(5)
            return say("Done.")

    app = create_app(provider=BlockingModel(), session_db=tmp_path / "sessions.sqlite")
    client = app.test_client()
    sid = post_search(client, "init").json["session"]["id"]

    result = {}

    def run_slow():
        result["status"] = post_search(client, "slow query").status_code

    worker = threading.Thread(target=run_slow)
    worker.start()
    try:
        assert started.wait(5)
        blocked = app.test_client().delete(f"/api/sessions/{sid}")
        assert blocked.status_code == 409
        assert blocked.json["error"]["code"] == "turn_in_progress"
    finally:
        release.set()
        worker.join(5)
    assert result["status"] == 200


def test_prune_oldest_caps_saved_sessions_without_dropping_recent(tmp_path):
    store = SessionStore(tmp_path / "prune.sqlite")
    now = time.time()
    # 3 old sessions (2 hours ago) and 2 recent sessions (just now)
    for i in range(3):
        store.create_session(f"old_sess_{i:04d}", now=now - 7200 + i)
    for i in range(2):
        store.create_session(f"new_sess_{i:04d}", now=now - 10 + i)

    pruned = store.prune_oldest(max_saved=3, min_age_seconds=3600, exclude_ids={"old_sess_0000"})
    assert pruned == 2
    assert store.count_all() == 3
    assert store.exists("old_sess_0000")      # excluded busy session preserved
    assert not store.exists("old_sess_0001")  # pruned
    assert not store.exists("old_sess_0002")  # pruned
    assert store.exists("new_sess_0000")      # recent preserved
    assert store.exists("new_sess_0001")      # recent preserved
    store.close()
