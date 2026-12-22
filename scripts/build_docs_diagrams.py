"""Generate 8 custom bilingual (EN/ZH) light+dark SVG diagrams for HK Traffic Signs Docs.

Matches and elevates the visual system of agent-loop.svg and tpdm-rag-pipeline.svg.
"""

from __future__ import annotations

import html
import os
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "src" / "assets" / "images"


# ---------------------------------------------------------------------------
# Color Tokens (Light & Dark)
# ---------------------------------------------------------------------------

THEMES = {
    "light": {
        "outer_bg": "#ffffff",
        "outer_stroke": "#dde3ee",
        "divider": "#e5eaf2",
        "dot_grid": "#cbd5e1",
        "dot_opacity": "0.35",
        "title": "#0f172a",
        "subtitle": "#5a6678",
        "legend_text": "#475569",
        "body_text": "#334155",
        "muted_text": "#64748b",
        "zone_bg": "#f5f8fc",
        "zone_stroke": "#cbd5e1",
        "zone_label": "#475569",
        "pill_bg": "#ffffff",
        "pill_stroke": "#cbd5e1",
        "pill_text": "#1e293b",
        "shadow_color": "#0f172a",
        "shadow_opacity": "0.06",
        "edge_muted": "#64748b",
        "blue": {
            "bg": "#eef5ff",
            "head": "#dceaff",
            "stroke": "#0f5fd7",
            "accent": "#0f5fd7",
            "badge_bg": "#dbeafe",
            "badge_fg": "#0a46a3",
            "zone_bg": "#f0f6ff",
            "zone_stroke": "#93c5fd",
        },
        "teal": {
            "bg": "#e9f8f5",
            "head": "#d2f1eb",
            "stroke": "#0e8a7d",
            "accent": "#0e8a7d",
            "badge_bg": "#ccfbf1",
            "badge_fg": "#0f766e",
            "zone_bg": "#effaf8",
            "zone_stroke": "#7dd3c8",
        },
        "amber": {
            "bg": "#fef7e8",
            "head": "#fce9c5",
            "stroke": "#c97a00",
            "accent": "#b46900",
            "badge_bg": "#fef3c7",
            "badge_fg": "#92400e",
            "zone_bg": "#fffaf0",
            "zone_stroke": "#f0c274",
        },
        "purple": {
            "bg": "#f5f1ff",
            "head": "#e8deff",
            "stroke": "#7c3aed",
            "accent": "#6d28d9",
            "badge_bg": "#ede9fe",
            "badge_fg": "#5b21b6",
            "zone_bg": "#f8f5ff",
            "zone_stroke": "#c4b5fd",
        },
        "green": {
            "bg": "#eaf8f0",
            "head": "#d3f2e1",
            "stroke": "#18864b",
            "accent": "#157a43",
            "badge_bg": "#dcfce7",
            "badge_fg": "#166534",
            "zone_bg": "#f0faf4",
            "zone_stroke": "#86efac",
        },
        "slate": {
            "bg": "#f8fafc",
            "head": "#edf1f7",
            "stroke": "#64748b",
            "accent": "#475569",
            "badge_bg": "#e2e8f0",
            "badge_fg": "#334155",
            "zone_bg": "#f8fafc",
            "zone_stroke": "#cbd5e1",
        },
    },
    "dark": {
        "outer_bg": "#141923",
        "outer_stroke": "#293244",
        "divider": "#263042",
        "dot_grid": "#475569",
        "dot_opacity": "0.22",
        "title": "#eef2f7",
        "subtitle": "#9aa6b8",
        "legend_text": "#a6b3c6",
        "body_text": "#c4cedd",
        "muted_text": "#8d9bb0",
        "zone_bg": "#1a2130",
        "zone_stroke": "#334155",
        "zone_label": "#9aa6b8",
        "pill_bg": "#1b2333",
        "pill_stroke": "#3a475e",
        "pill_text": "#e2e8f0",
        "shadow_color": "#000000",
        "shadow_opacity": "0.32",
        "edge_muted": "#94a3b8",
        "blue": {
            "bg": "#16243d",
            "head": "#1d3154",
            "stroke": "#5b9bff",
            "accent": "#7bb0ff",
            "badge_bg": "#1e3a66",
            "badge_fg": "#93c5fd",
            "zone_bg": "#141f33",
            "zone_stroke": "#33588f",
        },
        "teal": {
            "bg": "#102927",
            "head": "#153835",
            "stroke": "#2dd4bf",
            "accent": "#5eead4",
            "badge_bg": "#134e4a",
            "badge_fg": "#5eead4",
            "zone_bg": "#0f2221",
            "zone_stroke": "#226b64",
        },
        "amber": {
            "bg": "#2b2010",
            "head": "#3a2a14",
            "stroke": "#f5a623",
            "accent": "#fcd34d",
            "badge_bg": "#4d3512",
            "badge_fg": "#fde68a",
            "zone_bg": "#241c11",
            "zone_stroke": "#785722",
        },
        "purple": {
            "bg": "#221839",
            "head": "#2e204d",
            "stroke": "#a78bfa",
            "accent": "#c4b5fd",
            "badge_bg": "#3b2369",
            "badge_fg": "#ddd6fe",
            "zone_bg": "#1d1530",
            "zone_stroke": "#5b3f96",
        },
        "green": {
            "bg": "#11291d",
            "head": "#163827",
            "stroke": "#34d399",
            "accent": "#6ee7b7",
            "badge_bg": "#14492f",
            "badge_fg": "#86efac",
            "zone_bg": "#0f2218",
            "zone_stroke": "#236c49",
        },
        "slate": {
            "bg": "#1b2230",
            "head": "#232c3d",
            "stroke": "#7c8ca3",
            "accent": "#cbd5e1",
            "badge_bg": "#2a3548",
            "badge_fg": "#cbd5e1",
            "zone_bg": "#181f2c",
            "zone_stroke": "#3a475e",
        },
    },
}

SANS = '"Segoe UI", system-ui, -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif'
MONO = '"Cascadia Code", "JetBrains Mono", Consolas, ui-monospace, monospace'


def esc(s: str) -> str:
    return html.escape(s, quote=True)


# ---------------------------------------------------------------------------
# Minimalist 16x16 Vector Icons (stroke-based, crisp at any DPI)
# ---------------------------------------------------------------------------

def icon_svg(name: str, x: float, y: float, color: str, size: float = 14) -> str:
    scale = size / 16.0
    paths = {
        "book": '<path d="M2.5 3.5h4a2 2 0 0 1 1.5 1v8.5a1.5 1.5 0 0 0-1.5-.8h-4zM13.5 3.5h-4a2 2 0 0 0-1.5 1v8.5a1.5 1.5 0 0 1 1.5-.8h4z"/>',
        "cpu": '<rect x="4" y="4" width="8" height="8" rx="1.5"/><path d="M6.5 1.5v2.5M9.5 1.5v2.5M6.5 12v2.5M9.5 12v2.5M1.5 6.5h2.5M1.5 9.5h2.5M12 6.5h2.5M12 9.5h2.5"/>',
        "chart": '<path d="M2.5 13.5h11M4.5 11V8M8 11V5M11.5 11V3.5"/>',
        "code": '<path d="M5.5 4.5L2 8l3.5 3.5M10.5 4.5L14 8l-3.5 3.5M9 3.5l-2 9"/>',
        "adr": '<path d="M4 2.5h5.5L13 6v7.5H4z"/><path d="M9.5 2.5V6H13M6 8.5h4.5M6 11h3"/>',
        "map": '<path d="M2 4l4-1.5 4 1.5 4-1.5v9.5l-4 1.5-4-1.5-4 1.5zM6 2.5v9.5M10 4v9.5"/>',
        "user": '<circle cx="8" cy="5.2" r="2.7"/><path d="M2.8 13.5c.8-2.6 2.7-3.7 5.2-3.7s4.4 1.1 5.2 3.7"/>',
        "globe": '<circle cx="8" cy="8" r="5.8"/><path d="M2.4 8h11.2M8 2.2c1.7 1.7 2.4 3.7 2.4 5.8S9.7 12.1 8 13.8C6.3 12.1 5.6 10.1 5.6 8S6.3 3.9 8 2.2z"/>',
        "box": '<path d="M8 2l5.5 3v6L8 14l-5.5-3V5z"/><path d="M2.5 5L8 8l5.5-3M8 8v6"/>',
        "terminal": '<rect x="2" y="3" width="12" height="10" rx="1.8"/><path d="M4.8 6.5L7.2 8.2 4.8 10M8.5 10h2.7"/>',
        "cloud": '<path d="M4.5 12.5h7.3a2.7 2.7 0 0 0 .3-5.4A3.8 3.8 0 0 0 4.8 6 2.8 2.8 0 0 0 4.5 12.5z"/>',
        "db": '<ellipse cx="8" cy="4.2" rx="5" ry="2"/><path d="M3 4.2v7.6c0 1.1 2.2 2 5 2s5-.9 5-2V4.2M3 8c0 1.1 2.2 2 5 2s5-.9 5-2"/>',
        "shield": '<path d="M8 2l5 2v4c0 3.2-2.1 5.2-5 6.2C5.1 13.2 3 11.2 3 8V4z"/><path d="M5.8 8.2l1.6 1.6 3.1-3.3"/>',
        "layers": '<path d="M8 2.5l5.5 3L8 8.5l-5.5-3zM2.5 8.5L8 11.5l5.5-3M2.5 11.2L8 14.2l5.5-3"/>',
        "spark": '<path d="M8 2l1.4 4.1L13.5 7.5 9.4 8.9 8 13l-1.4-4.1-4.1-1.4 4.1-1.4z"/>',
        "search": '<circle cx="7" cy="7" r="4.3"/><path d="M10.3 10.3L13.5 13.5"/>',
        "curve": '<path d="M2.5 12.5C2.5 6 7 3.5 13.5 3.5"/><circle cx="2.5" cy="12.5" r="1.4" fill="currentColor"/><circle cx="13.5" cy="3.5" r="1.4" fill="currentColor"/><path d="M2.5 12.5L6.5 4.5" stroke-dasharray="1.5 1.5"/>',
        "poly": '<polygon points="8,2.2 13.5,6.2 11.4,13 4.6,13 2.5,6.2"/>',
        "cad": '<rect x="2.5" y="2.5" width="11" height="11" rx="1.2"/><path d="M2.5 6.5h11M6.5 6.5v7"/>',
        "check": '<circle cx="8" cy="8" r="5.5"/><path d="M5.5 8.2l1.7 1.8 3.4-3.6"/>',
        "wrench": '<path d="M10.5 2.8a3.2 3.2 0 0 0-3.8 4.4L3 10.9a1.4 1.4 0 0 0 2 2l3.7-3.7a3.2 3.2 0 0 0 4.4-3.8l-1.9 1.9-1.8-1.8z"/>',
        "filter": '<path d="M2.5 3.5h11L9.4 8.3v4.2l-2.8-1.2V8.3z"/>',
    }
    body = paths.get(name, paths["box"])
    return (
        f'<g transform="translate({x:.1f},{y:.1f}) scale({scale:.3f})" '
        f'fill="none" stroke="{color}" stroke-width="1.5" '
        f'stroke-linecap="round" stroke-linejoin="round" color="{color}">{body}</g>'
    )


