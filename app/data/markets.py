"""
Marchés où 1xBet / BetWinner sont couramment proposés (affilié).

⚠️ La disponibilité réelle dépend de la géolocalisation, des lois locales
et du back-office partenaire. Toujours vérifier dans ton espace affilié.
Les pays à régulation stricte (ex. USA, UK, France métropolitaine pour
certains produits) sont exclus volontairement.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Market:
    slug: str
    name: str
    name_local: str
    code: str  # ISO2
    region: str
    lang: str  # fr | en | pt | es | ar
    currency: str
    keywords: tuple[str, ...]
    partners: tuple[str, ...]  # 1xbet, betwinner
    flag: str
    priority: int = 2  # 1 = focus SEO fort


# --- Afrique francophone (priorité haute pour BetAndWin91) ---
MARKETS: list[Market] = [
    Market("togo", "Togo", "Togo", "TG", "Afrique de l'Ouest", "fr", "XOF",
           ("1xbet togo", "betwinner togo", "code promo 1xbet togo", "bonus betwinner togo", "pronos foot togo"),
           ("1xbet", "betwinner"), "🇹🇬", 1),
    Market("benin", "Bénin", "Bénin", "BJ", "Afrique de l'Ouest", "fr", "XOF",
           ("1xbet benin", "betwinner benin", "bonus 1xbet bénin", "code promo betwinner bénin"),
           ("1xbet", "betwinner"), "🇧🇯", 1),
    Market("cote-divoire", "Côte d'Ivoire", "Côte d'Ivoire", "CI", "Afrique de l'Ouest", "fr", "XOF",
           ("1xbet cote divoire", "betwinner côte d'ivoire", "bonus 1xbet abidjan", "pronos 1xbet ci"),
           ("1xbet", "betwinner"), "🇨🇮", 1),
    Market("senegal", "Sénégal", "Sénégal", "SN", "Afrique de l'Ouest", "fr", "XOF",
           ("1xbet senegal", "betwinner senegal", "bonus 1xbet dakar", "code promo betwinner sénégal"),
           ("1xbet", "betwinner"), "🇸🇳", 1),
    Market("cameroun", "Cameroun", "Cameroun", "CM", "Afrique centrale", "fr", "XAF",
           ("1xbet cameroun", "betwinner cameroun", "bonus 1xbet douala", "pronos betwinner cm"),
           ("1xbet", "betwinner"), "🇨🇲", 1),
    Market("burkina-faso", "Burkina Faso", "Burkina Faso", "BF", "Afrique de l'Ouest", "fr", "XOF",
           ("1xbet burkina", "betwinner burkina faso", "bonus 1xbet ouagadougou"),
           ("1xbet", "betwinner"), "🇧🇫", 1),
    Market("mali", "Mali", "Mali", "ML", "Afrique de l'Ouest", "fr", "XOF",
           ("1xbet mali", "betwinner mali", "bonus 1xbet bamako"),
           ("1xbet", "betwinner"), "🇲🇱", 1),
    Market("niger", "Niger", "Niger", "NE", "Afrique de l'Ouest", "fr", "XOF",
           ("1xbet niger", "betwinner niger", "bonus paris sportifs niger"),
           ("1xbet", "betwinner"), "🇳🇪", 1),
    Market("guinee", "Guinée", "Guinée", "GN", "Afrique de l'Ouest", "fr", "GNF",
           ("1xbet guinee", "betwinner guinée", "bonus 1xbet conakry"),
           ("1xbet", "betwinner"), "🇬🇳", 1),
    Market("rd-congo", "RD Congo", "République démocratique du Congo", "CD", "Afrique centrale", "fr", "CDF",
           ("1xbet rd congo", "betwinner kinshasa", "1xbet rdc", "bonus betwinner rdc"),
           ("1xbet", "betwinner"), "🇨🇩", 1),
    Market("congo", "Congo", "Congo-Brazzaville", "CG", "Afrique centrale", "fr", "XAF",
           ("1xbet congo", "betwinner brazzaville", "bonus 1xbet congo"),
           ("1xbet", "betwinner"), "🇨🇬", 2),
    Market("gabon", "Gabon", "Gabon", "GA", "Afrique centrale", "fr", "XAF",
           ("1xbet gabon", "betwinner gabon", "bonus 1xbet libreville"),
           ("1xbet", "betwinner"), "🇬🇦", 2),
    Market("tchad", "Tchad", "Tchad", "TD", "Afrique centrale", "fr", "XAF",
           ("1xbet tchad", "betwinner tchad", "bonus paris tchad"),
           ("1xbet", "betwinner"), "🇹🇩", 2),
    Market("centrafrique", "Centrafrique", "République centrafricaine", "CF", "Afrique centrale", "fr", "XAF",
           ("1xbet centrafricaine", "betwinner rca"),
           ("1xbet", "betwinner"), "🇨🇫", 3),
    Market("madagascar", "Madagascar", "Madagascar", "MG", "Afrique de l'Est", "fr", "MGA",
           ("1xbet madagascar", "betwinner madagascar", "bonus 1xbet antananarivo"),
           ("1xbet", "betwinner"), "🇲🇬", 2),
    Market("maurice", "Maurice", "Île Maurice", "MU", "Afrique de l'Est", "fr", "MUR",
           ("1xbet maurice", "betwinner mauritius"),
           ("1xbet", "betwinner"), "🇲🇺", 3),
    Market("tunisie", "Tunisie", "Tunisie", "TN", "Afrique du Nord", "fr", "TND",
           ("1xbet tunisie", "betwinner tunisie", "bonus 1xbet tunis"),
           ("1xbet", "betwinner"), "🇹🇳", 2),
    Market("maroc", "Maroc", "Maroc", "MA", "Afrique du Nord", "fr", "MAD",
           ("1xbet maroc", "betwinner maroc", "bonus 1xbet casablanca"),
           ("1xbet", "betwinner"), "🇲🇦", 2),
    Market("algerie", "Algérie", "Algérie", "DZ", "Afrique du Nord", "fr", "DZD",
           ("1xbet algerie", "betwinner algérie", "bonus paris alger"),
           ("1xbet", "betwinner"), "🇩🇿", 2),
    Market("haiti", "Haïti", "Haïti", "HT", "Caraïbes", "fr", "HTG",
           ("1xbet haiti", "betwinner haïti", "bonus 1xbet haiti"),
           ("1xbet", "betwinner"), "🇭🇹", 2),

    # --- Afrique anglophone ---
    Market("nigeria", "Nigeria", "Nigeria", "NG", "Afrique de l'Ouest", "en", "NGN",
           ("1xbet nigeria", "betwinner nigeria", "1xbet bonus nigeria", "betwinner promo code nigeria"),
           ("1xbet", "betwinner"), "🇳🇬", 1),
    Market("ghana", "Ghana", "Ghana", "GH", "Afrique de l'Ouest", "en", "GHS",
           ("1xbet ghana", "betwinner ghana", "1xbet bonus ghana"),
           ("1xbet", "betwinner"), "🇬🇭", 1),
    Market("kenya", "Kenya", "Kenya", "KE", "Afrique de l'Est", "en", "KES",
           ("1xbet kenya", "betwinner kenya", "1xbet mpesa kenya"),
           ("1xbet", "betwinner"), "🇰🇪", 1),
    Market("tanzanie", "Tanzanie", "Tanzania", "TZ", "Afrique de l'Est", "en", "TZS",
           ("1xbet tanzania", "betwinner tanzania"),
           ("1xbet", "betwinner"), "🇹🇿", 2),
    Market("ouganda", "Ouganda", "Uganda", "UG", "Afrique de l'Est", "en", "UGX",
           ("1xbet uganda", "betwinner uganda"),
           ("1xbet", "betwinner"), "🇺🇬", 2),
    Market("zambie", "Zambie", "Zambia", "ZM", "Afrique australe", "en", "ZMW",
           ("1xbet zambia", "betwinner zambia"),
           ("1xbet", "betwinner"), "🇿🇲", 2),
    Market("afrique-du-sud", "Afrique du Sud", "South Africa", "ZA", "Afrique australe", "en", "ZAR",
           ("1xbet south africa", "betwinner south africa"),
           ("1xbet", "betwinner"), "🇿🇦", 2),
    Market("zimbabwe", "Zimbabwe", "Zimbabwe", "ZW", "Afrique australe", "en", "USD",
           ("1xbet zimbabwe", "betwinner zimbabwe"),
           ("1xbet", "betwinner"), "🇿🇼", 3),
    Market("sierra-leone", "Sierra Leone", "Sierra Leone", "SL", "Afrique de l'Ouest", "en", "SLE",
           ("1xbet sierra leone", "betwinner sierra leone"),
           ("1xbet", "betwinner"), "🇸🇱", 3),
    Market("liberia", "Liberia", "Liberia", "LR", "Afrique de l'Ouest", "en", "LRD",
           ("1xbet liberia", "betwinner liberia"),
           ("1xbet", "betwinner"), "🇱🇷", 3),
    Market("gambie", "Gambie", "Gambia", "GM", "Afrique de l'Ouest", "en", "GMD",
           ("1xbet gambia", "betwinner gambia"),
           ("1xbet", "betwinner"), "🇬🇲", 3),

    # --- Autres marchés affiliés fréquents ---
    Market("bresil", "Brésil", "Brasil", "BR", "Amérique latine", "pt", "BRL",
           ("1xbet brasil", "betwinner brasil", "bonus 1xbet pix"),
           ("1xbet", "betwinner"), "🇧🇷", 2),
    Market("mexique", "Mexique", "México", "MX", "Amérique latine", "es", "MXN",
           ("1xbet mexico", "betwinner mexico"),
           ("1xbet", "betwinner"), "🇲🇽", 2),
    Market("perou", "Pérou", "Perú", "PE", "Amérique latine", "es", "PEN",
           ("1xbet peru", "betwinner peru"),
           ("1xbet", "betwinner"), "🇵🇪", 3),
    Market("colombie", "Colombie", "Colombia", "CO", "Amérique latine", "es", "COP",
           ("1xbet colombia", "betwinner colombia"),
           ("1xbet", "betwinner"), "🇨🇴", 3),
    Market("argentine", "Argentine", "Argentina", "AR", "Amérique latine", "es", "ARS",
           ("1xbet argentina", "betwinner argentina"),
           ("1xbet", "betwinner"), "🇦🇷", 3),
    Market("inde", "Inde", "India", "IN", "Asie", "en", "INR",
           ("1xbet india", "betwinner india", "1xbet bonus india"),
           ("1xbet", "betwinner"), "🇮🇳", 2),
    Market("bangladesh", "Bangladesh", "Bangladesh", "BD", "Asie", "en", "BDT",
           ("1xbet bangladesh", "betwinner bangladesh"),
           ("1xbet", "betwinner"), "🇧🇩", 2),
    Market("pakistan", "Pakistan", "Pakistan", "PK", "Asie", "en", "PKR",
           ("1xbet pakistan", "betwinner pakistan"),
           ("1xbet", "betwinner"), "🇵🇰", 3),
    Market("philippines", "Philippines", "Philippines", "PH", "Asie", "en", "PHP",
           ("1xbet philippines", "betwinner philippines"),
           ("1xbet", "betwinner"), "🇵🇭", 3),
    Market("turquie", "Turquie", "Türkiye", "TR", "Europe / Asie", "en", "TRY",
           ("1xbet turkiye", "betwinner turkey"),
           ("1xbet", "betwinner"), "🇹🇷", 3),
    Market("uzbekistan", "Ouzbékistan", "Oʻzbekiston", "UZ", "Asie centrale", "en", "UZS",
           ("1xbet uzbekistan", "betwinner uzbekistan"),
           ("1xbet", "betwinner"), "🇺🇿", 3),
    Market("kazakhstan", "Kazakhstan", "Қазақстан", "KZ", "Asie centrale", "en", "KZT",
           ("1xbet kazakhstan", "betwinner kazakhstan"),
           ("1xbet", "betwinner"), "🇰🇿", 3),
]


def all_markets() -> list[Market]:
    return sorted(MARKETS, key=lambda m: (m.priority, m.name))


def get_market(slug: str) -> Market | None:
    slug = slug.lower().strip()
    for m in MARKETS:
        if m.slug == slug or m.code.lower() == slug:
            return m
    return None


def markets_by_region() -> dict[str, list[Market]]:
    out: dict[str, list[Market]] = {}
    for m in all_markets():
        out.setdefault(m.region, []).append(m)
    return out


def priority_markets() -> list[Market]:
    return [m for m in all_markets() if m.priority == 1]
