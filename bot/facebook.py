#!/usr/bin/env python3
"""
Publication automatique sur une PAGE Facebook via l'API Graph.

Objectif : poster du contenu foot/hype avec liens d'inscription + CTA Telegram
pour ramener les gens vers le canal et convertir de nouveaux joueurs.

Pré-requis :
  - une PAGE Facebook (pas un profil perso) que tu administres ;
  - un token de page (Page Access Token) longue durée ;
  - le token est lu depuis la variable d'environnement FB_PAGE_TOKEN.

Comment obtenir le token :
  1. Crée une app sur https://developers.facebook.com/
  2. Ajoute le produit « Facebook Login » et l'autorisation pages_manage_posts.
  3. Dans l'outil Graph API Explorer, génère un token de TA page, puis échange-le
     contre un token longue durée (60 jours / permanent selon la config).
"""

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import requests

log = logging.getLogger("foot-bot.facebook")

GRAPH = "https://graph.facebook.com/v21.0"

# Compteur du process en cours. Remis à zéro à chaque tick (process neuf en CI).
_posts_this_run = 0
# Cache en mémoire (page_id, raw_token) → page_access_token pour éviter
# un appel GET /me redondant avant chaque photo lors d'une vague de résultats.
_page_token_cache: dict[tuple[str, str], str] = {}


def clear_token_cache() -> None:
    """Vide le cache mémoire du token de page (utile pour les tests)."""
    _page_token_cache.clear()


class FacebookDeferred(Exception):
    """Publication reportée : l'écart minimum ou le budget du passage est atteint."""


def reset_run_pace() -> None:
    """Remet le compteur du passage à zéro (tests, ou nouveau cycle long)."""
    global _posts_this_run
    _posts_this_run = 0


def posts_this_run() -> int:
    return _posts_this_run


