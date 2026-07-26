"""Guides éditoriaux versionnés dans content/guides/*.md."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDES_DIR = ROOT / "content" / "guides"

# Ordre d’affichage souhaité sur /guides
GUIDE_ORDER = [
    "tutoriel-inscription",
    "comparatif-1xbet-betwinner",
    "avantages-1xbet",
    "avantages-betwinner",
    "casino-en-ligne",
]


@dataclass
class Guide:
    slug: str
    title: str
    description: str
    body_md: str


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    meta: dict[str, str] = {}
    text = raw.strip()
    if not text.startswith("---"):
        return meta, raw
    parts = text.split("---", 2)
    if len(parts) < 3:
        return meta, raw
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        meta[key.strip()] = val.strip()
    return meta, parts[2].lstrip("\n")


def _title_from_body(body: str, slug: str) -> str:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return slug.replace("-", " ").title()


def list_guides() -> list[Guide]:
    if not GUIDES_DIR.exists():
        return []
    by_slug: dict[str, Guide] = {}
    for path in GUIDES_DIR.glob("*.md"):
        raw = path.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        slug = path.stem
        by_slug[slug] = Guide(
            slug=slug,
            title=meta.get("title") or _title_from_body(body, slug),
            description=meta.get("description") or "",
            body_md=body,
        )
    ordered: list[Guide] = []
    for slug in GUIDE_ORDER:
        if slug in by_slug:
            ordered.append(by_slug.pop(slug))
    ordered.extend(sorted(by_slug.values(), key=lambda g: g.slug))
    return ordered


def get_guide(slug: str) -> Guide | None:
    slug = (slug or "").strip()
    if not slug or not re.match(r"^[\w\-]+$", slug):
        return None
    path = GUIDES_DIR / f"{slug}.md"
    if not path.exists():
        return None
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)
    return Guide(
        slug=slug,
        title=meta.get("title") or _title_from_body(body, slug),
        description=meta.get("description") or "",
        body_md=body,
    )
