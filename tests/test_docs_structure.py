"""Offline parity, isolation, and link-integrity tests for GitHub Pages and bilingual docs."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from svg2dxf.server import search_agent

ROOT = Path(__file__).resolve().parents[1]
DOCS_SRC = ROOT / "docs" / "src"
EN_DIR = DOCS_SRC / "en"
ZH_DIR = DOCS_SRC / "zh"
PAGES_DIR = ROOT / "pages"
SITE_DIR = ROOT / "site"

MD_LINK_RE = re.compile(r"(!?)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
NAV_MD_RE = re.compile(r":\s+([A-Za-z0-9_./-]+\.md)\s*$")


def _rel_md_files(base: Path) -> set[str]:
    return {p.relative_to(base).as_posix() for p in base.rglob("*.md")}


def _load_build_pages_module():
    spec = importlib.util.spec_from_file_location("build_pages", ROOT / "scripts" / "build_pages.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_bilingual_doc_file_parity():
    en_files = _rel_md_files(EN_DIR)
    zh_files = _rel_md_files(ZH_DIR)
    assert len(en_files) >= 25
    assert en_files == zh_files


def test_mkdocs_nav_files_exist_in_both_locales():
    mkdocs_text = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    in_nav = False
    nav_pages: list[str] = []
    for line in mkdocs_text.splitlines():
        if line.startswith("nav:"):
            in_nav = True
            continue
        if in_nav and line and not line[0].isspace():
            break
        if in_nav:
            m = NAV_MD_RE.search(line)
            if m:
                nav_pages.append(m.group(1))
    assert len(nav_pages) >= 25
    for rel in nav_pages:
        assert (EN_DIR / rel).is_file(), f"Missing EN nav page: {rel}"
        assert (ZH_DIR / rel).is_file(), f"Missing ZH nav page: {rel}"


def test_markdown_image_and_internal_links_resolve():
    for locale_dir in (EN_DIR, ZH_DIR):
        for md_path in sorted(locale_dir.rglob("*.md")):
            text = md_path.read_text(encoding="utf-8")
            # Strip fenced code blocks so example markdown snippets aren't treated as live links.
            cleaned = re.sub(r"```[\s\S]*?```", "", text)
            for is_img, target in MD_LINK_RE.findall(cleaned):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                clean_target = target.split("#", 1)[0].split("?", 1)[0]
                if not clean_target:
                    continue
                if is_img == "!":
                    resolved = (md_path.parent / clean_target).resolve()
                    assert resolved.is_file(), f"Broken image {target!r} in {md_path.relative_to(ROOT)}"
                elif clean_target.endswith(".md"):
                    resolved = (md_path.parent / clean_target).resolve()
                    assert resolved.is_file(), f"Broken doc link {target!r} in {md_path.relative_to(ROOT)}"


def test_docker_site_isolated_from_github_pages_overlay():
    # Docker's site/ remains the original Drawing Gallery app (Gallery | Map | Assistant).
    docker_index = (SITE_DIR / "index.html").read_text(encoding="utf-8")
    assert 'id="grid"' in docker_index
    assert 'assets/app.js' in docker_index
    assert 'class="landing-page"' not in docker_index

    # GitHub Pages overlay carries the Product Intro landing page & relocated Gallery.
    pages_index = (PAGES_DIR / "index.html").read_text(encoding="utf-8")
    assert 'class="landing-page"' in pages_index
    assert 'class="companion-drawer"' in pages_index
    header_match = re.search(r"<header[\s\S]*?</header>", pages_index)
    assert header_match is not None
    header = header_match.group(0)
    assert "gallery.html" not in header
    assert "map.html" not in header

    pages_gallery = (PAGES_DIR / "gallery.html").read_text(encoding="utf-8")
    assert 'assets/app.js' in pages_gallery
    assert 'id="grid"' in pages_gallery


def test_build_pages_assembles_github_pages_bundle(tmp_path):
    mod = _load_build_pages_module()
    out = mod.assemble_pages(tmp_path / "_pages", build_docs=False)

    assert (out / ".nojekyll").is_file()
    assert 'class="landing-page"' in (out / "index.html").read_text(encoding="utf-8")
    assert 'id="grid"' in (out / "gallery.html").read_text(encoding="utf-8")

    for js_rel in ("assets/assistant.js", "assets/inline-map.js", "assets/map.js"):
        js = (out / js_rel).read_text(encoding="utf-8")
        assert "index.html?q=" not in js, f"Stale gallery query link in assembled {js_rel}"
        assert "location.href = 'index.html'" not in js, f"Stale gallery redirect in assembled {js_rel}"
    assert "gallery.html?q=" in (out / "assets" / "map.js").read_text(encoding="utf-8")
    assert "gallery.html?q=" in (out / "assets" / "inline-map.js").read_text(encoding="utf-8")


def test_readme_and_docs_metrics_match_source_of_truth():
    report = json.loads((ROOT / "data" / "tpdm-index-report.json").read_text(encoding="utf-8"))
    clauses_fmt = f"{report['clauses']:,}"
    tables_str = str(report["tables"])

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"{clauses_fmt} clauses" in readme
    assert f"{tables_str} structured tables" in readme
    assert f"Max **{search_agent.MAX_MODEL_CALLS} model calls**" in readme
    assert f"**{search_agent.TURN_SECONDS} s** turn timeout" in readme

    for rel in ("pages/index.html", "docs/src/en/index.md", "docs/src/zh/index.md"):
        content = (ROOT / rel).read_text(encoding="utf-8")
        assert clauses_fmt in content, f"{clauses_fmt} missing from {rel}"
        assert tables_str in content, f"{tables_str} missing from {rel}"


def test_frontend_css_svgs_and_theme_sync_hygiene():
    # Guard against invalid CSS `font: ... inherit;` shorthands (silently dropped by browsers).
    invalid_font_re = re.compile(r"\bfont\s*:[^;]*\S\s+inherit\s*;")
    for css_dir in (PAGES_DIR / "assets", SITE_DIR / "assets"):
        for css_path in sorted(css_dir.glob("*.css")):
            css = css_path.read_text(encoding="utf-8")
            assert not invalid_font_re.search(css), f"Invalid font shorthand in {css_path}"

    # Verify both light and dark SVG diagram pairs exist and reflect current metrics.
    report = json.loads((ROOT / "data" / "tpdm-index-report.json").read_text(encoding="utf-8"))
    clauses_fmt = f"{report['clauses']:,}"
    tables_str = str(report["tables"])
    max_turns = str(search_agent.MAX_MODEL_CALLS)

    for folder in (PAGES_DIR / "assets" / "showcase", DOCS_SRC / "assets" / "images"):
        for variant in ("agent-loop.svg", "agent-loop-dark.svg"):
            svg = (folder / variant).read_text(encoding="utf-8")
            assert f"up to {max_turns} turns" in svg, f"Stale turn cap in {folder / variant}"
        for variant in ("tpdm-rag-pipeline.svg", "tpdm-rag-pipeline-dark.svg"):
            svg = (folder / variant).read_text(encoding="utf-8")
            assert f"{clauses_fmt} numbered clauses" in svg, f"Stale clause count in {folder / variant}"
            assert f"{tables_str} tables" in svg, f"Stale table count in {folder / variant}"

    # Verify landing ARIA tabpanels, scroll sentinel, back-to-top, and rich i18n hooks.
    index_html = (PAGES_DIR / "index.html").read_text(encoding="utf-8")
    assert 'class="top-sentinel"' in index_html
    assert 'id="to-top"' in index_html
    assert 'role="tabpanel"' in index_html
    assert 'aria-controls="showcase-panel-map"' in index_html
    assert 'data-i18n-rich="p3Body"' in index_html

    # Verify docs left-sidebar mode, custom top header, theme-sync JS, and Mermaid tokens.
    mkdocs_yml = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert "navigation.tabs" not in mkdocs_yml
    assert "custom_dir: docs/overrides" in mkdocs_yml
    assert (ROOT / "docs" / "overrides" / "partials" / "header.html").is_file()
    assert "assets/javascripts/theme-sync.js" in mkdocs_yml
    assert (DOCS_SRC / "assets" / "javascripts" / "theme-sync.js").is_file()
    extra_css = (DOCS_SRC / "assets" / "stylesheets" / "extra.css").read_text(encoding="utf-8")
    assert "--md-mermaid-sequence-note-fg-color" in extra_css