# ---------------------------------------------------------------------------
# SVG Builder Primitives
# ---------------------------------------------------------------------------

class SvgCanvas:
    def __init__(
        self,
        width: int,
        height: int,
        theme_name: str,
        title: str,
        subtitle: str,
        legend: list[tuple[str, str]],
        header_icon: str = "layers",
        grid_bg: bool = True,
    ):
        self.w = width
        self.h = height
        self.theme_name = theme_name
        self.t = THEMES[theme_name]
        self.title = title
        self.subtitle = subtitle
        self.legend = legend
        self.header_icon = header_icon
        self.grid_bg = grid_bg
        self.parts: list[str] = []
        self._clip_id = 0

    def add(self, raw: str) -> None:
        self.parts.append(raw)

    def next_clip(self) -> str:
        self._clip_id += 1
        return f"clip-{self._clip_id}"

    def zone(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str,
        color_key: str | None = None,
        right_label: str | None = None,
        rx: int = 14,
    ) -> None:
        if color_key:
            c = self.t[color_key]
            bg = c["zone_bg"]
            stroke = c["zone_stroke"]
            lfg = c["accent"]
        else:
            bg = self.t["zone_bg"]
            stroke = self.t["zone_stroke"]
            lfg = self.t["zone_label"]
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{bg}" stroke="{stroke}" stroke-width="1.25" stroke-dasharray="5 4" />'
        )
        if label:
            self.add(
                f'<text x="{x + 14}" y="{y + 20}" font-size="11" font-weight="700" '
                f'letter-spacing="0.03em" fill="{lfg}">{esc(label)}</text>'
            )
        if right_label:
            self.add(
                f'<text x="{x + w - 14}" y="{y + 20}" text-anchor="end" font-size="10.5" '
                f'font-family=\'{MONO}\' fill="{self.t["muted_text"]}">{esc(right_label)}</text>'
            )

    def card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color_key: str,
        kicker: str,
        title: str,
        lines: list[str],
        *,
        icon: str | None = None,
        badge: str | None = None,
        mono_title: bool = False,
        rx: int = 12,
        head_h: int = 26,
        title_size: float = 13.5,
        line_size: float = 11.2,
        line_gap: float = 16.5,
    ) -> None:
        c = self.t[color_key]
        cid = self.next_clip()
        self.add(
            f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>'
        )
        # Main card body with soft shadow
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{c["bg"]}" filter="url(#card-shadow)" />'
        )
        # Tinted header band clipped to top rounded corners
        if head_h > 0:
            self.add(
                f'<rect x="{x}" y="{y}" width="{w}" height="{head_h}" '
                f'fill="{c["head"]}" clip-path="url(#{cid})" />'
            )
            self.add(
                f'<line x1="{x}" y1="{y + head_h}" x2="{x + w}" y2="{y + head_h}" '
                f'stroke="{c["stroke"]}" stroke-opacity="0.22" stroke-width="1" />'
            )
        # Crisp border on top
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="none" stroke="{c["stroke"]}" stroke-width="1.65" />'
        )
        # Header content
        tx = x + 12
        if icon:
            self.add(icon_svg(icon, x + 10, y + (head_h - 13) / 2, c["accent"], size=13))
            tx = x + 28
        if kicker:
            self.add(
                f'<text x="{tx}" y="{y + head_h - 8.5}" font-size="10" font-weight="700" '
                f'letter-spacing="0.04em" fill="{c["accent"]}">{esc(kicker)}</text>'
            )
        if badge:
            bw = max(46, len(badge) * 6.3 + 14)
            bx = x + w - bw - 8
            by = y + (head_h - 17) / 2
            self.add(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="17" rx="8.5" '
                f'fill="{c["badge_bg"]}" stroke="{c["stroke"]}" stroke-opacity="0.35" stroke-width="1" />'
            )
            self.add(
                f'<text x="{bx + bw / 2:.1f}" y="{by + 11.8:.1f}" text-anchor="middle" '
                f'font-size="9.5" font-weight="700" font-family=\'{MONO}\' '
                f'fill="{c["badge_fg"]}">{esc(badge)}</text>'
            )
        # Title
        title_y = y + head_h + 20
        font_attr = f'font-family=\'{MONO}\'' if mono_title else ""
        self.add(
            f'<text x="{x + 12}" y="{title_y}" font-size="{title_size}" font-weight="700" '
            f'{font_attr} fill="{self.t["title"]}">{esc(title)}</text>'
        )
        # Detail lines
        ly = title_y + 18
        for ln in lines:
            self.add(
                f'<text x="{x + 12}" y="{ly:.1f}" font-size="{line_size}" '
                f'fill="{self.t["body_text"]}">{esc(ln)}</text>'
            )
            ly += line_gap

    def pill_node(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color_key: str,
        text: str,
        subtext: str | None = None,
        icon: str | None = None,
    ) -> None:
        c = self.t[color_key]
        rx = h / 2 if not subtext else 12
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx:.1f}" '
            f'fill="{c["bg"]}" stroke="{c["stroke"]}" stroke-width="1.8" filter="url(#card-shadow)" />'
        )
        cx = x + w / 2
        if subtext:
            tx = cx + (8 if icon else 0)
            if icon:
                self.add(icon_svg(icon, x + 12, y + h / 2 - 7, c["accent"], size=14))
            self.add(
                f'<text x="{tx}" y="{y + h * 0.43:.1f}" text-anchor="middle" font-size="13" '
                f'font-weight="700" fill="{self.t["title"]}">{esc(text)}</text>'
            )
            self.add(
                f'<text x="{tx}" y="{y + h * 0.77:.1f}" text-anchor="middle" font-size="10.8" '
                f'fill="{self.t["muted_text"]}">{esc(subtext)}</text>'
            )
        else:
            if icon:
                self.add(icon_svg(icon, x + 12, y + h / 2 - 7, c["accent"], size=14))
                self.add(
                    f'<text x="{x + 31}" y="{y + h / 2 + 4.5:.1f}" font-size="12.5" '
                    f'font-weight="700" fill="{self.t["title"]}">{esc(text)}</text>'
                )
            else:
                self.add(
                    f'<text x="{cx}" y="{y + h / 2 + 4.5:.1f}" text-anchor="middle" font-size="12.5" '
                    f'font-weight="700" fill="{self.t["title"]}">{esc(text)}</text>'
                )

    def arrow(
        self,
        d: str,
        color_key: str | None = None,
        *,
        dashed: bool = False,
        width: float = 1.9,
        both: bool = False,
    ) -> None:
        if color_key:
            stroke = self.t[color_key]["stroke"]
            marker = f"arr-{color_key}"
        else:
            stroke = self.t["edge_muted"]
            marker = "arr-muted"
        dash_attr = ' stroke-dasharray="5 4"' if dashed else ""
        start_attr = f' marker-start="url(#{marker})"' if both else ""
        self.add(
            f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}"'
            f'{dash_attr}{start_attr} marker-end="url(#{marker})" />'
        )

    def line(
        self,
        d: str,
        color_key: str | None = None,
        *,
        dashed: bool = False,
        width: float = 1.8,
    ) -> None:
        stroke = self.t[color_key]["stroke"] if color_key else self.t["edge_muted"]
        dash_attr = ' stroke-dasharray="5 4"' if dashed else ""
        self.add(
            f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}"{dash_attr} />'
        )

    def edge_pill(
        self,
        cx: float,
        cy: float,
        text: str,
        color_key: str | None = None,
        *,
        min_w: float = 64,
        font_size: float = 10.5,
        mono: bool = False,
    ) -> None:
        # Estimate width safely for mixed ASCII + CJK
        est = sum(11.0 if ord(ch) > 127 else 6.1 for ch in text) + 18
        pw = max(min_w, est)
        ph = 21
        if color_key:
            stroke = self.t[color_key]["stroke"]
            fg = self.t[color_key]["accent"]
        else:
            stroke = self.t["pill_stroke"]
            fg = self.t["pill_text"]
        f_attr = f'font-family=\'{MONO}\'' if mono else ""
        self.add(
            f'<rect x="{cx - pw / 2:.1f}" y="{cy - ph / 2:.1f}" width="{pw:.1f}" height="{ph}" '
            f'rx="10.5" fill="{self.t["pill_bg"]}" stroke="{stroke}" stroke-opacity="0.7" stroke-width="1.15" />'
        )
        self.add(
            f'<text x="{cx:.1f}" y="{cy + 3.6:.1f}" text-anchor="middle" font-size="{font_size}" '
            f'font-weight="600" {f_attr} fill="{fg}">{esc(text)}</text>'
        )

    def render(self) -> str:
        t = self.t
        markers = []
        for key in ("blue", "teal", "amber", "purple", "green", "slate"):
            col = t[key]["stroke"]
            markers.append(
                f'    <marker id="arr-{key}" viewBox="0 0 10 10" refX="8.2" refY="5" '
                f'markerWidth="6.2" markerHeight="6.2" orient="auto-start-reverse">'
                f'<path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{col}" /></marker>'
            )
        markers.append(
            f'    <marker id="arr-muted" viewBox="0 0 10 10" refX="8.2" refY="5" '
            f'markerWidth="6.2" markerHeight="6.2" orient="auto-start-reverse">'
            f'<path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{t["edge_muted"]}" /></marker>'
        )

        # Build right-aligned legend items cleanly
        legend_svg = []
        cur_x = self.w - 22
        for color_key, label in reversed(self.legend):
            lw = sum(11.5 if ord(ch) > 127 else 6.4 for ch in label)
            cur_x -= lw
            dot_x = cur_x - 10
            col = t[color_key]["stroke"]
            legend_svg.append(
                f'<circle cx="{dot_x:.1f}" cy="24" r="4.2" fill="{col}" />'
                f'<text x="{cur_x:.1f}" y="28" font-size="11" font-weight="500" '
                f'fill="{t["legend_text"]}">{esc(label)}</text>'
            )
            cur_x = dot_x - 16

        grid_rect = ""
        if self.grid_bg:
            grid_rect = (
                f'  <rect x="14" y="68" width="{self.w - 28}" height="{self.h - 82}" '
                f'rx="12" fill="url(#dot-grid)" />'
            )

        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}" role="img" aria-label="{esc(self.title)}">',
            f'  <title>{esc(self.title)}</title>',
            '  <defs>',
            f'    <style>text {{ font-family: {SANS}; }}</style>',
            f'    <filter id="card-shadow" x="-6%" y="-6%" width="112%" height="116%">',
            f'      <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="{t["shadow_color"]}" flood-opacity="{t["shadow_opacity"]}" />',
            '    </filter>',
            f'    <pattern id="dot-grid" width="18" height="18" patternUnits="userSpaceOnUse">',
            f'      <circle cx="2" cy="2" r="1" fill="{t["dot_grid"]}" fill-opacity="{t["dot_opacity"]}" />',
            '    </pattern>',
            *markers,
            '  </defs>',
            f'  <rect x="1" y="1" width="{self.w - 2}" height="{self.h - 2}" rx="16" '
            f'fill="{t["outer_bg"]}" stroke="{t["outer_stroke"]}" stroke-width="1.5" />',
            # Header icon badge
            f'  <rect x="20" y="16" width="32" height="32" rx="9" fill="{t["blue"]["head"]}" '
            f'stroke="{t["blue"]["stroke"]}" stroke-opacity="0.35" stroke-width="1.2" />',
            "  " + icon_svg(self.header_icon, 28, 24, t["blue"]["accent"], size=16),
            f'  <text x="62" y="30" font-size="14.5" font-weight="700" fill="{t["title"]}">{esc(self.title)}</text>',
            f'  <text x="62" y="47" font-size="11.2" fill="{t["subtitle"]}">{esc(self.subtitle)}</text>',
            "  " + "\n  ".join(legend_svg),
            f'  <line x1="20" y1="60" x2="{self.w - 20}" y2="60" stroke="{t["divider"]}" stroke-width="1.1" />',
            grid_rect,
            *["  " + p for p in self.parts],
            '</svg>',
        ])


