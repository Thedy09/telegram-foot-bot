#!/usr/bin/env python3
"""
Moteur de pronostics :
  1) Veille matchs (fixtures.json multi-compétitions)
  2) Crée un prono + affiche chic → Telegram
  3) Vérifie le résultat ESPN + stats boxscore (tirs, corners, fautes…)
  4) Partage stats clubs + totaux sur Telegram ET Facebook (chaque match)
"""

from __future__ import annotations

import json
import logging
import random
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import requests

from espn_client import ESPN_HEADERS, summary_url

try:
    import affiche as affiche_mod
except Exception:  # pragma: no cover
    affiche_mod = None

try:
    import links as affiliate_links
except Exception:  # pragma: no cover
    affiliate_links = None

log = logging.getLogger("foot-bot.predictions")

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
FIXTURES_PATH = BASE_DIR / "fixtures.json"
TIPS_PATH = BASE_DIR / "state" / "tips.json"

# Stats boxscore ESPN → clés FR (touches = throw-ins, souvent absent chez ESPN)
STAT_ROWS: list[tuple[str, str, str, str]] = [
    # espn_name, key, label_fr, mode: sum | avg | none
    ("totalShots", "shots", "Tirs", "sum"),
    ("shotsOnTarget", "shots_on_target", "Tirs cadrés", "sum"),
    ("wonCorners", "corners", "Corners", "sum"),
    ("foulsCommitted", "fouls", "Fautes", "sum"),
    ("throwIns", "throw_ins", "Touches", "sum"),
    ("yellowCards", "yellow_cards", "Cartons jaunes", "sum"),
    ("redCards", "red_cards", "Cartons rouges", "sum"),
    ("offsides", "offsides", "Hors-jeu", "sum"),
    ("saves", "saves", "Arrêts", "sum"),
    ("possessionPct", "possession", "Possession %", "none"),
]


def _cfg() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _pred_cfg() -> dict:
    return _cfg().get("predictions", {})


def _tz() -> str:
    return _cfg().get("timezone", "Africa/Lome")


def _now() -> datetime:
    return datetime.now(ZoneInfo(_tz())).replace(tzinfo=None)


def _load_tips() -> list[dict]:
    if not TIPS_PATH.exists():
        return []
    try:
        data = json.loads(TIPS_PATH.read_text(encoding="utf-8"))
        return data.get("tips", [])
    except Exception:
        return []


def _save_tips(tips: list[dict]) -> None:
    TIPS_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tips": tips,
    }
    TIPS_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _load_fixtures() -> list[dict]:
    try:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        return data.get("matches", [])
    except Exception:
        return []


def _match_dt(m: dict) -> datetime | None:
    if not m.get("date") or not m.get("time"):
        return None
    try:
        return datetime.strptime(f"{m['date']} {m['time']}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _tip_id(m: dict, market: str) -> str:
    raw = f"{m.get('id') or ''}|{m.get('date')}|{m.get('home')}|{m.get('away')}|{market}"
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw).strip("-")[:80]
    return safe or f"tip-{int(datetime.utcnow().timestamp())}"


def _already_tipped(tips: list[dict], match: dict) -> bool:
    mid = match.get("id") or ""
    key = (match.get("date"), match.get("home"), match.get("away"))
    for t in tips:
        if mid and t.get("event_id") == mid:
            return True
        if (t.get("date"), t.get("home"), t.get("away")) == key:
            return True
    return False


