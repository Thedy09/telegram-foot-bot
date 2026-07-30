from __future__ import annotations

import hashlib
import json
import random
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from app.config import Settings

Partner = Literal["1xbet", "betwinner"]

ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = ROOT / "bot" / "fixtures.json"

# Repli si fixtures.json vide / indisponible
LEAGUES = [
    ("Match amical clubs", "Amical"),
    ("Premier League", "Angleterre"),
    ("Ligue 1", "France"),
    ("CAF Champions League", "Afrique"),
]

TEAMS = {
    "Amical": ["PSV", "Ajax", "Galatasaray", "Fenerbahce", "Benfica", "Porto"],
    "Angleterre": ["Arsenal", "Man City", "Liverpool", "Chelsea", "Tottenham", "Newcastle"],
    "France": ["PSG", "Marseille", "Lyon", "Monaco", "Lille", "Nice"],
    "Afrique": ["Al Ahly", "Espérance", "Wydad", "Mamelodi Sundowns", "TP Mazembe"],
}

ANGLES = [
    "analyse pré-match",
    "value bet du jour",
    "pronostic double chance",
    "focus over/under 2.5",
    "meilleur bonus bookmaker",
    "stratégie bankroll",
    "comparatif cotes",
]

CTA_LINES = {
    "1xbet": "Inscription rapide + bonus bienvenue via mon lien partenaire 1xBet.",
    "betwinner": "Profite du bonus BetWinner (code THD09) via mon lien affilié.",
}


@dataclass
class GeneratedPost:
    title: str
    slug: str
    body_md: str
    partner: Partner
    channel: str
    week_key: str


def week_key_for(d: date | None = None) -> str:
    d = d or date.today()
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9àâäéèêëïîôùûüç\s-]", "", text)
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text[:80] or "post"


def _seeded_rng(week_key: str, index: int) -> random.Random:
    seed = int(hashlib.sha256(f"{week_key}:{index}".encode()).hexdigest()[:16], 16)
    return random.Random(seed)


def _load_real_fixtures() -> list[dict[str, Any]]:
    if not FIXTURES_PATH.exists():
        return []
    try:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    matches = data.get("matches") if isinstance(data, dict) else data
    if not isinstance(matches, list):
        return []
    out = []
    for m in matches:
        if not isinstance(m, dict):
            continue
        if m.get("tbd"):
            continue
        home, away = m.get("home"), m.get("away")
        if not home or not away:
            continue
        # Exclure scores déjà joués si statut completed
        status = m.get("status") or {}
        if isinstance(status, dict) and status.get("completed"):
            continue
        out.append(m)
    return out


def _pick_fixture(rng: random.Random, real: list[dict[str, Any]] | None = None) -> tuple[str, str, str, str, str]:
    """Retourne league, country/market, home, away, date_label."""
    real = real if real is not None else _load_real_fixtures()
    if real:
        m = rng.choice(real)
        league = str(m.get("stage") or m.get("competition") or m.get("source") or "Football")
        country = str(m.get("source") or "calendrier")
        home = str(m["home"])
        away = str(m["away"])
        date_label = ""
        if m.get("date"):
            date_label = str(m["date"])
            if m.get("time"):
                date_label += f" {m['time']}"
        return league, country, home, away, date_label or "prochainement"

    league, country = rng.choice(LEAGUES)
    pool = TEAMS[country]
    home, away = rng.sample(pool, 2)
    return league, country, home, away, "semaine en cours"


