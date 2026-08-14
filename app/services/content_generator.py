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
    "1xbet": "Inscription en 2 minutes, devise XOF, Mobile Money selon le pays.",
    "betwinner": "Même parcours côté BetWinner — code THD09 à l’inscription.",
}


@dataclass
class GeneratedPost:
    title: str
    slug: str
    body_md: str
    partner: Partner
    channel: str
    week_key: str


@dataclass
class _FixturePick:
    league: str
    country: str
    home: str
    away: str
    date_label: str
    venue: str
    source: str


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
        status = m.get("status") or {}
        if isinstance(status, dict) and status.get("completed"):
            continue
        out.append(m)
    return out


def _pick_fixture(rng: random.Random, real: list[dict[str, Any]] | None = None) -> _FixturePick:
    """Retourne une affiche. L’usage du RNG (choice / sample) reste identique."""
    real = real if real is not None else _load_real_fixtures()
    if real:
        m = rng.choice(real)
        league = str(m.get("stage") or m.get("competition") or m.get("source") or "Football")
        country = str(m.get("source") or "calendrier")
        date_label = ""
        if m.get("date"):
            date_label = str(m["date"])
            if m.get("time"):
                date_label += f" {m['time']}"
        return _FixturePick(
            league=league,
            country=country,
            home=str(m["home"]),
            away=str(m["away"]),
            date_label=date_label or "prochainement",
            venue=str(m.get("venue") or ""),
            source=str(m.get("source") or ""),
        )

    league, country = rng.choice(LEAGUES)
    pool = TEAMS[country]
    home, away = rng.sample(pool, 2)
    return _FixturePick(
        league=league,
        country=country,
        home=home,
        away=away,
        date_label="semaine en cours",
        venue="",
        source="",
    )


def _bucket(league: str, source: str = "") -> str:
    blob = f"{league} {source}".lower()
    if "amical" in blob or "friendly" in blob:
        return "friendly"
    if "caf" in blob:
        return "caf"
    if "champions" in blob and "europa" not in blob:
        return "ucl"
    if "europa" in blob:
        return "europa"
    if any(k in blob for k in ("premier", "liga", "serie", "bundes", "ligue 1", "eng.1", "esp.1", "ita.1", "ger.1", "fra.1")):
        return "league"
    return "other"


def _kickoff_fr(date_label: str) -> str:
    """2026-08-14 18:30 → 14/08 à 18:30 (heure de Lomé)."""
    raw = (date_label or "").strip()
    if not raw or raw in {"prochainement", "semaine en cours"}:
        return "horaire à confirmer (heure de Lomé)"
    try:
        dt = datetime.strptime(raw, "%Y-%m-%d %H:%M")
        return f"{dt.strftime('%d/%m')} à {dt.strftime('%H:%M')} (heure de Lomé)"
    except ValueError:
        try:
            d = datetime.strptime(raw[:10], "%Y-%m-%d")
            return f"{d.strftime('%d/%m')} (heure de Lomé, coup d’envoi à confirmer)"
        except ValueError:
            return f"{raw} (heure de Lomé)"


def _context_line(fx: _FixturePick, kickoff: str) -> str:
    venue = f", à {fx.venue}" if fx.venue else ""
    bucket = _bucket(fx.league, fx.source)
    if bucket == "friendly":
        return (
            f"**{fx.home}** reçoit **{fx.away}** en {fx.league}{venue}. "
            f"Coup d’envoi {kickoff}. En amical, les titulaires tournent : "
            f"l’intérêt est le rythme offensif, pas le classement."
        )
    if bucket == "caf":
        return (
            f"**{fx.home}** – **{fx.away}**, {fx.league}{venue}. "
            f"Coup d’envoi {kickoff}. En CAF, le bloc à domicile gère souvent "
            f"le tempo ; on lit le match avant de forcer un vainqueur."
        )
    if bucket == "ucl":
        return (
            f"**{fx.home}** – **{fx.away}**, Ligue des Champions{venue}. "
            f"Coup d’envoi {kickoff}. Intensité européenne : un marché simple, "
            f"mise courte."
        )
    if bucket == "europa":
        return (
            f"**{fx.home}** – **{fx.away}**, Ligue Europa{venue}. "
            f"Coup d’envoi {kickoff}. Affiche ouverte : on privilégie un marché "
            f"lisible plutôt qu’un combiné."
        )
    if bucket == "league":
        return (
            f"**{fx.home}** – **{fx.away}**, {fx.league}{venue}. "
            f"Coup d’envoi {kickoff}. Match de championnat : on s’appuie sur "
            f"le rythme habituel des deux blocs, pas sur une rumeur."
        )
    return (
        f"**{fx.home}** – **{fx.away}** ({fx.league}){venue}. "
        f"Coup d’envoi {kickoff}."
    )


