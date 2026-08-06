"""Client HTTP partagé pour l'API ESPN.

`site.api.espn.com` est souvent bloqué par Akamai depuis GitHub Actions
(et certains cloud IPs). `site.web.api.espn.com` reste accessible avec des
en-têtes navigateur.
"""

from __future__ import annotations

ESPN_API_HOST = "site.web.api.espn.com"
ESPN_API_BASE = f"https://{ESPN_API_HOST}/apis/site/v2/sports/soccer"

# Ancien host bloqué — on le réécrit automatiquement.
_LEGACY_HOSTS = (
    "site.api.espn.com",
    "site.web.api.espn.com",  # idempotent rewrite
)

ESPN_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.espn.com/",
    "Origin": "https://www.espn.com",
}


def scoreboard_url(slug: str) -> str:
    return f"{ESPN_API_BASE}/{slug}/scoreboard"


def summary_url(slug: str) -> str:
    return f"{ESPN_API_BASE}/{slug}/summary"


def normalize_espn_url(url: str) -> str:
    """Force le host web.api même si config/code pointe encore vers site.api."""
    if not url:
        return url
    for host in _LEGACY_HOSTS:
        if host in url:
            return url.replace(host, ESPN_API_HOST, 1)
    return url
