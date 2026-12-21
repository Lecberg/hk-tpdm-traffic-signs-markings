"""Offline unit and integration tests for TPDM Volume 3 parsing and SQLite retrieval."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_tpdm_index as builder
from svg2dxf.server import create_app
from svg2dxf.server.tpdm import TpdmIndex, normalize_table_id, normalize_tpdm_code


def test_code_and_reference_extractors_separate_ts_rm_from_tc():
    catalog = {"TS_101", "TS_102", "TS_401", "TS_797", "RM_1013", "RM_1115"}
    text = (
        'Traffic sign 101 "Stop" (T.C. 101) may use advance warning sign traffic sign 401 '
        'with supplementary plate 797. See paragraph 2.3.3.8, Table 2.3.2.1, '
        'Diagrams 2.3.2.2 and 2.3.2.3, RM 1013, RM1115 and Chapter 5.'
    )
    codes, tc = builder.extract_codes(text, catalog)
    assert codes == ["RM_1013", "RM_1115", "TS_101", "TS_401", "TS_797"]
    assert tc == ["TC_101"]

    refs = builder.extract_references(text, own_id="2.3.2.17")
    assert ("table", "Table 2.3.2.1") in refs
    assert ("diagram", "Diagram 2.3.2.2") in refs
    assert ("diagram", "Diagram 2.3.2.3") in refs
    assert ("section", "2.3.3.8") in refs
    assert ("chapter", "Chapter 5") in refs


def test_multiline_table_expansion_preserves_spanning_remarks():
    raw_rows = [
        ["Speed Limit (km/h)", "Visibility distance (m)", "Remarks"],
        ["80\n70\n60\n50\n40", "70\n55\n40\n30\n20", "Measured from 3m back or 4.5m back."],
    ]
    headers, rows, remarks = builder.normalize_table_rows(raw_rows)
    assert headers == ["Speed Limit (km/h)", "Visibility distance (m)"]
    assert rows == [["80", "70"], ["70", "55"], ["60", "40"], ["50", "30"], ["40", "20"]]
    assert remarks == ["Measured from 3m back or 4.5m back."]


def test_normalizers():
    assert normalize_tpdm_code("TS 101") == "TS_101"
    assert normalize_tpdm_code("rm1013") == "RM_1013"
    assert normalize_tpdm_code("invalid") == ""
    assert normalize_table_id("2.3.2.1") == "Table 2.3.2.1"
    assert normalize_table_id("table 5.3.2.1") == "Table 5.3.2.1"
    assert normalize_table_id("not a table") == ""


def test_sqlite_index_smoke_and_read_only_queries():
    db = ROOT / "data" / "tpdm.sqlite"
    assert db.is_file(), "data/tpdm.sqlite must be built before running tests"
    idx = TpdmIndex(db)
    info = idx.info()
    assert info["edition"] == "TPDM Volume 3, August 2026"
    assert info["clauses"] > 1500
    assert info["tables"] >= 60
    assert info["diagrams"] >= 400

    # Stop visibility lookup finds 2.3.2.7/2.3.2.8 and Table 2.3.2.1
    stop = idx.search("Stop sign visibility justification", code="TS101", limit=5)
    stop_ids = [r["clause_id"] for r in stop["results"]]
    assert any(cid in stop_ids for cid in ("2.3.2.7", "2.3.2.8"))
    assert "Table 2.3.2.1" in [t["table_id"] for t in stop["tables"]]

    # Table 2.3.2.1 has clean 5 rows with 50 -> 30 and remarks
    tab = idx.get_table("2.3.2.1")
    assert tab is not None
    assert tab["table_id"] == "Table 2.3.2.1"
    assert tab["pdf_page"] == 21
    assert ["50", "30"] in tab["rows"]
    assert "3m back" in tab["remarks"]

    # Neighbor expansion gathers consecutive Stop clauses cleanly
    sec = idx.read_section("2.3.2.6", include_neighbors=True)
    assert sec is not None
    assert "2.3.2.6" in sec["clause_ids"]
    assert "2.3.2.8" in sec["clause_ids"]
    assert "Table 2.3.2.1" in sec["referenced_tables"]

    # Give Way links RM_1013, RM_1115, and Chapter 5
    gw = idx.read_section("2.3.2.20", include_neighbors=False)
    assert gw is not None
    assert "RM_1013" in gw["catalog_codes"]
    assert "RM_1115" in gw["catalog_codes"]
    assert "Chapter 5" in gw["chapter_refs"]

    # FTS5 punctuation / operator characters never crash
    weird = idx.search('NOT OR NEAR (foo:bar* "unterminated)', limit=5)
    assert isinstance(weird["results"], list)


def test_tpdm_open_optional_returns_none_when_missing(tmp_path):
    assert TpdmIndex.open_optional(tmp_path / "missing.sqlite") is None


def test_tpdm_api_endpoints():
    client = create_app().test_client()
    r = client.get("/api/tpdm/search?q=Stop+visibility&code=TS101&limit=3")
    assert r.status_code == 200
    assert r.json["matched_total"] >= 1
    assert r.json["results"][0]["source_url"].startswith("https://www.td.gov.hk/")

    t = client.get("/api/tpdm/tables/2.3.2.1")
    assert t.status_code == 200
    assert t.json["table_id"] == "Table 2.3.2.1"
    assert ["50", "30"] in t.json["rows"]

    assert client.get("/api/tpdm/tables/9.9.9.9").status_code == 404
    assert client.get("/api/tpdm/search?q=stop&chapter=99").status_code == 400


def test_recovered_clauses_tables_and_cantonese_glossary():
    idx = TpdmIndex(ROOT / "data" / "tpdm.sqlite")
    # Previously swallowed clause & previously missing/empty tables now present
    c23280 = idx.read_section("2.3.2.80", include_neighbors=False)
    assert c23280 is not None and "570" in c23280["text"]
    for tid in ("Table 2.3.3.2", "Table 3.6.3.2", "Table 7.3.2.5", "Table 7.3.2.7", "Table 3.5.5.2"):
        tab = idx.get_table(tid)
        assert tab is not None and len(tab["rows"]) >= 1, f"{tid} should be present with >= 1 row"

    # Raw Cantonese queries hit target clauses via built-in HK glossary
    dwl = [r["clause_id"] for r in idx.search("雙白線可唔可以越過？", limit=5)["results"]]
    assert any(c.startswith("5.3.2.") for c in dwl)
    box = [r["clause_id"] for r in idx.search("黃格路口設計", limit=5)["results"]]
    assert any(c in box for c in ("5.3.2.45", "5.3.2.46", "5.3.2.47", "5.3.2.49"))
    zz = [r["clause_id"] for r in idx.search("斑馬線鋸齒線要畫幾多格", limit=5)["results"]]
    assert any(c in zz for c in ("5.7.2.7", "5.7.2.8", "5.7.2.9"))
    rb = [r["clause_id"] for r in idx.search("迴旋處使唔使畫讓路三角形", limit=5)["results"]]
    assert any(c in rb for c in ("5.6.5.2", "5.4.2.33"))

    # Reverse table-reference edge boosts clauses citing a named Table ID
    tref = [r["clause_id"] for r in idx.search("Table 2.3.2.1 visibility 50 km/h", limit=5)["results"]]
    assert "2.3.2.8" in tref