def generate_post(
    settings: Settings,
    week_key: str,
    index: int,
    partner: Partner | None = None,
    real_fixtures: list[dict[str, Any]] | None = None,
) -> GeneratedPost:
    rng = _seeded_rng(week_key, index)
    league, country, home, away, date_label = _pick_fixture(rng, real_fixtures)
    angle = ANGLES[index % len(ANGLES)]
    partner = partner or rng.choice(["1xbet", "betwinner"])  # type: ignore[assignment]
    day_offset = index % 7
    try:
        publish_day = datetime.strptime(week_key + "-1", "%G-W%V-%u") + timedelta(days=day_offset)
        publish_str = publish_day.strftime("%d/%m/%Y")
    except ValueError:
        publish_str = date_label

    title = f"{home} vs {away} — {angle.title()} ({league})"
    slug = _slugify(f"{week_key}-{home}-vs-{away}-{angle}")

    tip_type = rng.choice(
        [
            f"Double chance {home} ou nul",
            "Over 2.5 buts",
            "Les deux équipes marquent (BTTS)",
            f"Victoire {home}",
            "Under 3.5 buts",
        ]
    )
    confidence = rng.choice(["moyenne", "bonne", "élevée"])
    markets = ", ".join(settings.markets)
    code = settings.promo_code or "THD09"

    track_1x = f"{settings.app_base_url.rstrip('/')}/r/1xbet?src=content&c={slug}"
    track_bw = f"{settings.app_base_url.rstrip('/')}/r/betwinner?src=content&c={slug}"
    primary = track_1x if partner == "1xbet" else track_bw

    real_note = (
        f"Calendrier réel ({country}) — coup d'envoi indicatif **{date_label}**."
        if real_fixtures or _load_real_fixtures()
        else f"Fenêtre éditoriale autour du **{publish_str}**."
    )

    body = f"""# {title}

> Contenu BetandWin — semaine {week_key} · marchés : {markets}

## Contexte
Match **{league}** : **{home}** vs **{away}**.
{real_note}
Analyse orientée lecteurs Afrique francophone (Togo, Côte d'Ivoire, Sénégal, Cameroun…).

## Pronostic principal
- **Sélection:** {tip_type}
- **Confiance:** {confidence}
- **Angle:** {angle}

## Points clés
1. Forme récente et motivation des deux équipes.
2. Historique des confrontations et style de jeu.
3. Lecture des cotes pour trouver une value éventuelle.
4. Gestion de mise : 1–2% de la bankroll max.

## Où parier ?
**{partner.upper()}** — {CTA_LINES[partner]}

👉 [Ouvrir mon lien sécurisé]({primary})

Code promo BetWinner : **{code}**

### Comparatif rapide
| Bookmaker | Lien tracké |
|-----------|-------------|
| 1xBet | [S'inscrire]({track_1x}) |
| BetWinner | [S'inscrire]({track_bw}) · code {code} |

## Message Telegram (prêt à poster)
⚽ **{home} vs {away}** ({league})
📌 Tip: {tip_type}
🔥 Confiance: {confidence}

💸 Bonus via mon lien:
{primary}
🎟 Code BetWinner: {code}

⚠️ Jouer responsable. 18+ seulement. Ne mise jamais plus que tu peux perdre.

---
*Publié pour {settings.brand_name} · contenu éducatif / divertissement.*
"""

    return GeneratedPost(
        title=title,
        slug=slug,
        body_md=body,
        partner=partner,  # type: ignore[arg-type]
        channel="blog",
        week_key=week_key,
    )


def generate_week(
    settings: Settings,
    week_key: str | None = None,
    count: int | None = None,
) -> list[GeneratedPost]:
    week_key = week_key or week_key_for()
    count = count or settings.weekly_posts_count
    partners: list[Partner] = ["1xbet", "betwinner"]
    real = _load_real_fixtures()
    posts: list[GeneratedPost] = []
    for i in range(count):
        partner = partners[i % 2]
        posts.append(
            generate_post(settings, week_key, i, partner=partner, real_fixtures=real or None)
        )
    return posts


def telegram_caption(post: GeneratedPost, settings: Settings) -> str:
    """Extrait le bloc Telegram du markdown, sinon fallback court."""
    marker = "## Message Telegram (prêt à poster)"
    if marker in post.body_md:
        chunk = post.body_md.split(marker, 1)[1]
        chunk = chunk.split("---", 1)[0].strip()
        return chunk

    url = f"{settings.app_base_url.rstrip('/')}/r/{post.partner}?src=telegram&c={post.slug}"
    return (
        f"⚽ {post.title}\n\n"
        f"👉 Lien: {url}\n\n"
        f"⚠️ 18+ · Jouer responsable"
    )