def _pick_market(match: dict, rng: random.Random) -> dict:
    """Choisit un marché simple et vérifiable sur le score final."""
    home = match["home"]
    stage = (match.get("stage") or "").lower()
    # Amicaux / attaque → over ; ligues → 1X2 / BTTS
    if "amical" in stage or "friendly" in stage:
        pool = [
            {
                "market": "over_25",
                "selection": "over_25",
                "selection_label": "Plus de 2.5 buts",
                "confidence": "moyenne",
            },
            {
                "market": "btts",
                "selection": "btts_yes",
                "selection_label": "Les deux équipes marquent",
                "confidence": "moyenne",
            },
            {
                "market": "1x2",
                "selection": "home",
                "selection_label": f"Victoire {home}",
                "confidence": "prudente",
            },
        ]
    else:
        pool = [
            {
                "market": "1x2",
                "selection": "home",
                "selection_label": f"Victoire {home}",
                "confidence": "moyenne",
            },
            {
                "market": "1x2",
                "selection": "draw",
                "selection_label": "Match nul",
                "confidence": "prudente",
            },
            {
                "market": "over_25",
                "selection": "over_25",
                "selection_label": "Plus de 2.5 buts",
                "confidence": "moyenne",
            },
            {
                "market": "btts",
                "selection": "btts_yes",
                "selection_label": "Les deux équipes marquent",
                "confidence": "moyenne",
            },
            {
                "market": "double_chance",
                "selection": "home_or_draw",
                "selection_label": f"Double chance 1X ({home} ou nul)",
                "confidence": "bonne",
            },
        ]
    return rng.choice(pool)


_JOURS_FR = (
    "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche",
)


def _when_label(match: dict) -> str:
    """Libellé horaire. « Aujourd'hui » seulement le jour J — jamais « Demain »
    (figé trop tôt dans tips.json et répété partout dans les posts)."""
    dt = _match_dt(match)
    if not dt:
        return match.get("date", "")
    now = _now()
    delta = (dt.date() - now.date()).days
    if delta == 0:
        day = "Aujourd'hui"
    else:
        day = f"{_JOURS_FR[dt.weekday()]} {dt.strftime('%d/%m')}"
    return f"{day} · {dt.strftime('%H:%M')} (heure Lomé)"


def _format_stats_block(tip: dict) -> list[str]:
    """Bloc texte stats clubs + totaux pour légendes TG/FB."""
    ms = tip.get("match_stats") or {}
    rows = ms.get("rows") or []
    if not rows:
        return []
    home = tip.get("home", "Domicile")
    away = tip.get("away", "Extérieur")
    lines = [
        "📈 Statistiques du match",
        f"{home}  |  Total  |  {away}",
    ]
    for row in rows:
        h, a, t = row.get("home"), row.get("away"), row.get("total")
        if h is None and a is None:
            continue
        hv = "—" if h is None else h
        av = "—" if a is None else a
        tv = "—" if t is None else t
        label = row.get("label", row.get("key", ""))
        lines.append(f"{hv}  {label}  {av}  (Σ {tv})")
    return lines


def _build_caption(tip: dict, *, for_facebook: bool = False) -> str:
    tokens = (
        affiliate_links.format_tokens(
            source="facebook" if for_facebook else "telegram",
            campaign=tip.get("id", "prono"),
        )
        if affiliate_links is not None
        else {
            "registration_link": _cfg().get("registration_link", ""),
            "registration_link_secondary": _cfg().get("registration_link", ""),
            "promo_code": _cfg().get("promo_code", ""),
            "telegram_channel_url": _cfg().get("telegram_channel_url", ""),
        }
    )
    footer = _cfg().get("responsible_gambling_footer", "⚠️ 18+")
    if tip.get("result") == "won":
        status_line = "✅ PRONO VALIDÉ — stats du match"
    elif tip.get("match_stats") or tip.get("score_label"):
        # Chaque match (gagné ou non) : informer les followers
        status_line = "📊 Résultat & statistiques du match"
    else:
        status_line = "🎯 Prono du jour"
    # Toujours recalculer (évite un « Demain » figé la veille).
    when = _when_label(tip)
    tip["when_label"] = when
    lines = [
        status_line,
        "",
        f"🏆 {tip.get('competition', '')}",
        f"⚽️ {tip['home']} vs {tip['away']}",
        f"🗓️ {when}",
        "",
        f"📌 Sélection : *{tip.get('selection_label', '')}*",
        f"🔥 Confiance : {tip.get('confidence', '')}",
        "",
    ]
    if tip.get("score_label"):
        lines += [f"📊 Score final : {tip['score_label']}", ""]
    stats_lines = _format_stats_block(tip)
    if stats_lines:
        lines += stats_lines + [""]
    if for_facebook:
        tg = tokens.get("telegram_channel_url", "")
        if tg:
            lines += [f"📲 Pronos gratuits : {tg}", ""]
    c1 = tokens.get("cta_line_1") or f"👉 1xBet : {tokens.get('link_1xbet', tokens.get('registration_link', ''))}"
    c2 = tokens.get("cta_line_2") or f"👉 BetWinner : {tokens.get('link_betwinner', tokens.get('registration_link_secondary', ''))}"
    code = tip.get("promo_code") or tokens.get("promo_code") or ""
    lines += [c1, c2]
    if code:
        lines += ["", f"🎟 Code promo BetWinner : *{code}*"]
    lines += ["", footer]
    return "\n".join(lines)


