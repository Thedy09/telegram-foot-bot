#!/usr/bin/env python3
"""Collecte des cotes 1X2 (et over/under si dispo) pour le site.

Sources retenues (légales / stables) :
  - ESPN scoreboard (`competitions[].odds`) — déjà dans le pipeline fixtures.
    Provider typique : DraftKings (cotes US, converties en décimal).
  - The Odds API (optionnel, `ODDS_API_KEY`) — bookmaker `onexbet` = 1xBet réel.

On n'appelle PAS les sites 1xBet / BetWinner :
  - pas d'API publique documentée et stable ;
  - les endpoints internes type LineFeed/Get1x2_VZip sont non officiels,
    souvent CAPTCHA / geo-block / ToS, et cassent depuis GitHub Actions.
  - The Odds API liste 1xBet (`onexbet`, région eu) mais PAS BetWinner.

Donc : jamais de comparatif 1xBet vs BetWinner inventé. Si on a 1xBet via
The Odds API, on l'affiche comme tel. Sinon cotes ESPN indicatives + CTA
affilié « voir la cote en live ».
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests

from espn_client import ESPN_HEADERS, get_thread_session, normalize_espn_url, scoreboard_url

log = logging.getLogger("foot-bot.odds")

BASE_DIR = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR.parent / ".env")
except Exception:  # pragma: no cover
    pass
CONFIG_PATH = BASE_DIR / "config.json"
FIXTURES_PATH = BASE_DIR / "fixtures.json"
STATE_PATH = BASE_DIR / "state" / "odds.json"

ODDS_API_URL = "https://api.the-odds-api.com/v4/sports/{sport}/odds"
CACHE_MINUTES_DEFAULT = 20

# ESPN slug → sport key The Odds API (ligues majeures seulement).
ODDS_API_SPORTS: dict[str, str] = {
    "eng.1": "soccer_epl",
    "esp.1": "soccer_spain_la_liga",
    "ita.1": "soccer_italy_serie_a",
    "ger.1": "soccer_germany_bundesliga",
    "fra.1": "soccer_france_ligue_one",
    "uefa.champions": "soccer_uefa_champs_league",
    "uefa.europa": "soccer_uefa_europa_league",
    "por.1": "soccer_portugal_primeira_liga",
    "ned.1": "soccer_netherlands_eredivisie",
    "bel.1": "soccer_belgium_first_div",
    "tur.1": "soccer_turkey_super_league",
    "sco.1": "soccer_spl",
    "eng.2": "soccer_efl_champ",
    "gre.1": "soccer_greece_super_league",
    "sui.1": "soccer_switzerland_superleague",
    "aut.1": "soccer_austria_bundesliga",
}

PARTNER_BOOKS = {
    "onexbet": "1xBet",
    "1xbet": "1xBet",
    "betwinner": "BetWinner",
}

_STRIP_TEAM = re.compile(
    r"\b(fc|cf|afc|sc|ac|as|ss|ud|cd|rc|rcc|fk|sk|nk|bk|if|fk|de|the)\b",
    re.I,
)


def _cfg() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _odds_cfg() -> dict:
    return _cfg().get("odds") or {}


def _tz() -> str:
    return _cfg().get("timezone", "Africa/Lome")


def _now_utc() -> datetime:
    return datetime.now(ZoneInfo("UTC"))


def american_to_decimal(american: int) -> float | None:
    """Cote américaine → décimale européenne (ex. +215 → 3.15, -130 → 1.77)."""
    if american == 0:
        return None
    if american > 0:
        return round(1 + american / 100.0, 2)
    return round(1 + 100.0 / abs(american), 2)


def to_decimal(raw: Any) -> float | None:
    """Accepte américain (+215, -130, 255) ou déjà décimal (2.15)."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, str):
        s = raw.strip().replace(",", ".")
        if not s or s in {".", "-", "+"}:
            return None
        if s[0] in "+-" and s[1:].replace(".", "", 1).isdigit():
            try:
                n = float(s)
            except ValueError:
                return None
            if abs(n) >= 100 or s[0] == "+":
                return american_to_decimal(int(round(n)))
            if n < 0:
                return american_to_decimal(int(round(n)))
        try:
            n = float(s)
        except ValueError:
            return None
        raw = n
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        n = float(raw)
        if n == 0:
            return None
        if abs(n) >= 100 and n == int(n):
            return american_to_decimal(int(n))
        if n > 1.0:
            return round(n, 2)
    return None


def _close_or_open(side: dict | None) -> dict:
    if not isinstance(side, dict):
        return {}
    close = side.get("close")
    if isinstance(close, dict) and (close.get("odds") not in (None, "")):
        return close
    open_ = side.get("open")
    return open_ if isinstance(open_, dict) else side


