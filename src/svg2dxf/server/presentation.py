"""Turn checked tool output into the only factual cards the assistant shows.

The model's reply is shown above these cards, but the cards themselves are
built only from tool results.
"""


def _tpdm_card_item(item):
    if item.get("kind") == "table":
        return {
            "kind": "table",
            "handle": item.get("handle", ""),
            "table_id": item["table_id"],
            "title": item.get("title", ""),
            "chapter": item.get("chapter"),
            "pdf_page": item.get("pdf_page"),
            "edition": item.get("edition", "TPDM Volume 3, August 2026"),
            "source_url": item.get("source_url", ""),
            "headers": item.get("headers", []),
            "rows": item.get("rows", []),
            "remarks": item.get("remarks", ""),
        }
    return {
        "kind": "clause",
        "handle": item.get("handle", ""),
        "clause_id": item.get("clause_id", ""),
        "clause_range": item.get("clause_range") or item.get("clause_id", ""),
        "chapter": item.get("chapter"),
        "chapter_title": item.get("chapter_title", ""),
        "subsection_title": item.get("subsection_title", ""),
        "pdf_page_start": item.get("pdf_page_start"),
        "pdf_page_end": item.get("pdf_page_end") or item.get("pdf_page_start"),
        "edition": item.get("edition", "TPDM Volume 3, August 2026"),
        "source_url": item.get("source_url", ""),
        "excerpt": item.get("text") or item.get("snippet", ""),
        "snippet": item.get("snippet", ""),
        "catalog_codes": item.get("catalog_codes", []),
        "referenced_tables": item.get("referenced_tables", []),
        "referenced_diagrams": item.get("referenced_diagrams", []),
    }


def present(tool_results):
    blocks, actions = [], []
    seen_signs = set()
    tpdm_items = []
    seen_tpdm = set()

    def add_tpdm(item):
        key = (item.get("kind", "clause"), item.get("table_id") if item.get("kind") == "table" else item.get("clause_range") or item.get("clause_id"))
        if key in seen_tpdm:
            return
        seen_tpdm.add(key)
        tpdm_items.append(_tpdm_card_item(item))

    for item in tool_results:
        name, result = item["tool"], item["result"]
        if result.get("error"):
            blocks.append({"type": "notice", "code": result["error"],
                           "message": result.get("message", "The lookup did not finish.")})
        elif name == "search_signs":
            signs = [sign for sign in result["results"] if sign["code"] not in seen_signs]
            seen_signs.update(sign["code"] for sign in signs)
            blocks.append({"type": "signs", "items": signs,
                           "matched_total": result["matched_total"], "truncated": result["truncated"],
                           "coverage": result["coverage"]})
            codes = [sign["code"] for sign in signs]
            if codes:
                actions.append({"type": "show_gallery", "codes": codes})
        elif name in ("get_sign", "get_downloads"):
            if result["code"] in seen_signs:
                continue
            seen_signs.add(result["code"])
            blocks.append({"type": "signs", "items": [result], "matched_total": 1,
                           "truncated": False})
            actions.append({"type": "show_gallery", "codes": [result["code"]]})
        elif name == "resolve_place":
            blocks.append({"type": "places", "items": result["results"],
                           "matched_total": result["matched_total"], "ambiguous": result["ambiguous"],
                           "truncated": result.get("truncated", False),
                           "lookup_status": result.get("lookup_status", "local")})
        elif name in ("find_nearby_signs", "summarize_area"):
            scope = result["query_scope"]
            key = (tuple(scope["center"] or ()), scope["radius_km"], scope["code"])
            # Asking for the same area twice shows it once, where it was last asked.
            for index, old in enumerate(blocks):
                if old["type"] == "map" and old["scope_key"] == key:
                    del blocks[index]
                    break
            actions[:] = [a for a in actions if a.get("scope_key") != key]
            place = result.get("place") or {}
            drawing = result.get("drawing") or {}
            counts = sorted((result.get("code_counts") or {}).items(), key=lambda kv: (-kv[1], kv[0]))
            blocks.append({"type": "map", "scope_key": key, "matched_total": result["matched_total"],
                           "returned_records": result.get("returned_records", []),
                           "truncated": result["truncated"], "data_complete": result["data_complete"],
                           "missing_cells": result["missing_cells"],
                           "available_drawings": result["available_drawings"],
                           "query_scope": scope,
                           "place": {k: place[k] for k in ("name_en", "name_zh_hant", "kind", "source") if k in place},
                           "drawing": {"code": drawing["code"], **{
                               k: drawing["metadata"][k] for k in ("name_en", "name_zh_hant")
                               if k in (drawing.get("metadata") or {})}} if drawing else None,
                           "code_counts": [{"code": code, "count": count} for code, count in counts[:10]]})
            if scope["center"] and scope["radius_km"]:
                actions.append({"type": "open_map", "scope_key": key, "latitude": scope["center"][0],
                                "longitude": scope["center"][1], "radius_km": scope["radius_km"],
                                "code": scope["code"], "place": blocks[-1]["place"] or None})
        elif name in ("tpdm_citation", "read_tpdm_section", "get_tpdm_table"):
            add_tpdm(result)
        elif name == "search_tpdm":
            for ev in (result.get("items") or [])[:3]:
                add_tpdm(ev)

    if tpdm_items:
        blocks.append({"type": "tpdm", "items": tpdm_items[:6]})

    # Merge multiple show_gallery actions into a single button with deduplicated codes.
    merged_actions = []
    gallery_codes = []
    for action in actions:
        if action.get("type") == "show_gallery":
            for code in action.get("codes", []):
                if code not in gallery_codes:
                    gallery_codes.append(code)
        else:
            merged_actions.append(action)
    if gallery_codes:
        merged_actions.append({"type": "show_gallery", "codes": gallery_codes})
    actions = merged_actions

    for item in blocks + actions:
        item.pop("scope_key", None)
    return blocks, actions