def _editorial(
    angle: str,
    fx: _FixturePick,
    rng: random.Random,
) -> dict[str, Any]:
    """Sélection + argument alignés sur l’angle éditorial (plus de copier-coller)."""
    home, away = fx.home, fx.away
    bucket = _bucket(fx.league, fx.source)
    stake = "1 % de la bankroll"

    if angle == "pronostic double chance":
        tip = f"Double chance {home} ou nul (1X)"
        confidence = "bonne"
        why = (
            f"{home} a le match à domicile (ou le statut de favori). "
            f"Le 1X évite de tout miser sur un écart de un but."
        )
        bullets = [
            f"Marché : 1X — {home} gagne ou match nul.",
            "Intérêt : on encaisse un scénario serré sans viser le score exact.",
            f"À éviter : un combiné avec un autre match le même soir.",
            f"Mise conseillée : {stake}.",
        ]
    elif angle == "focus over/under 2.5":
        if bucket == "friendly":
            tip = "Plus de 2,5 buts"
            confidence = "bonne"
            why = (
                "En amical, les rotations affaiblissent souvent le pressing défensif. "
                "Les deux équipes cherchent le rythme, pas le 0-0."
            )
        else:
            tip = rng.choice(["Plus de 2,5 buts", "Moins de 3,5 buts"])
            confidence = "moyenne"
            why = (
                f"Sur {home}–{away}, le rythme de championnat penche vers un match ouvert, "
                "sans forcément un festival. On reste sur un seuil de buts, pas sur le vainqueur."
            )
        bullets = [
            f"Sélection : {tip}.",
            "On lit le match par le tempo, pas par « qui va gagner ».",
            "Si le live part 0-0 très fermé après 30 min, on n’ajoute pas de mise.",
            f"Mise conseillée : {stake}.",
        ]
    elif angle == "value bet du jour":
        if bucket == "friendly":
            tip = "Les deux équipes marquent (BTTS)"
            confidence = "moyenne"
            why = (
                f"{home} et {away} n’ont rien à verrouiller au classement. "
                "BTTS paie souvent mieux qu’une victoire sèche sur ce type d’affiche."
            )
        else:
            tip = rng.choice(
                [
                    "Les deux équipes marquent (BTTS)",
                    f"Double chance {away} ou nul (X2)",
                ]
            )
            confidence = "moyenne"
            why = (
                "On cherche un marché un peu moins joué que la victoire du favori. "
                "La cote est l’argument, pas l’intuition."
            )
        bullets = [
            "Comparer la cote 1xBet et BetWinner avant de valider.",
            "Si l’écart est mince, on reste sur le marché, on ne force pas un autre pari.",
            f"Pas de combiné : une seule sélection, {stake}.",
            "On note la cote au moment du ticket (preuves pour soi).",
        ]
    elif angle == "stratégie bankroll":
        tip = f"Double chance {home} ou nul (1X)"
        confidence = "bonne"
        stake = "1 % de la bankroll (plafond 2 %)"
        why = (
            "Objectif : rester en vie sur la semaine. "
            "Un 1X à mise courte bat un combiné « pour se refaire »."
        )
        bullets = [
            f"Un seul ticket sur {home}–{away}.",
            "Mise fixe : 1 % ; jamais plus de 2 %, même si la cote « paraît belle ».",
            "Si le ticket perd : on arrête pour la soirée.",
            "Le bonus d’inscription n’est pas un argent gratuit — lire les conditions de mise.",
        ]
    elif angle == "meilleur bonus bookmaker":
        tip = "Plus de 2,5 buts" if bucket == "friendly" else f"Victoire {home}"
        confidence = "moyenne"
        why = (
            "Sélection simple à suivre pour un premier ticket. "
            "L’intérêt du jour : ouvrir le compte où le bonus et la cote sont les plus clairs."
        )
        bullets = [
            "1xBet : inscription rapide, XOF, Mobile Money selon le pays.",
            "BetWinner : même logique + code THD09 à saisir à l’inscription.",
            "Comparer les deux cotes sur le même marché avant de jouer.",
            f"Mise conseillée : {stake} — le bonus ne justifie pas de surmiser.",
        ]
    elif angle == "comparatif cotes":
        tip = f"Victoire {home}"
        confidence = "moyenne"
        why = (
            f"Sur un 1X2 {home}, l’écart de cote entre bookmakers peut valoir plus "
            "qu’un « feeling » de dernière minute. On prend le meilleur prix."
        )
        bullets = [
            f"Marché : victoire {home} — même sélection sur les deux bookmakers.",
            "On joue là où la cote est la plus haute au moment du ticket.",
            "Un compte sur chaque plateforme évite de courir après le prix.",
            f"Mise conseillée : {stake}.",
        ]
    else:  # analyse pré-match
        if bucket == "friendly":
            tip = "Plus de 2,5 buts"
            confidence = "bonne"
            why = (
                f"{home} et {away} testent des schémas. "
                "Les buts viennent souvent des espaces laissés par les remplaçants."
            )
        else:
            tip = f"Victoire {home}"
            confidence = rng.choice(["moyenne", "bonne"])
            why = (
                f"{home} a le contexte le plus favorable (domicile ou statut). "
                "On reste sur un 1X2 simple, sans score exact."
            )
        bullets = [
            f"Affiche : {home} vs {away} ({fx.league}).",
            why,
            "Pas de score exact, pas de combiné à 4 matchs.",
            f"Mise conseillée : {stake}.",
        ]

    return {
        "tip": tip,
        "confidence": confidence,
        "why": why,
        "bullets": bullets,
        "stake": stake,
    }


