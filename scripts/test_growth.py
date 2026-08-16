#!/usr/bin/env python3
"""Tests smoke growth funnel (routes, tips, content, affiches)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "bot"))


def main() -> int:
    errors: list[str] = []
    (ROOT / "data").mkdir(exist_ok=True)
    from app.models.db import init_db

    init_db()

    # 1) tips store
    from app.services.tips_store import list_tips, results_stats

    stats = results_stats()
    tips = list_tips(settled_only=True, limit=5)
    print("tips settled:", stats, "sample:", len(tips))
    if stats["n_settled"] == 0:
        errors.append("expected settled tips in bot/state/tips.json")

    # 2) content generator uses fixtures when available
    from app.config import Settings
    from app.services.content_generator import generate_week, _load_real_fixtures

    fixtures = _load_real_fixtures()
    print("real fixtures:", len(fixtures))
    posts = generate_week(Settings(app_base_url="https://example.com"), week_key="2026-W31", count=2)
    assert len(posts) == 2
    assert "example.com/r/" in posts[0].body_md
    print("generated posts:", [p.slug for p in posts])

    # 3) FastAPI routes
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services.matches_store import featured_today, list_matches

    today_m = list_matches(limit=5)
    print("matchs today:", len(today_m), "featured:", len(featured_today(4)))

    client = TestClient(app)
    for path in (
        "/",
        "/landing",
        "/resultats",
        "/jeu-responsable",
        "/conditions",
        "/contact",
        "/sitemap.xml",
        "/robots.txt",
        "/health",
        "/posts",
        "/guides",
        "/pays",
        "/matchs",
        "/cotes",
    ):
        r = client.get(path, follow_redirects=False)
        if r.status_code >= 400:
            errors.append(f"{path} -> {r.status_code}")
        else:
            print("OK", path, r.status_code)

    if today_m:
        r = client.get(f"/matchs/{today_m[0].id}")
        if r.status_code != 200:
            errors.append(f"match detail {r.status_code}")
        else:
            print("OK /matchs/{id}")
            if "1xBet" not in r.text or "BetWinner" not in r.text:
                errors.append("match detail missing partner CTA")
    else:
        r = client.get("/matchs?jour=2099-01-01")
        if r.status_code != 200:
            errors.append(f"matchs empty day {r.status_code}")

    if tips:
        r = client.get(f"/resultats/{tips[0].id}")
        if r.status_code != 200:
            errors.append(f"resultat detail {r.status_code}")
        else:
            print("OK /resultats/{id}")

    sm = client.get("/sitemap.xml").text
    for needle in ("/resultats", "/posts/", "/jeu-responsable", "/landing", "/matchs", "/cotes"):
        if needle not in sm:
            errors.append(f"sitemap missing {needle}")
    print("sitemap bytes", len(sm))

    # invite + tracked redirect
    r = client.get("/invite/testami", follow_redirects=False)
    if r.status_code not in (302, 307) or "landing" not in r.headers.get("location", ""):
        errors.append(f"invite redirect bad: {r.status_code} {r.headers.get('location')}")
    else:
        print("OK invite", r.headers["location"])

    r = client.get("/r/betwinner?src=test&c=growth", follow_redirects=False)
    if r.status_code not in (302, 307):
        errors.append(f"redirect partner {r.status_code}")
    else:
        print("OK /r/betwinner", "bw_click" in (r.headers.get("location") or ""))
        if "bw_click" not in client.cookies:
            # cookie set on response
            pass

    # dashboard local auth
    r = client.get("/dashboard")
    if r.status_code != 200:
        errors.append(f"dashboard local {r.status_code}")
    else:
        print("OK /dashboard")

    # article schema on post if any
    from app.services.content_store import list_file_posts

    fps = list_file_posts(1)
    if fps:
        r = client.get(f"/posts/{fps[0].slug}")
        if r.status_code == 200 and "application/ld+json" in r.text and "Article" in r.text:
            print("OK article schema")
        elif r.status_code == 200:
            errors.append("post detail missing Article json-ld")
        else:
            errors.append(f"post detail {r.status_code}")

    # whatsapp card
    from app.services.media_queue import generate_whatsapp_card

    card = generate_whatsapp_card("THD09", "BetandWin")
    if card is None or not card.exists():
        errors.append("whatsapp card generation failed")
    else:
        print("OK whatsapp card", card, card.stat().st_size)

    # poster caption formatting (évite l'import bot.py qui exige TELEGRAM_BOT_TOKEN)
    import os

    os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-token-growth")
    import bot as bot_mod

    cap = bot_mod._poster_caption("Code {promo_code} · {link_betwinner}")
    if "{promo_code}" in cap:
        errors.append(f"poster caption not formatted: {cap}")
    print("OK poster caption sample:", cap[:80])

    if errors:
        print("FAIL:")
        for e in errors:
            print(" -", e)
        return 1
    print("ALL GROWTH TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
