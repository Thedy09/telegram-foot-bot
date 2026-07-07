#!/usr/bin/env python3
"""
Met à jour fixtures.json en scrappant le calendrier ESPN (API publique).

Exécuté plusieurs fois par jour via GitHub Actions pour refléter les équipes
confirmées à chaque phase (16es, 8es, quarts, demis, finale).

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

ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"

# ESPN (anglais) → noms français utilisés dans fixtures.json
TEAM_FR: dict[str, str] = {
    "Algeria": "Algérie",
    "Argentina": "Argentine",
    "Australia": "Australie",
    "Austria": "Autriche",
    "Belgium": "Belgique",
    "Bosnia-Herzegovina": "Bosnie-Herzégovine",
    "Brazil": "Brésil",
    "Canada": "Canada",
    "Cape Verde": "Cap-Vert",
    "Colombia": "Colombie",
    "Congo DR": "RD Congo",
    "Croatia": "Croatie",
    "Curaçao": "Curaçao",
    "Ecuador": "Équateur",
    "Egypt": "Égypte",
    "England": "Angleterre",
    "France": "France",
    "Germany": "Allemagne",
    "Ghana": "Ghana",
    "Haiti": "Haïti",
    "Iran": "Iran",
    "Iraq": "Irak",
    "Ivory Coast": "Côte d'Ivoire",
    "Japan": "Japon",
    "Jordan": "Jordanie",
    "Mexico": "Mexique",
    "Morocco": "Maroc",
    "Netherlands": "Pays-Bas",
    "New Zealand": "Nouvelle-Zélande",
    "Norway": "Norvège",
    "Panama": "Panama",
    "Paraguay": "Paraguay",
    "Portugal": "Portugal",
    "Saudi Arabia": "Arabie saoudite",
    "Scotland": "Écosse",
    "Senegal": "Sénégal",
    "South Africa": "Afrique du Sud",
    "South Korea": "Corée du Sud",
    "Spain": "Espagne",
    "Sweden": "Suède",
    "Switzerland": "Suisse",
    "Tunisia": "Tunisie",
    "Turkey": "Turquie",
    "Türkiye": "Turquie",
    "United States": "États-Unis",
    "Uruguay": "Uruguay",
    "Uzbekistan": "Ouzbékistan",
    "Czechia": "Tchéquie",
    "Czech Republic": "Tchéquie",
}

# Noms de stades ESPN → clé normalisée pour le rapprochement
STADIUM_ALIASES: dict[str, str] = {
    "estadio banorte": "estadio azteca",
    "geha field at arrowhead stadium": "arrowhead stadium",
}

_PLACEHOLDER_RE = re.compile(
    r"(?i)(winner|loser|vainqueur|perdant|2e groupe|3e groupe|match \d+|"
    r"round of \d+|quarterfinal|semifinal|final \d)",
)

# Phases à élimination directe couvertes par le scraper (jusqu'à la finale).
KNOCKOUT_PHASES = (
    "16es de finale",
    "8es de finale",
    "Quarts de finale",
    "Demi-finales",
    "Match pour la 3e place",
    "Finale",
)


def _scraper_config() -> dict:
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return cfg.get("fixtures_scraper", {})
    except Exception:
        return {}


def _in_tournament_window() -> bool:
    """True si on est dans la fenêtre du tournoi (début → finale incluse)."""
    sc = _scraper_config()
    if not sc.get("enabled", True):
        return False
    tz = ZoneInfo(_timezone())
    today = datetime.now(tz).date()
    try:
        start = datetime.strptime(sc.get("tournament_start", "2026-06-11"), "%Y-%m-%d").date()
        end = datetime.strptime(sc.get("tournament_end", "2026-07-19"), "%Y-%m-%d").date()
    except ValueError:
        return True
    return start <= today <= end + timedelta(days=1)


def _timezone() -> str:
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return cfg.get("timezone", "Africa/Lome")
    except Exception:
        return "Africa/Lome"


def _normalize_stadium(name: str) -> str:
    s = name.lower().strip()
    for ch in "éèêëàâäùûüôöîïç":
        repl = {"é": "e", "è": "e", "ê": "e", "ë": "e", "à": "a", "â": "a",
                "ä": "a", "ù": "u", "û": "u", "ü": "u", "ô": "o", "ö": "o",
                "î": "i", "ï": "i", "ç": "c"}
        s = s.replace(ch, repl[ch])
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return STADIUM_ALIASES.get(s, s)


def _stadium_key(venue: str) -> str:
    """Extrait la partie stade d'une entrée fixtures « Ville / Stade »."""
    part = venue.split("/")[-1] if "/" in venue else venue
    return _normalize_stadium(part)