# ===========================================================================
# 1. Documentation Architecture (index.md)
# ===========================================================================

def build_docs_architecture(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 386, theme,
        title="文档体系与阅读路径" if zh else "Documentation Architecture",
        subtitle="按 Diátaxis / arc42 分层组织 · 从快速部署深入系统内核、评测与配套工具" if zh else "Diátaxis & arc42 structure · start at Quick Start, branch into Core, Verification & Companion Tools",
        legend=[
            ("blue", "入门与核心" if zh else "Start & Core"),
            ("amber", "质量评测" if zh else "Evaluation"),
            ("teal", "接口参考" if zh else "Reference"),
            ("purple", "决策记录" if zh else "ADRs"),
            ("green", "配套模块" if zh else "Companions"),
        ],
        header_icon="book",
    )

    # Trunk connector: Start -> Core (top) and Start -> Companion (bottom)
    c.arrow("M 244 202 L 284 202 Q 296 202 296 190 L 296 164 Q 296 152 308 152 L 336 152", "blue")
    c.arrow("M 244 236 L 284 236 Q 296 236 296 248 L 296 294 Q 296 306 308 306 L 336 306", "green")

    # Branch connectors: Core -> Eval, Ref, ADR
    c.arrow("M 578 134 L 616 134 Q 628 134 628 122 L 628 122 Q 628 110 640 110 L 668 110", "amber")
    c.arrow("M 578 160 L 668 160", "teal")
    c.arrow("M 578 186 L 616 186 Q 628 186 628 198 L 628 214 Q 628 226 640 226 L 668 226", "purple")

    # Root Node: Start
    c.card(
        28, 152, 216, 134, "blue",
        kicker="ENTRY · START HERE" if not zh else "入口 · 从这里开始",
        title="概览与快速部署" if zh else "Landing & Quick Start",
        lines=(
            ["• 项目全景与核心指标", "• Docker 一键启动与配置", "• 智能助手端到端使用指南", "• 双语导航（EN / 简体中文）"]
            if zh else
            ["• Overview & live key metrics", "• Docker Quick Start setup", "• Assistant User Guide", "• Bilingual EN / 简体中文 docs"]
        ),
        icon="spark",
        badge="START",
    )

    # Middle Top: Assistant Core
    c.card(
        340, 92, 238, 136, "blue",
        kicker="ARC42 / C4 CORE" if not zh else "核心架构 · ARC42 / C4",
        title="助手核心架构" if zh else "Assistant Core",
        lines=(
            ["• C4 三层系统与容器拓扑", "• LangGraph 状态机与 HITL", "• TPDM 第三卷 FTS5 RAG 引擎", "• 四道确定性护栏与会话持久化"]
            if zh else
            ["• C4 System, Container & Code", "• LangGraph Loop & HITL", "• TPDM Vol. 3 FTS5 RAG Engine", "• 4-Rail Guardrails & Sessions"]
        ),
        icon="cpu",
        badge="6 PAGES",
    )

    # Middle Bottom: Companion Modules
    c.card(
        340, 250, 572, 108, "green",
        kicker="COMPANION TOOLS & PIPELINES" if not zh else "配套模块与数据流水线",
        title="配套模块与离线构建流水线" if zh else "Companion Modules & Pipelines",
        lines=(
            ["• 实测标志交互地图（157,372 点位） · 标准图纸画廊（1,327 套 SVG/DXF）",
             "• svg2dxf 三阶段 CAD 转换引擎 · 数据解析、索引构建与人工审校流水线"]
            if zh else
            ["• Interactive Survey Map (157,372 signs) · Drawing Gallery (1,327 SVG/DXF)",
             "• svg2dxf 3-stage CAD converter · Offline PDF indexing & sign metadata pipelines"]
        ),
        icon="map",
        badge="4 PAGES",
    )

    # Right Leaf 1: Evaluation
    c.card(
        672, 76, 240, 74, "amber",
        kicker="VERIFICATION" if not zh else "质量与评测",
        title="四层 RAG 评测与 CI" if zh else "4-Layer Benchmark & CI",
        lines=["68 用例基准 v2.0 · 自动化测试" if zh else "68-case v2.0 · Pytest & UI CI"],
        icon="chart",
        badge="98.9%",
        head_h=24,
        title_size=13,
    )

    # Right Leaf 2: Reference
    c.card(
        672, 160, 240, 74, "teal",
        kicker="CONTRACTS" if not zh else "参考手册",
        title="API / 工具 / 配置 / Schema" if zh else "API, Tools & Schemas",
        lines=["HTTP 端点 · 8 工具契约 · SQLite 表" if zh else "HTTP endpoints · 8 tools · SQLite"],
        icon="code",
        badge="4 DOCS",
        head_h=24,
        title_size=13,
    )

    # Right Leaf 3: ADRs (wait - let's check y overlap with Companion at y=250!)
    # Let's move Companion slightly down or keep 3 compact right leaves!
    # Wait: Leaf 3 at y=244 would collide with Companion (y=250, w=572).
    # Let's make Companion width=238 (under Assistant Core) OR give more height!
    # Even cleaner: put Companion on bottom-left/middle (x=340, w=238) and Right column has 3 leaves (y=76, 174, 272)!
    return _build_docs_architecture_clean(theme, lang)


