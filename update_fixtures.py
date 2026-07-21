#!/usr/bin/env python3
"""
Met à jour fixtures.json en scrappant les matchs amicaux internationaux (API ESPN).

Exécuté plusieurs fois par jour via GitHub Actions. Remplace le calendrier par
les rencontres trouvées dans une fenêtre glissante (aujourd'hui → +N jours).

Usage :
    python update_fixtures.py          # met à jour fixtures.json
    python update_fixtures.py --dry-run  # affiche les changements sans écrire
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

log = logging.getLogger("foot-bot.update_fixtures")

BASE_DIR = Path(__file__).resolve().parent
FIXTURES_PATH = BASE_DIR / "fixtures.json"
CONFIG_PATH = BASE_DIR / "config.json"

DEFAULT_SCOREBOARD = (
    "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.friendly/scoreboard"
)

# ESPN (anglais) → noms français utilisés dans fixtures.json
TEAM_FR: dict[str, str] = {
    "Algeria": "Algérie",
    "Argentina": "Argentine",
    "Australia": "Australie",
    "Austria": "Autriche",
    "Azerbaijan": "Azerbaïdjan",
    "Belgium": "Belgique",
    "Bolivia": "Bolivie",
    "Bosnia-Herzegovina": "Bosnie-Herzégovine",
    "Brazil": "Brésil",
    "Burundi": "Burundi",
    "Cambodia": "Cambodge",
    "Canada": "Canada",
    "Cape Verde": "Cap-Vert",
    "Colombia": "Colombie",
    "Congo DR": "RD Congo",
    "Croatia": "Croatie",
    "Curaçao": "Curaçao",
    "Czech Republic": "Tchéquie",
    "Czechia": "Tchéquie",
    "Ecuador": "Équateur",
    "Egypt": "Égypte",
    "England": "Angleterre",
    "Equatorial Guinea": "Guinée équatoriale",
    "Faroe Islands": "Îles Féroé",
    "Finland": "Finlande",
    "France": "France",
    "Germany": "Allemagne",
    "Ghana": "Ghana",
    "Gibraltar": "Gibraltar",
    "Grenada": "Grenade",
    "Guatemala": "Guatemala",
    "Haiti": "Haïti",
    "Iceland": "Islande",
    "Iran": "Iran",
    "Iraq": "Irak",
    "Ivory Coast": "Côte d'Ivoire",
    "Jamaica": "Jamaïque",
    "Japan": "Japon",
    "Jordan": "Jordanie",
    "Kazakhstan": "Kazakhstan",
    "Kenya": "Kenya",
    "Kuwait": "Koweït",
    "Kyrgyz Republic": "Kirghizistan",
    "Lebanon": "Liban",
    "Lesotho": "Lesotho",
    "Liechtenstein": "Liechtenstein",
    "Macau": "Macao",
    "Malaysia": "Malaisie",
    "Maldives": "Maldives",
    "Mexico": "Mexique",
    "Morocco": "Maroc",
    "Namibia": "Namibie",
    "Netherlands": "Pays-Bas",
    "New Zealand": "Nouvelle-Zélande",
    "North Macedonia": "Macédoine du Nord",
    "Norway": "Norvège",
    "Pakistan": "Pakistan",
    "Panama": "Panama",
    "Paraguay": "Paraguay",
    "Portugal": "Portugal",
    "Qatar": "Qatar",
    "Republic of Ireland": "Irlande",
    "Russia": "Russie",
    "Saudi Arabia": "Arabie saoudite",
    "Scotland": "Écosse",
    "Senegal": "Sénégal",
    "Singapore": "Singapour",
    "South Africa": "Afrique du Sud",
    "South Korea": "Corée du Sud",
    "Spain": "Espagne",
    "Sudan": "Soudan",
    "Sweden": "Suède",
    "Switzerland": "Suisse",
    "Syria": "Syrie",
    "Tajikistan": "Tadjikistan",
    "Trinidad and Tobago": "Trinité-et-Tobago",
    "Tunisia": "Tunisie",
    "Turkey": "Turquie",
    "Türkiye": "Turquie",
    "United Arab Emirates": "Émirats arabes unis",
    "United States": "États-Unis",
    "Uruguay": "Uruguay",
    "Uzbekistan": "Ouzbékistan",
    "Vietnam": "Vietnam",
}

_PLACEHOLDER_RE = re.compile(
    r"(?i)(winner|loser|vainqueur|perdant|2e groupe|3e groupe|match \d+|"
    r"round of \d+|quarterfinal|semifinal|final \d|tbd|à déterminer)",
)


def _scraper_config() -> dict:
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return cfg.get("fixtures_scraper", {})
    except Exception:
        return {}


def _timezone() -> str:
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return cfg.get("timezone", "Africa/Lome")
    except Exception:
        return "Africa/Lome"


def _window_dates() -> tuple[datetime, datetime] | None:
    """Fenêtre glissante [aujourd'hui - lookback, aujourd'hui + lookahead]."""
    sc = _scraper_config()
    if not sc.get("enabled", True):
        return None
    tz = ZoneInfo(_timezone())
    today = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    lookback = int(sc.get("lookback_days", 1))
    lookahead = int(sc.get("lookahead_days", 60))
    return today - timedelta(days=lookback), today + timedelta(days=lookahead)


def _to_french(team_en: str) -> str:
    return TEAM_FR.get(team_en, team_en)


def _is_placeholder(name: str) -> bool:
    return bool(_PLACEHOLDER_RE.search(name))


def _parse_espn_event(event: dict, tz_name: str) -> dict | None:
    comps = event.get("competitions") or []
    if not comps:
        return None
    comp = comps[0]

    home_en = away_en = ""
    for c in comp.get("competitors", []):
        name = (c.get("team") or {}).get("displayName", "")
        if c.get("homeAway") == "home":
            home_en = name
        else:
            away_en = name
    if not home_en or not away_en:
        return None

    raw_date = event.get("date", "")
    try:
        dt_utc = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
    except ValueError:
        return None
    dt_local = dt_utc.astimezone(ZoneInfo(tz_name)).replace(tzinfo=None)

    venue_info = comp.get("venue") or {}
    stadium = venue_info.get("fullName", "")
    city = (venue_info.get("address") or {}).get("city", "")
    venue_label = f"{city} / {stadium}" if city and stadium else (stadium or "Lieu à confirmer")

    home_fr = _to_french(home_en)
    away_fr = _to_french(away_en)
    confirmed = not (_is_placeholder(home_fr) or _is_placeholder(away_fr))

    return {
        "date": dt_local.strftime("%Y-%m-%d"),
        "time": dt_local.strftime("%H:%M"),
        "home": home_fr,
        "away": away_fr,
        "stage": "Match amical",
        "venue": venue_label,
        "tbd": not confirmed,
    }


def _fetch_espn_matches(scoreboard_url: str, start: str, end: str) -> list[dict]:
    """Récupère les matchs ESPN entre deux dates YYYYMMDD (inclus)."""
    url = f"{scoreboard_url}?dates={start}-{end}"
    log.info("Requête ESPN : %s", url)
    r = requests.get(url, timeout=30, headers={"User-Agent": "foot-bot-fixtures/1.0"})
    r.raise_for_status()
    data = r.json()
    tz = _timezone()
    matches = []
    for ev in data.get("events", []):
        parsed = _parse_espn_event(ev, tz)
        if parsed:
            matches.append(parsed)
    log.info("%d matchs récupérés depuis ESPN.", len(matches))
    return matches


def _dedupe_matches(matches: list[dict]) -> list[dict]:
    """Dédoublonne (date+heure+équipes) et trie chronologiquement."""
    seen: set[tuple] = set()
    unique: list[dict] = []
    for m in matches:
        key = (m.get("date"), m.get("time"), m.get("home"), m.get("away"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(m)
    unique.sort(key=lambda m: (m.get("date", ""), m.get("time") or "99:99"))
    return unique


def _current_stage(matches: list[dict]) -> str:
    """Libellé de phase : premier match amical à venir, sinon « hors fenêtre »."""
    today = datetime.now(ZoneInfo(_timezone())).date()
    upcoming = []
    for m in matches:
        try:
            d = datetime.strptime(m["date"], "%Y-%m-%d").date()
        except ValueError:
            continue
        if d >= today and not m.get("tbd"):
            upcoming.append((d, m))
    if not upcoming:
        return "hors fenêtre"
    upcoming.sort(key=lambda x: (x[0], x[1].get("time") or "99:99"))
    m = upcoming[0][1]
    return f"Match amical — {m['home']} vs {m['away']}"


def update_fixtures(dry_run: bool = False) -> int:
    """Point d'entrée principal. Retourne 0 si OK, 1 si erreur."""
    window = _window_dates()
    if window is None:
        log.info("Scraper désactivé — aucune mise à jour.")
        return 0

    start_dt, end_dt = window
    sc = _scraper_config()
    scoreboard = sc.get("scoreboard_url", DEFAULT_SCOREBOARD)
    competition = sc.get("competition", "Matchs amicaux internationaux")

    espn_all: list[dict] = []
    cursor = start_dt
    while cursor <= end_dt:
        block_end = min(cursor + timedelta(days=13), end_dt)
        espn_all.extend(
            _fetch_espn_matches(
                scoreboard,
                cursor.strftime("%Y%m%d"),
                block_end.strftime("%Y%m%d"),
            )
        )
        cursor = block_end + timedelta(days=1)

    matches = _dedupe_matches(espn_all)
    phase = _current_stage(matches)
    confirmed = sum(1 for m in matches if not m.get("tbd"))
    now_utc = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")

    data = {
        "competition": competition,
        "timezone_note": (
            "Horaires en heure de Lomé (Africa/Lomé, UTC+0). "
            "Calendrier des matchs amicaux mis à jour automatiquement via l'API ESPN "
            "(update_fixtures.py). Fenêtre glissante — tbd=false quand les deux "
            "équipes sont confirmées."
        ),
        "last_updated": now_utc,
        "current_phase": phase,
        "matches_confirmed": confirmed,
        "window_start": start_dt.strftime("%Y-%m-%d"),
        "window_end": end_dt.strftime("%Y-%m-%d"),
        "matches": matches,
    }

    log.info(
        "%d match(s) amicaux (dont %d confirmés). Phase : %s | fenêtre %s → %s",
        len(matches), confirmed, phase, data["window_start"], data["window_end"],
    )
    for m in matches[:10]:
        print(
            f"[{m['stage']}] {m['date']} {m.get('time') or '??:??'} "
            f"{m['home']} vs {m['away']} (tbd={m['tbd']})"
        )
    if len(matches) > 10:
        print(f"… et {len(matches) - 10} autre(s)")

    if dry_run:
        print(f"\n(dry-run) {len(matches)} match(s) non écrits.")
        return 0

    FIXTURES_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description="Met à jour fixtures.json (matchs amicaux) depuis ESPN."
    )
    parser.add_argument("--dry-run", action="store_true", help="Affiche sans écrire")
    args = parser.parse_args()
    try:
        return update_fixtures(dry_run=args.dry_run)
    except requests.RequestException as e:
        log.error("Erreur réseau ESPN : %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
