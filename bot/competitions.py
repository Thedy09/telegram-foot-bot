"""Compétitions ESPN suivies — slugs vérifiés (scoreboard HTTP 200).

Couverture complète : ligues européennes + américaines, coupes nationales,
UEFA, CONMEBOL, CAF, compétitions internationales (Coupe du Monde, Euro,
CAN, Nations League, qualifications mondiales). Amicaux exclus des posts
stats / tips publics.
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

# Ligues américaines et autres continents.
AMERICAS_LEAGUE_SLUGS: frozenset[str] = frozenset(
    {
        "usa.1",  # MLS
        "mex.1",  # Liga MX
        "bra.1",  # Brasileirão
        "arg.1",  # Liga Profesional Argentina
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

# Compétitions continentales clubs (Amériques et Afrique).
CONMEBOL_SLUGS: frozenset[str] = frozenset(
    {
        "conmebol.libertadores",
        "conmebol.sudamericana",
    }
)

CAF_SLUGS: frozenset[str] = frozenset({"caf.champions"})

# Compétitions internationales équipes nationales (tournois finaux).
INTERNATIONAL_TOURNAMENT_SLUGS: frozenset[str] = frozenset(
    {
        "fifa.world",  # Coupe du Monde FIFA
        "uefa.euro",  # Championnat d'Europe UEFA
        "caf.nations",  # Coupe d'Afrique des Nations (CAN)
        "conmebol.america",  # Copa América
        "concacaf.gold",  # Gold Cup
        "afc.asian.cup",  # Coupe d'Asie
        "uefa.nations",  # Ligue des Nations UEFA
        "concacaf.nations.league",  # Ligue des Nations CONCACAF
        "fifa.confederations",  # Coupe des Confédérations (obsolète mais slug 200)
    }
)

# Qualifications Coupe du Monde (toutes zones).
WORLD_CUP_QUALIFIER_SLUGS: frozenset[str] = frozenset(
    {
        "fifa.worldq",  # Qualifications mondiales (générique)
        "fifa.worldq.uefa",  # Zone UEFA
        "fifa.worldq.conmebol",  # Zone CONMEBOL
        "fifa.worldq.concacaf",  # Zone CONCACAF
        "fifa.worldq.caf",  # Zone CAF
        "fifa.worldq.afc",  # Zone AFC
    }
)

FRIENDLY_SLUGS: frozenset[str] = frozenset({"fifa.friendly", "club.friendly"})

# Résultats publiés : ligues, coupes et compétitions UEFA. Pas les championnats hors Europe.
EUROPE_SLUGS: frozenset[str] = (
    BIG8_SLUGS
    | EXTRA_LEAGUE_SLUGS
    | CUP_SLUGS
    | UEFA_SLUGS
    | frozenset({"uefa.euro", "uefa.nations", "fifa.worldq.uefa"})
)

# Toutes les compétitions dont on publie les stats (et qu'on priorise en tips).
STATS_SLUGS: frozenset[str] = (
    BIG8_SLUGS
    | EXTRA_LEAGUE_SLUGS
    | AMERICAS_LEAGUE_SLUGS
    | CUP_SLUGS
    | UEFA_SLUGS
    | CONMEBOL_SLUGS
    | CAF_SLUGS
    | INTERNATIONAL_TOURNAMENT_SLUGS
    | WORLD_CUP_QUALIFIER_SLUGS
)

# Ordre d'affichage / de publication (ligues d'abord, puis internationales, puis coupes).
SOURCE_PRIORITY: tuple[str, ...] = (
    # Ligues européennes Big 8
    "eng.1",
    "esp.1",
    "ita.1",
    "ger.1",
    "fra.1",
    "por.1",
    "ned.1",
    "bel.1",
    # Ligues européennes secondaires
    "tur.1",
    "sco.1",
    "eng.2",
    "gre.1",
    "sui.1",
    "aut.1",
    # Ligues Amériques
    "bra.1",
    "arg.1",
    "mex.1",
    "usa.1",
    # UEFA clubs
    "uefa.champions",
    "uefa.europa",
    "uefa.europa.conf",
    # CONMEBOL clubs
    "conmebol.libertadores",
    "conmebol.sudamericana",
    # CAF clubs
    "caf.champions",
    # Compétitions internationales équipes nationales
    "fifa.world",
    "uefa.euro",
    "caf.nations",
    "conmebol.america",
    "concacaf.gold",
    "afc.asian.cup",
    "uefa.nations",
    "concacaf.nations.league",
    "fifa.confederations",
    # Qualifications Coupe du Monde
    "fifa.worldq",
    "fifa.worldq.uefa",
    "fifa.worldq.conmebol",
    "fifa.worldq.concacaf",
    "fifa.worldq.caf",
    "fifa.worldq.afc",
    # Coupes nationales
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


def is_european_source(slug: str | None) -> bool:
    """Ligues et coupes européennes, y compris l'UEFA. Hors Amériques, CAF, Asie."""
    return (slug or "").strip() in EUROPE_SLUGS


def source_rank(slug: str | None) -> int:
    s = (slug or "").strip()
    try:
        return SOURCE_PRIORITY.index(s)
    except ValueError:
        return 80 if is_friendly_source(s) else 50
