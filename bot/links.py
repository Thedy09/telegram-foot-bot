#!/usr/bin/env python3
"""Liens affiliés unifiés — 1xBet & BetWinner à égalité, avec tracking optionnel.

Les deux partenaires sont toujours exposés. La rotation (featured) ne sert
qu'à varier l'ordre d'affichage, jamais à en cacher un.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote

import json

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT_DIR / ".env")
except Exception:  # pragma: no cover
    pass

_CONFIG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))


def _cfg() -> dict[str, Any]:
    return _CONFIG


def equal_partners() -> bool:
    flag = os.environ.get("EQUAL_PARTNERS", "")
    if flag:
        return flag.lower() in {"1", "true", "yes", "on"}
    return bool(_cfg().get("equal_partners", True))


def primary_partner() -> str:
    """Partenaire mis en premier (rotation). Les deux restent toujours affichés."""
    return os.environ.get("PRIMARY_PARTNER") or _cfg().get("primary_partner", "1xbet")


def featured_partner(campaign: str = "organic") -> str:
    """Alterne 1xBet / BetWinner selon la campagne pour un affichage équilibré."""
    if not equal_partners():
        return primary_partner()
    dig = int(hashlib.sha256(campaign.encode()).hexdigest()[:8], 16)
    return "1xbet" if dig % 2 == 0 else "betwinner"


def app_base_url() -> str:
    return (os.environ.get("APP_BASE_URL") or _cfg().get("app_base_url") or "").rstrip("/")


def use_tracked() -> bool:
    flag = os.environ.get("USE_TRACKED_LINKS", "true").lower()
    return bool(app_base_url()) and flag in {"1", "true", "yes", "on"}


def partner_block(partner: str | None = None) -> dict[str, Any]:
    partner = (partner or primary_partner()).lower()
    partners = _cfg().get("partners", {})
    if partner in partners:
        return partners[partner]
    return {
        "registration_link": _cfg().get("registration_link", ""),
        "app_download_link": _cfg().get("app_download_link", ""),
        "promo_code": _cfg().get("promo_code", ""),
        "label": partner,
    }


def direct_registration(partner: str | None = None) -> str:
    partner = (partner or primary_partner()).lower()
    env_key = {
        "1xbet": "AFFILIATE_1XBET_URL",
        "betwinner": "AFFILIATE_BETWINNER_URL",
    }.get(partner)
    if env_key and os.environ.get(env_key):
        return os.environ[env_key].strip()
    return partner_block(partner).get("registration_link", "")


def tracked(partner: str, source: str, campaign: str) -> str:
    partner = partner.lower()
    if use_tracked():
        return (
            f"{app_base_url()}/r/{quote(partner)}"
            f"?src={quote(source)}&c={quote(campaign)}"
        )
    return direct_registration(partner)


def registration_link(source: str = "telegram", campaign: str = "organic") -> str:
    return tracked(featured_partner(campaign), source, campaign)


def secondary_registration_link(source: str = "telegram", campaign: str = "organic") -> str:
    featured = featured_partner(campaign)
    other = "betwinner" if featured == "1xbet" else "1xbet"
    return tracked(other, source, campaign)


def link_1xbet(source: str = "telegram", campaign: str = "organic") -> str:
    return tracked("1xbet", source, campaign)


def link_betwinner(source: str = "telegram", campaign: str = "organic") -> str:
    return tracked("betwinner", source, campaign)


def app_download_link(partner: str | None = None) -> str:
    block = partner_block(partner)
    return block.get("app_download_link") or tracked(
        partner or featured_partner("app"), "telegram", "app"
    )


def promo_code(partner: str = "betwinner") -> str:
    return partner_block(partner).get("promo_code") or _cfg().get("promo_code", "")


def landing_url(source: str = "facebook", campaign: str = "organic") -> str:
    base = app_base_url()
    if base:
        return f"{base}/landing?src={quote(source)}&c={quote(campaign)}"
    return _cfg().get("telegram_channel_url", "")


def dual_cta_lines(source: str, campaign: str) -> list[str]:
    """Deux lignes CTA à poids égal (ordre selon rotation)."""
    featured = featured_partner(campaign)
    code = promo_code("betwinner")
    line_1x = f"👉 1xBet : {link_1xbet(source, campaign)}"
    line_bw = f"👉 BetWinner : {link_betwinner(source, campaign)}"
    if code:
        line_bw += f" · code {code}"
    if featured == "betwinner":
        return [line_bw, line_1x]
    return [line_1x, line_bw]


def format_tokens(source: str, campaign: str) -> dict[str, str]:
    """Tokens pour posts.json / générateur — toujours les deux partenaires."""
    featured = featured_partner(campaign)
    other = "betwinner" if featured == "1xbet" else "1xbet"
    return {
        "registration_link": tracked(featured, source, campaign),
        "registration_link_secondary": tracked(other, source, campaign),
        "link_1xbet": link_1xbet(source, campaign),
        "link_betwinner": link_betwinner(source, campaign),
        "app_download_link": app_download_link(featured),
        "app_download_1xbet": app_download_link("1xbet"),
        "app_download_betwinner": app_download_link("betwinner"),
        "promo_code": promo_code("betwinner"),
        "landing_url": landing_url(source, campaign),
        "primary_partner": featured,
        "featured_partner": featured,
        "telegram_channel_url": _cfg().get("telegram_channel_url", ""),
        "cta_line_1": dual_cta_lines(source, campaign)[0],
        "cta_line_2": dual_cta_lines(source, campaign)[1],
    }