def _line_number(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip().lower().replace(",", ".")
    s = s.replace("o", "").replace("u", "").replace("over", "").replace("under", "")
    try:
        return float(s)
    except ValueError:
        return None


def snapshot_from_espn_competition(comp: dict) -> dict[str, Any] | None:
    """Extrait 1X2 + O/U depuis `competitions[0].odds` ESPN (ou None)."""
    raw_list = comp.get("odds") if isinstance(comp, dict) else None
    if not raw_list:
        return None
    if isinstance(raw_list, dict):
        raw_list = [raw_list]
    if not isinstance(raw_list, list):
        return None

    for item in raw_list:
        if not isinstance(item, dict):
            continue
        provider = item.get("provider") or {}
        provider_name = (
            provider.get("displayName")
            or provider.get("name")
            or "ESPN"
        )
        ml = item.get("moneyline") or {}
        home_d = to_decimal(_close_or_open(ml.get("home")).get("odds"))
        away_d = to_decimal(_close_or_open(ml.get("away")).get("odds"))
        draw_d = to_decimal(_close_or_open(ml.get("draw")).get("odds"))
        if draw_d is None:
            draw_d = to_decimal((item.get("drawOdds") or {}).get("moneyLine"))
        if home_d is None:
            home_d = to_decimal((item.get("homeTeamOdds") or {}).get("moneyLine"))
        if away_d is None:
            away_d = to_decimal((item.get("awayTeamOdds") or {}).get("moneyLine"))

        total = item.get("total") or {}
        over_side = _close_or_open(total.get("over"))
        under_side = _close_or_open(total.get("under"))
        over_d = to_decimal(over_side.get("odds"))
        under_d = to_decimal(under_side.get("odds"))
        ou_line = (
            _line_number(over_side.get("line"))
            or _line_number(under_side.get("line"))
            or _line_number(item.get("overUnder"))
        )

        if home_d is None and away_d is None and draw_d is None and over_d is None:
            continue
        return {
            "book": "espn",
            "label": f"ESPN ({provider_name})",
            "provider": str(provider_name),
            "partner": False,
            "home": home_d,
            "draw": draw_d,
            "away": away_d,
            "over_25": over_d if ou_line == 2.5 else None,
            "under_25": under_d if ou_line == 2.5 else None,
            "totals_line": ou_line,
            "over": over_d,
            "under": under_d,
        }
    return None


def _norm_name(name: str) -> str:
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower()
    s = _STRIP_TEAM.sub(" ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def names_match(a: str, b: str) -> bool:
    na, nb = _norm_name(a), _norm_name(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if na in nb or nb in na:
        return min(len(na), len(nb)) >= 5
    ta, tb = set(na.split()), set(nb.split())
    if not ta or not tb:
        return False
    return len(ta & tb) >= min(2, len(ta), len(tb)) and (ta & tb)


def load_cache() -> dict[str, Any]:
    if not STATE_PATH.exists():
        return {"updated_at": None, "sources": [], "matches": {}}
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"updated_at": None, "sources": [], "matches": {}}
    matches = data.get("matches")
    if not isinstance(matches, dict):
        matches = {}
    return {
        "updated_at": data.get("updated_at"),
        "sources": list(data.get("sources") or []),
        "notes": data.get("notes") or [],
        "matches": matches,
    }


def save_cache(payload: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def cache_age_seconds(cache: dict[str, Any] | None = None) -> float | None:
    cache = cache if cache is not None else load_cache()
    raw = cache.get("updated_at") or ""
    if not raw:
        return None
    try:
        ts = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=ZoneInfo("UTC"))
        return max(0.0, (_now_utc() - ts.astimezone(ZoneInfo("UTC"))).total_seconds())
    except Exception:
        return None


def _empty_entry(event_id: str, home: str, away: str, **extra: Any) -> dict[str, Any]:
    row = {
        "event_id": event_id,
        "home": home,
        "away": away,
        "books": [],
    }
    row.update(extra)
    return row


def _upsert_book(entry: dict[str, Any], book: dict[str, Any]) -> None:
    books = entry.setdefault("books", [])
    key = book.get("book")
    for i, existing in enumerate(books):
        if existing.get("book") == key:
            books[i] = {**existing, **book}
            return
    books.append(book)


def ingest_snapshots(matches: list[dict], *, persist: bool = True) -> dict[str, Any]:
    """Fusionne les snapshots ESPN extraits du scoreboard dans odds.json."""
    cache = load_cache()
    by_id: dict[str, Any] = dict(cache.get("matches") or {})
    n = 0
    for m in matches:
        snap = m.get("odds_snapshot")
        event_id = str(m.get("id") or m.get("event_id") or "").strip()
        if not snap or not event_id:
            continue
        entry = by_id.get(event_id) or _empty_entry(
            event_id,
            str(m.get("home") or ""),
            str(m.get("away") or ""),
            date=m.get("date"),
            source=m.get("source"),
        )
        entry["home"] = m.get("home") or entry.get("home")
        entry["away"] = m.get("away") or entry.get("away")
        entry["date"] = m.get("date") or entry.get("date")
        entry["source"] = m.get("source") or entry.get("source")
        book = dict(snap)
        book["updated_at"] = _now_utc().strftime("%Y-%m-%dT%H:%M:%SZ")
        _upsert_book(entry, book)
        by_id[event_id] = entry
        n += 1
    sources = list(dict.fromkeys(list(cache.get("sources") or []) + (["espn"] if n else [])))
    payload = {
        "updated_at": _now_utc().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": sources,
        "notes": cache.get("notes") or [],
        "matches": _prune_matches(by_id),
    }
    if persist:
        save_cache(payload)
        log.info("Cotes ESPN ingérées : %s match(s) avec snapshot.", n)
    return payload


def _prune_matches(by_id: dict[str, Any], keep_days: int = 5) -> dict[str, Any]:
    cutoff = (_now_utc().date() - timedelta(days=keep_days)).isoformat()
    kept = {}
    for eid, row in by_id.items():
        date_s = str(row.get("date") or "9999-99-99")
        if date_s >= cutoff:
            kept[eid] = row
    return kept


def _league_sources() -> list[dict]:
    sc = _cfg().get("fixtures_scraper") or {}
    out = []
    for src in sc.get("sources") or []:
        if not isinstance(src, dict):
            continue
        slug = (src.get("slug") or "").strip()
        if not slug or "friendly" in slug.lower():
            continue
        if (src.get("tier") or "").lower() == "friendly":
            continue
        url = src.get("url") or src.get("scoreboard_url") or scoreboard_url(slug)
        out.append({"slug": slug, "url": normalize_espn_url(url)})
    return out


def _fetch_espn_odds_one(
    src: dict,
    day: str,
    tz_name: str,
    *,
    timeout: int = 15,
) -> list[dict]:
    """Récupère les cotes ESPN pour une source et une journée (YYYYMMDD)."""
    session = get_thread_session()
    try:
        r = session.get(
            src["url"],
            params={"dates": day},
            timeout=timeout,
            headers=ESPN_HEADERS,
        )
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        log.warning("ESPN odds %s (%s) : %s", src["slug"], day, e)
        return []
    if not isinstance(data, dict):
        return []
    rows: list[dict] = []
    tz = ZoneInfo(tz_name)
    for ev in data.get("events") or []:
        comps = ev.get("competitions") or []
        if not comps:
            continue
        snap = snapshot_from_espn_competition(comps[0])
        if not snap:
            continue
        home = away = ""
        for c in comps[0].get("competitors") or []:
            name = (c.get("team") or {}).get("displayName") or ""
            if c.get("homeAway") == "home":
                home = name
            elif c.get("homeAway") == "away":
                away = name
        raw_date = ev.get("date") or ""
        date_local = ""
        try:
            dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            date_local = dt.astimezone(tz).strftime("%Y-%m-%d")
        except ValueError:
            pass
        rows.append(
            {
                "id": str(ev.get("id") or ""),
                "home": home,
                "away": away,
                "date": date_local,
                "source": src["slug"],
                "odds_snapshot": snap,
            }
        )
    return rows


def fetch_espn_odds(*, lookahead_days: int = 2, timeout: int = 15) -> list[dict]:
    """Requête scoreboards ligues jour par jour en parallèle → matchs + odds_snapshot.

    L'API ESPN web renvoie HTTP 400 sur les plages multi-jours (`start-end`) :
    on interroge chaque date individuellement (`?dates=YYYYMMDD`).
    """
    tz_name = _tz()
    today = datetime.now(ZoneInfo(tz_name)).date()
    days = [
        (today + timedelta(days=offset)).strftime("%Y%m%d")
        for offset in range(max(lookahead_days, 0) + 1)
    ]
    tasks = [(src, day) for src in _league_sources() for day in days]
    if not tasks:
        return []

    found: list[dict] = []
    seen_ids: set[str] = set()
    workers = min(8, len(tasks))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for batch in pool.map(
            lambda item: _fetch_espn_odds_one(item[0], item[1], tz_name, timeout=timeout),
            tasks,
        ):
            for row in batch:
                eid = row.get("id") or ""
                if eid and eid in seen_ids:
                    continue
                if eid:
                    seen_ids.add(eid)
                found.append(row)
    return found


def _odds_api_key() -> str:
    return (os.environ.get("ODDS_API_KEY") or _odds_cfg().get("api_key") or "").strip()


def fetch_odds_api(*, timeout: int = 20) -> list[dict]:
    """1X2 1xBet (onexbet) via The Odds API. Liste vide si pas de clé / erreur."""
    key = _odds_api_key()
    if not key:
        return []
    sports = list(dict.fromkeys(ODDS_API_SPORTS.values()))
    out: list[dict] = []
    for sport in sports:
        url = ODDS_API_URL.format(sport=sport)
        try:
            r = requests.get(
                url,
                params={
                    "apiKey": key,
                    "regions": "eu",
                    "markets": "h2h",
                    "oddsFormat": "decimal",
                    "bookmakers": "onexbet",
                },
                timeout=timeout,
                headers={"User-Agent": "BetandWin/1.0 (odds cache; +https://betandwin.onrender.com)"},
            )
            if r.status_code == 401:
                log.warning("The Odds API : clé invalide.")
                return []
            if r.status_code == 429:
                log.warning("The Odds API : quota atteint.")
                return out
            r.raise_for_status()
            payload = r.json()
        except requests.RequestException as e:
            log.warning("The Odds API %s : %s", sport, e)
            continue
        remaining = r.headers.get("x-requests-remaining")
        if remaining is not None:
            log.info("The Odds API %s — crédits restants : %s", sport, remaining)
        if not isinstance(payload, list):
            continue
        for ev in payload:
            if not isinstance(ev, dict):
                continue
            books = []
            for bk in ev.get("bookmakers") or []:
                bkey = (bk.get("key") or "").lower()
                label = PARTNER_BOOKS.get(bkey) or bk.get("title") or bkey
                home_p = draw_p = away_p = None
                home_name = ev.get("home_team") or ""
                away_name = ev.get("away_team") or ""
                for market in bk.get("markets") or []:
                    if market.get("key") != "h2h":
                        continue
                    for oc in market.get("outcomes") or []:
                        name = oc.get("name") or ""
                        price = to_decimal(oc.get("price"))
                        lname = name.lower()
                        if lname in {"draw", "tie", "n", "x"}:
                            draw_p = price
                        elif names_match(name, home_name):
                            home_p = price
                        elif names_match(name, away_name):
                            away_p = price
                if home_p is None and draw_p is None and away_p is None:
                    continue
                books.append(
                    {
                        "book": bkey,
                        "label": label,
                        "partner": bkey in PARTNER_BOOKS,
                        "home": home_p,
                        "draw": draw_p,
                        "away": away_p,
                        "updated_at": bk.get("last_update")
                        or _now_utc().strftime("%Y-%m-%dT%H:%M:%SZ"),
                    }
                )
            if not books:
                continue
            out.append(
                {
                    "home": ev.get("home_team") or "",
                    "away": ev.get("away_team") or "",
                    "commence_time": ev.get("commence_time") or "",
                    "sport": sport,
                    "books": books,
                }
            )
        time.sleep(0.2)
    return out


def _load_fixtures() -> list[dict]:
    if not FIXTURES_PATH.exists():
        return []
    try:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        items = data.get("matches") or []
        return items if isinstance(items, list) else []
    except Exception:
        return []


def _match_api_event(fixtures: list[dict], home: str, away: str, commence: str) -> dict | None:
    date_s = ""
    if commence:
        try:
            dt = datetime.fromisoformat(commence.replace("Z", "+00:00"))
            date_s = dt.astimezone(ZoneInfo(_tz())).strftime("%Y-%m-%d")
        except ValueError:
            pass
    candidates = []
    for m in fixtures:
        if date_s and m.get("date") and m.get("date") != date_s:
            continue
        if names_match(m.get("home") or "", home) and names_match(m.get("away") or "", away):
            candidates.append(m)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1 and date_s:
        same = [c for c in candidates if c.get("date") == date_s]
        return same[0] if same else candidates[0]
    return candidates[0] if candidates else None


def merge_odds_api(cache: dict[str, Any], api_events: list[dict]) -> dict[str, Any]:
    fixtures = _load_fixtures()
    by_id: dict[str, Any] = dict(cache.get("matches") or {})
    attached = 0
    for ev in api_events:
        fx = _match_api_event(fixtures, ev.get("home") or "", ev.get("away") or "", ev.get("commence_time") or "")
        if not fx or not fx.get("id"):
            continue
        eid = str(fx["id"])
        entry = by_id.get(eid) or _empty_entry(
            eid,
            str(fx.get("home") or ev.get("home") or ""),
            str(fx.get("away") or ev.get("away") or ""),
            date=fx.get("date"),
            source=fx.get("source"),
        )
        for book in ev.get("books") or []:
            _upsert_book(entry, book)
        by_id[eid] = entry
        attached += 1
    sources = list(cache.get("sources") or [])
    if attached and "odds_api" not in sources:
        sources.append("odds_api")
    log.info("The Odds API : %s événement(s) rattaché(s) aux fixtures.", attached)
    cache["matches"] = by_id
    cache["sources"] = sources
    return cache


def refresh_odds(*, force: bool = False, persist: bool = True) -> dict[str, Any]:
    """Rafraîchit le cache disque (TTL 15–30 min). Ne lève pas sur erreur réseau."""
    cfg = _odds_cfg()
    if not cfg.get("enabled", True):
        return load_cache()
    ttl_min = int(cfg.get("cache_minutes", CACHE_MINUTES_DEFAULT))
    cache = load_cache()
    age = cache_age_seconds(cache)
    if not force and age is not None and age < ttl_min * 60:
        log.info("Cache cotes encore frais (%.0fs) — skip.", age)
        return cache

    lookahead = int(cfg.get("lookahead_days", 2))
    espn_rows: list[dict] = []
    if cfg.get("espn", True):
        espn_rows = fetch_espn_odds(lookahead_days=lookahead)
        cache = ingest_snapshots(espn_rows, persist=False)

    notes = [
        "Cotes ESPN = provider du scoreboard (souvent DraftKings), indicatives.",
        "1xBet réel seulement si The Odds API (onexbet) est configuré.",
        "BetWinner : pas d’API publique stable — CTA « cote en live » uniquement.",
    ]
    cache["notes"] = notes
    cache["updated_at"] = _now_utc().strftime("%Y-%m-%dT%H:%M:%SZ")
    if not cache.get("sources"):
        cache["sources"] = ["espn"] if espn_rows else []

    api_attached = 0
    if cfg.get("odds_api", True):
        try:
            api_events = fetch_odds_api()
            if api_events:
                before = len(cache.get("matches") or {})
                cache = merge_odds_api(cache, api_events)
                api_attached = max(0, len(cache.get("matches") or {}) - before + 1)
        except Exception as e:  # noqa: BLE001
            log.warning("The Odds API ignorée : %s", e)

    if not espn_rows and not api_attached:
        prev = load_cache()
        if prev.get("matches"):
            log.warning("Collecte cotes vide — cache précédent conservé.")
            # Met à jour updated_at pour respecter le TTL au lieu de relancer
            # 144 requêtes ESPN à chaque tick de 5 min.
            prev["updated_at"] = _now_utc().strftime("%Y-%m-%dT%H:%M:%SZ")
            if persist:
                save_cache(prev)
            return prev

    cache["matches"] = _prune_matches(cache.get("matches") or {})
    if persist:
        save_cache(cache)
        log.info(
            "odds.json : %s match(s), sources=%s",
            len(cache.get("matches") or {}),
            cache.get("sources"),
        )
    return cache


def get_books_for_event(event_id: str) -> list[dict[str, Any]]:
    cache = load_cache()
    row = (cache.get("matches") or {}).get(str(event_id)) or {}
    books = row.get("books") or []
    return [b for b in books if isinstance(b, dict)]


def partner_compare_available(books: list[dict]) -> bool:
    keys = {str(b.get("book") or "").lower() for b in books}
    has_1x = bool(keys & {"onexbet", "1xbet"})
    has_bw = "betwinner" in keys
    return has_1x and has_bw


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Collecte cotes ESPN (+ Odds API optionnelle).")
    parser.add_argument("--refresh", action="store_true", help="Force le rafraîchissement du cache.")
    parser.add_argument("--dry-run", action="store_true", help="Collecte sans écrire odds.json.")
    args = parser.parse_args()
    cache = refresh_odds(force=True, persist=not args.dry_run)
    n = len(cache.get("matches") or {})
    print(f"{n} match(s) avec cotes · sources={cache.get('sources')}")
    shown = 0
    for eid, row in (cache.get("matches") or {}).items():
        books = row.get("books") or []
        if not books:
            continue
        b0 = books[0]
        print(
            f"  {row.get('home')} vs {row.get('away')} "
            f"[{b0.get('label')}] 1 {b0.get('home')}  X {b0.get('draw')}  2 {b0.get('away')}"
        )
        shown += 1
        if shown >= 12:
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
