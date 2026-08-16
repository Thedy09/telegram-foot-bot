"""Compétitions ESPN suivies — slugs vérifiés (scoreboard HTTP 200).

8 D1 + 6 autres grands championnats européens + coupes nationales stables
+ UEFA + CAF. Amicaux exclus des posts stats / tips publics.

Coupes sans scoreboard ESPN (400) : on ne les invente pas
(Belgique, Turquie, Grèce, Suisse, Autriche).
"""

from __future__ import annotations

BIG8_SLUGS: frozenset[str] = frozenset(
    {
        "eng.1",
        "esp.1",
        "ita.1",
        "ger.1",
        "fra.1",
        "por.1",
        "ned.1",
        "bel.1",
    }
)

# D1/D2 européens à fort volume paris — slugs testés 200.
EXTRA_LEAGUE_SLUGS: frozenset[str] = frozenset(
    {
        "tur.1",
        "sco.1",
        "eng.2",
        "gre.1",
        "sui.1",
        "aut.1",
    }
)

CUP_SLUGS: frozenset[str] = frozenset(
    {
        "eng.fa",
        "eng.league_cup",
        "esp.copa_del_rey",
        "ita.coppa_italia",
        "ger.dfb_pokal",
        "fra.coupe_de_france",
        "por.taca.portugal",
        "ned.cup",
        "sco.tennents",
        "sco.cis",
    }
)

UEFA_SLUGS: frozenset[str] = frozenset(
    {
        "uefa.champions",
        "uefa.europa",
        "uefa.europa.conf",
    }
)

CAF_SLUGS: frozenset[str] = frozenset({"caf.champions"})

FRIENDLY_SLUGS: frozenset[str] = frozenset({"fifa.friendly", "club.friendly"})

# Toutes les compétitions dont on publie les stats (et qu’on priorise en tips).
STATS_SLUGS: frozenset[str] = (
    BIG8_SLUGS | EXTRA_LEAGUE_SLUGS | CUP_SLUGS | UEFA_SLUGS | CAF_SLUGS
)

# Ordre d’affichage / de publication (ligues d’abord, puis UEFA, CAF, coupes).
SOURCE_PRIORITY: tuple[str, ...] = (
    "eng.1",
    "esp.1",
    "ita.1",
    "ger.1",
    "fra.1",
    "por.1",
    "ned.1",
    "bel.1",
    "tur.1",
    "sco.1",
    "eng.2",
    "gre.1",
    "sui.1",
    "aut.1",
    "uefa.champions",
    "uefa.europa",
    "uefa.europa.conf",
    "caf.champions",
    "eng.fa",
    "eng.league_cup",
    "esp.copa_del_rey",
    "ita.coppa_italia",
    "ger.dfb_pokal",
    "fra.coupe_de_france",
    "por.taca.portugal",
    "ned.cup",
    "sco.tennents",
    "sco.cis",
)


def is_friendly_source(slug: str | None) -> bool:
    s = (slug or "").strip().lower()
    if s in FRIENDLY_SLUGS:
        return True
    return "friendly" in s or "amical" in s


def is_stats_source(slug: str | None) -> bool:
    return (slug or "").strip() in STATS_SLUGS


def source_rank(slug: str | None) -> int:
    s = (slug or "").strip()
    try:
        return SOURCE_PRIORITY.index(s)
    except ValueError:
        return 80 if is_friendly_source(s) else 50
