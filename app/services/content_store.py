"""Lit les articles générés depuis content/weekly/*.md (persistés via GitHub Actions)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTENT_DIR = ROOT / "content" / "weekly"


@dataclass
class FilePost:
    week_key: str
    slug: str
    title: str
    body_md: str
    partner: str
    status: str = "published"


def _title_from_md(body: str, slug: str) -> str:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return slug.replace("-", " ").title()


def _partner_from_md(body: str) -> str:
    low = body.lower()
    if "betwinner" in low and "1xbet" not in low:
        return "betwinner"
    if "1xbet" in low and "betwinner" not in low:
        return "1xbet"
    # Par défaut : alterne selon slug
    return "1xbet" if hash(body) % 2 == 0 else "betwinner"


def list_file_posts(limit: int = 60) -> list[FilePost]:
    if not CONTENT_DIR.exists():
        return []
    posts: list[FilePost] = []
    for week_dir in sorted(CONTENT_DIR.iterdir(), reverse=True):
        if not week_dir.is_dir():
            continue
        week_key = week_dir.name
        for path in sorted(week_dir.glob("*.md"), reverse=True):
            body = path.read_text(encoding="utf-8")
            slug = path.stem
            posts.append(
                FilePost(
                    week_key=week_key,
                    slug=slug,
                    title=_title_from_md(body, slug),
                    body_md=body,
                    partner=_partner_from_md(body),
                )
            )
            if len(posts) >= limit:
                return posts
    return posts


def get_file_post(slug: str) -> FilePost | None:
    slug = slug.strip()
    if not slug or not re.match(r"^[\w\-]+$", slug, flags=re.UNICODE):
        # allow unicode slugs from content
        pass
    if not CONTENT_DIR.exists():
        return None
    for path in CONTENT_DIR.glob(f"**/{slug}.md"):
        body = path.read_text(encoding="utf-8")
        return FilePost(
            week_key=path.parent.name,
            slug=path.stem,
            title=_title_from_md(body, path.stem),
            body_md=body,
            partner=_partner_from_md(body),
        )
    return None
