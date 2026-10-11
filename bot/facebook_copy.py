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
_FB_QUESTION_RE = re.compile(
    r"(?i)^(?:"
    r"quel score\b|"
    r"tu vois\b.+devant|"
    r"tu suis plutôt|"
    r"quel match tu regardes|"
    r"écris\b|ecris\b|"
    r"dis le score|"
    r"dis ton (?:score|match)|"
    r"à toi de dire|a toi de dire"
    r")"
)


def facebook_caption(text: str, telegram_url: str = "") -> str:
    """Match du jour. Un seul lien (le canal). Pas de bookmaker, de 18+, ni de question."""
    kept: list[str] = []
    for line in (text or "").replace("*", "").splitlines():
        stripped = line.strip()
        if not stripped:
            kept.append("")
            continue
        if _FB_DROP_LINE_RE.search(stripped) or _FB_QUESTION_RE.search(stripped):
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
    if tg and tg not in body:
        body += f"\n\nLa suite des matchs : {tg}"
    return re.sub(r"\n{3,}", "\n\n", body).strip()