def _to_french(team_en: str) -> str:
    if team_en in TEAM_FR:
        return TEAM_FR[team_en]
    return team_en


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
    venue_label = f"{city} / {stadium}" if city and stadium else stadium

    home_fr = _to_french(home_en)
    away_fr = _to_french(away_en)
    confirmed = not (_is_placeholder(home_fr) or _is_placeholder(away_fr))

    return {
        "date": dt_local.strftime("%Y-%m-%d"),
        "time": dt_local.strftime("%H:%M"),
        "home": home_fr,
        "away": away_fr,
        "venue_key": _normalize_stadium(stadium),
        "venue": venue_label,
        "tbd": not confirmed,
        "espn_name": event.get("name", ""),
    }


def _fetch_espn_matches(start: str, end: str) -> list[dict]:
    """Récupère les matchs ESPN entre deux dates YYYYMMDD (inclus)."""
    url = f"{ESPN_SCOREBOARD}?dates={start}-{end}"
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


def _match_score(fixture: dict, espn: dict) -> int:
    """Score de correspondance entre une entrée fixtures et un match ESPN."""
    score = 0
    if fixture.get("date") == espn["date"]:
        score += 10
    else:
        return 0

    fx_time = fixture.get("time")
    if fx_time and espn.get("time"):
        if fx_time == espn["time"]:
            score += 8
        else:
            # Tolérance ±30 min (décalages horaires / reprogrammations)
            try:
                ft = datetime.strptime(f"{fixture['date']} {fx_time}", "%Y-%m-%d %H:%M")
                et = datetime.strptime(f"{espn['date']} {espn['time']}", "%Y-%m-%d %H:%M")
                diff = abs((ft - et).total_seconds())
                if diff <= 1800:
                    score += 5
                elif diff <= 3600:
                    score += 2
                else:
                    score -= 5
            except ValueError:
                pass
    elif not fx_time and espn.get("time"):
        score += 3

    fx_key = _stadium_key(fixture.get("venue", ""))
    if fx_key and espn.get("venue_key"):
        if fx_key == espn["venue_key"]:
            score += 15
        elif fx_key in espn["venue_key"] or espn["venue_key"] in fx_key:
            score += 8

    return score


def _apply_updates(fixtures: list[dict], espn_matches: list[dict]) -> tuple[list[dict], list[str]]:
    """Fusionne les données ESPN dans le calendrier existant."""
    changes: list[str] = []
    used_espn: set[int] = set()

    for i, fx in enumerate(fixtures):
        best_j = -1
        best_score = 0
        for j, espn in enumerate(espn_matches):
            if j in used_espn:
                continue
            sc = _match_score(fx, espn)
            if sc > best_score:
                best_score = sc
                best_j = j

        if best_j < 0 or best_score < 15:
            continue

        espn = espn_matches[best_j]
        used_espn.add(best_j)

        # Ne remplace pas les placeholders français par des libellés ESPN anglais.
        if espn["tbd"]:
            updates = {}
            if espn.get("time") and fx.get("time") != espn["time"]:
                updates["time"] = espn["time"]
            if fx.get("tbd") is not True:
                updates["tbd"] = True
        else:
            updates = {}
            if fx.get("home") != espn["home"]:
                updates["home"] = espn["home"]
            if fx.get("away") != espn["away"]:
                updates["away"] = espn["away"]
            if espn.get("time") and fx.get("time") != espn["time"]:
                updates["time"] = espn["time"]
            if fx.get("tbd") is not False:
                updates["tbd"] = False

        if updates:
            stage = fx.get("stage", "?")
            old = f"{fx.get('home')} vs {fx.get('away')} (tbd={fx.get('tbd')})"
            for k, v in updates.items():
                fx[k] = v
            new = f"{fx.get('home')} vs {fx.get('away')} (tbd={fx.get('tbd')})"
            msg = f"[{stage}] {fx['date']} {fx.get('time', '?'):>5} : {old} → {new}"
            changes.append(msg)
            log.info("Mise à jour : %s", msg)

    return fixtures, changes


