#!/usr/bin/env python3
"""
Publication automatique sur une PAGE Facebook via l'API Graph.

Objectif : poster du contenu foot/hype qui ramène les gens vers le canal Telegram.
On NE met PAS de lien bookmaker ici (politique Facebook stricte sur les paris).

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

import os
import logging

import requests

log = logging.getLogger("foot-bot.facebook")

GRAPH = "https://graph.facebook.com/v21.0"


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
    """
    token = _token()

    r = requests.get(
        f"{GRAPH}/me",
        params={"fields": "id", "access_token": token},
        timeout=30,
    )
    r.raise_for_status()
    if r.json().get("id") == page_id:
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
