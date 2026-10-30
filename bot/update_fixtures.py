#!/usr/bin/env python3
"""
Scraper quotidien des matchs (API ESPN) — ligues d'abord, amicaux ensuite.

Chaque jour, scanne une fenêtre glissante (journées week-end + midweek) et
met à jour fixtures.json. Conçu pour tourner via GitHub Actions :
  - scan matinal dédié (cron quotidien)
  - rafraîchissements dans la journée
  - avant chaque tick du bot

Usage :
    python update_fixtures.py              # scan complet → écrit fixtures.json
    python update_fixtures.py --daily      # idem, libellé « scan quotidien »
    python update_fixtures.py --dry-run    # affiche sans écrire
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from espn_client import ESPN_HEADERS, normalize_espn_url, scoreboard_url

try:
    import odds as odds_mod
except Exception:  # pragma: no cover
    odds_mod = None

log = logging.getLogger("foot-bot.update_fixtures")

BASE_DIR = Path(__file__).resolve().parent
FIXTURES_PATH = BASE_DIR / "fixtures.json"
CONFIG_PATH = BASE_DIR / "config.json"
STATE_DIR = BASE_DIR / "state"
SCRAPER_STATE_PATH = STATE_DIR / "scraper_state.json"

DEFAULT_SCOREBOARD = scoreboard_url("fifa.friendly")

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


def _today_local() -> date:
    return datetime.now(ZoneInfo(_timezone())).date()


def _window_dates() -> tuple[date, date] | None:
    """Fenêtre glissante [aujourd'hui - lookback, aujourd'hui + lookahead]."""
    sc = _scraper_config()
    if not sc.get("enabled", True):
        return None
    today = _today_local()
    lookback = int(sc.get("lookback_days", 1))
    lookahead = int(sc.get("lookahead_days", 90))
    return today - timedelta(days=lookback), today + timedelta(days=lookahead)


def _is_friendly_source(source: dict) -> bool:
    if (source.get("tier") or "").lower() == "friendly":
        return True
    slug = (source.get("slug") or "").lower()
    return "friendly" in slug


def _sources() -> list[dict]:
    """Sources ESPN à scanner (ligues en priorité, amicaux en dernier)."""
    sc = _scraper_config()
    configured = sc.get("sources")
    if isinstance(configured, list) and configured:
        out = []
        for i, src in enumerate(configured):
            if not isinstance(src, dict):
                continue
            url = src.get("url") or src.get("scoreboard_url")
            slug = src.get("slug", "fifa.friendly")
            if not url:
                url = scoreboard_url(slug)
            default_tier = "friendly" if "friendly" in slug.lower() else "league"
            default_priority = 80 + i if default_tier == "friendly" else i + 1
            out.append({
                "slug": slug,
                "label": src.get("label", "Match amical"),
                "url": normalize_espn_url(url),
                "tier": src.get("tier") or default_tier,
                "priority": int(src.get("priority", default_priority)),
            })
        if out:
            out.sort(key=lambda s: int(s.get("priority", 50)))
            return out
    return [{
        "slug": "fifa.friendly",
        "label": "Match amical",
        "url": normalize_espn_url(sc.get("scoreboard_url", DEFAULT_SCOREBOARD)),
        "tier": "friendly",
        "priority": 90,
    }]


def _source_scan_window(
    source: dict, start: date, end: date
) -> tuple[date, date]:
    """Fenêtre plus courte pour les amicaux (saison de ligues prioritaire)."""
    if not _is_friendly_source(source):
        return start, end
    sc = _scraper_config()
    today = _today_local()
    lookback = int(sc.get("friendly_lookback_days", 1))
    lookahead = int(sc.get("friendly_lookahead_days", 3))
    f_start = max(start, today - timedelta(days=lookback))
    f_end = min(end, today + timedelta(days=lookahead))
    return f_start, f_end


def _load_previous_matches() -> list[dict]:
    if not FIXTURES_PATH.exists():
        return []
    try:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        matches = data.get("matches") or []
        return matches if isinstance(matches, list) else []
    except Exception:
        return []


def espn_status_fields(status_obj: dict | None) -> dict:
    """Statut ESPN exploitable : le FT est dans `detail`, pas toujours dans `description`."""
    st = status_obj or {}
    detail = (
        st.get("detail")
        or st.get("shortDetail")
        or st.get("description")
        or st.get("name")
        or ""
    )
    return {
        "state": st.get("state") or "pre",
        "completed": bool(st.get("completed")),
        "detail": str(detail),
        "name": str(st.get("name") or ""),
        "description": str(st.get("description") or ""),
        "shortDetail": str(st.get("shortDetail") or ""),
    }


def _to_french(team_en: str) -> str:
    return TEAM_FR.get(team_en, team_en)


def _is_placeholder(name: str) -> bool:
    return bool(_PLACEHOLDER_RE.search(name))


def _team_logo_url(team: dict) -> str:
    """URL logo ESPN (scoreboard `logo` ou CDN par id)."""
    logo = (team.get("logo") or "").strip()
    if logo:
        return logo
    for item in team.get("logos") or []:
        href = (item.get("href") or "").strip()
        if href:
            return href
    team_id = str(team.get("id") or "").strip()
    if team_id:
        return f"https://a.espncdn.com/i/teamlogos/soccer/500/{team_id}.png"
    return ""


def _parse_espn_event(event: dict, tz_name: str, stage_label: str) -> dict | None:
    comps = event.get("competitions") or []
    if not comps:
        return None
    comp = comps[0]

    home_en = away_en = ""
    home_team_id = away_team_id = ""
    home_logo = away_logo = ""
    for c in comp.get("competitors", []):
        team = c.get("team") or {}
        name = team.get("displayName", "")
        tid = str(team.get("id") or "").strip()
        logo = _team_logo_url(team)
        if c.get("homeAway") == "home":
            home_en = name
            home_team_id = tid
            home_logo = logo
        else:
            away_en = name
            away_team_id = tid
            away_logo = logo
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

    # Scores + statut (pour valider les pronos après coup d'envoi)
    score_home = score_away = None
    for c in comp.get("competitors", []):
        try:
            sc = int((c.get("score") if c.get("score") not in (None, "") else -1))
        except (TypeError, ValueError):
            sc = None
        if sc is not None and sc < 0:
            sc = None
        if c.get("homeAway") == "home":
            score_home = sc
        else:
            score_away = sc

    # ESPN met souvent le vrai « FT » dans competition.status.type.detail
    # alors que event.status.description reste « Second Half » et state « in ».
    merged_status = dict((event.get("status") or {}).get("type") or {})
    for key, value in ((comp.get("status") or {}).get("type") or {}).items():
        if value not in (None, ""):
            merged_status[key] = value
    status = espn_status_fields(merged_status)

    parsed = {
        "id": str(event.get("id") or ""),
        "date": dt_local.strftime("%Y-%m-%d"),
        "time": dt_local.strftime("%H:%M"),
        "home": home_fr,
        "away": away_fr,
        "home_team_id": home_team_id,
        "away_team_id": away_team_id,
        "home_logo": home_logo,
        "away_logo": away_logo,
        "stage": stage_label,
        "venue": venue_label,
        "tbd": not confirmed,
        "source": event.get("_source_slug", ""),
        "score_home": score_home,
        "score_away": score_away,
        "status": status,
    }
    if odds_mod is not None:
        snap = odds_mod.snapshot_from_espn_competition(comp)
        if snap:
            parsed["odds_snapshot"] = snap
    return parsed


def _fetch_espn_range(
    board_url: str,
    start: str,
    end: str,
    stage_label: str,
    source_slug: str,
) -> tuple[list[dict], bool]:
    """Récupère les matchs ESPN entre deux dates YYYYMMDD (inclus).

    Retourne (matches, ok). ok=False si la requête HTTP a échoué.
    """
    board_url = normalize_espn_url(board_url)
    url = (
        f"{board_url}?dates={start}-{end}"
        if start != end
        else f"{board_url}?dates={start}"
    )
    log.info("Scan ESPN [%s] %s → %s", source_slug, start, end)
    try:
        r = requests.get(url, timeout=30, headers=ESPN_HEADERS)
        r.raise_for_status()
    except requests.RequestException as e:
        log.warning("Échec scan %s (%s–%s) : %s", source_slug, start, end, e)
        return [], False

    data = r.json()
    tz = _timezone()
    matches = []
    for ev in data.get("events", []):
        ev = dict(ev)
        ev["_source_slug"] = source_slug
        parsed = _parse_espn_event(ev, tz, stage_label)
        if parsed:
            matches.append(parsed)
    if matches:
        log.info("  → %d match(s) trouvé(s)", len(matches))
    return matches, True


def _iter_scan_blocks(
    start: date, end: date, daily_scan_days: int
) -> list[tuple[date, date]]:
    """Découpe la fenêtre : jour-par-jour sur N jours proches, puis blocs de 7j."""
    blocks: list[tuple[date, date]] = []
    near_end = min(start + timedelta(days=max(daily_scan_days, 0) - 1), end)
    cursor = start
    # Zone proche : 1 jour = 1 requête (meilleure couverture ESPN).
    while cursor <= near_end:
        blocks.append((cursor, cursor))
        cursor += timedelta(days=1)
    # Zone lointaine : blocs de 7 jours.
    while cursor <= end:
        block_end = min(cursor + timedelta(days=6), end)
        blocks.append((cursor, block_end))
        cursor = block_end + timedelta(days=1)
    return blocks


def _scan_all_sources(
    start: date, end: date
) -> tuple[list[dict], int, int, list[str]]:
    """Parcourt toutes les sources. Ligues : jour-par-jour sur toute la fenêtre.

    Retourne (matches, ok_count, fail_count, failed_slugs).
    failed_slugs = sources dont toutes les requêtes ont échoué (à fusionner
    avec l'ancien calendrier pour ne pas perdre la journée).
    """
    found: list[dict] = []
    ok_count = 0
    fail_count = 0
    failed_slugs: list[str] = []
    for source in _sources():
        s_start, s_end = _source_scan_window(source, start, end)
        if s_start > s_end:
            continue
        # Jour-par-jour = meilleure couverture ESPN (week-end + midweek).
        n_daily = (s_end - s_start).days + 1
        blocks = _iter_scan_blocks(s_start, s_end, n_daily)
        src_ok = 0
        src_fail = 0
        for b_start, b_end in blocks:
            batch, ok = _fetch_espn_range(
                source["url"],
                b_start.strftime("%Y%m%d"),
                b_end.strftime("%Y%m%d"),
                source["label"],
                source["slug"],
            )
            found.extend(batch)
            if ok:
                ok_count += 1
                src_ok += 1
            else:
                fail_count += 1
                src_fail += 1
        if src_ok == 0 and src_fail > 0:
            failed_slugs.append(source["slug"])
            log.warning(
                "Source %s totalement en échec (%d requête(s)) — calendrier conservé.",
                source["slug"],
                src_fail,
            )
    return found, ok_count, fail_count, failed_slugs


def _dedupe_matches(matches: list[dict]) -> list[dict]:
    """Dédoublonne (date+heure+équipes) et trie chronologiquement."""
    seen: set[tuple] = set()
    unique: list[dict] = []
    for m in matches:
        key = (m.get("date"), m.get("time"), m.get("home"), m.get("away"))
        if key in seen:
            continue
        seen.add(key)
        # Ne persiste pas le champ technique source dans fixtures si vide.
        clean = {k: v for k, v in m.items() if k != "source" or v}
        unique.append(clean)
    unique.sort(key=lambda m: (m.get("date", ""), m.get("time") or "99:99"))
    return unique


def _current_stage(matches: list[dict]) -> str:
    """Libellé de phase : premier match de ligue à venir, sinon premier match."""
    today = _today_local()
    upcoming = []
    for m in matches:
        try:
            d = datetime.strptime(m["date"], "%Y-%m-%d").date()
        except ValueError:
            continue
        if d >= today and not m.get("tbd"):
            src = (m.get("source") or "").lower()
            league_rank = 1 if ("friendly" in src) else 0
            upcoming.append((league_rank, d, m.get("time") or "99:99", m))
    if not upcoming:
        return "hors fenêtre"
    upcoming.sort(key=lambda x: (x[0], x[1], x[2]))
    m = upcoming[0][3]
    return f"{m.get('stage', 'Match')} — {m['home']} vs {m['away']}"


def _matches_today(matches: list[dict]) -> list[dict]:
    today = _today_local().strftime("%Y-%m-%d")
    return [m for m in matches if m.get("date") == today and not m.get("tbd")]


def _save_scraper_state(
    *,
    scan_date: str,
    matches_total: int,
    matches_today: int,
    window_start: str,
    window_end: str,
    sources: list[str],
    ok: bool,
) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    state = {
        "last_scan_at": datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "last_scan_date": scan_date,
        "ok": ok,
        "matches_total": matches_total,
        "matches_today": matches_today,
        "window_start": window_start,
        "window_end": window_end,
        "sources": sources,
    }
    SCRAPER_STATE_PATH.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _fixtures_age_hours() -> float | None:
    """Âge de fixtures.json via last_updated (heures), ou None si inconnu."""
    if not FIXTURES_PATH.exists():
        return None
    try:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        raw = data.get("last_updated") or ""
        if not raw:
            return None
        ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        now = datetime.now(ZoneInfo("UTC"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=ZoneInfo("UTC"))
        return max(0.0, (now - ts.astimezone(ZoneInfo("UTC"))).total_seconds() / 3600)
    except Exception:
        return None


def update_fixtures(
    dry_run: bool = False,
    daily: bool = False,
    if_stale: float | None = None,
) -> int:
    """Point d'entrée principal. Retourne 0 si OK, 1 si erreur."""
    if if_stale is not None:
        age = _fixtures_age_hours()
        if age is not None and age < if_stale:
            log.info(
                "fixtures.json encore frais (%.1fh < %.1fh) — scrape ignoré.",
                age, if_stale,
            )
            return 0

    window = _window_dates()
    if window is None:
        log.info("Scraper désactivé — aucune mise à jour.")
        return 0

    start_d, end_d = window
    today = _today_local()
    sc = _scraper_config()
    competition = sc.get("competition", "Matchs amicaux")
    sources = _sources()

    mode = "quotidien" if daily else "complet"
    log.info(
        "=== Scan %s des matchs (%s) — %s → %s ===",
        mode, today.isoformat(), start_d.isoformat(), end_d.isoformat(),
    )
    log.info("Sources : %s", ", ".join(s["slug"] for s in sources))

    espn_all, ok_count, fail_count, failed_slugs = _scan_all_sources(start_d, end_d)
    if failed_slugs:
        previous = _load_previous_matches()
        kept = [
            m
            for m in previous
            if m.get("source") in failed_slugs
            and start_d.isoformat() <= str(m.get("date") or "") <= end_d.isoformat()
        ]
        if kept:
            log.warning(
                "Conservation de %d match(s) des sources en échec : %s",
                len(kept),
                ", ".join(failed_slugs),
            )
            espn_all.extend(kept)
    matches = _dedupe_matches(espn_all)
    today_matches = _matches_today(matches)
    phase = _current_stage(matches)
    confirmed = sum(1 for m in matches if not m.get("tbd"))
    now_utc = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    by_src = Counter(m.get("source") or "?" for m in matches)

    log.info(
        "%d match(s) (dont %d confirmés, %d aujourd'hui). Phase : %s "
        "(requêtes OK=%d / échecs=%d)",
        len(matches), confirmed, len(today_matches), phase, ok_count, fail_count,
    )
    log.info("Par source : %s", dict(by_src))

    # Ne jamais écraser le calendrier avec une liste vide si TOUTES les
    # requêtes ESPN ont échoué (Akamai 403, etc.).
    if not matches and fail_count > 0 and ok_count == 0:
        log.error(
            "Scan ESPN totalement en échec (%d requête(s)) — "
            "fixtures.json conservé.",
            fail_count,
        )
        if not dry_run:
            _save_scraper_state(
                scan_date=today.isoformat(),
                matches_total=0,
                matches_today=0,
                window_start=start_d.isoformat(),
                window_end=end_d.isoformat(),
                sources=[s["slug"] for s in sources],
                ok=False,
            )
        return 1

    data = {
        "competition": competition,
        "timezone_note": (
            "Horaires en heure de Lomé (Africa/Lomé, UTC+0). "
            "Veille multi-compétitions via ESPN (update_fixtures.py). "
            "Chaque match peut porter id/status/scores pour valider les pronos."
        ),
        "last_updated": now_utc,
        "last_daily_scan": today.isoformat(),
        "current_phase": phase,
        "matches_confirmed": confirmed,
        "matches_today": len(today_matches),
        "window_start": start_d.isoformat(),
        "window_end": end_d.isoformat(),
        "sources": [s["slug"] for s in sources],
        "matches": matches,
    }

    if today_matches:
        print(f"\n📅 Matchs du jour ({today.isoformat()}) :")
        for m in today_matches:
            print(
                f"  • {m.get('time') or '??:??'} {m['home']} vs {m['away']} "
                f"[{m.get('stage', '')}]"
            )
    else:
        print(f"\n📅 Aucun match confirmé aujourd'hui ({today.isoformat()}).")

    print("\n🗓️ Prochains matchs :")
    shown = 0
    for m in matches:
        if m.get("date", "") < today.isoformat():
            continue
        print(
            f"[{m.get('stage', '?')}] {m['date']} {m.get('time') or '??:??'} "
            f"{m['home']} vs {m['away']} (tbd={m['tbd']})"
        )
        shown += 1
        if shown >= 15:
            remaining = sum(
                1 for x in matches if x.get("date", "") >= today.isoformat()
            ) - shown
            if remaining > 0:
                print(f"… et {remaining} autre(s)")
            break
    if shown == 0:
        print("  (aucun dans la fenêtre)")

    if dry_run:
        print(f"\n(dry-run) {len(matches)} match(s) non écrits.")
        return 0

    if odds_mod is not None:
        try:
            odds_mod.ingest_snapshots(matches, persist=True)
        except Exception as e:  # noqa: BLE001
            log.warning("Ingestion cotes ESPN ignorée : %s", e)
    for m in matches:
        m.pop("odds_snapshot", None)
    data["matches"] = matches

    FIXTURES_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _save_scraper_state(
        scan_date=today.isoformat(),
        matches_total=len(matches),
        matches_today=len(today_matches),
        window_start=start_d.isoformat(),
        window_end=end_d.isoformat(),
        sources=[s["slug"] for s in sources],
        ok=True,
    )
    log.info("fixtures.json + state/scraper_state.json mis à jour.")
    return 0


def refresh_today_scores(*, dry_run: bool = False) -> int:
    """Met à jour scores et statuts du jour, sans rescanner les deux semaines.

    Un appel par championnat, date du jour seulement. Assez court pour
    tourner à chaque tick et publier le score dès le coup de sifflet final.
    """
    from competitions import EUROPE_SLUGS

    today = _today_local()
    day = today.strftime("%Y%m%d")
    sources = [s for s in _sources() if s.get("slug") in EUROPE_SLUGS]
    found: list[dict] = []
    ok_count = 0
    for source in sources:
        batch, ok = _fetch_espn_range(
            source["url"],
            day,
            day,
            source["label"],
            source["slug"],
        )
        if ok:
            ok_count += 1
            found.extend(batch)
    if ok_count == 0:
        log.error("Rafraîchissement des scores du jour en échec — fixtures conservées.")
        return 1
    if not found:
        log.info("Aucun match européen aujourd'hui — rien à mettre à jour.")
        return 0

    if not FIXTURES_PATH.exists():
        log.warning("fixtures.json absent — lance un scan complet d'abord.")
        return 1
    data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    previous = data.get("matches") or []
    by_id = {str(m.get("id")): m for m in previous if m.get("id")}
    updated = 0
    for fresh in found:
        fid = str(fresh.get("id") or "")
        if not fid or fid not in by_id:
            continue
        old = by_id[fid]
        status = fresh.get("status") or {}
        if status:
            old["status"] = status
        if fresh.get("score_home") is not None:
            old["score_home"] = fresh["score_home"]
        if fresh.get("score_away") is not None:
            old["score_away"] = fresh["score_away"]
        updated += 1
    finished = sum(
        1
        for m in found
        if (m.get("status") or {}).get("completed")
        or str((m.get("status") or {}).get("state") or "").lower() == "post"
    )
    log.info(
        "Scores du jour : %d match(s) européen(s), %d terminé(s), %d statut(s) mis à jour.",
        len(found),
        finished,
        updated,
    )
    if dry_run:
        return 0
    data["matches"] = previous
    data["last_updated"] = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    data["matches_today"] = len(_matches_today(previous))
    FIXTURES_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description="Scraper quotidien des matchs (ESPN ligues + amicaux → fixtures.json)."
    )
    parser.add_argument(
        "--daily",
        action="store_true",
        help="Mode scan quotidien (même logique, libellé dédié).",
    )
    parser.add_argument(
        "--today",
        action="store_true",
        help="Rafraîchit seulement les scores du jour (rapide, avant publication).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Affiche sans écrire")
    parser.add_argument(
        "--if-stale",
        type=float,
        default=None,
        metavar="HOURS",
        help="Ne scrape que si fixtures.json a plus de N heures (sinon exit 0).",
    )
    args = parser.parse_args()
    try:
        if args.today:
            return refresh_today_scores(dry_run=args.dry_run)
        return update_fixtures(
            dry_run=args.dry_run, daily=args.daily, if_stale=args.if_stale
        )
    except requests.RequestException as e:
        log.error("Erreur réseau ESPN : %s", e)
        try:
            _save_scraper_state(
                scan_date=_today_local().isoformat(),
                matches_total=0,
                matches_today=0,
                window_start="",
                window_end="",
                sources=[s["slug"] for s in _sources()],
                ok=False,
            )
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