def candidates_for_tips(matches: list[dict], tips: list[dict]) -> list[dict]:
    """Matchs confirmés dans la fenêtre pré-match, pas encore tippés.

    Priorité forte au jour J : s'il reste des matchs aujourd'hui, on ignore
    ceux de demain (sinon tous les posts disent « demain »).
    """
    pc = _pred_cfg()
    min_h = float(pc.get("min_hours_before_kickoff", 1))
    max_h = float(pc.get("max_hours_before_kickoff", 36))
    now = _now()
    today = now.date()
    out = []
    for m in matches:
        if m.get("tbd"):
            continue
        if (m.get("status") or {}).get("completed"):
            continue
        dt = _match_dt(m)
        if not dt:
            continue
        hours = (dt - now).total_seconds() / 3600
        if hours < min_h or hours > max_h:
            continue
        if _already_tipped(tips, m):
            continue
        out.append(m)

    same_day = [m for m in out if (_match_dt(m) or now).date() == today]
    if same_day:
        out = same_day

    # Priorité : jour J (déjà filtré) → premium → bientôt
    premium = {"uefa.champions", "eng.1", "esp.1", "ita.1", "fra.1", "ger.1", "caf.champions"}

    def sort_key(m: dict):
        dt = _match_dt(m) or now
        src = m.get("source", "")
        return (0 if src in premium else 1, dt)

    out.sort(key=sort_key)
    return out


def create_tip(match: dict) -> dict:
    seed = f"{match.get('id')}|{match.get('date')}|{match.get('home')}"
    rng = random.Random(int(hashlib_sha(seed), 16) % (2**32))
    market = _pick_market(match, rng)
    partners = _cfg().get("partners") or {}
    tip = {
        "id": _tip_id(match, market["market"]),
        "event_id": match.get("id") or "",
        "source": match.get("source") or "",
        "competition": match.get("stage") or "Football",
        "date": match.get("date"),
        "time": match.get("time"),
        "home": match["home"],
        "away": match["away"],
        "home_team_id": match.get("home_team_id") or "",
        "away_team_id": match.get("away_team_id") or "",
        "home_logo": match.get("home_logo") or "",
        "away_logo": match.get("away_logo") or "",
        "when_label": _when_label(match),
        "market": market["market"],
        "selection": market["selection"],
        "selection_label": market["selection_label"],
        "confidence": market["confidence"],
        "brand": _cfg().get("brand_name") or "BetandWin",
        "partners": ["1xBet", "BetWinner"],
        "promo_code": (
            (partners.get("betwinner") or {}).get("promo_code")
            or _cfg().get("promo_code")
            or ""
        ),
        "footer_short": "18+ · Jouer responsable",
        "status": "pending",  # pending | posted_tg | won | lost | void
        "result": None,
        "score_home": None,
        "score_away": None,
        "score_label": None,
        "affiche_path": None,
        "affiche_win_path": None,
        "telegram_posted_at": None,
        "facebook_posted_at": None,
        "created_at": _now().strftime("%Y-%m-%d %H:%M"),
    }
    return tip


def hashlib_sha(s: str) -> str:
    import hashlib

    return hashlib.sha256(s.encode()).hexdigest()


def render_affiche(tip: dict, *, won: bool = False) -> Path | None:
    if affiche_mod is None:
        log.warning("Module affiche indisponible (Pillow ?).")
        return None
    path = affiche_mod.render_tip_affiche(tip, won=won)
    return path