def _current_stage(matches: list[dict]) -> str:
    """Phase la plus proche : premier match à venir (confirmé ou non)."""
    today = datetime.now(ZoneInfo(_timezone())).date()
    upcoming = []
    for m in matches:
        try:
            d = datetime.strptime(m["date"], "%Y-%m-%d").date()
        except ValueError:
            continue
        if d >= today:
            upcoming.append((d, m.get("stage", "")))
    if not upcoming:
        return "terminé"
    upcoming.sort(key=lambda x: x[0])
    return upcoming[0][1]


def update_fixtures(dry_run: bool = False) -> int:
    """Point d'entrée principal. Retourne 0 si OK, 1 si erreur."""
    if not FIXTURES_PATH.exists():
        log.error("fixtures.json introuvable.")
        return 1

    if not _in_tournament_window():
        log.info("Tournoi terminé ou scraper désactivé — aucune mise à jour.")
        return 0

    data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    matches: list[dict] = data.get("matches", [])

    if not matches:
        log.error("Aucun match dans fixtures.json.")
        return 1

    dates = sorted(m["date"] for m in matches if m.get("date"))
    start = datetime.strptime(dates[0], "%Y-%m-%d")
    end = datetime.strptime(dates[-1], "%Y-%m-%d")

    # ESPN accepte des plages par blocs ; on découpe par mois pour limiter la taille.
    espn_all: list[dict] = []
    cursor = start
    while cursor <= end:
        block_end = min(cursor + timedelta(days=13), end)
        espn_all.extend(
            _fetch_espn_matches(
                cursor.strftime("%Y%m%d"),
                block_end.strftime("%Y%m%d"),
            )
        )
        cursor = block_end + timedelta(days=1)

    updated, changes = _apply_updates(matches, espn_all)
    data["matches"] = updated

    phase = _current_stage(updated)
    confirmed_knockout = sum(
        1 for m in updated
        if m.get("stage") in KNOCKOUT_PHASES and not m.get("tbd")
        and not _is_placeholder(m.get("home", ""))
    )
    data["last_updated"] = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    data["current_phase"] = phase
    data["knockout_confirmed"] = confirmed_knockout
    data["timezone_note"] = (
        "Horaires en heure de Lomé (Africa/Lomé, UTC+0). "
        "Calendrier mis à jour automatiquement via l'API ESPN (update_fixtures.py). "
        "tbd=false quand les deux équipes sont confirmées."
    )

    if not changes:
        log.info(
            "Aucun changement. Phase : %s | matchs knockout confirmés : %d",
            phase, confirmed_knockout,
        )
        if not dry_run:
            data["last_updated"] = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
            FIXTURES_PATH.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        return 0

    log.info("%d match(s) mis à jour. Phase : %s", len(changes), phase)
    for c in changes:
        print(c)

    if dry_run:
        print(f"\n(dry-run) {len(changes)} modification(s) non écrites.")
        return 0

    FIXTURES_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Met à jour fixtures.json depuis ESPN.")
    parser.add_argument("--dry-run", action="store_true", help="Affiche sans écrire")
    args = parser.parse_args()
    try:
        return update_fixtures(dry_run=args.dry_run)
    except requests.RequestException as e:
        log.error("Erreur réseau ESPN : %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
