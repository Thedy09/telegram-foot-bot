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
    token = os.environ.get("FB_PAGE_TOKEN")
    if not token:
        raise RuntimeError("FB_PAGE_TOKEN absente de l'environnement.")
    return token


def post_text(page_id: str, message: str) -> dict:
    """Publie un post texte sur la page."""
    r = requests.post(
        f"{GRAPH}/{page_id}/feed",
        data={"message": message, "access_token": _token()},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def post_photo(page_id: str, image_path, caption: str) -> dict:
    """Publie une image + légende sur la page."""
    with open(image_path, "rb") as img:
        r = requests.post(
            f"{GRAPH}/{page_id}/photos",
            data={"caption": caption, "access_token": _token()},
            files={"source": img},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()
