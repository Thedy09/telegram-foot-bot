#!/usr/bin/env python3
"""
Génère des posts de promo optimisés via OpenRouter (API gratuite, compatible OpenAI).

Chaque post généré contient OBLIGATOIREMENT :
  - le lien d'inscription
  - le lien de téléchargement direct de l'application mobile
  - le code promo

La clé API est lue depuis la variable d'environnement OPENROUTER_API_KEY.
Crée ta clé gratuite sur https://openrouter.ai/keys
"""

import os
import json
import logging
from pathlib import Path

import requests

log = logging.getLogger("foot-bot.generator")

BASE_DIR = Path(__file__).resolve().parent
CONFIG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Brief par catégorie : guide le style du post sans figer le contenu.
_BRIEFS = {
    "prono_du_jour": (
        "Rédige un post Telegram court et accrocheur de PRONOSTIC FOOT du jour "
        "pour la Coupe du Monde 2026. Mets un match plausible, un pari simple "
        "(ex: plus de 2,5 buts, victoire d'une équipe) et une cote estimée réaliste."
    ),
    "info_cdm": (
        "Rédige un post Telegram d'actualité / anecdote sur la Coupe du Monde 2026 "
        "(48 équipes, organisée par USA, Canada et Mexique). Donne envie de parier "
        "pendant tout le tournoi."
    ),
    "gros_match": (
        "Rédige un post Telegram pour annoncer LE gros match du soir de la Coupe du "
        "Monde 2026, avec une mini-analyse de 2-3 lignes et un pari coup de cœur."
    ),
}

_SYSTEM = (
    "Tu es un copywriter spécialisé dans la promotion de paris sportifs sur Telegram, "
    "en français, pour une audience francophone (Afrique de l'Ouest notamment).\n"
    "Style : punchy, emojis foot pertinents, 80 à 130 mots maximum, facile à lire sur mobile.\n"
    "\n"
    "Chaque post DOIT impérativement contenir, intégrés naturellement :\n"
    "1. Un appel à s'inscrire avec le LIEN D'INSCRIPTION fourni.\n"
    "2. Un appel à télécharger l'application avec le LIEN DE TÉLÉCHARGEMENT fourni.\n"
    "3. Le CODE PROMO fourni, mis en évidence.\n"
    "\n"
    "Termine toujours par la mention de jeu responsable fournie.\n"
    "Réponds UNIQUEMENT avec le texte final du post, sans commentaire ni guillemets."
)


def generate_custom(context: str = "") -> str:
    """Génère un post à partir d'une consigne libre (ex: la légende d'une photo
    envoyée au bot). Si `context` est vide, produit un post promo générique."""
    if context.strip():
        brief = (
            "Rédige un post Telegram promotionnel à partir de la consigne / du "
            "contexte suivant, fourni par l'admin (il accompagne une image) :\n"
            f"« {context.strip()} »\n"
            "Reste fidèle à l'intention, rends-le accrocheur et adapté au foot / "
            "à la Coupe du Monde 2026."
        )
    else:
        brief = (
            "Rédige un post Telegram promotionnel accrocheur sur le foot / la "
            "Coupe du Monde 2026 pour accompagner une image."
        )
    return _generate(brief)


def generate_post(category: str) -> str:
    """Génère un post pour la catégorie donnée. Lève une exception en cas d'échec."""
    brief = _BRIEFS.get(category, _BRIEFS["info_cdm"])
    return _generate(brief)


def _generate(brief: str) -> str:
    """Cœur de la génération : envoie le brief à l'IA et garantit les liens promo."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY absente de l'environnement.")

    ai_cfg = CONFIG.get("ai", {})

    user_prompt = (
        f"{brief}\n\n"
        f"Informations à insérer dans le post :\n"
        f"- Lien d'inscription : {CONFIG['registration_link']}\n"
        f"- Lien de téléchargement de l'application : {CONFIG['app_download_link']}\n"
        f"- Code promo : {CONFIG['promo_code']}\n"
        f"- Mention de jeu responsable (à mettre à la fin) : "
        f"{CONFIG.get('responsible_gambling_footer', '')}\n"
    )

    payload = {
        "model": ai_cfg.get("model", "meta-llama/llama-3.3-70b-instruct:free"),
        "max_tokens": 600,
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    r = requests.post(OPENROUTER_URL, json=payload, headers=headers, timeout=60)
    r.raise_for_status()
    data = r.json()
    text = data["choices"][0]["message"]["content"].strip()
    if not text:
        raise RuntimeError("L'API a renvoyé un post vide.")

    # Garde-fou : on vérifie que les 3 éléments obligatoires sont bien présents.
    required = [
        CONFIG["registration_link"],
        CONFIG["app_download_link"],
        CONFIG["promo_code"],
    ]
    missing = [r for r in required if r not in text]
    if missing:
        log.warning("Éléments manquants dans le post généré : %s — ajout automatique.", missing)
        for label, value in [
            ("Inscris-toi", CONFIG["registration_link"]),
            ("Télécharge l'app", CONFIG["app_download_link"]),
        ]:
            if value in missing:
                text += f"\n👉 {label} : {value}"
        if CONFIG["promo_code"] in missing:
            text += f"\n🎁 Code promo : {CONFIG['promo_code']}"

    return text