def _build_docs_architecture_clean(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 396, theme,
        title="文档体系与阅读路径" if zh else "Documentation Architecture",
        subtitle="按 Diátaxis / arc42 分层组织 · 从快速部署深入核心架构、评测基准、参考手册与配套工具" if zh else "Diátaxis & arc42 hierarchy · branch from Quick Start into Core, Evaluation, Reference, ADRs & Companions",
        legend=[
            ("blue", "入门与核心" if zh else "Start & Core"),
            ("amber", "评测与 CI" if zh else "Evaluation"),
            ("teal", "技术参考" if zh else "Reference"),
            ("purple", "决策记录" if zh else "ADRs"),
            ("green", "配套模块" if zh else "Companions"),
        ],
        header_icon="book",
    )

    # Connectors: Start -> Core & Start -> Companion
    c.arrow("M 244 210 L 278 210 Q 290 210 290 198 L 290 162 Q 290 150 302 150 L 330 150", "blue")
    c.arrow("M 244 246 L 278 246 Q 290 246 290 258 L 290 300 Q 290 312 302 312 L 330 312", "green")

    # Connectors: Core -> Eval, Ref, ADR (clean 3-way tree bus)
    c.arrow("M 588 134 L 616 134 Q 628 134 628 122 L 628 122 Q 628 112 640 112 L 668 112", "amber")
    c.arrow("M 588 164 L 616 164 Q 628 164 628 176 L 628 206 Q 628 218 640 218 L 668 218", "teal")
    c.arrow("M 588 190 L 606 190 Q 618 190 618 202 L 618 312 Q 618 324 630 324 L 668 324", "purple")

    # Root Node: Start
    c.card(
        26, 154, 218, 146, "blue",
        kicker="START HERE" if not zh else "阅读起点",
        title="概览与快速部署" if zh else "Landing & Quick Start",
        lines=(
            ["• 核心指标与双版本说明", "• Docker 5 分钟部署", "• 智能助手交互指南", "• EN / 简体中文同步维护"]
            if zh else
            ["• Key metrics & editions", "• 5-min Docker Quick Start", "• Assistant User Guide", "• Synced EN / 简体中文"]
        ),
        icon="spark",
        badge="ENTRY",
    )

    # Mid Top: Assistant Core
    c.card(
        334, 84, 254, 144, "blue",
        kicker="ARC42 / C4 CORE" if not zh else "核心架构 · ARC42 / C4",
        title="助手核心架构" if zh else "Assistant Core",
        lines=(
            ["• 系统上下文、容器与组件树", "• LangGraph 循环与人机协同", "• TPDM 第三卷 SQLite FTS5 RAG", "• 四道确定性护栏与会话存储"]
            if zh else
            ["• C4 Context, Container & Code", "• LangGraph Loop & HITL", "• TPDM Vol. 3 FTS5 RAG Engine", "• 4-Rail Guardrails & Sessions"]
        ),
        icon="cpu",
        badge="6 DOCS",
    )

    # Mid Bottom: Companion Modules
    c.card(
        334, 250, 254, 122, "green",
        kicker="COMPANION MODULES" if not zh else "配套模块与流水线",
        title="配套工具与数据流水线" if zh else "Companions & Pipelines",
        lines=(
            ["• 157,372 实测标志交互地图", "• 1,327 套 SVG/DXF 标准画廊", "• svg2dxf CAD 转换与构建管线"]
            if zh else
            ["• 157,372-sign Survey Map", "• 1,327-drawing SVG/DXF Gallery", "• svg2dxf CAD & Index Pipelines"]
        ),
        icon="map",
        badge="4 DOCS",
    )

    # Right Leaves (3 evenly spaced cards)
    c.card(
        672, 78, 242, 86, "amber",
        kicker="EVALUATION & CI" if not zh else "评测与质量保障",
        title="四层 RAG 评测与 CI" if zh else "4-Layer Benchmark & CI",
        lines=(
            ["• 68 用例基准 · 98.9% L3 召回", "• Pytest、Playwright 与部署 CI"]
            if zh else
            ["• 68-case v2.0 · 98.9% L3 recall", "• Pytest, Playwright & Pages CI"]
        ),
        icon="chart",
        badge="2 DOCS",
        head_h=24,
        title_size=13,
        line_gap=15.5,
    )

    c.card(
        672, 182, 242, 86, "teal",
        kicker="TECHNICAL REFERENCE" if not zh else "参考手册",
        title="API / 工具 / 配置 / Schema" if zh else "API, Tools & Schemas",
        lines=(
            ["• HTTP 契约与 8 智能体工具", "• 环境变量与 SQLite 表结构"]
            if zh else
            ["• HTTP API & 8 Tool Contracts", "• Env Config & SQLite Schemas"]
        ),
        icon="code",
        badge="4 DOCS",
        head_h=24,
        title_size=13,
        line_gap=15.5,
    )

    c.card(
        672, 286, 242, 86, "purple",
        kicker="DECISION LOG" if not zh else "架构决策记录",
        title="架构决策记录 (ADR)" if zh else "Architecture Decisions",
        lines=(
            ["• ADR-001 至 ADR-005 权衡记录", "• FTS5、不透明句柄与双库分离"]
            if zh else
            ["• ADR-001 to ADR-005 trade-offs", "• FTS5, handles & split storage"]
        ),
        icon="adr",
        badge="5 ADRS",
        head_h=24,
        title_size=13,
        line_gap=15.5,
    )

    return c.render()


# ===========================================================================
# 2. C4 Level 1 — System Context (architecture.md)
# ===========================================================================

def build_c4_system_context(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 474, theme,
        title="C4 第一层 — 系统上下文（System Context）" if zh else "C4 Level 1 — System Context",
        subtitle="用户交互入口、系统三大运行形态以及与外部云端大模型 / 香港政府开放服务的边界关系" if zh else "Actors, three delivery editions of the system boundary, and external cloud & HKSAR API integrations",
        legend=[
            ("slate", "用户入口" if zh else "Actor"),
            ("blue", "系统边界" if zh else "System"),
            ("purple", "大模型 API" if zh else "LLM API"),
            ("amber", "地政总署" if zh else "Lands Dept"),
            ("green", "运输署数据" if zh else "Transport Dept"),
        ],
        header_icon="globe",
    )

    # Center Zone: System Boundary
    c.zone(
        262, 78, 304, 344,
        label="香港交通标志与道路标记系统" if zh else "HK TRAFFIC SIGNS & MARKINGS SYSTEM",
        color_key="blue",
    )

    # Right Zone: External Services
    c.zone(
        652, 78, 266, 344,
        label="外部依赖与政府开放服务" if zh else "EXTERNAL SERVICES",
        color_key=None,
    )

    # --- Arrows ---
    # Actor -> 3 System cards
    c.arrow("M 192 222 L 230 222 Q 240 222 240 212 L 240 162 Q 240 152 250 152 L 276 152", "blue")
    c.arrow("M 192 250 L 276 250", "teal")
    c.arrow("M 192 278 L 230 278 Q 240 278 240 288 L 240 350 Q 240 360 250 360 L 276 360", "slate")

    # DockerStack -> LLM (top external)
    c.arrow("M 548 238 L 598 238 Q 610 238 610 226 L 610 164 Q 610 152 622 152 L 664 152", "purple")
    c.edge_pill(608, 178, "对话与工具调用" if zh else "Chat + Tools", "purple", min_w=78)

    # DockerStack -> Lands Dept (middle external)
    c.arrow("M 548 256 L 664 256", "amber")
    c.edge_pill(608, 256, "地理编码 2326" if zh else "Geocode 2326", "amber", min_w=78)

    # Dashed browser-direct paths routed cleanly along bottom rail (y=442, y=456)
    c.arrow(
        "M 118 326 L 118 438 Q 118 446 126 446 L 614 446 Q 624 446 624 436 L 624 298 Q 624 288 634 288 L 664 288",
        "amber", dashed=True, width=1.6,
    )
    c.edge_pill(372, 446, "浏览器直连：Leaflet 地图底图瓦片" if zh else "Browser direct: Leaflet Basemap Tiles", "amber")

    c.arrow(
        "M 92 326 L 92 454 Q 92 462 100 462 L 774 462 Q 786 462 786 450 L 786 410",
        "green", dashed=True, width=1.6,
    )
    c.edge_pill(674, 462, "官方 PDF 页码锚点" if zh else "Official PDF #page=N", "green")

    # --- Cards ---
    # Left: Actor
    c.card(
        24, 174, 168, 152, "slate",
        kicker="USER / ACTOR" if not zh else "使用角色",
        title="交通工程师 / 评审" if zh else "Traffic Engineer",
        lines=(
            ["• 现代桌面 / 移动浏览器", "• 查询规范条文与表格", "• 统计实测标志分布", "• 下载 SVG / DXF 图纸"]
            if zh else
            ["• Modern Web Browser", "• Query TPDM design rules", "• Inspect surveyed signs", "• Export SVG / DXF CAD"]
        ),
        icon="user",
        badge="BROWSER",
    )

    # Center 1: GitHub Pages
    c.card(
        280, 110, 268, 86, "blue",
        kicker="STATIC EDITION" if not zh else "静态公开版",
        title="GitHub Pages 静态版" if zh else "GitHub Pages Edition",
        lines=(
            ["• 产品主页 + 双语 MkDocs 技术文档", "• 静态实测地图与图纸画廊"]
            if zh else
            ["• Product Site + Bilingual Docs", "• Static Map & Drawing Gallery"]
        ),
        icon="globe",
        badge="PUBLIC",
        head_h=24,
        title_size=13,
    )

    # Center 2: Local Docker Edition
    c.card(
        280, 208, 268, 94, "teal",
        kicker="FULL-STACK EDITION" if not zh else "本地完整版",
        title="Local Docker 完整版" if zh else "Local Docker Edition",
        lines=(
            ["• 127.0.0.1:8517 本地私有运行", "• LangGraph 助手 + FTS5 RAG + 历史库"]
            if zh else
            ["• Runs locally at 127.0.0.1:8517", "• LangGraph + FTS5 RAG + History"]
        ),
        icon="box",
        badge="DOCKER",
        head_h=24,
        title_size=13,
    )

    # Center 3: CLI
    c.card(
        280, 314, 268, 92, "slate",
        kicker="OFFLINE PYTHON PKG" if not zh else "离线命令行包",
        title="svg2dxf CLI 与本地 Web UI" if zh else "svg2dxf CLI & Local Web UI",
        lines=(
            ["• 批量 SVG 转 DXF R2010 CAD 文件", "• 零网络依赖离线运行"]
            if zh else
            ["• Batch SVG -> DXF R2010 CAD", "• 100% offline Python package"]
        ),
        icon="terminal",
        badge="OFFLINE",
        head_h=24,
        title_size=13,
    )

    # Right 1: LLM API
    c.card(
        668, 110, 234, 86, "purple",
        kicker="LLM PROVIDER" if not zh else "云端 / 自定义大模型",
        title="OpenAI 兼容大模型 API" if zh else "Cloud / Custom LLM API",
        lines=(
            ["• DeepSeek / OpenAI / Vercel", "• 支持任意 OpenAI 协议端点"]
            if zh else
            ["• DeepSeek / OpenAI / Vercel", "• Any OpenAI-compatible API"]
        ),
        icon="cloud",
        badge="HTTPS",
        head_h=24,
        title_size=13,
    )

    # Right 2: Lands Dept
    c.card(
        668, 212, 234, 88, "amber",
        kicker="HKSAR LANDS DEPT" if not zh else "香港地政总署",
        title="Lands Dept 地理服务" if zh else "HKSAR Lands Dept API",
        lines=(
            ["• locationSearch 地名检索", "• 香港底图瓦片（HK1980）"]
            if zh else
            ["• locationSearch geocoding", "• HK basemap tiles (EPSG:2326)"]
        ),
        icon="map",
        badge="GOV.HK",
        head_h=24,
        title_size=13,
    )

    # Right 3: Transport Dept
    c.card(
        668, 316, 234, 88, "green",
        kicker="TRANSPORT DEPT" if not zh else "香港运输署",
        title="TD 规范手册与开放数据" if zh else "HKSAR Transport Dept",
        lines=(
            ["• TPDM 第三卷官方 PDF 锚点", "• DTAD 交通标志实测开放数据"]
            if zh else
            ["• TPDM Vol. 3 PDF page anchors", "• DTAD surveyed sign open data"]
        ),
        icon="book",
        badge="OPEN DATA",
        head_h=24,
        title_size=13,
    )

    return c.render()