def evaluate_tip(tip: dict, score_home: int, score_away: int) -> str:
    """Retourne won | lost | void."""
    total = score_home + score_away
    sel = tip.get("selection")
    market = tip.get("market")
    if market == "1x2" or sel in {"home", "draw", "away"}:
        if sel == "home":
            return "won" if score_home > score_away else "lost"
        if sel == "away":
            return "won" if score_away > score_home else "lost"
        if sel == "draw":
            return "won" if score_home == score_away else "lost"
    if market == "double_chance" or sel == "home_or_draw":
        return "won" if score_home >= score_away else "lost"
    if market == "over_25" or sel == "over_25":
        return "won" if total > 2.5 else "lost"
    if market == "under_25" or sel == "under_25":
        return "won" if total < 2.5 else "lost"
    if market == "btts" or sel == "btts_yes":
        return "won" if score_home > 0 and score_away > 0 else "lost"
    return "void"


def _stat_number(raw: Any) -> int | float | None:
    if raw is None or raw == "":
        return None
    try:
        if isinstance(raw, str) and "." in raw:
            return round(float(raw), 1)
        return int(float(raw))
    except (TypeError, ValueError):
        return None


def _team_stats_map(statistics: list[dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for s in statistics or []:
        name = s.get("name")
        if not name:
            continue
        out[name] = _stat_number(s.get("displayValue") if s.get("displayValue") not in (None, "") else s.get("value"))
    return out


def parse_match_stats(summary: dict) -> dict[str, Any] | None:
    """Extrait stats home/away + totaux depuis un summary ESPN."""
    teams = (summary.get("boxscore") or {}).get("teams") or []
    if len(teams) < 2:
        return None
    by_side: dict[str, dict[str, Any]] = {}
    for t in teams:
        side = t.get("homeAway")
        if side not in {"home", "away"}:
            continue
        by_side[side] = _team_stats_map(t.get("statistics") or [])
    if "home" not in by_side or "away" not in by_side:
        return None

    home: dict[str, Any] = {}
    away: dict[str, Any] = {}
    totals: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    for espn_name, key, label, mode in STAT_ROWS:
        hv = by_side["home"].get(espn_name)
        av = by_side["away"].get(espn_name)
        # Ignore les lignes totalement absentes (ex. touches / throwIns)
        if hv is None and av is None:
            continue
        home[key] = hv
        away[key] = av
        total = None
        if mode == "sum" and hv is not None and av is not None:
            total = hv + av
            # garder int si les deux sont int
            if isinstance(hv, int) and isinstance(av, int):
                total = int(total)
        totals[key] = total
        rows.append(
            {
                "key": key,
                "label": label,
                "home": hv,
                "away": av,
                "total": total,
            }
        )
    if not rows:
        return None
    return {"home": home, "away": away, "totals": totals, "rows": rows}


def _score_from_fixtures(tip: dict) -> tuple[int, int] | None:
    for m in _load_fixtures():
        same_id = tip.get("event_id") and m.get("id") == tip.get("event_id")
        same_teams = (
            m.get("date") == tip.get("date")
            and m.get("home") == tip.get("home")
            and m.get("away") == tip.get("away")
        )
        if not (same_id or same_teams):
            continue
        st = m.get("status") or {}
        if st.get("completed") and m.get("score_home") is not None and m.get("score_away") is not None:
            return int(m["score_home"]), int(m["score_away"])
    return None


def _fetch_espn_summary(tip: dict) -> dict[str, Any] | None:
    """Score final + stats boxscore via ESPN summary (fixtures en repli score)."""
    event_id = tip.get("event_id")
    slug = tip.get("source")
    data = None
    if event_id and slug:
        url = summary_url(slug)
        try:
            r = requests.get(
                url,
                params={"event": event_id},
                timeout=25,
                headers=ESPN_HEADERS,
            )
            r.raise_for_status()
            data = r.json()
        except requests.RequestException as e:
            log.warning("ESPN summary échoué pour %s : %s", event_id, e)

    score_home = score_away = None
    stats = None
    if data:
        header = data.get("header") or {}
        competitions = header.get("competitions") or []
        if competitions:
            comp = competitions[0]
            status = (comp.get("status") or {}).get("type") or {}
            if status.get("completed"):
                for c in comp.get("competitors", []):
                    try:
                        sc = int(c.get("score"))
                    except (TypeError, ValueError):
                        sc = None
                    if c.get("homeAway") == "home":
                        score_home = sc
                    else:
                        score_away = sc
                stats = parse_match_stats(data)

    if score_home is None or score_away is None:
        fx = _score_from_fixtures(tip)
        if fx is None:
            return None
        score_home, score_away = fx

    return {
        "score_home": int(score_home),
        "score_away": int(score_away),
        "stats": stats,
    }


def _fetch_espn_result(tip: dict) -> tuple[int, int] | None:
    """Compat : score final uniquement."""
    summary = _fetch_espn_summary(tip)
    if not summary:
        return None
    return int(summary["score_home"]), int(summary["score_away"])


def render_stats_affiche(tip: dict) -> Path | None:
    if affiche_mod is None or not hasattr(affiche_mod, "render_stats_affiche"):
        return None
    return affiche_mod.render_stats_affiche(tip)


def publish_new_tips(
    *,
    post_photo: Callable[[Path, str], bool],
    post_text: Callable[[str], bool] | None = None,
) -> list[dict]:
    """Crée et publie sur Telegram les nouveaux pronos (avec affiche)."""
    pc = _pred_cfg()
    if not pc.get("enabled", True):
        return []

    tips = _load_tips()
    matches = _load_fixtures()
    cands = candidates_for_tips(matches, tips)
    max_day = int(pc.get("max_tips_per_day", 5))
    min_day = int(pc.get("min_tips_per_day", 2))
    busy_min = int(pc.get("busy_day_min_candidates", 8))
    # Jours chargés → viser 5 ; sinon 3–4 selon le volume de matchs éligibles
    n_cands = len(cands)
    if n_cands >= busy_min:
        target = max_day
    elif n_cands >= 5:
        target = min(max_day, 4)
    else:
        target = min(max_day, max(min_day, n_cands))
    today = _now().strftime("%Y-%m-%d")
    already_today = sum(1 for t in tips if (t.get("telegram_posted_at") or "").startswith(today))
    budget = max(0, target - already_today)
    if budget <= 0:
        log.info("Quota quotidien de pronos atteint (cible %s / max %s).", target, max_day)
        return []
    log.info(
        "Pronos : %s candidats, cible %s, déjà %s, budget %s",
        n_cands, target, already_today, budget,
    )

    published = []
    for match in cands[:budget]:
        tip = create_tip(match)
        tip["when_label"] = _when_label(tip)
        path = render_affiche(tip, won=False)
        caption = _build_caption(tip, for_facebook=False)
        # Telegram caption max 1024
        caption_tg = caption.replace("*", "")
        ok = False
        if path is not None:
            tip["affiche_path"] = str(path)
            ok = post_photo(path, caption_tg[:1024])
        elif post_text is not None:
            ok = post_text(caption)
        if not ok:
            log.error("Échec publication Telegram pour %s", tip["id"])
            continue
        tip["status"] = "posted_tg"
        tip["telegram_posted_at"] = _now().strftime("%Y-%m-%d %H:%M")
        tips.append(tip)
        published.append(tip)
        log.info(
            "Prono TG publié : %s vs %s → %s",
            tip["home"], tip["away"], tip["selection_label"],
        )

    if published:
        _save_tips(tips)
    return published


def validate_and_promote(
    *,
    post_facebook: Callable[[str, Path | None], None],
    post_photo: Callable[[Path, str], bool] | None = None,
) -> list[dict]:
    """Vérifie les pronos ; partage score + stats sur TG et Facebook (chaque match)."""
    pc = _pred_cfg()
    if not pc.get("enabled", True):
        return []
    share_stats_tg = pc.get("share_stats_telegram", True)
    # Par défaut : stats de CHAQUE match sur Facebook (followers informés)
    share_stats_fb = pc.get("share_stats_facebook", True)
    tips = _load_tips()
    changed = False
    promoted = []

    for tip in tips:
        if tip.get("status") not in {"posted_tg", "pending"}:
            continue
        if tip.get("facebook_posted_at") and tip.get("telegram_stats_posted_at"):
            continue
        # Attendre la fin du match (+15 min de marge)
        dt = None
        if tip.get("date") and tip.get("time"):
            try:
                dt = datetime.strptime(f"{tip['date']} {tip['time']}", "%Y-%m-%d %H:%M")
            except ValueError:
                dt = None
        if dt and _now() < dt + timedelta(minutes=105):
            continue  # match probablement pas fini

        summary = _fetch_espn_summary(tip)
        if summary is None:
            continue
        sh, sa = int(summary["score_home"]), int(summary["score_away"])
        result = evaluate_tip(tip, sh, sa)
        tip["score_home"] = sh
        tip["score_away"] = sa
        tip["score_label"] = f"{tip['home']} {sh}-{sa} {tip['away']}"
        tip["result"] = result
        tip["status"] = result
        tip["validated_at"] = _now().strftime("%Y-%m-%d %H:%M")
        if summary.get("stats"):
            tip["match_stats"] = summary["stats"]
        changed = True
        log.info("Prono %s → %s (%s)", tip["id"], result, tip["score_label"])

        stats_path = None
        if tip.get("match_stats"):
            try:
                stats_path = render_stats_affiche(tip)
                if stats_path:
                    tip["affiche_stats_path"] = str(stats_path)
            except Exception as e:  # noqa: BLE001
                log.warning("Affiche stats non générée : %s", e)

        # Affiche win en complément (badge PRONO VALIDÉ) — utile si pas de stats
        win_path = None
        if result == "won":
            try:
                win_path = render_affiche(tip, won=True)
                if win_path:
                    tip["affiche_win_path"] = str(win_path)
            except Exception as e:  # noqa: BLE001
                log.warning("Affiche win non générée : %s", e)

        # Telegram : stats dès que le match est bouclé
        if (
            share_stats_tg
            and stats_path
            and post_photo is not None
            and not tip.get("telegram_stats_posted_at")
        ):
            caption_tg = _build_caption(tip, for_facebook=False).replace("*", "")
            try:
                if post_photo(stats_path, caption_tg[:1024]):
                    tip["telegram_stats_posted_at"] = _now().strftime("%Y-%m-%d %H:%M")
                    log.info("Stats TG publiées : %s", tip["id"])
            except Exception as e:  # noqa: BLE001
                log.warning("Publication stats TG échouée pour %s : %s", tip["id"], e)

        # Facebook : stats de CHAQUE match (won ou lost) pour informer les followers
        if share_stats_fb and not tip.get("facebook_posted_at"):
            fb_image = stats_path or win_path
            caption = _build_caption(tip, for_facebook=True).replace("*", "")
            try:
                post_facebook(caption, fb_image)
                tip["facebook_posted_at"] = _now().strftime("%Y-%m-%d %H:%M")
                promoted.append(tip)
                log.info(
                    "Stats Facebook publiées (%s) : %s",
                    result,
                    tip["id"],
                )
            except Exception as e:  # noqa: BLE001
                log.warning("Facebook échoué pour %s : %s", tip["id"], e)

        # Clip TikTok local (upload manuel) quand un prono est gagné
        if result == "won" and pc.get("tiktok_on_win", True):
            try:
                import tiktok_video as tv

                tip["tiktok_path"] = str(tv.render_tip_tiktok(tip, won=True))
                log.info("Clip TikTok généré : %s", tip["tiktok_path"])
            except Exception as e:  # noqa: BLE001
                log.warning("Clip TikTok non généré : %s", e)

    if changed:
        _save_tips(tips)
    return promoted


def run_prediction_cycle(
    *,
    post_photo: Callable[[Path, str], bool],
    post_text: Callable[[str], bool] | None,
    post_facebook: Callable[[str, Path | None], None],
) -> dict[str, Any]:
    """Cycle complet veille→prono TG→validation→FB (+ stats)."""
    new_tips = publish_new_tips(post_photo=post_photo, post_text=post_text)
    wins = validate_and_promote(post_facebook=post_facebook, post_photo=post_photo)
    return {
        "new_tips": len(new_tips),
        "validated_to_facebook": len(wins),
        "tips": [t["id"] for t in new_tips],
        "wins": [t["id"] for t in wins],
    }
