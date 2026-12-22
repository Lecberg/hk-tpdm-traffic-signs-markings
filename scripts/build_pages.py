"""Assemble the static GitHub Pages bundle (Product Intro + Docs + relocated Gallery).

Keeps ``site/`` and ``docker/`` strictly on the original Docker app layout
(``index.html`` = Gallery, ``map.html``, ``assistant.html``) while building the
GitHub Pages release bundle with:
  - ``index.html`` = Bilingual Product Introduction landing page (from ``pages/``)
  - ``gallery.html`` = Relocated Drawing Gallery (links rewritten from ``index.html``)
  - ``map.html`` / ``assistant.html`` = Updated static nav + fixed CSS/theme sync
  - ``docs/`` = Compiled bilingual MkDocs Material portal (``en`` + ``zh``)
  - ``.nojekyll``
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = ROOT / "site"
PAGES_DIR = ROOT / "pages"


def _rewrite_exact(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise RuntimeError(f"Expected pattern not found in {path.name}: {old!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _patch_static_js_gallery_links(output_dir: Path) -> None:
    assistant_js = output_dir / "assets" / "assistant.js"
    _rewrite_exact(
        assistant_js,
        "    var toGallery = el('a', 'assistant-link', 'Browse gallery');\n"
        "    toGallery.href = 'index.html';\n"
        "    var toMap = el('a', 'assistant-link', 'Open map');\n"
        "    toMap.href = 'map.html';\n"
        "    actions.appendChild(toGallery);",
        "    var toHome = el('a', 'assistant-link', 'Product overview');\n"
        "    toHome.href = 'index.html';\n"
        "    var toDocs = el('a', 'assistant-link', 'Engineering docs');\n"
        "    toDocs.href = 'docs/';\n"
        "    var toGallery = el('a', 'assistant-link', 'Browse gallery');\n"
        "    toGallery.href = 'gallery.html';\n"
        "    var toMap = el('a', 'assistant-link', 'Open map');\n"
        "    toMap.href = 'map.html';\n"
        "    actions.appendChild(toHome);\n"
        "    actions.appendChild(toDocs);\n"
        "    actions.appendChild(toGallery);",
    )
    _rewrite_exact(
        assistant_js,
        "location.href = 'index.html';",
        "location.href = 'gallery.html';",
    )
    _rewrite_exact(
        output_dir / "assets" / "inline-map.js",
        'href="index.html?q=',
        'href="gallery.html?q=',
    )
    _rewrite_exact(
        output_dir / "assets" / "map.js",
        'href="index.html?q=',
        'href="gallery.html?q=',
    )


def _find_mkdocs_exe() -> str:
    exe_dir = Path(sys.executable).resolve().parent
    for name in ("mkdocs.exe", "mkdocs"):
        candidate = exe_dir / name
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("mkdocs")
    if found:
        return found
    raise FileNotFoundError("mkdocs executable not found; install with `pip install -e .[docs]`.")


def assemble_pages(
    output_dir: Path,
    *,
    build_docs: bool = True,
    site_url: str | None = None,
) -> Path:
    output_dir = output_dir.resolve()
    if output_dir.exists():
        shutil.rmtree(output_dir)

    shutil.copytree(
        SITE_DIR,
        output_dir,
        ignore=shutil.ignore_patterns("docs"),
    )
    shutil.copytree(PAGES_DIR, output_dir, dirs_exist_ok=True)
    _patch_static_js_gallery_links(output_dir)

    if build_docs:
        env = os.environ.copy()
        if site_url:
            env["MKDOCS_SITE_URL"] = site_url
        docs_out = output_dir / "docs"
        subprocess.run(
            [_find_mkdocs_exe(), "build", "--strict", "-d", str(docs_out)],
            cwd=str(ROOT),
            env=env,
            check=True,
        )

    (output_dir / ".nojekyll").write_text("", encoding="utf-8")
    return output_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the static GitHub Pages bundle.")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "_pages",
        help="Destination directory (default: _pages)",
    )
    parser.add_argument(
        "--skip-docs",
        action="store_true",
        help="Assemble static site files without invoking mkdocs build",
    )
    parser.add_argument(
        "--site-url",
        default=None,
        help="Optional override for MKDOCS_SITE_URL (e.g. http://127.0.0.1:8519/docs/)",
    )
    args = parser.parse_args(argv)
    out = assemble_pages(args.output, build_docs=not args.skip_docs, site_url=args.site_url)
    print(f"Assembled GitHub Pages bundle at {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