# ===========================================================================
# 3. C4 Level 2 — Container & Deployment Topology (architecture.md)
# ===========================================================================

def build_c4_container_topology(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 586, theme,
        title="C4 第二层 — 容器与部署拓扑（Docker 完整版）" if zh else "C4 Level 2 — Container & Deployment Topology",
        subtitle="最小权限双容器隔离（read_only 根文件系统）· Nginx 反向代理与只读/持久化双库分离" if zh else "Hardened two-container Compose stack (read_only rootfs) · Nginx reverse proxy & split RO/WAL storage",
        legend=[
            ("slate", "浏览器" if zh else "Browser"),
            ("blue", "web 容器" if zh else "web (Nginx)"),
            ("teal", "backend 容器" if zh else "backend (Flask)"),
            ("amber", "持久化卷" if zh else "SQLite Volume"),
        ],
        header_icon="box",
    )

    # Top Browser bar
    c.pill_node(
        290, 76, 360, 44, "slate",
        text="浏览器 · http://localhost:8517" if zh else "Browser · http://localhost:8517",
        subtext="单端口统一入口（127.0.0.1 仅本机监听）" if zh else "Single localhost entry point (loopback-only binding)",
        icon="globe",
    )

    # Outer Docker Compose Network Zone
    c.zone(
        22, 162, 896, 412,
        label="DOCKER COMPOSE INTERNAL NETWORK" if not zh else "DOCKER COMPOSE 内部隔离网络",
        right_label="compose.yaml",
    )

    # Left Sub-Zone: web container
    c.zone(
        40, 194, 386, 366,
        label="web 容器 · nginx-unprivileged:1.27.5-alpine" if zh else "web · nginx-unprivileged:1.27.5-alpine",
        color_key="blue",
        right_label="read_only · tmpfs 16m",
    )

    # Right Sub-Zone: backend container
    c.zone(
        486, 194, 414, 272,
        label="backend 容器 · python:3.12.8-slim" if zh else "backend · python:3.12.8-slim",
        color_key="teal",
        right_label="uid 10001 · 1g · 64 pids",
    )

    # --- Arrows ---
    # Browser -> web container (cleanly enters top border of web zone without piercing text)
    c.arrow("M 378 120 L 378 138 Q 378 144 370 144 L 318 144 Q 310 144 310 152 L 310 192", "blue")
    c.edge_pill(276, 144, "GET /, /docs/*, /api/*", "blue", mono=True)

    # web Proxy -> backend Gunicorn
    c.arrow("M 408 512 L 444 512 Q 456 512 456 500 L 456 262 Q 456 250 468 250 L 502 250", "teal")
    c.edge_pill(456, 366, "/api/*", "teal", min_w=54, mono=True)

    # Backend internal vertical flow
    c.arrow("M 693 274 L 693 288", "teal")
    c.arrow("M 693 338 L 693 352", "teal")
    c.arrow("M 693 402 L 693 414", "teal")

    # FlaskApp <-> Named Volume (routed cleanly down right edge of backend zone)
    c.arrow(
        "M 880 314 L 896 314 Q 906 314 906 326 L 906 514 Q 906 526 894 526 L 876 526",
        "amber", both=True,
    )
    c.edge_pill(816, 478, "WAL 读写" if zh else "WAL R/W", "amber", min_w=64)

    # --- web Container Cards ---
    c.card(
        58, 226, 350, 68, "blue",
        kicker="STATIC FRONTEND" if not zh else "静态前端页面",
        title="index · assistant · gallery · map.html",
        lines=["HTML / CSS / JS 与 Leaflet 地图前端资源" if zh else "Product site, Assistant UI, Gallery & Survey Map"],
        icon="globe",
        mono_title=True,
        head_h=22,
        title_size=12,
    )
    c.card(
        58, 306, 350, 68, "blue",
        kicker="COMPILED DOCS" if not zh else "预编译文档包",
        title="/docs/ (EN) & /docs/zh/ (简体中文)",
        lines=["MkDocs Material 静态工程文档包" if zh else "Compiled MkDocs Material bilingual bundle"],
        icon="book",
        mono_title=True,
        head_h=22,
        title_size=12,
    )
    c.card(
        58, 386, 350, 68, "slate",
        kicker="RUNTIME FEATURE FLAG" if not zh else "运行时能力配置",
        title="docker/runtime-config.json",
        lines=["{ api_enabled: true, api_version: 1 }" if not zh else "注入 { api_enabled: true, api_version: 1 }"],
        icon="code",
        mono_title=True,
        head_h=22,
        title_size=12,
    )
    c.card(
        58, 466, 350, 78, "blue",
        kicker="REVERSE PROXY" if not zh else "反向代理网关",
        title="Nginx Proxy (/api/* -> backend:8000)",
        lines=["105s 代理超时 · 同源 Cookie 与 CORS 隔离" if zh else "105s proxy timeout · same-origin cookie routing"],
        icon="shield",
        badge="105s",
        head_h=22,
        title_size=12.5,
    )

    # --- backend Container Pipeline ---
    c.pill_node(504, 226, 378, 48, "teal", "Gunicorn WSGI", "1 worker · 4 threads · 100s timeout", icon="server")
    c.pill_node(504, 290, 378, 48, "teal", "Flask API (src/svg2dxf/server/app.py)", "安全网关 · 会话锁 · 限流 · 幂等缓存" if zh else "Security gates · session locks · rate limits", icon="shield")
    c.pill_node(504, 354, 378, 48, "blue", "LangGraph SearchAgent (search_agent.py)", "有界推理循环 · 8 工具调度 · 确定性校验" if zh else "Bounded agent loop · 8 tools · deterministic verify", icon="cpu")
    c.pill_node(504, 416, 378, 42, "green", "三大只读本地数据平面" if zh else "3 Read-Only Local Data Planes", "tpdm.sqlite (RO) · map-data/ · index.json", icon="db")

    # --- Persistent Volume ---
    c.card(
        486, 492, 388, 68, "amber",
        kicker="NAMED DOCKER VOLUME" if not zh else "DOCKER 持久化命名卷",
        title="assistant_history -> sessions.sqlite",
        lines=["/var/lib/svgcad/sessions.sqlite (SQLite WAL 模式)" if zh else "/var/lib/svgcad/sessions.sqlite · WAL mode · survives restarts"],
        icon="db",
        badge="WAL",
        mono_title=True,
        head_h=22,
        title_size=12,
    )

    return c.render()


# ===========================================================================
# 4. C4 Level 3 — Backend Component Decomposition Tree Map (architecture.md)
# ===========================================================================

def build_c4_backend_components(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 560, theme,
        title="C4 第三层 — 后端组件拆解树（src/svg2dxf/server/）" if zh else "C4 Level 3 — Backend Component Tree",
        subtitle="四层树状依赖结构：HTTP 入口网关 → 会话编排与渲染层 → LLM 与工具注册表 → 四大本地数据引擎" if zh else "4-tier dependency tree: HTTP Gateway -> Orchestration -> LLM & Tool Registry -> 4 Local Data Engines",
        legend=[
            ("blue", "网关与状态图" if zh else "Gateway & Graph"),
            ("amber", "会话持久化" if zh else "Persistence"),
            ("green", "UI 渲染层" if zh else "Presentation"),
            ("purple", "LLM 适配" if zh else "LLM Provider"),
            ("teal", "工具与数据引擎" if zh else "Tools & Engines"),
        ],
        header_icon="layers",
    )

    # --- Tree Bus Lines (orthogonal, crisp!) ---
    # Tier 1 (app.py centered x=270..670, bottom y=156) -> Tier 2 bus (y=176)
    c.line("M 470 156 L 470 176", "blue")
    c.line("M 178 176 L 762 176", "blue")
    c.arrow("M 178 176 L 178 194", "blue")
    c.arrow("M 470 176 L 470 194", "amber")
    c.arrow("M 762 176 L 762 194", "green")

    # Tier 2 (search_agent.py center x=178, bottom y=288) -> Tier 3 bus (y=308)
    c.line("M 178 288 L 178 308", "purple")
    c.line("M 178 308 L 548 308", "teal")
    c.arrow("M 178 308 L 178 326", "purple")
    c.arrow("M 548 308 L 548 326", "teal")

    # Tier 3 (tools.py center x=548, bottom y=420) -> Tier 4 4-way bus (y=440)
    c.line("M 548 420 L 548 440", "teal")
    c.line("M 136 440 L 804 440", "teal")
    for cx in (136, 358, 582, 804):
        c.arrow(f"M {cx} 440 L {cx} 456", "teal")

    # --- Tier 1: Gateway ---
    c.card(
        240, 78, 460, 78, "blue",
        kicker="TIER 1 · HTTP GATEWAY" if not zh else "第一层 · HTTP 入口网关",
        title="app.py",
        lines=(
            ["HTTP 路由 · 安全网关 · 会话并发锁 · 速率限制 · 幂等请求缓存"]
            if zh else
            ["HTTP Routing · Security Gates · Session Locks · Rate Limits · Idempotency"]
        ),
        icon="shield",
        badge="FLASK",
        mono_title=True,
        head_h=24,
        title_size=14,
    )

    # --- Tier 2: Orchestration / Persistence / Presentation ---
    c.card(
        34, 196, 288, 92, "blue",
        kicker="TIER 2 · AGENT GRAPH" if not zh else "第二层 · 智能体状态图",
        title="search_agent.py",
        lines=(
            ["• LangGraph StateGraph 循环控制", "• model / tools / choose / verify / finish"]
            if zh else
            ["• LangGraph StateGraph orchestration", "• model / tools / choose / verify / finish"]
        ),
        icon="cpu",
        badge="CORE",
        mono_title=True,
        head_h=24,
    )
    c.card(
        340, 196, 260, 92, "amber",
        kicker="TIER 2 · STORAGE" if not zh else "第二层 · 持久化",
        title="session_store.py",
        lines=(
            ["• SQLite WAL 事务会话存储", "• 孤儿挂起轮次自动清理"]
            if zh else
            ["• SQLite WAL session persistence", "• Orphan waiting-turn cleanup"]
        ),
        icon="db",
        badge="WAL",
        mono_title=True,
        head_h=24,
    )
    c.card(
        618, 196, 288, 92, "green",
        kicker="TIER 2 · UI BUILDER" if not zh else "第二层 · 卡片渲染",
        title="presentation.py",
        lines=(
            ["• 纯数据确定性 UI 卡片组装", "• 引用、表格、小地图与页面动作"]
            if zh else
            ["• Deterministic data-only UI blocks", "• Citations, tables, maps & actions"]
        ),
        icon="spark",
        badge="DATA-ONLY",
        mono_title=True,
        head_h=24,
    )

    # --- Tier 3: Provider & Toolbox ---
    c.card(
        34, 328, 326, 92, "purple",
        kicker="TIER 3 · LLM ADAPTER" if not zh else "第三层 · 模型适配层",
        title="agent.py",
        lines=(
            ["• ChatCompletionsProvider 多厂商兼容", "• 双语 _summary() 确定性兜底摘要"]
            if zh else
            ["• ChatCompletionsProvider (4 providers)", "• Bilingual _summary() safe fallback"]
        ),
        icon="cloud",
        badge="4 PROVIDERS",
        mono_title=True,
        head_h=24,
    )
    c.card(
        390, 328, 326, 92, "teal",
        kicker="TIER 3 · TOOLBOX" if not zh else "第三层 · 工具注册表",
        title="tools.py",
        lines=(
            ["• 8 工具统一注册与严格参数校验", "• 不透明证据句柄签发 [c1] / [t1]"]
            if zh else
            ["• Toolbox Registry (8 agent tools)", "• Strict schema checks & opaque handles"]
        ),
        icon="wrench",
        badge="8 TOOLS",
        mono_title=True,
        head_h=24,
    )

    # --- Tier 4: 4 Local Data Engines (Leaf Row) ---
    leaf_w = 208
    leaf_h = 88
    leaves = [
        (
            32, "tpdm.py", "FTS5 RO",
            ["• TpdmIndex 只读全文检索", "• 50+ 香港粤语词表扩展"] if zh else ["• TpdmIndex (SQLite FTS5)", "• 50+ Cantonese glossary"],
        ),
        (
            254, "places.py", "EPSG:2326",
            ["• 本地地名库 + LRU 缓存", "• 地政总署 API 兜底转投影"] if zh else ["• Local gazetteer + LRU", "• Lands Dept EPSG:2326"],
        ),
        (
            478, "geo.py", "157K SIGNS",
            ["• MapData 自适应空间网格", "• Haversine 精确半径统计"] if zh else ["• MapData split-cell grid", "• Haversine radius search"],
        ),
        (
            700, "catalog.py", "1,327 SVG",
            ["• 1,327 套标准图纸索引", "• 100 项人工复核双语名称"] if zh else ["• 1,327 standard drawings", "• 100 verified sign names"],
        ),
    ]
    for lx, fname, badge, lns in leaves:
        c.card(
            lx, 458, leaf_w, leaf_h, "teal",
            kicker="DATA ENGINE" if not zh else "数据引擎",
            title=fname,
            lines=lns,
            icon="db",
            badge=badge,
            mono_title=True,
            head_h=22,
            title_size=12.5,
            line_size=10.6,
            line_gap=15,
        )

    return c.render()