def _partner_pitch(partner: Partner, code: str) -> str:
    if partner == "1xbet":
        return (
            f"**1xBet** — {CTA_LINES['1xbet']}\n\n"
            f"BetWinner reste disponible en parallèle (code **{code}**). "
            "Les deux comptes servent à comparer les cotes sur le même marché."
        )
    return (
        f"**BetWinner** — {CTA_LINES['betwinner']}\n\n"
        "1xBet reste disponible en parallèle. "
        "Les deux comptes servent à comparer les cotes sur le même marché."
    )


def _telegram_block(
    fx: _FixturePick,
    editorial: dict[str, Any],
    kickoff: str,
    primary: str,
    track_1x: str,
    track_bw: str,
    code: str,
) -> str:
    venue = f" · {fx.venue}" if fx.venue else ""
    return (
        f"{fx.home} vs {fx.away}\n"
        f"{fx.league}{venue}\n"
        f"{kickoff}\n\n"
        f"Sélection : {editorial['tip']}\n"
        f"Confiance : {editorial['confidence']}\n\n"
        f"{editorial['why']}\n\n"
        f"Mise : {editorial['stake']}\n\n"
        f"1xBet : {track_1x}\n"
        f"BetWinner : {track_bw} · code {code}\n\n"
        "18+ · Jouer responsable. Ne mise que ce que tu peux perdre."
    )


def _render_body(
    *,
    title: str,
    week_key: str,
    markets: str,
    fx: _FixturePick,
    angle: str,
    editorial: dict[str, Any],
    kickoff: str,
    real_note: str,
    partner: Partner,
    code: str,
    primary: str,
    track_1x: str,
    track_bw: str,
    brand: str,
) -> str:
    bullets = "\n".join(f"{i}. {b}" for i, b in enumerate(editorial["bullets"], 1))
    return f"""# {title}

> {brand} — semaine {week_key} · marchés : {markets}

## Contexte
{_context_line(fx, kickoff)}
{real_note}

## Pronostic
- **Sélection :** {editorial['tip']}
- **Confiance :** {editorial['confidence']}
- **Mise :** {editorial['stake']}
- **Angle :** {angle}

## Pourquoi ce pari
{editorial['why']}

{bullets}

## Où placer le ticket
{_partner_pitch(partner, code)}

👉 [Lien d’inscription]({primary})

Code promo BetWinner : **{code}**

| Bookmaker | Lien |
|-----------|------|
| 1xBet | [S’inscrire]({track_1x}) |
| BetWinner | [S’inscrire]({track_bw}) · code {code} |

## Message Telegram (prêt à poster)
{_telegram_block(fx, editorial, kickoff, primary, track_1x, track_bw, code)}

---
*{brand} · contenu éducatif / divertissement. 18+.*
"""


def generate_post(
    settings: Settings,
    week_key: str,
    index: int,
    partner: Partner | None = None,
    real_fixtures: list[dict[str, Any]] | None = None,
) -> GeneratedPost:
    rng = _seeded_rng(week_key, index)
    fx = _pick_fixture(rng, real_fixtures)
    angle = ANGLES[index % len(ANGLES)]
    partner = partner or rng.choice(["1xbet", "betwinner"])  # type: ignore[assignment]
    day_offset = index % 7
    try:
        publish_day = datetime.strptime(week_key + "-1", "%G-W%V-%u") + timedelta(days=day_offset)
        publish_str = publish_day.strftime("%d/%m/%Y")
    except ValueError:
        publish_str = fx.date_label

    title = f"{fx.home} vs {fx.away} — {angle.title()} ({fx.league})"
    slug = _slugify(f"{week_key}-{fx.home}-vs-{fx.away}-{angle}")

    editorial = _editorial(angle, fx, rng)
    kickoff = _kickoff_fr(fx.date_label)
    markets = ", ".join(settings.markets)
    code = settings.promo_code or "THD09"

    track_1x = f"{settings.app_base_url.rstrip('/')}/r/1xbet?src=content&c={slug}"
    track_bw = f"{settings.app_base_url.rstrip('/')}/r/betwinner?src=content&c={slug}"
    primary = track_1x if partner == "1xbet" else track_bw

    has_real = bool(real_fixtures or _load_real_fixtures())
    real_note = (
        f"Calendrier réel ({fx.country}) — {kickoff}."
        if has_real
        else f"Fenêtre éditoriale autour du **{publish_str}**."
    )

    body = _render_body(
        title=title,
        week_key=week_key,
        markets=markets,
        fx=fx,
        angle=angle,
        editorial=editorial,
        kickoff=kickoff,
        real_note=real_note,
        partner=partner,
        code=code,
        primary=primary,
        track_1x=track_1x,
        track_bw=track_bw,
        brand=settings.brand_name,
    )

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
        f"{post.title}\n\n"
        f"1xBet / BetWinner : {url}\n\n"
        f"18+ · Jouer responsable"
    )


