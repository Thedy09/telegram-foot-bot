#!/usr/bin/env python3
"""Liens affiliés unifiés — 1xBet (prioritaire) + BetWinner, avec tracking optionnel.

Si APP_BASE_URL est défini (dashboard déployé), les posts utilisent
`/r/{partner}?src=&c=` pour mesurer les clics. Sinon → lien direct.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import quote

import json

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

# Charge .env racine si python-dotenv est dispo (dashboard Affiliate)
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT_DIR / ".env")
except Exception:  # pragma: no cover
    pass

_CONFIG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))


def _cfg() -> dict[str, Any]:
    return _CONFIG


def primary_partner() -> str:
    return os.environ.get("PRIMARY_PARTNER") or _cfg().get("primary_partner", "1xbet")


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
    # Compat ancienne config plate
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
    """URL finale à mettre dans les posts."""
    partner = partner.lower()
    if use_tracked():
        return (
            f"{app_base_url()}/r/{quote(partner)}"
            f"?src={quote(source)}&c={quote(campaign)}"
        )
    return direct_registration(partner)


def registration_link(source: str = "telegram", campaign: str = "organic") -> str:
    return tracked(primary_partner(), source, campaign)


def secondary_registration_link(source: str = "telegram", campaign: str = "organic") -> str:
    primary = primary_partner()
    other = "betwinner" if primary == "1xbet" else "1xbet"
    return tracked(other, source, campaign)


def app_download_link() -> str:
    block = partner_block()
    return block.get("app_download_link") or registration_link("telegram", "app")


def promo_code() -> str:
    return partner_block().get("promo_code") or _cfg().get("promo_code", "")


def landing_url(source: str = "facebook", campaign: str = "organic") -> str:
    base = app_base_url()
    if base:
        return f"{base}/landing?src={quote(source)}&c={quote(campaign)}"
    return _cfg().get("telegram_channel_url", "")


def format_tokens(source: str, campaign: str) -> dict[str, str]:
    """Tokens pour posts.json / générateur."""
    return {
        "registration_link": registration_link(source, campaign),
        "registration_link_secondary": secondary_registration_link(source, campaign),
        "app_download_link": app_download_link(),
        "promo_code": promo_code(),
        "landing_url": landing_url(source, campaign),
        "primary_partner": primary_partner(),
        "telegram_channel_url": _cfg().get("telegram_channel_url", ""),
    }