# ===========================================================================
# 5. Multi-Signal Clause Ranking Formula (tpdm-rag.md)
# ===========================================================================

def build_tpdm_ranking(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 528, theme,
        title="五信号融合条文排序公式（tpdm.py）" if zh else "Multi-Signal Clause Ranking Formula",
        subtitle="无需外部向量库：融合精确条文号、香港粤语词表、图号加权、SQLite FTS5 BM25 与反向表引用" if zh else "Zero external vector DB: fuses exact clause ID, Cantonese glossary, code weight, FTS5 BM25 & reverse table boost",
        legend=[
            ("blue", "精确命中" if zh else "Exact Match"),
            ("purple", "粤语词表扩展" if zh else "Glossary"),
            ("teal", "编码与 BM25" if zh else "Code & BM25"),
            ("amber", "反向表引用" if zh else "Table Boost"),
            ("green", "融合输出" if zh else "Top-K Output"),
        ],
        header_icon="filter",
    )

    # Top Query Entry Pill
    c.pill_node(
        260, 76, 420, 44, "slate",
        text="输入查询词 + 可选章节 / 标志编码过滤" if zh else "Query + Optional Chapter / Sign Code Filter",
        subtext="search_tpdm(query, chapter?, code?)" ,
        icon="search",
    )

    # Fan-out bus from Query (y=120 -> y=140) to 3 top cards (S1 left, S2 center, S5 right)
    c.line("M 470 120 L 470 140", None)
    c.line("M 164 140 L 776 140", None)
    c.arrow("M 164 140 L 164 158", "blue")
    c.arrow("M 470 140 L 470 158", "purple")
    c.arrow("M 776 140 L 776 158", "amber")

    # S2 Glossary -> feeds S3 (mid-left) and S4 (mid-right)
    c.line("M 470 250 L 470 268", "purple")
    c.line("M 316 268 L 624 268", "purple")
    c.arrow("M 316 268 L 316 286", "teal")
    c.arrow("M 624 268 L 624 286", "teal")

    # Direct query signal also feeds S3 (routed cleanly through gap x=307 between S1 and S2)
    c.arrow("M 307 140 L 307 286", "teal", dashed=True, width=1.6)

    # Converge bus into bottom Rank Synthesis (S1, S3, S4, S5 -> y=424 -> y=444)
    c.line("M 110 250 L 110 424", "blue")
    c.line("M 316 398 L 316 424", "teal")
    c.line("M 624 398 L 624 424", "teal")
    c.line("M 830 250 L 830 424", "amber")
    c.line("M 110 424 L 830 424", "green")
    c.arrow("M 470 424 L 470 444", "green", width=2.2)

    # --- Row 1 Cards: S1, S2, S5 ---
    c.card(
        34, 160, 260, 90, "blue",
        kicker="SIGNAL 1 · EXACT ID" if not zh else "信号 1 · 精确条文号",
        title="精确条文编号命中" if zh else "Exact Clause ID Match",
        lines=(
            ["• 直接命中 § 2.3.2.1 等编号", "• 最高优先级置顶返回"]
            if zh else
            ["• Direct hit on §2.3.2.1 etc.", "• Deterministic top-rank override"]
        ),
        icon="check",
        badge="+1000.0",
        head_h=24,
    )
    c.card(
        320, 160, 300, 90, "purple",
        kicker="SIGNAL 2 · BILINGUAL EXPAND" if not zh else "信号 2 · 词表扩展",
        title="香港粤语 / 繁体工程词表" if zh else "Cantonese / CJK Glossary",
        lines=(
            ["• 50+ 本地交通术语映射为英文词元", "• 自动补充关联 TS / RM 标准编码"]
            if zh else
            ["• 50+ HK traffic terms -> EN tokens", "• Auto-expands matching TS/RM codes"]
        ),
        icon="spark",
        badge="50+ TERMS",
        head_h=24,
    )
    c.card(
        646, 160, 260, 90, "amber",
        kicker="SIGNAL 5 · REVERSE LINK" if not zh else "信号 5 · 反向引用",
        title="反向表号引用提权" if zh else "Reverse Table Boost",
        lines=(
            ["• 查询包含 Table ID 时触发", "• 提权引用该表格的正文条文"]
            if zh else
            ["• Triggered by Table ID in query", "• Boosts clauses citing that table"]
        ),
        icon="book",
        badge="+140.0",
        head_h=24,
    )

    # --- Row 2 Cards: S3, S4 ---
    c.card(
        156, 288, 320, 110, "teal",
        kicker="SIGNAL 3 · CODE WEIGHTING" if not zh else "信号 3 · 编码加权",
        title="显式或词表 TS/RM 编码加权" if zh else "Explicit or Glossary Code Match",
        lines=(
            ["• 主控 topic_code 条文：+240 / +175", "• 其他正文提及条文：+110 / +80", "• 区分法定 Cap. 374G 编码与图号"]
            if zh else
            ["• Primary topic clause: +240 / +175", "• Secondary mention: +110 / +80", "• Separates Cap. 374G TC vs TS/RM"]
        ),
        icon="code",
        badge="+240 / +175",
        head_h=24,
    )
    c.card(
        494, 288, 320, 110, "teal",
        kicker="SIGNAL 4 · FULL-TEXT IR" if not zh else "信号 4 · 全文检索",
        title="SQLite FTS5 加权 BM25" if zh else "SQLite FTS5 Weighted BM25",
        lines=(
            ["• 分词器：porter unicode61", "• 严格 AND（+90 + BM25）优先", "• 选择性 OR 回退（+30，min_token_hits≥2）"]
            if zh else
            ["• Tokenizer: porter unicode61", "• Strict AND (+90 + BM25) primary", "• Selective OR (+30, min_token_hits≥2)"]
        ),
        icon="db",
        badge="+90 / +30",
        head_h=24,
    )

    # --- Bottom Output Bar ---
    c.card(
        136, 446, 668, 66, "green",
        kicker="SCORE AGGREGATION & ENRICHMENT" if not zh else "分数累加排序与上下文富化",
        title="累加总分 -> Top-K 条文 + 关联编码、表格、图号与交叉引用" if zh else "Sum Scores -> Top-K Clauses + Enriched Codes, Tables, Diagrams & Refs",
        lines=[],
        icon="layers",
        badge="TOP-K",
        head_h=22,
        title_size=13,
    )

    return c.render()


# ===========================================================================
# 6. Four-Rail Guardrail Flow (guardrails.md)
# ===========================================================================

