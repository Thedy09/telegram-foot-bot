from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from app.config import Settings

Partner = Literal["1xbet", "betwinner"]

LEAGUES = [
    ("Ligue 1", "France"),
    ("Premier League", "Angleterre"),
    ("La Liga", "Espagne"),
    ("Serie A", "Italie"),
    ("Bundesliga", "Allemagne"),
    ("CAF Champions League", "Afrique"),
    ("Ligue des Champions", "Europe"),
    ("Botola Pro", "Maroc"),
    ("Ligue 1 Côte d'Ivoire", "Côte d'Ivoire"),
    ("Ligue Pro Sénégal", "Sénégal"),
]

MATCH_TEMPLATES = [
    ("{home} vs {away}", "{home}", "{away}"),
]

TEAMS = {
    "France": ["PSG", "Marseille", "Lyon", "Monaco", "Lille", "Nice"],
    "Angleterre": ["Arsenal", "Man City", "Liverpool", "Chelsea", "Tottenham", "Newcastle"],
    "Espagne": ["Real Madrid", "Barcelone", "Atlético", "Seville", "Real Sociedad"],
    "Italie": ["Inter", "Milan", "Juventus", "Napoli", "Roma", "Lazio"],
    "Allemagne": ["Bayern", "Dortmund", "Leipzig", "Leverkusen", "Frankfurt"],
    "Afrique": ["Al Ahly", "Espérance", "Wydad", "Mamelodi Sundowns", "TP Mazembe"],
    "Europe": ["Real Madrid", "Man City", "Bayern", "PSG", "Inter", "Arsenal"],
    "Maroc": ["Wydad", "Raja", "AS FAR", "RS Berkane", "FUS Rabat"],
    "Côte d'Ivoire": ["ASEC Mimosas", "Africa Sports", "Stade d'Abidjan", "SOA"],
    "Sénégal": ["Génération Foot", "ASC Jaraaf", "Teungueth FC", "Casa Sports"],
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
    "betwinner": "Profite du bonus BetWinner et des cotes boostées via mon lien affilié.",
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


def _pick_fixture(rng: random.Random) -> tuple[str, str, str, str]:
    league, country = rng.choice(LEAGUES)
    pool = TEAMS[country]
    home, away = rng.sample(pool, 2)
    return league, country, home, away


def generate_post(
    settings: Settings,
    week_key: str,
    index: int,
    partner: Partner | None = None,
) -> GeneratedPost:
    rng = _seeded_rng(week_key, index)
    league, country, home, away = _pick_fixture(rng)
    angle = ANGLES[index % len(ANGLES)]
    partner = partner or rng.choice(["1xbet", "betwinner"])  # type: ignore[assignment]
    day_offset = index % 7
    publish_day = datetime.strptime(week_key + "-1", "%G-W%V-%u") + timedelta(days=day_offset)

    title = f"{home} vs {away} — {angle.title()} ({league})"
    slug = _slugify(f"{week_key}-{home}-vs-{away}-{angle}")

    tip_type = rng.choice(
        [
            f"Double chance {home} ou nul",
            f"Over 2.5 buts",
            f"Les deux équipes marquent (BTTS)",
            f"Victoire {home}",
            f"Under 3.5 buts",
        ]
    )
    confidence = rng.choice(["moyenne", "bonne", "élevée"])
    markets = ", ".join(settings.markets)

    track_1x = f"{settings.app_base_url}/r/1xbet?src=content&c={slug}"
    track_bw = f"{settings.app_base_url}/r/betwinner?src=content&c={slug}"
    primary = track_1x if partner == "1xbet" else track_bw

    body = f"""# {title}

> Contenu automatisé — semaine {week_key} · marché cible: {markets}

## Contexte
Match de **{league}** ({country}) prévu autour du **{publish_day.strftime('%d/%m/%Y')}**.
Analyse orientée lecteur africophone francophone (Côte d'Ivoire, Sénégal, Cameroun…).

## Pronostic principal
- **Sélection:** {tip_type}
- **Confiance:** {confidence}
- **Angle:** {angle}

## Points clés
1. Forme récente et motivation des deux équipes.
2. Historique des confrontations et style de jeu.
3. Lecture des cotes pour trouver une value éventuelle.
4. Gestion de mise: 1–2% de la bankroll max.

## Où parier ?
**{partner.upper()}** — {CTA_LINES[partner]}

👉 [Ouvrir mon lien sécurisé]({primary})

### Comparatif rapide
| Bookmaker | Lien tracké |
|-----------|-------------|
| 1xBet | [S'inscrire]({track_1x}) |
| BetWinner | [S'inscrire]({track_bw}) |

## Message Telegram (prêt à poster)
⚽ **{home} vs {away}** ({league})
📌 Tip: {tip_type}
🔥 Confiance: {confidence}

💸 Bonus via mon lien:
{primary}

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
    posts: list[GeneratedPost] = []
    for i in range(count):
        partner = partners[i % 2]
        posts.append(generate_post(settings, week_key, i, partner=partner))
    return posts


def telegram_caption(post: GeneratedPost, settings: Settings) -> str:
    """Extrait le bloc Telegram du markdown, sinon fallback court."""
    marker = "## Message Telegram (prêt à poster)"
    if marker in post.body_md:
        chunk = post.body_md.split(marker, 1)[1]
        chunk = chunk.split("---", 1)[0].strip()
        return chunk

    url = f"{settings.app_base_url}/r/{post.partner}?src=telegram&c={post.slug}"
    return (
        f"⚽ {post.title}\n\n"
        f"👉 Lien: {url}\n\n"
        f"⚠️ 18+ · Jouer responsable"
    )
