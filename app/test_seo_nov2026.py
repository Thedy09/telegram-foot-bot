"""SEO Nov 2026 verification gate for PR #30 fixes."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import BANNED_COUNTRIES, app

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)

PROHIBITED = re.compile(
    r"18\+|\+18|jouer responsable|joues responsable|jeu responsable|"
    r"responsible gambling|coupe du monde 2026|world cup 2026|\bNGF\b",
    re.IGNORECASE,
)

FR_COUNTRIES = [
    "cote-divoire",
    "cameroun",
    "senegal",
    "burkina-faso",
    "rd-congo",
    "mali",
    "niger",
    "togo",
    "benin",
    "guinee",
]

OK_ROUTES = [
    "/",
    "/pays",
    "/pays/togo",
    "/pays/cote-divoire",
    "/code-promo-betwinner",
    *[f"/code-promo-betwinner/{s}" for s in FR_COUNTRIES],
    "/pt/codigo-promocional-betwinner",
    "/pt/palpites-do-dia",
    "/pt/codigo-promocional-betwinner-mocambique",
    "/es/codigo-promocional-betwinner",
    "/code-promo-1xbet",
    "/apk-betwinner",
    "/apk-1xbet",
    "/bonus-betwinner",
    "/bonus-1xbet",
    "/guides",
    "/landing",
    "/matchs",
    "/sitemap.xml",
    "/robots.txt",
    "/llms.txt",
]


def _extract_json_ld(html: str) -> list:
    blocks = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>',
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    out = []
    for b in blocks:
        out.append(json.loads(b))
    return out


@pytest.mark.parametrize("path", OK_ROUTES)
def test_routes_return_200(path: str):
    r = client.get(path, follow_redirects=False)
    assert r.status_code == 200, f"{path} -> {r.status_code}"


def test_jeu_responsable_301():
    r = client.get("/jeu-responsable", follow_redirects=False)
    assert r.status_code == 301
    assert r.headers.get("location") == "/conditions"


@pytest.mark.parametrize("slug", BANNED_COUNTRIES)
def test_banned_pays_404(slug: str):
    r = client.get(f"/pays/{slug}")
    assert r.status_code == 404


def test_banned_slugs_absent_from_public_surfaces():
    surfaces = [
        client.get("/").text,
        client.get("/pays").text,
        client.get("/sitemap.xml").text,
        client.get("/code-promo-betwinner").text,
    ]
    for slug in FR_COUNTRIES[:1]:
        surfaces.append(client.get(f"/code-promo-betwinner/{slug}").text)
    blob = "\n".join(surfaces).lower()
    for slug in BANNED_COUNTRIES:
        assert f"/pays/{slug}" not in blob, f"/pays/{slug} leaked"
        # Path-token check (avoid false positives like "inde" inside "index")
        assert f"/{slug}" not in blob and f'"{slug}"' not in blob, f"banned slug token {slug} leaked"


def test_json_ld_valid_on_all_html_pages():
    for path in OK_ROUTES:
        if path.endswith((".xml", ".txt")):
            continue
        html = client.get(path).text
        blocks = _extract_json_ld(html)
        # pages without JSON-LD are fine; when present must parse
        for data in blocks:
            assert isinstance(data, (dict, list))


def test_promo_pillar_and_togo_freshness():
    for path in ("/code-promo-betwinner", "/code-promo-betwinner/togo"):
        html = client.get(path).text
        assert "Sans code vs avec THD09" in html
        assert "Vérifié en novembre 2026" in html
        assert "2026" in re.search(r"<title>(.*?)</title>", html, re.I | re.S).group(1)
        assert "31 octobre 2026" not in html
        assert "à lire avant de publier" not in html


def test_pt_es_welcome_100_not_200():
    for path in (
        "/pt/codigo-promocional-betwinner-mocambique",
        "/es/codigo-promocional-betwinner",
    ):
        html = client.get(path).text
        # Welcome bonus rows / comparison must be 100 %, not 200 %
        assert "200 %" not in html and "200%" not in html
        assert "100 %" in html or "100%" in html
        assert "<th>Avantage</th>" not in html


def test_pt_br_landing_thd09():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    path = "/pt/codigo-promocional-betwinner"
    r = client.get(path)
    assert r.status_code == 200
    html = r.text
    assert 'lang="pt-BR"' in html
    assert "Código promocional BetWinner THD09" in html
    assert "500 R$" in html
    assert "7.500 R$" in html
    assert "150 giros" in html
    assert "+100 %" in html or "+100%" in html
    assert "3 %" in html or "3%" in html
    assert "+10 %" in html or "+10%" in html
    assert 'id="copy-promo-btn"' in html
    assert "Copiar" in html
    assert "/r/betwinner?src=seo-pt&amp;c=pt-codigo-1216" in html or "/r/betwinner?src=seo-pt&c=pt-codigo-1216" in html
    assert "bwredir.com" not in html
    assert "bw-prm" not in html
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y")
    assert f"Atualizado em {today}" in html
    assert "garantido" not in html.lower()
    assert "garanti" not in html.lower()
    assert "100% seguro" not in html.lower() and "100 % sûr" not in html.lower()
    # Canonical + meta
    assert 'rel="canonical"' in html
    assert path in html
    assert "/pt/palpites-do-dia" in html


def test_pt_palpites_do_dia():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    path = "/pt/palpites-do-dia"
    r = client.get(path)
    assert r.status_code == 200
    html = r.text
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y")
    assert 'lang="pt-BR"' in html
    assert f"Palpites do dia — {today}" in html
    assert 'rel="canonical"' in html
    assert path in html
    assert 'id="copy-promo-btn"' in html
    assert (
        "/r/betwinner?src=seo-pt&amp;c=palpites-do-dia" in html
        or "/r/betwinner?src=seo-pt&c=palpites-do-dia" in html
    )
    assert "bwredir.com" not in html
    assert "bw-prm" not in html
    assert "garantido" not in html.lower()
    assert "garanti" not in html.lower()
    assert "lucro certo" not in html.lower()
    assert "100% certo" not in html.lower() and "100 % certo" not in html.lower()
    assert "100 % sûr" not in html.lower()
    assert "afiliado independente" in html.lower()
    assert "/pt/codigo-promocional-betwinner" in html
    assert "só depois da postagem no Telegram" in html
    # Empty state or tip cards — never invent content; either real tips or honest empty copy
    assert ("Os palpites de hoje saem em breve no canal" in html) or ("tip-card" in html)
    # Unposted tips must not claim a channel publish time from created_at
    assert "Publicado às 21:01" not in html
    # Sitemap + llms
    sm = client.get("/sitemap.xml").text
    assert "/pt/palpites-do-dia" in sm
    llms = client.get("/llms.txt").text
    assert "/pt/palpites-do-dia" in llms


def test_apk_and_1xbet_pages_full_content():
    for path in ("/apk-betwinner", "/apk-1xbet", "/code-promo-1xbet"):
        html = client.get(path).text
        assert "/static/promo.css" in html
        assert "Mobile Money" in html or "mobile money" in html.lower()
        if path.startswith("/apk-"):
            assert "App mobile vs site mobile" in html
            assert "non pris en compte" in html
            assert "Orange Money" in html


def test_homepage_betwinner_first():
    html = client.get("/").text
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.I | re.S)
    assert h1, "missing H1"
    h1_text = re.sub(r"<[^>]+>", "", h1.group(1))
    assert "Code promo BetWinner" in h1_text
    # BetWinner CTA before 1xBet in home CTA block
    bw = html.find("Ouvrir BetWinner")
    x1 = html.find("Ouvrir 1xBet")
    assert bw != -1 and x1 != -1 and bw < x1


def test_zero_prohibited_in_rendered_and_sources():
    # Rendered responses
    for path in OK_ROUTES:
        body = client.get(path).text
        m = PROHIBITED.search(body)
        assert m is None, f"{path} contains prohibited: {m.group(0) if m else ''}"

    # Source scan: app/ + content/guides/
    roots = [ROOT / "app", ROOT / "content" / "guides"]
    for root in roots:
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".py", ".html", ".md", ".css", ".txt", ".json"}:
                continue
            if "__pycache__" in str(path) or path.name.endswith(".pyc"):
                continue
            if path.name == "test_seo_nov2026.py":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            # Allow the legacy redirect route path itself
            if path.name == "main.py":
                text = text.replace('"/jeu-responsable"', '""')
            m = PROHIBITED.search(text)
            assert m is None, f"{path} contains prohibited: {m.group(0)}"


def test_bot_and_workflows_untouched():
    out = subprocess.check_output(
        ["git", "diff", "origin/main", "--", "bot/", ".github/"],
        cwd=ROOT,
        text=True,
    )
    assert out.strip() == ""