def build_guardrails(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 412, theme,
        title="四道确定性护栏防线（Guardrails & Verification）" if zh else "Four-Rail Deterministic Guardrails",
        subtitle="不依赖大模型自觉：在输入边界、检索数据、工具参数与输出发布前实施全链路确定性校验" if zh else "Deterministic defense-in-depth across input boundaries, retrieval, tool calls & pre-publish output verification",
        legend=[
            ("blue", "护栏 1 · 输入" if zh else "Rail 1 · Input"),
            ("purple", "规划器" if zh else "Planner"),
            ("teal", "护栏 2 & 3 · 检索/工具" if zh else "Rail 2 & 3 · Data/Tool"),
            ("amber", "护栏 4 · 输出校验" if zh else "Rail 4 · Verify"),
            ("green", "可信输出" if zh else "Verified UI"),
        ],
        header_icon="shield",
    )

    # Background dashed zone for Agent Execution Loop
    c.zone(
        336, 108, 260, 282,
        label="BOUNDED AGENT LOOP" if not zh else "有界工具调用循环",
        color_key="teal",
    )

    # --- Arrows ---
    # User Request -> Rail 1
    c.arrow("M 116 184 L 146 184", None)
    # Rail 1 -> Planner
    c.arrow("M 314 184 L 368 184", "blue")
    # Planner -> Rail 3 (down) -> Rail 2 (down) -> return up left lane of loop to Planner
    c.arrow("M 476 228 L 476 260", "purple")
    c.arrow("M 476 312 L 476 326", "teal")
    c.arrow(
        "M 372 353 L 358 353 Q 348 353 348 343 L 348 214 Q 348 204 358 204 L 368 204",
        "teal", width=1.9,
    )
    # Planner -> Rail 4
    c.arrow("M 580 184 L 616 184", "amber")
    # Rail 4 -> Planner (top bounded repair arc!)
    c.arrow(
        "M 704 138 L 704 94 Q 704 82 692 82 L 486 82 Q 474 82 474 94 L 474 138",
        "amber", dashed=True, width=2.0,
    )
    c.edge_pill(588, 82, "最多 1 次有界修复（<= 1 repair）" if zh else "<= 1 bounded repair retry", "amber")
    # Rail 4 -> Verified Output
    c.arrow("M 704 232 L 704 294", "green", width=2.2)
    c.edge_pill(704, 262, "通过或安全兜底" if zh else "verified / fallback", "green")

    # --- Nodes ---
    c.pill_node(
        20, 160, 96, 48, "slate",
        text="用户请求" if zh else "Request",
        icon="user",
    )

    c.card(
        150, 138, 164, 94, "blue",
        kicker="RAIL 1 · INPUT" if not zh else "护栏 1 · 输入",
        title="app.py",
        lines=(
            ["• 长度与字符校验", "• 限流与幂等保护"]
            if zh else
            ["• Input sanitization", "• Rate limit & locks"]
        ),
        icon="shield",
        badge="R1",
        mono_title=True,
        head_h=24,
        title_size=13,
        line_size=10.8,
    )

    c.card(
        372, 138, 208, 90, "purple",
        kicker="PLANNER" if not zh else "智能体规划器",
        title="LangGraph Planner",
        lines=(
            ["• 工具调用决策与起草", "• 最多 10 轮模型上限"]
            if zh else
            ["• Decides tools & drafts", "• Max 10 model turns"]
        ),
        icon="cpu",
        badge="LLM",
        head_h=24,
        title_size=13,
        line_size=10.8,
    )

    c.pill_node(
        372, 262, 208, 50, "teal",
        text="护栏 3：工具调用校验" if zh else "Rail 3: Tool Call Gate",
        subtext="tools.py · Schema 与句柄绑定" if zh else "tools.py · strict schema & handles",
        icon="wrench",
    )

    c.pill_node(
        372, 328, 208, 50, "teal",
        text="护栏 2：检索数据约束" if zh else "Rail 2: Retrieval Guard",
        subtext="tpdm / places / geo · 只读边界" if zh else "tpdm / places / geo · RO bounds",
        icon="db",
    )

    c.card(
        620, 138, 168, 94, "amber",
        kicker="RAIL 4 · VERIFY" if not zh else "护栏 4 · 输出",
        title="_verify + _finish",
        lines=(
            ["• 句柄与数值一致性", "• 越界零命中拒答校验"]
            if zh else
            ["• Handle & digit checks", "• Zero-hit abstention"]
        ),
        icon="shield",
        badge="NO AI",
        mono_title=True,
        head_h=24,
        title_size=12.5,
        line_size=10.8,
    )

    c.card(
        620, 298, 296, 86, "green",
        kicker="VERIFIED PUBLISH" if not zh else "可信发布输出",
        title="已校验正文 + 纯数据 UI 卡片" if zh else "Verified Prose + Data-Only Cards",
        lines=(
            ["• 展开 [TPDM §..., pp.] 官方链接", "• 确定性引用卡、表格与内嵌小地图"]
            if zh else
            ["• Expands [TPDM §..., pp.] citations", "• Deterministic cards, tables & mini-map"]
        ),
        icon="check",
        badge="0.0% CONTRADICT",
        head_h=24,
        title_size=13,
    )

    return c.render()


# ===========================================================================
# 7. 4-Layer Benchmark Architecture (evaluation/rag-benchmark.md)
# ===========================================================================

def build_rag_benchmark(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 488, theme,
        title="四层 RAG 评测架构（68 用例基准 v2.0）" if zh else "4-Layer RAG Benchmark Architecture (v2.0)",
        subtitle="由低成本离线静态审计逐层推进至端到端在线智能体召回、引用归因与人工盲评校准" if zh else "Progressive verification pyramid from $0 offline audits to live agentic recall, attribution & human calibration",
        legend=[
            ("slate", "L1 索引审计" if zh else "L1 Index Audit"),
            ("teal", "L2 纯检索 IR" if zh else "L2 Pure IR"),
            ("blue", "L3 智能体召回" if zh else "L3 Agentic"),
            ("green", "L4 质量与校准" if zh else "L4 Quality & Human"),
        ],
        header_icon="chart",
    )

    tiers = [
        (
            "L1", "slate",
            "第一层 — 解析与索引完整性审计" if zh else "Layer 1 — Parser & Index Integrity Audit",
            "$0 OFFLINE",
            "scripts/audit_index.py",
            "检查表格错行缺陷、交叉引用缺口、条文清洗卫生与只读 SQLite 结构一致性" if zh else "Audits table extraction defects, broken cross-references, clause hygiene & SQLite schema integrity",
            ["Table Defects", "Referential Gaps", "Clause Hygiene"] if not zh else ["表格缺陷审计", "交叉引用检查", "条文清洗校验"],
        ),
        (
            "L2", "teal",
            "第二层 — 纯检索器 IR 基准评测" if zh else "Layer 2 — Pure Retriever IR Benchmark",
            "$0 PURE IR",
            "scripts/eval_retrieval.py",
            "对比原始提问 message 与标准英文改写 paraphrased_en（零作弊提示），量化检索排序与拒答能力" if zh else "Compares raw user message vs clean paraphrased_en (zero oracle hints) for pure retrieval precision",
            ["Recall@1/3/5", "Table R@3", "MRR@5 · NDCG@5", "Near-Miss FPR"],
        ),
        (
            "L3", "blue",
            "第三层 — 在线智能体多轮检索召回" if zh else "Layer 3 — Live Agentic Retrieval Recall",
            "LIVE AGENT",
            "scripts/eval_e2e.py",
            "执行真实多轮 LangGraph 会话，评估工具规划、条文/表格最终召回率与稳定性（98.9% / 100%）" if zh else "Runs multi-turn LangGraph sessions measuring tool planning, clause/table recall (98.9% / 100%) & consistency",
            ["Multi-Turn Sessions", "Clause Recall 98.9%", "Table Recall 100%", "pass@1 & pass^k"],
        ),
        (
            "L4", "green",
            "第四层 — 答案质量、引用归因与人工校准" if zh else "Layer 4 — Answer Quality, Attribution & Calibration",
            "JUDGE + HUMAN",
            "scripts/calibrate.py",
            "确定性护栏校验 + TREC 核心要点召回 + 引用归因精度 + CRAG 得分 + 人工校准表一致性评估" if zh else "Deterministic checks + TREC vital nuggets + citation attribution + CRAG score + human calibration sheet",
            ["TREC Vital Nuggets", "Citation Attribution", "CRAG Score", "Human Calibration"],
        ),
    ]

    y = 78
    row_h = 84
    gap = 18
    for idx, (code, col_key, title, cost_badge, script_name, desc, chips) in enumerate(tiers):
        col = c.t[col_key]
        # Tier card
        c.add(
            f'<rect x="28" y="{y}" width="884" height="{row_h}" rx="12" '
            f'fill="{col["bg"]}" stroke="{col["stroke"]}" stroke-width="1.65" filter="url(#card-shadow)" />'
        )
        # Left medallion strip
        c.add(
            f'<rect x="28" y="{y}" width="72" height="{row_h}" rx="12" fill="{col["head"]}" />'
        )
        c.add(
            f'<rect x="88" y="{y}" width="12" height="{row_h}" fill="{col["head"]}" />'
        )
        c.add(
            f'<line x1="100" y1="{y}" x2="100" y2="{y + row_h}" stroke="{col["stroke"]}" stroke-opacity="0.28" stroke-width="1.2" />'
        )
        c.add(
            f'<text x="64" y="{y + 42}" text-anchor="middle" font-size="18" font-weight="800" '
            f'fill="{col["accent"]}">{code}</text>'
        )
        c.add(
            f'<text x="64" y="{y + 59}" text-anchor="middle" font-size="9.5" font-weight="700" '
            f'fill="{c.t["muted_text"]}">LAYER {idx + 1}</text>'
        )

        # Title + script badge + cost pill
        c.add(
            f'<text x="116" y="{y + 25}" font-size="13.8" font-weight="700" fill="{c.t["title"]}">{esc(title)}</text>'
        )
        # Cost badge (top right)
        cbw = max(86, len(cost_badge) * 6.8 + 18)
        cbx = 912 - cbw - 12
        c.add(
            f'<rect x="{cbx:.1f}" y="{y + 10}" width="{cbw:.1f}" height="20" rx="10" '
            f'fill="{col["badge_bg"]}" stroke="{col["stroke"]}" stroke-opacity="0.45" stroke-width="1" />'
        )
        c.add(
            f'<text x="{cbx + cbw / 2:.1f}" y="{y + 23.5}" text-anchor="middle" font-size="9.5" '
            f'font-weight="700" font-family=\'{MONO}\' fill="{col["badge_fg"]}">{esc(cost_badge)}</text>'
        )
        # Script badge left of cost badge
        sbw = len(script_name) * 6.1 + 16
        sbx = cbx - sbw - 8
        c.add(
            f'<rect x="{sbx:.1f}" y="{y + 10}" width="{sbw:.1f}" height="20" rx="6" '
            f'fill="{c.t["pill_bg"]}" stroke="{c.t["pill_stroke"]}" stroke-width="1" />'
        )
        c.add(
            f'<text x="{sbx + sbw / 2:.1f}" y="{y + 23.5}" text-anchor="middle" font-size="9.8" '
            f'font-family=\'{MONO}\' fill="{c.t["body_text"]}">{esc(script_name)}</text>'
        )

        # Description line
        c.add(
            f'<text x="116" y="{y + 45}" font-size="11.2" fill="{c.t["body_text"]}">{esc(desc)}</text>'
        )

        # Metric chips
        cx = 116.0
        for chip in chips:
            cw = sum(10.5 if ord(ch) > 127 else 6.0 for ch in chip) + 16
            c.add(
                f'<rect x="{cx:.1f}" y="{y + 54}" width="{cw:.1f}" height="20" rx="6" '
                f'fill="{c.t["pill_bg"]}" stroke="{col["stroke"]}" stroke-opacity="0.4" stroke-width="1" />'
            )
            c.add(
                f'<text x="{cx + cw / 2:.1f}" y="{y + 67.5}" text-anchor="middle" font-size="10" '
                f'font-weight="600" fill="{col["accent"]}">{esc(chip)}</text>'
            )
            cx += cw + 8

        # Connector arrow to next tier
        if idx < len(tiers) - 1:
            next_col = tiers[idx + 1][1]
            c.arrow(f"M 64 {y + row_h} L 64 {y + row_h + gap - 2}", next_col, width=2.0)

        y += row_h + gap

    return c.render()


