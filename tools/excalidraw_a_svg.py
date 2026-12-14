#!/usr/bin/env python3
"""Convierte wireframes Excalidraw sencillos a SVG, sin dependencias externas."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

MARGIN = 20
FONT = "Virgil, Segoe Print, Comic Sans MS, sans-serif"


def number(value: object, fallback: float = 0) -> float:
    return float(value) if isinstance(value, (int, float)) else fallback


def bounds(elements: list[dict]) -> tuple[float, float, float, float]:
    visible = [e for e in elements if not e.get("isDeleted")]
    if not visible:
        return (0, 0, 390, 844)
    left = min(number(e.get("x")) for e in visible)
    top = min(number(e.get("y")) for e in visible)
    right = max(number(e.get("x")) + number(e.get("width")) for e in visible)
    bottom = max(number(e.get("y")) + number(e.get("height")) for e in visible)
    return left, top, right, bottom


def style(element: dict) -> str:
    stroke = escape(str(element.get("strokeColor", "#1e1e1e")))
    fill = escape(str(element.get("backgroundColor", "transparent")))
    if fill == "transparent":
        fill = "none"
    return f'fill="{fill}" stroke="{stroke}" stroke-width="{number(element.get("strokeWidth"), 1)}"'


def points(element: dict) -> list[tuple[float, float]]:
    x, y = number(element.get("x")), number(element.get("y"))
    raw = element.get("points") or [[0, 0], [number(element.get("width")), number(element.get("height"))]]
    return [(x + number(pair[0]), y + number(pair[1])) for pair in raw if len(pair) >= 2]


def draw(element: dict) -> str:
    kind = element.get("type")
    x, y = number(element.get("x")), number(element.get("y"))
    w, h = number(element.get("width")), number(element.get("height"))
    common = style(element)
    if kind == "rectangle":
        radius = 0
        if element.get("roundness"):
            radius = min(12, w / 5, h / 5)
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" ry="{radius}" {common}/>'
    if kind == "ellipse":
        return f'<ellipse cx="{x + w / 2}" cy="{y + h / 2}" rx="{w / 2}" ry="{h / 2}" {common}/>'
    if kind == "diamond":
        coords = f"{x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h} {x},{y+h/2}"
        return f'<polygon points="{coords}" {common}/>'
    if kind in {"line", "arrow"}:
        pts = points(element)
        coords = " ".join(f"{px},{py}" for px, py in pts)
        marker = ' marker-end="url(#arrowhead)"' if kind == "arrow" else ""
        return f'<polyline points="{coords}" {common}{marker}/>'
    if kind == "text":
        content = str(element.get("text", ""))
        size = number(element.get("fontSize"), 16)
        align = element.get("textAlign", "left")
        anchor = {"center": "middle", "right": "end"}.get(align, "start")
        tx = x + ({"center": w / 2, "right": w}.get(align, 0))
        color = escape(str(element.get("strokeColor", "#1e1e1e")))
        lines = content.split("\n")
        tspans = "".join(
            f'<tspan x="{tx}" dy="{size * 1.25 if index else 0}">{escape(line)}</tspan>'
            for index, line in enumerate(lines)
        )
        return (f'<text x="{tx}" y="{y + size}" fill="{color}" font-size="{size}" '
                f'font-family="{FONT}" text-anchor="{anchor}">{tspans}</text>')
    return ""


def convert(source: Path) -> Path:
    payload = json.loads(source.read_text(encoding="utf-8"))
    elements = payload.get("elements", [])
    left, top, right, bottom = bounds(elements)
    width, height = right - left + MARGIN * 2, bottom - top + MARGIN * 2
    body = "\n  ".join(filter(None, (draw(e) for e in elements if not e.get("isDeleted"))))
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{left-MARGIN} {top-MARGIN} {width} {height}">
  <defs><marker id="arrowhead" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1e1e1e"/></marker></defs>
  <rect x="{left-MARGIN}" y="{top-MARGIN}" width="{width}" height="{height}" fill="white"/>
  {body}
</svg>
'''
    destination = source.with_suffix(".svg")
    destination.write_text(svg, encoding="utf-8")
    ET.parse(destination)
    return destination


def main() -> None:
    directory = Path(__file__).resolve().parents[1] / "docs" / "wireframes"
    for source in sorted(directory.glob("*.excalidraw")):
        print(convert(source))


if __name__ == "__main__":
    main()