_ANGLE_FROM_SLUG = [
    ("meilleur-bonus-bookmaker", "meilleur bonus bookmaker"),
    ("strategie-bankroll", "stratégie bankroll"),
    ("comparatif-cotes", "comparatif cotes"),
    ("pronostic-double-chance", "pronostic double chance"),
    ("focus-overunder-25", "focus over/under 2.5"),
    ("value-bet-du-jour", "value bet du jour"),
    ("analyse-pre-match", "analyse pré-match"),
    ("analyse-pré-match", "analyse pré-match"),
]


def rewrite_generic_markdown(body: str, settings: Settings, week_key: str, slug: str) -> str:
    """Réécrit un article weekly trop générique en gardant affiche, liens et partenaire."""
    title = ""
    for line in body.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break

    home, away, league = "", "", "Football"
    m = re.match(r"^(.+?)\s+vs\s+(.+?)\s+—\s+.+?\s+\((.+)\)$", title)
    if m:
        home, away, league = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()

    angle = "analyse pré-match"
    slug_l = slug.lower()
    for needle, name in _ANGLE_FROM_SLUG:
        if needle in slug_l:
            angle = name
            break

    date_label = ""
    dm = re.search(r"\*\*(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?)\*\*", body)
    if dm:
        date_label = dm.group(1)
    venue = ""
    partner: Partner = "1xbet"
    if re.search(r"\*\*BETWINNER\*\*", body, re.I) and not re.search(r"\*\*1XBET\*\*", body):
        partner = "betwinner"
    elif "**BETWINNER**" in body.upper() and body.lower().find("**betwinner**") < body.lower().find("**1xbet**"):
        partner = "betwinner"
    if re.search(r"\*\*1XBET\*\*", body, re.I):
        # keep 1xbet if that's the featured heading
        if re.search(r"## Où parier \?\n\*\*1XBET\*\*", body, re.I) or re.search(
            r"## Où parier \?\n\*\*1xBet\*\*", body, re.I
        ):
            partner = "1xbet"

    track_1x = ""
    track_bw = ""
    um = re.search(r"https?://[^\s)]+/r/1xbet\?src=content&c=[^\s)]+", body)
    if um:
        track_1x = um.group(0)
    um = re.search(r"https?://[^\s)]+/r/betwinner\?src=content&c=[^\s)]+", body)
    if um:
        track_bw = um.group(0)
    if not track_1x:
        track_1x = f"{settings.app_base_url.rstrip('/')}/r/1xbet?src=content&c={slug}"
    if not track_bw:
        track_bw = f"{settings.app_base_url.rstrip('/')}/r/betwinner?src=content&c={slug}"
    primary = track_1x if partner == "1xbet" else track_bw

    fx = _FixturePick(
        league=league,
        country="calendrier",
        home=home or "Équipe A",
        away=away or "Équipe B",
        date_label=date_label or "prochainement",
        venue=venue,
        source="",
    )
    rng = _seeded_rng(week_key, abs(hash(slug)) % 97)
    editorial = _editorial(angle, fx, rng)
    kickoff = _kickoff_fr(fx.date_label)
    code = settings.promo_code or "THD09"
    markets = ", ".join(settings.markets)
    real_note = f"Calendrier réel — {kickoff}." if date_label else ""

    new_title = f"{fx.home} vs {fx.away} — {angle.title()} ({fx.league})"
    return _render_body(
        title=new_title,
        week_key=week_key,
        markets=markets,
        fx=fx,
        angle=angle,
        editorial=editorial,
        kickoff=kickoff,
        real_note=real_note,
        partner=partner,
        code=code,
        primary=primary,
        track_1x=track_1x,
        track_bw=track_bw,
        brand=settings.brand_name,
    )