# ===========================================================================
# 8. Three-Stage Geometric Pipeline (modules/svg2dxf-converter.md)
# ===========================================================================

def build_svg2dxf_pipeline(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 294, theme,
        title="svg2dxf 三阶段几何重构管线" if zh else "svg2dxf Three-Stage Geometric Pipeline",
        subtitle="将香港运输署 SVG 交通标志矢量图无损重构为分层、真彩色实体填充的 AutoCAD DXF R2010 图纸" if zh else "Lossless geometric reconstruction from HK TPDM vector .svg signs to layered true-color DXF R2010 CAD",
        legend=[
            ("slate", "输入 SVG" if zh else "Input .svg"),
            ("blue", "1. 曲线解析" if zh else "1. Parse"),
            ("teal", "2. 拓扑构建" if zh else "2. Geometry"),
            ("amber", "3. DXF 写出" if zh else "3. DXF Write"),
            ("green", "输出 DXF" if zh else "Output .dxf"),
        ],
        header_icon="cad",
    )

    # Arrows
    c.arrow("M 118 182 L 146 182", "blue", width=2.1)
    c.arrow("M 362 182 L 388 182", "teal", width=2.1)
    c.arrow("M 604 182 L 630 182", "amber", width=2.1)
    c.arrow("M 846 182 L 872 182", "green", width=2.1)

    # Input Pill
    c.pill_node(
        22, 148, 96, 68, "slate",
        text=".svg",
        subtext="输入矢量" if zh else "Input SVG",
        icon="curve",
    )

    # Stage 1
    c.card(
        150, 108, 212, 148, "blue",
        kicker="STAGE 1 · PARSE" if not zh else "阶段 1 · 解析离散",
        title="parser.py",
        lines=(
            ["• 自适应弦误差曲线离散", "• 嵌套变换矩阵烘焙", "• SVG Y 轴向下 -> CAD Y 向上", "• 保留精确图层与颜色属性"]
            if zh else
            ["• Adaptive curve flattening", "• Nested transform bake", "• CAD Y-axis coordinate flip", "• Preserves paint & z-order"]
        ),
        icon="curve",
        badge="STEP 1",
        mono_title=True,
        head_h=25,
    )

    # Stage 2
    c.card(
        392, 108, 212, 148, "teal",
        kicker="STAGE 2 · TOPOLOGY" if not zh else "阶段 2 · 拓扑重建",
        title="geometry.py",
        lines=(
            ["• Shapely 精度网格捕捉", "• fill-rule 多边形与孔洞重建", "• 画家算法 Z 序遮挡消除", "• 消除重叠填充导致的 CAD 闪烁"]
            if zh else
            ["• Shapely precision grid snap", "• fill-rule polygon + hole build", "• Painter's-algorithm z-order", "• Zero overlapping CAD hatches"]
        ),
        icon="poly",
        badge="STEP 2",
        mono_title=True,
        head_h=25,
    )

    # Stage 3
    c.card(
        634, 108, 212, 148, "amber",
        kicker="STAGE 3 · CAD EXPORT" if not zh else "阶段 3 · CAD 导出",
        title="dxf_writer.py",
        lines=(
            ["• 生成 DXF R2010 模型空间", "• 实体 HATCH + 零线宽边界", "• 真彩色 FILL_* / STROKE_*", "• 兼容 AutoCAD / BricsCAD"]
            if zh else
            ["• DXF R2010 modelspace", "• Solid HATCH + hairline edge", "• True-color FILL_*/STROKE_*", "• AutoCAD & BricsCAD ready"]
        ),
        icon="cad",
        badge="R2010",
        mono_title=True,
        head_h=25,
    )

    # Output Pill
    c.pill_node(
        876, 148, 46, 68, "green",
        text=".dxf",
    )
    # Wait: 46px is too tight for ".dxf"! Let's keep input/output pills balanced (82px each) by making stage cards 204px wide!
    return _build_svg2dxf_balanced(theme, lang)


def _build_svg2dxf_balanced(theme: str, lang: str) -> str:
    zh = lang == "zh"
    c = SvgCanvas(
        940, 294, theme,
        title="svg2dxf 三阶段几何重构管线" if zh else "svg2dxf Three-Stage Geometric Pipeline",
        subtitle="将香港运输署 SVG 交通标志矢量图无损重构为分层、真彩色实体填充的 AutoCAD DXF R2010 图纸" if zh else "Lossless geometric reconstruction from HK TPDM vector .svg signs to layered true-color DXF R2010 CAD",
        legend=[
            ("slate", "输入 SVG" if zh else "Input"),
            ("blue", "1. 解析" if zh else "1. Parse"),
            ("teal", "2. 几何" if zh else "2. Geometry"),
            ("amber", "3. 写出" if zh else "3. Write"),
            ("green", "输出 DXF" if zh else "Output"),
        ],
        header_icon="cad",
    )

    # Layout math:
    # Input pill: x=20..108 (w=88) -> arrow -> S1: x=132..342 (w=210) -> arrow -> S2: x=366..576 (w=210) -> arrow -> S3: x=600..810 (w=210) -> arrow -> Output pill: x=834..920 (w=86)
    c.arrow("M 108 182 L 128 182", "blue", width=2.1)
    c.arrow("M 342 182 L 362 182", "teal", width=2.1)
    c.arrow("M 576 182 L 596 182", "amber", width=2.1)
    c.arrow("M 810 182 L 830 182", "green", width=2.1)

    c.pill_node(
        20, 148, 88, 68, "slate",
        text=".svg",
        subtext="输入矢量" if zh else "Input",
    )
    c.card(
        132, 108, 210, 148, "blue",
        kicker="STAGE 1 · PARSE" if not zh else "阶段 1 · 解析离散",
        title="parser.py",
        lines=(
            ["• 自适应弦误差曲线离散", "• 嵌套变换矩阵烘焙", "• CAD Y 轴坐标系翻转", "• 保留填充与绘制顺序"]
            if zh else
            ["• Adaptive curve flattening", "• Transform matrix bake", "• CAD Y-axis coordinate flip", "• Preserves paint & z-order"]
        ),
        icon="curve",
        badge="STEP 1",
        mono_title=True,
        head_h=25,
    )
    c.card(
        366, 108, 210, 148, "teal",
        kicker="STAGE 2 · TOPOLOGY" if not zh else "阶段 2 · 拓扑重建",
        title="geometry.py",
        lines=(
            ["• Shapely 精度网格捕捉", "• fill-rule 多边形与孔洞", "• 画家算法 Z 序遮挡消除", "• 杜绝重叠 HATCH 闪烁"]
            if zh else
            ["• Shapely precision snap", "• fill-rule polygon + holes", "• Painter's z-order overlay", "• Zero overlapping hatches"]
        ),
        icon="poly",
        badge="STEP 2",
        mono_title=True,
        head_h=25,
    )
    c.card(
        600, 108, 210, 148, "amber",
        kicker="STAGE 3 · EXPORT" if not zh else "阶段 3 · CAD 导出",
        title="dxf_writer.py",
        lines=(
            ["• DXF R2010 模型空间", "• 实体 HATCH + 零线宽边", "• 真彩色 FILL_*/STROKE_*", "• 兼容主流 CAD 软件"]
            if zh else
            ["• DXF R2010 modelspace", "• Solid HATCH + hairline", "• True-color FILL_*/STROKE_*", "• AutoCAD & BricsCAD ready"]
        ),
        icon="cad",
        badge="R2010",
        mono_title=True,
        head_h=25,
    )
    c.pill_node(
        834, 148, 86, 68, "green",
        text=".dxf",
        subtext="输出图纸" if zh else "Output",
    )

    return c.render()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

BUILDERS = {
    "docs-architecture": build_docs_architecture,
    "c4-system-context": build_c4_system_context,
    "c4-container-topology": build_c4_container_topology,
    "c4-backend-components": build_c4_backend_components,
    "tpdm-ranking-formula": build_tpdm_ranking,
    "guardrails-four-rails": build_guardrails,
    "rag-benchmark-layers": build_rag_benchmark,
    "svg2dxf-pipeline": build_svg2dxf_pipeline,
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    count = 0
    for name, fn in BUILDERS.items():
        for lang in ("en", "zh"):
            for theme in ("light", "dark"):
                suffix_lang = "" if lang == "en" else "-zh"
                suffix_theme = "" if theme == "light" else "-dark"
                fname = f"{name}{suffix_lang}{suffix_theme}.svg"
                svg = fn(theme, lang)
                (OUT_DIR / fname).write_text(svg, encoding="utf-8")
                count += 1
    print(f"Generated {count} SVGs in {OUT_DIR}")


if __name__ == "__main__":
    main()
