#!/usr/bin/env python3
"""Légendes Facebook : discussion de match, sans signaux qui restreignent la page."""

from __future__ import annotations

import re

_FB_DROP_LINE_RE = re.compile(
    r"(?i)(?:"
    r"1xbet|betwinner|bookmaker|"
    r"\bbonus\b|\binscription\b|\bparier\b|\bmise\b|"
    r"code\s+promo|code\s+bet|"
    r"jeu responsable|jouer responsable|18\s*\+|"
    r"interdit aux mineurs|jouez avec modération|"
    r"les paris comportent|"
    r"^sélection\s*:|^selection\s*:|"
    r"^prono|"
    r"^code\b"
    r")"
)
_FB_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_TG_URL_RE = re.compile(r"https?://(?:t\.me|telegram\.me)/\S+", re.IGNORECASE)
_VS_LINE_RE = re.compile(r"^(.+?)\s+vs\s+(.+?)\s*$", re.IGNORECASE)
_GROWTH_ALREADY_RE = re.compile(
    r"quel score|tu vois .+ devant|tu suis plutôt|quel match tu regardes",
    re.IGNORECASE,
)


def facebook_caption(text: str, telegram_url: str = "") -> str:
    """Foot + une question. Un seul lien (le canal). Pas de bookmaker ni de 18+.

    La question dépend de l'affiche pour ne pas répéter la même phrase.
    """
    kept: list[str] = []
    for line in (text or "").replace("*", "").splitlines():
        stripped = line.strip()
        if not stripped:
            kept.append("")
            continue
        if _FB_DROP_LINE_RE.search(stripped):
            continue
        if _FB_URL_RE.search(stripped) and not _TG_URL_RE.search(stripped):
            continue
        kept.append(stripped)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    tg = (telegram_url or "").strip()
    if tg:
        body = body.replace(tg, "")
    body = re.sub(r"(?im)^.*(?:pronos du canal|la suite des matchs)\s*:.*$", "", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()

    if body and not _GROWTH_ALREADY_RE.search(body):
        match = None
        for line in body.splitlines():
            found = _VS_LINE_RE.match(line.strip())
            if found:
                match = found
                break
        if match:
            home = match.group(1).strip(" -–—")
            away = match.group(2).strip(" -–—")
            questions = [
                f"Quel score entre {home} et {away} ?",
                f"Tu vois {home} ou {away} devant à la fin ?",
                f"Tu suis plutôt {home} ou {away} ?",
            ]
            question = questions[hash(f"{home}|{away}") % len(questions)]
        else:
            question = "Quel match tu regardes aujourd'hui ?"
        body = f"{body}\n\n{question}\nÉcris ta réponse en commentaire.".strip()
    elif not body:
        body = (
            "Quel match tu regardes aujourd'hui ?\n"
            "Écris le club et le score en commentaire."
        )
    if tg and tg not in body:
        body += f"\n\nLa suite des matchs : {tg}"
    return re.sub(r"\n{3,}", "\n\n", body).strip()