def _format_wait(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    if minutes and secs:
        return f"{minutes} min {secs} s"
    if minutes:
        return f"{minutes} min"
    return f"{secs} s"


def _parse_stamp(raw: str) -> datetime | None:
    text = (raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def load_last_posted(state_path: Path) -> datetime | None:
    if not state_path.is_file():
        return None
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return _parse_stamp(str(data.get("last_posted_at") or ""))


def seconds_until_next(
    last: datetime | None,
    now: datetime,
    min_minutes: float,
) -> float:
    """Secondes à attendre avant le prochain post. 0 si l'écart est déjà respecté."""
    if last is None or min_minutes <= 0:
        return 0.0
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    elapsed = (now.astimezone(timezone.utc) - last.astimezone(timezone.utc)).total_seconds()
    return max(0.0, float(min_minutes) * 60.0 - elapsed)


def acquire_slot(
    state_path: Path,
    *,
    min_minutes: float,
    max_posts_per_run: int,
    now: datetime | None = None,
    sleep: Callable[[float], None] = time.sleep,
    ignore_run_budget: bool = False,
    immediate: bool = False,
) -> None:
    """Attend l'écart minimum avant un post Facebook.

    ``immediate`` (résultat de match) ne dort pas et n'est pas limité par le
    budget du passage : le score part dès que le match est terminé.
    Sinon, lève FacebookDeferred sans dormir quand ce passage a déjà publié
    ``max_posts_per_run`` posts : le suivant partira au tick d'après, et le job
    peut se terminer pour enregistrer l'état.
    """
    if immediate:
        return
    if (
        not ignore_run_budget
        and max_posts_per_run > 0
        and _posts_this_run >= max_posts_per_run
    ):
        raise FacebookDeferred(
            f"{_posts_this_run} post(s) déjà envoyés sur ce passage "
            f"(max {max_posts_per_run}) — la suite part au prochain tick"
        )

    current = now or datetime.now(timezone.utc)
    wait = seconds_until_next(load_last_posted(state_path), current, min_minutes)
    if wait <= 0:
        return
    log.info("Pause Facebook de %s avant le prochain post.", _format_wait(wait))
    sleep(wait)


def remember_post(state_path: Path, *, now: datetime | None = None) -> None:
    """Mémorise l'heure du post réussi pour le prochain écart."""
    global _posts_this_run
    _posts_this_run += 1
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    stamp = current.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"last_posted_at": stamp}
    state_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def graph_error_text(response: requests.Response | None) -> str:
    """Message Graph sans URL ni token (code, sous-code, texte)."""
    if response is None:
        return ""
    err: dict = {}
    try:
        payload = response.json()
        if isinstance(payload, dict):
            raw = payload.get("error")
            if isinstance(raw, dict):
                err = raw
    except ValueError:
        err = {}
    message = str(err.get("message") or "").strip()
    parts: list[str] = []
    if message:
        parts.append(message)
    code = err.get("code")
    sub = err.get("error_subcode")
    if code is not None:
        parts.append(f"code {code}")
    if sub is not None:
        parts.append(f"subcode {sub}")
    if parts:
        return " — ".join(parts)
    body = " ".join((response.text or "").split())
    return body[:300]


def describe_http_error(exc: BaseException) -> str:
    """Résumé lisible d'une erreur HTTP Graph, sans coller le token dans les logs."""
    response = getattr(exc, "response", None)
    detail = graph_error_text(response)
    status = getattr(response, "status_code", None)
    if status and detail:
        return f"HTTP {status} — {detail}"
    if detail:
        return detail
    text = str(exc)
    return text.split(" for url:", 1)[0]


def _token() -> str:
    token = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("FB_PAGE_TOKEN absente de l'environnement.")
    return token


def _page_access_token(page_id: str) -> str:
    """Renvoie un token de PAGE utilisable pour publier.

    FB_PAGE_TOKEN est en pratique un token de page (recommandé dans le README).
    Dans ce cas, GET /{page_id}?fields=access_token renvoie 400 — on détecte
    le type via /me et on réutilise le token directement.

    Si c'est un token utilisateur, on demande à l'API le token de la page ciblée.
    Si /me refuse le token, on l'utilise quand même : c'est le jeton de page stocké.
    """
    token = _token()
    cache_key = (str(page_id), token)
    cached = _page_token_cache.get(cache_key)
    if cached:
        return cached

    r = requests.get(
        f"{GRAPH}/me",
        params={"fields": "id", "access_token": token},
        timeout=30,
    )
    if not r.ok:
        log.warning(
            "Lecture du token /me refusée (%s). Envoi avec le token de page tel quel.",
            graph_error_text(r) or f"HTTP {r.status_code}",
        )
        _page_token_cache[cache_key] = token
        return token
    if str(r.json().get("id") or "") == str(page_id):
        _page_token_cache[cache_key] = token
        return token

    r = requests.get(
        f"{GRAPH}/{page_id}",
        params={"fields": "access_token", "access_token": token},
        timeout=30,
    )
    r.raise_for_status()
    page_token = r.json().get("access_token")
    if not page_token:
        raise RuntimeError(
            f"Impossible d'obtenir le token de la page {page_id}. "
            "Vérifie que le token a les droits pages_manage_posts + pages_read_engagement "
            "et que tu es admin de la page."
        )
    _page_token_cache[cache_key] = page_token
    return page_token


def diagnose(page_id: str) -> None:
    """Affiche le type du token, son identité et ses permissions, pour le débogage."""
    token = _token()

    # 1) À qui appartient ce token ? (page -> nom de page ; utilisateur -> nom perso)
    r = requests.get(f"{GRAPH}/me", params={"fields": "id,name", "access_token": token}, timeout=30)
    me = r.json()
    log.info("Token /me -> %s", me)

    # 2) Quelles permissions ce token porte-t-il ?
    r = requests.get(f"{GRAPH}/me/permissions", params={"access_token": token}, timeout=30)
    log.info("Token /me/permissions -> %s", r.json())

    # 3) Le token donne-t-il accès à la page ciblée et à son propre token de page ?
    r = requests.get(
        f"{GRAPH}/{page_id}",
        params={"fields": "id,name,access_token", "access_token": token},
        timeout=30,
    )
    data = r.json()
    has_page_token = "access_token" in data
    safe = {k: ("<présent>" if k == "access_token" else v) for k, v in data.items()}
    log.info("Accès à la page %s -> %s", page_id, safe)
    log.info("Token de page obtenable directement : %s", "OUI" if has_page_token else "NON")


def post_text(page_id: str, message: str) -> dict:
    """Publie un post texte sur la page."""
    r = requests.post(
        f"{GRAPH}/{page_id}/feed",
        data={"message": message, "access_token": _page_access_token(page_id)},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def post_photo(page_id: str, image_path, caption: str) -> dict:
    """Publie une image + légende sur la page."""
    page_token = _page_access_token(page_id)
    with open(image_path, "rb") as img:
        r = requests.post(
            f"{GRAPH}/{page_id}/photos",
            data={"caption": caption, "access_token": page_token},
            files={"source": img},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()
