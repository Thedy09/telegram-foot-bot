"""
Pages SEO « code promo BetWinner THD09 ».

Contenu : 1 page pilier FR, 10 pages pays FR (publish), 1 page PT (Moçambique), 1 page ES (LatAm hors ES/CO/UY/BR).

Sources des faits (aucun montant inventé) — uploads/SOURCES.md (nov. 2026) :
  - Bonus sport de bienvenue : 100 % international typique ; jusqu'à 200 % selon certains pays africains (ex. Cameroun, Sénégal) ;
  - Pack casino 4 dépôts jusqu'à 1 500 € + 150 free spins ;
  - Rechargement du jeudi +100 % (équiv. jusqu'à 100 €, mise ×3, 24 h) ;
  - Cashback sport hebdomadaire 3 % ;
  - Accumulateur du jour +10 % ;
  - Boutique de codes promo + bonus d'anniversaire ;
  - Lundi 50 % NON retenu (non vérifié sur le guidebook officiel).
Règles de rédaction : aucune mention d'âge, aucune promesse de gain.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

SITE = "https://betandwin.onrender.com"
TELEGRAM = "https://t.me/Betandwin91"
CODE = "THD09"
TRACK_BASE = "https://bwredir.com/1HZQ?p=%2Fregistration%2F"
LAST_UPDATED = "Vérifié en novembre 2026"
LAST_UPDATED_PT = "Verificado em novembro de 2026"
LAST_UPDATED_ES = "Verificado en noviembre de 2026"


def tracked(s2: str) -> str:
    """Lien d'inscription suivi : s1=website, s2=<slug de la page>, s3=registration, s4=thd09."""
    return f"{TRACK_BASE}&s1=website&s2={s2}&s3=registration&s4=thd09"


# --------------------------------------------------------------------------- UI
UI = {
    "fr": {
        "code_label": "Code promo",
        "cta": "S’inscrire avec le code THD09",
        "cta_note": "Lien partenaire : le code THD09 est à saisir dans le champ « Code promo » si on te le demande.",
        "tg": "Rejoindre le canal Telegram",
        "tg_banner_title": "📱 Rejoins le canal Telegram",
        "tg_banner_text": "Pronos gratuits, analyses et résultats · Code {promo_code} partagé quotidiennement",
        "toc": "Sommaire",
        "steps": "Comment s’inscrire, étape par étape",
        "faq": "Questions fréquentes",
        "other": "Autres pages",
        "bonus_title": "Le bonus THD09 en un coup d’œil",
        "home": "Accueil",
        "locale": "fr_FR",
        "disclaimer": "BetandWin est un site d’affilié indépendant, pas le site officiel de BetWinner. Les offres, devises, moyens de paiement et conditions peuvent changer : seules les informations affichées sur BetWinner au moment de l’inscription font foi. Les règles locales sur les jeux d’argent en ligne varient d’un pays à l’autre : renseigne-toi sur la réglementation qui s’applique chez toi.",
        "foot_links": "Pays",
        "partners": "Lien partenaire BetWinner",
        "updated": LAST_UPDATED,
        "comparison_title": "Sans code vs avec THD09",
        "th_feature": "Élément",
        "th_without": "Sans code",
        "th_with": "Avec THD09",
    },
    "pt": {
        "code_label": "Código promocional",
        "cta": "Cadastrar com o código THD09",
        "cta_note": "Link de parceiro: digite o código THD09 no campo « Código promocional » se ele for solicitado.",
        "tg": "Entrar no canal do Telegram",
        "tg_banner_title": "📱 Entre no canal do Telegram",
        "tg_banner_text": "Prognósticos gratuitos, análises e resultados · Código {promo_code} compartilhado diariamente",
        "toc": "Índice",
        "steps": "Como se cadastrar, passo a passo",
        "faq": "Perguntas frequentes",
        "other": "Outras páginas",
        "bonus_title": "O bônus THD09 num relance",
        "home": "Início",
        "locale": "pt_PT",
        "disclaimer": "BetandWin é um site de afiliado independente, não o site oficial da BetWinner. Ofertas, moedas, meios de pagamento e condições podem mudar: só valem as informações exibidas na BetWinner no momento do cadastro. As regras locais sobre apostas online variam de país para país: informe-se sobre a regulamentação que se aplica onde você vive.",
        "foot_links": "Países",
        "partners": "Link de parceiro BetWinner",
        "updated": LAST_UPDATED_PT,
        "comparison_title": "Sem código vs com THD09",
        "th_feature": "Item",
        "th_without": "Sem código",
        "th_with": "Com THD09",
    },
    "es": {
        "code_label": "Código promocional",
        "cta": "Registrarme con el código THD09",
        "cta_note": "Enlace de afiliado: escribe el código THD09 en el campo « Código promocional » si te lo piden.",
        "tg": "Unirse al canal de Telegram",
        "tg_banner_title": "📱 Únete al canal de Telegram",
        "tg_banner_text": "Pronósticos gratuitos, análisis y resultados · Código {promo_code} compartido diariamente",
        "toc": "Índice",
        "steps": "Cómo registrarse, paso a paso",
        "faq": "Preguntas frecuentes",
        "other": "Otras páginas",
        "bonus_title": "El bono THD09 de un vistazo",
        "home": "Inicio",
        "locale": "es_LA",
        "disclaimer": "BetandWin es un sitio de afiliado independiente, no el sitio oficial de BetWinner. Las ofertas, monedas, métodos de pago y condiciones pueden cambiar: solo vale la información que BetWinner muestra en el momento del registro. La normativa local sobre apuestas en línea varía según el país: infórmate sobre las reglas que se aplican donde vives.",
        "foot_links": "Países",
        "partners": "Enlace de afiliado BetWinner",
        "updated": LAST_UPDATED_ES,
        "comparison_title": "Sin código vs con THD09",
        "th_feature": "Elemento",
        "th_without": "Sin código",
        "th_with": "Con THD09",
    },
}


def comparison_fr(cur: str, wallets: str, welcome: str) -> list[tuple[str, str, str]]:
    """Tableau honnête Inscription directe vs Lien partenaire + THD09 (FR)."""
    return [
        (
            "Rattachement partenaire & code",
            "Aucun code (ajout impossible après coup)",
            f"Lien partenaire + code {CODE} dès l’inscription (valable aussi sur 1xBet)",
        ),
        (
            f"Bonus 1er dépôt sport ({cur})",
            f"Offre standard de la caisse ({cur})",
            f"{welcome} ; plafond exact en {cur} affiché à la caisse",
        ),
        (
            "Pack casino 4 dépôts (option casino)",
            "Choix sport ou casino à l’ouverture",
            f"Jusqu’à 1 500 € (équiv. {cur}) + 150 free spins sur 4 dépôts",
        ),
        (
            "Rechargement du jeudi",
            "Conditions promos standards",
            f"+100 % le jeudi (équiv. jusqu’à 100 € en {cur}, mise ×3 en 24 h)",
        ),
        (
            "Cashback hebdo sport",
            "Offre compte standard",
            "3 % chaque mardi sur pertes nettes éligibles (cotes ≥ 1,50)",
        ),
        (
            "Combiné du jour & Boutique promo",
            "Promos standards",
            "+10 % Accumulateur du Jour + points échangeables dès 100 pts + bonus anniversaire",
        ),
        (
            "Guides locaux & suivi",
            "Aucun suivi",
            f"Guides {wallets} en {cur} + pronos quotidiens sur Telegram",
        ),
    ]


def comparison_pt() -> list[tuple[str, str, str]]:
    return [
        (
            "Vínculo de parceiro & código",
            "Nenhum código (não dá para adicionar depois)",
            f"Link de parceiro + código {CODE} no cadastro (também válido na 1xBet)",
        ),
        (
            "Bônus 1º depósito esporte (MZN)",
            "Oferta padrão do caixa (MZN)",
            "100 % no 1º depósito em MZN (limite exibido no caixa)",
        ),
        (
            "Pacote cassino 4 depósitos",
            "Escolha esporte ou cassino na abertura",
            "Até 1 500 € (equiv. MZN) + 150 free spins em 4 depósitos",
        ),
        (
            "Recarga de quinta-feira",
            "Promoções padrão da conta",
            "+100 % na quinta (equiv. até 100 € em MZN, rollover ×3 em 24 h)",
        ),
        (
            "Cashback semanal esporte",
            "Oferta padrão da conta",
            "3 % às terças sobre perdas líquidas elegíveis (odds ≥ 1,50)",
        ),
        (
            "Acumulador do dia & loja promo",
            "Promoções padrão",
            "+10 % Acumulador do Dia + pontos trocáveis a partir de 100 pts + bônus de aniversário",
        ),
        (
            "Guias locais & acompanhamento",
            "Sem acompanhamento",
            "Guias em MZN + palpites diários no Telegram",
        ),
    ]


def comparison_es() -> list[tuple[str, str, str]]:
    return [
        (
            "Vínculo de afiliado & código",
            "Sin código (no se puede añadir después)",
            f"Enlace de afiliado + código {CODE} al registrarte (también válido en 1xBet)",
        ),
        (
            "Bono 1.er depósito deporte",
            "Oferta estándar de la caja",
            "100 % en el 1.er depósito (tope según tu moneda, mostrado en la caja)",
        ),
        (
            "Paquete casino 4 depósitos",
            "Elección deporte o casino al abrir",
            "Hasta 1 500 € (equiv.) + 150 free spins en 4 depósitos",
        ),
        (
            "Recarga de jueves",
            "Promos estándar de la cuenta",
            "+100 % los jueves (equiv. hasta 100 €, requisito ×3 en 24 h)",
        ),
        (
            "Cashback semanal deporte",
            "Oferta estándar de la cuenta",
            "3 % los martes sobre pérdidas netas elegibles (cuotas ≥ 1,50)",
        ),
        (
            "Combinada del día & tienda promo",
            "Promos estándar",
            "+10 % Acumulador del Día + puntos canjeables desde 100 pts + bono de cumpleaños",
        ),
        (
            "Guías locales & seguimiento",
            "Sin seguimiento",
            "Guías locales + tips diarios en Telegram",
        ),
    ]


@dataclass
class Page:
    key: str
    path: str
    lang: str
    hreflang: str
    s2: str
    title: str
    description: str
    h1: str
    lead: str
    image: str
    image_alt: str
    og_image: str
    bonus_rows: list
    sections: list
    steps: list
    faq: list
    status: str = "publish"
    nav_label: str = ""
    breadcrumb: str = ""
    extra: dict = field(default_factory=dict)
    comparison_table: list = field(default_factory=list)

    @property
    def url(self) -> str:
        return f"{SITE}{self.path}"

    @property
    def link(self) -> str:
        return tracked(self.s2)

    @property
    def ui(self) -> dict:
        return UI[self.lang]


# ------------------------------------------------------- blocs communs
BONUS_ROWS_FR = [
    ("1er dépôt sport", "Jusqu’à 200 % selon le pays (sinon 100 % standard)"),
    ("Chaque jeudi", "Rechargement +100 % (équiv. jusqu’à 100 €, mise ×3 en 24 h)"),
    ("Cashback sport", "3 % chaque mardi sur pertes nettes éligibles (cotes ≥ 1,50)"),
    ("Accumulateur du jour", "+10 % sur le combiné sélectionné"),
    ("Pack casino 4 dépôts", "Jusqu’à 1 500 € + 150 free spins"),
    ("Boutique & anniversaire", "Points échangeables dès 100 pts + bonus d’anniversaire"),
]
BONUS_ROWS_PT = [
    ("1º depósito esporte", "100 % no 1º depósito (limite exibido no caixa em MZN)"),
    ("Toda quinta-feira", "Recarga +100 % (equiv. até 100 €, rollover ×3 em 24 h)"),
    ("Cashback esporte", "3 % às terças sobre perdas líquidas elegíveis (odds ≥ 1,50)"),
    ("Acumulador do dia", "+10 % no acumulador selecionado"),
    ("Pacote cassino 4 depósitos", "Até 1 500 € + 150 free spins"),
    ("Loja & aniversário", "Pontos trocáveis a partir de 100 pts + bônus de aniversário"),
]
BONUS_ROWS_ES = [
    ("1.er depósito deporte", "100 % en el 1.er depósito (tope según tu moneda)"),
    ("Cada jueves", "Recarga +100 % (equiv. hasta 100 €, requisito ×3 en 24 h)"),
    ("Cashback deporte", "3 % los martes sobre pérdidas netas elegibles (cuotas ≥ 1,50)"),
    ("Acumulador del día", "+10 % en la combinada seleccionada"),
    ("Paquete casino 4 depósitos", "Hasta 1 500 € + 150 free spins"),
    ("Tienda & cumpleaños", "Puntos canjeables desde 100 pts + bono de cumpleaños"),
]

STEPS_FR = [
    "Clique sur le bouton « S’inscrire avec le code THD09 » de cette page : il t’envoie sur BetWinner avec mon lien partenaire (la page d’inscription s’ouvre directement).",
    "Choisis ta méthode d’inscription : numéro de téléphone (code reçu par SMS), e-mail, « en un clic » ou réseau social. Le téléphone est le plus rapide sur mobile.",
    "Sélectionne ton pays et ta devise avec soin : la devise du compte détermine les moyens de paiement proposés dans la caisse.",
    "Dans le champ « Code promo », saisis THD09 (s’il est déjà rempli par le lien, laisse-le tel quel) et choisis l’offre de bienvenue sportive si le formulaire te la propose.",
    "Valide l’inscription, puis complète ton profil dans « Profil personnel » : nom et téléphone confirmé sont demandés pour le retrait et pour recevoir le bonus.",
    "Dans « Mon compte », vérifie que l’option de participation aux offres bonus est activée : l’offre doit être acceptée avant le dépôt.",
    "Fais ton premier dépôt depuis l’onglet « Dépôt » : le bonus de bienvenue est crédité automatiquement quand les conditions du bonus sont remplies.",
]

STEPS_PT = [
    "Clique no botão « Cadastrar com o código THD09 » desta página: ele abre a BetWinner com o meu link de parceiro, direto na página de cadastro.",
    "Escolha o método de cadastro: telefone (código por SMS), e-mail, « em um clique » ou rede social. O telefone costuma ser o mais rápido no celular.",
    "Selecione o país e a moeda com atenção: a moeda da conta define os meios de pagamento exibidos no caixa.",
    "No campo « Código promocional », digite THD09 (se já vier preenchido pelo link, deixe como está) e escolha a oferta de boas-vindas esportiva, se o formulário a mostrar.",
    "Conclua o cadastro e complete o perfil em « Perfil pessoal »: nome e telefone confirmado são pedidos para o saque e para receber o bônus.",
    "Em « Minha conta », confira se a opção de participar das ofertas de bônus está ativa: a oferta precisa ser aceita antes do depósito.",
    "Faça o primeiro depósito na aba « Depósito »: o bônus de boas-vindas é creditado automaticamente quando as condições são cumpridas.",
]

STEPS_ES = [
    "Haz clic en el botón « Registrarme con el código THD09 » de esta página: abre BetWinner con mi enlace de afiliado, directo a la página de registro.",
    "Elige el método de registro: teléfono (código por SMS), correo electrónico, « en un clic » o red social. El teléfono suele ser lo más rápido en el móvil.",
    "Selecciona tu país y tu moneda con cuidado: la moneda de la cuenta define los métodos de pago que aparecen en la caja.",
    "En el campo « Código promocional » escribe THD09 (si el enlace ya lo rellenó, déjalo tal cual) y elige la oferta de bienvenida deportiva si el formulario te la muestra.",
    "Termina el registro y completa tu perfil en « Perfil personal »: nombre y teléfono confirmado se piden para retirar y para recibir el bono.",
    "En « Mi cuenta », comprueba que la opción de participar en las ofertas de bono esté activada: la oferta debe aceptarse antes del depósito.",
    "Haz tu primer depósito desde la pestaña « Depósito »: el bono de bienvenida se acredita automáticamente cuando se cumplen las condiciones.",
]

TERMS_FR = (
    "Conditions à connaître : d’après le guide officiel de BetWinner, le bonus de 1er dépôt est unique par client, "
    "exige un dépôt minimum, doit être accepté avant de déposer, et le bonus doit être joué 5 fois en paris combinés "
    "(au moins 3 sélections avec une cote de 1,40 ou plus) dans les 30 jours. Les retraits sont bloqués tant que la mise "
    "n’est pas réalisée. Ces règles peuvent varier selon le pays et l’offre : relis toujours les conditions affichées dans ton compte."
)
TERMS_PT = (
    "Condições a conhecer: segundo o guia oficial da BetWinner, o bônus de 1º depósito é único por cliente, exige um depósito "
    "mínimo, precisa ser aceito antes de depositar e deve ser apostado 5 vezes em apostas múltiplas (pelo menos 3 seleções com "
    "odd de 1,40 ou mais) em até 30 dias. Os saques ficam bloqueados enquanto o rollover não for cumprido. Essas regras podem variar "
    "conforme o país e a oferta: leia sempre as condições exibidas na sua conta."
)
TERMS_ES = (
    "Condiciones que conviene conocer: según la guía oficial de BetWinner, el bono del primer depósito es único por cliente, exige "
    "un depósito mínimo, debe aceptarse antes de depositar y hay que apostarlo 5 veces en apuestas combinadas (al menos 3 selecciones "
    "con cuota de 1,40 o más) en 30 días. Los retiros quedan bloqueados mientras no se cumpla el requisito. Estas reglas pueden variar "
    "según el país y la oferta: lee siempre las condiciones que aparecen en tu cuenta."
)

OFFER_BLURB_FR = (
    "Avec le code THD09, tu actives l’inscription partenaire BetandWin. Les offres vérifiées (guide officiel BetWinner, nov. 2026) "
    "incluent : bonus 1er dépôt sport (100 % standard international, jusqu’à 200 % selon certains pays africains), "
    "rechargement du jeudi +100 % (équiv. jusqu’à 100 €, mise ×3 en 24 h), cashback sport hebdomadaire 3 % (mardi, cotes ≥ 1,50), "
    "+10 % Accumulateur du jour, pack casino jusqu’à 1 500 € + 150 free spins sur 4 dépôts, boutique de codes promo et bonus d’anniversaire. "
    "Le joueur choisit UN seul bonus de bienvenue (sport OU casino). Les plafonds exacts dans ta devise s’affichent dans la caisse à l’inscription."
)


def _faq_common_fr(name: str, cur: str) -> list:
    return [
        (
            f"Quel est le code promo BetWinner à utiliser {name} ?",
            f"Le code est {CODE}. Tu peux l’entrer dans le champ « Code promo » du formulaire d’inscription, ou simplement passer par le bouton de cette page, "
            "dont le lien partenaire associe ton inscription au code.",
        ),
        (
            "Le code THD09 fonctionne-t-il aussi sur 1xBet ?",
            f"Oui, le code {CODE} est également valide sur 1xBet. Cette page se concentre sur BetWinner, qui est le partenaire principal, mais tu peux utiliser le même code sur 1xBet si tu préfères.",
        ),
    ]


# ------------------------------------------------------------------ PILIER FR
def _pillar() -> Page:
    s2 = "code-promo-betwinner"
    wallets = "Orange Money, MTN, Wave, Moov, Airtel / M-Pesa"
    return Page(
        key="pillar", path="/code-promo-betwinner", lang="fr", hreflang="fr", s2=s2,
        title="Code promo BetWinner THD09 2026 : bonus et inscription",
        description="Code promo BetWinner THD09 : bonus 1er dépôt jusqu’à 200 % selon le pays, 100 % le jeudi, 3 % cashback hebdo sport. Inscription pas à pas, mobile money Afrique, FAQ 2026.",
        h1="Code promo BetWinner THD09",
        lead=("Le code promo BetWinner THD09 est le code partenaire du canal BetandWin. Cette page explique ce que contient l’offre de bienvenue, "
              "comment t’inscrire sans te tromper, comment déposer et retirer avec ton mobile money en Afrique francophone, et ce qu’il faut "
              "vérifier avant de valider."),
        image="bonus-fr",
        image_alt="Visuel BetWinner : bonus 1er dépôt jusqu’à 200 % selon le pays, 100 % le jeudi, cashback 3 %, code promo THD09",
        og_image="og-fr.jpg", bonus_rows=BONUS_ROWS_FR,
        sections=[
            {"h2": "Le bonus BetWinner avec THD09, expliqué simplement", "p": [
                OFFER_BLURB_FR,
                "Le plafond et le dépôt minimum dépendent de ta devise et sont affichés par BetWinner au moment de l’inscription ; "
                "je ne les invente pas ici parce qu’ils changent d’un pays à l’autre.",
                f"À noter : le code {CODE} est également valide sur 1xBet. Cette page se concentre sur BetWinner, mais tu peux utiliser le même code sur 1xBet si c’est ta préférence.",
                "Les promotions du jeudi et le cashback hebdomadaire s’appliquent selon les conditions de la promotion en cours : "
                "consulte la rubrique « Promotions » de ton compte pour connaître le plafond, le dépôt minimum et les dates.",
                TERMS_FR,
            ]},
            {"h2": "Comment utiliser le code promo THD09", "p": [
                "Un code promo se saisit pendant l’inscription, avant de valider le formulaire. Sur un compte déjà créé, il n’est en général plus possible d’en ajouter un après coup, "
                "donc si tu as déjà un compte BetWinner, ce code ne concerne probablement pas ton compte actuel.",
                "Le plus sûr est de passer par le bouton de cette page : l’ouverture se fait directement sur la page d’inscription et ton inscription est rattachée au code partenaire.",
            ]},
            {"h2": "Déposer et retirer avec le mobile money", "p": [
                "En Afrique francophone, la grande majorité des joueurs utilisent un portefeuille mobile. Les moyens proposés dépendent du pays et de la devise du compte ; "
                "la liste exacte s’affiche dans l’onglet « Dépôt » une fois connecté. Les guides pays de BetWinner citent notamment :",
            ], "ul": [
                "Côte d’Ivoire : Orange Money, MTN Mobile Money, Wave, Moov Money (selon la caisse).",
                "Cameroun : MTN Mobile Money et Orange Money.",
                "Sénégal : Orange Money et Free Money.",
                "Burkina Faso : Wave et Moov Money.",
                "Mali : Orange Money et Moov Money.",
                "RD Congo : Airtel Money et Vodacom M-Pesa.",
            ]},
            {"h2": "Dépôt : les bons réflexes", "p": [
                "Pour déposer : onglet « Dépôt », choix du moyen de paiement, montant (le minimum est indiqué pour chaque moyen), confirmation sur ton téléphone avec ton code mobile money. "
                "Les dépôts sont en général crédités immédiatement. Utilise un compte mobile money à ton nom : c’est ce qui évite les blocages au retrait.",
            ]},
            {"h2": "Retrait : vérification et délais", "p": [
                "Pour retirer : onglet « Retirer des fonds », choix du moyen, montant, confirmation. Le premier retrait demande une vérification d’identité (pièce d’identité valide et, selon les cas, "
                "preuve liée au moyen de paiement). Le délai dépend du moyen choisi : le mobile money est plus rapide que la carte bancaire, mais aucun délai n’est garanti. "
                "Si un bonus est actif, la condition de mise doit être remplie avant de pouvoir retirer.",
                "Astuce : retire vers le même moyen que celui utilisé pour déposer, et garde une capture d’écran de la demande.",
            ]},
            {"h2": "Pages par pays", "p": [
                "Chaque pays a ses moyens de paiement, sa devise et ses habitudes de paris. Choisis ton pays pour une page détaillée :",
            ], "links": "countries"},
        ],
        steps=STEPS_FR,
        faq=[
            ("Le code THD09 fonctionne-t-il aussi sur 1xBet ?", f"Oui, le code {CODE} est également valide sur 1xBet. Cette page se concentre sur BetWinner, qui est le partenaire principal, mais tu peux utiliser le même code sur 1xBet si tu préfères."),
            ("Quel est le code promo BetWinner ?", f"Le code promo du canal BetandWin est {CODE}. Saisis-le dans le champ « Code promo » à l’inscription ou passe par le bouton de cette page."),
            ("Que donne le code THD09 ?", "THD09 rattache ton inscription au canal partenaire. Les offres vérifiées incluent le bonus 1er dépôt (100 % standard, jusqu’à 200 % selon certains pays), le rechargement du jeudi +100 %, le cashback sport 3 %, l’accumulateur du jour +10 %, le pack casino 4 dépôts, la boutique promo et le bonus d’anniversaire. Les plafonds exacts s’affichent dans ta devise sur BetWinner."),
            ("Puis-je mettre le code après l’inscription ?", "Non : un code promo se saisit pendant l’inscription. Sur un compte déjà créé, il n’est en général plus possible d’en ajouter un."),
            ("Faut-il accepter le bonus avant de déposer ?", "Oui. D’après le guide BetWinner, l’offre doit être acceptée avant le dépôt, sinon le bonus n’est pas crédité."),
            ("Comment retirer mes gains avec Orange Money, MTN, Wave ou Moov ?", "Onglet « Retirer des fonds », choisis ton moyen mobile money, saisis le montant et ton numéro, puis confirme. La première fois, une vérification d’identité est demandée, et la condition de mise du bonus doit être remplie s’il est actif."),
            ("Quels sont les frais de dépôt ?", "BetWinner indique chercher à ne pas facturer les dépôts ; ton opérateur mobile money peut en revanche appliquer ses propres frais. Vérifie le détail avant de confirmer."),
            ("BetandWin est-il le site officiel de BetWinner ?", "Non. BetandWin est un site d’affilié indépendant : il présente l’offre et te redirige vers BetWinner. Les informations officielles sont celles affichées sur BetWinner."),
        ],
        nav_label="Code promo BetWinner", breadcrumb="Code promo BetWinner THD09",
        comparison_table=comparison_fr("ta devise", wallets, "Jusqu’à 200 % selon le pays (ou 100 % standard)"),
    )


# ------------------------------------------------------------- PAGES PAYS FR
# welcome_label: texte pour le tableau de comparaison / section bonus
COUNTRIES = [
    dict(
        slug="cote-divoire", name="Côte d’Ivoire", loc="en Côte d’Ivoire", flag="🇨🇮", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-CI", status="publish",
        title="Code promo BetWinner Côte d’Ivoire THD09 2026 : bonus et mobile money",
        desc="Code promo BetWinner Côte d’Ivoire 2026 : THD09. Bonus 1er dépôt jusqu’à 200 % selon le pays, inscription en XOF, dépôt et retrait Orange Money, MTN, Wave et Moov Money.",
        lead="Tu joues depuis Abidjan, Bouaké ou San-Pédro ? Voici comment utiliser le code promo BetWinner THD09 en Côte d’Ivoire, avec ton compte en francs CFA et ton mobile money.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact en XOF affiché à la caisse)",
        local=[
            ("BetWinner en Côte d’Ivoire : ce qu’on peut vérifier", [
                "BetWinner dispose d’un domaine local .ci, et l’opérateur figure dans la liste des opérateurs publiée par l’ARJH, l’autorité ivoirienne des jeux (société DIGITAL FUTURE LLC, marque Betwinner) lors de notre vérification de novembre 2026. C’est un des marchés francophones les mieux documentés pour BetWinner.",
                "Le compte se crée en francs CFA (XOF) : choisis cette devise à l’inscription pour voir apparaître les moyens de paiement locaux.",
            ]),
            ("Orange Money, MTN, Wave, Moov : lequel choisir ?", [
                "Les guides citent quatre portefeuilles pour les comptes ivoiriens : Orange Money, MTN Mobile Money (MoMo), Wave et Moov Money. Wave est souvent apprécié pour sa simplicité, Orange Money et MTN pour leur large couverture. "
                "Le plus pratique est de retirer vers le même portefeuille que celui utilisé au dépôt : cela évite des demandes de justificatifs supplémentaires.",
                "Le délai de crédit dépend de l’étape de contrôle de BetWinner puis de l’opérateur ; aucun délai n’est garanti. Les frais éventuels de l’opérateur (retrait cash, transfert) sont à vérifier côté Orange, MTN, Wave ou Moov.",
            ]),
            ("Les paris qui intéressent les joueurs ivoiriens", [
                "Les Éléphants, vainqueurs de la CAN 2023 organisée à domicile, restent la référence, mais la majorité des mises porte sur les championnats européens (Ligue 1, Premier League, Liga) et sur la Ligue des champions. "
                "Au pays, le championnat de Ligue 1 ivoirienne avec l’ASEC Mimosas et l’Africa Sports attire aussi les pronostics du week-end.",
                "Quelle que soit la compétition, l’offre de bienvenue ne garantit aucun gain : elle ajoute du solde de jeu, soumis à une condition de mise.",
            ]),
        ],
        faq=[
            ("BetWinner est-il accessible en Côte d’Ivoire ?", "Oui : BetWinner propose un domaine local .ci et figure dans la liste des opérateurs de l’ARJH consultée en novembre 2026. Vérifie toujours l’adresse officielle affichée avant de saisir tes informations."),
            ("Peut-on déposer avec Wave ou Orange Money en Côte d’Ivoire ?", "Les guides BetWinner et les pages d’aide ivoiriennes citent Orange Money, MTN MoMo, Wave et Moov Money pour les comptes en XOF. La liste exacte dépend de ta caisse."),
            ("Quelle devise choisir pour le bonus ?", "Le franc CFA (XOF) est la devise naturelle pour un joueur en Côte d’Ivoire : le bonus et son plafond sont alors exprimés en XOF dans la caisse."),
        ],
    ),
    dict(
        slug="cameroun", name="Cameroun", loc="au Cameroun", flag="🇨🇲", cur="XAF", cur_name="franc CFA (XAF)", hl="fr-CM", status="publish",
        title="Code promo BetWinner Cameroun THD09 2026 : bonus 200 % et MTN MoMo",
        desc="Code promo BetWinner Cameroun 2026 : THD09. Bonus de 200 % au 1er dépôt (marché vérifié), compte en XAF, dépôt et retrait par MTN Mobile Money et Orange Money.",
        lead="À Douala, Yaoundé, Garoua ou Bafoussam : voici comment profiter du code promo BetWinner THD09 au Cameroun, avec un compte en francs CFA (XAF) et MTN MoMo ou Orange Money.",
        welcome="Jusqu’à 200 % au 1er dépôt (plafond exact en XAF affiché à la caisse)",
        local=[
            ("BetWinner au Cameroun : les repères", [
                "BetWinner propose un domaine local .cm. Selon des sources secondaires, l’opérateur serait enregistré auprès du ministère de l’Administration territoriale (autorisation n° 000036 de 2021, DIGITAL LAB LIMITED BETWINNER S.A.) ; ce point reste moins solide que pour la Côte d’Ivoire, d’où l’intérêt de lire les conditions affichées sur le site.",
                "La devise du compte est le franc CFA de la zone CEMAC (XAF), différent du XOF utilisé en Afrique de l’Ouest : ne confonds pas les deux au moment de choisir ta devise.",
            ]),
            ("MTN Mobile Money et Orange Money au Cameroun", [
                "Le guide BetWinner pour le Cameroun cite MTN Mobile Money et Orange Money parmi les moyens de paiement, aux côtés des cartes et des portefeuilles électroniques. "
                "Dépose depuis le numéro enregistré à ton nom, et garde ce numéro pour le retrait.",
                "Les minimums de dépôt et de retrait en XAF sont affichés directement dans la caisse pour chaque moyen ; ils sont modifiés de temps en temps, donc fie-toi à l’écran plutôt qu’à un article.",
            ]),
            ("Football et paris au Cameroun", [
                "Les Lions Indomptables, cinq fois champions d’Afrique, font vibrer tout le pays, et l’Elite One (Coton Sport de Garoua, Canon de Yaoundé) a ses propres amateurs de pronostics. "
                "Beaucoup de joueurs camerounais suivent aussi la Ligue des champions et les grands championnats européens en direct.",
                "Le bonus de bienvenue augmente ton solde de départ mais ne change pas les cotes.",
            ]),
        ],
        faq=[
            ("Quel moyen mobile money utiliser pour BetWinner au Cameroun ?", "MTN Mobile Money et Orange Money sont cités dans le guide BetWinner Cameroun. Choisis celui dont le numéro est à ton nom."),
            ("XAF ou XOF : quelle devise pour un compte camerounais ?", "Le Cameroun utilise le franc CFA CEMAC (XAF). C’est la devise à sélectionner pour voir les moyens de paiement locaux."),
            ("Le code THD09 fonctionne-t-il aussi avec l’application ?", "Le code se saisit à l’inscription, sur le site mobile ou dans l’application. Le plus simple est de t’inscrire via le bouton de cette page puis de télécharger l’application ensuite."),
        ],
    ),
    dict(
        slug="senegal", name="Sénégal", loc="au Sénégal", flag="🇸🇳", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-SN", status="publish",
        title="Code promo BetWinner Sénégal THD09 2026 : bonus 200 % et Orange Money",
        desc="Code promo BetWinner Sénégal 2026 : THD09. Bonus de 200 % au 1er dépôt (marché vérifié), compte en XOF, dépôt et retrait par Orange Money et Free Money.",
        lead="De Dakar à Thiès, Saint-Louis ou Touba : voici comment utiliser le code promo BetWinner THD09 au Sénégal, avec un compte en francs CFA et Orange Money ou Free Money.",
        welcome="Jusqu’à 200 % au 1er dépôt (plafond exact en XOF affiché à la caisse)",
        local=[
            ("BetWinner au Sénégal : ce qu’il faut savoir avant de t’inscrire", [
                "BetWinner propose un domaine local .sn. Le cadre juridique des jeux d’argent en ligne est particulier au Sénégal : la LONASE publie une liste de plateformes autorisées et qualifie les autres de non autorisées. À la date de notre vérification (novembre 2026), nous n’avons pas pu confirmer la correspondance entre BetWinner et le nom présent sur cette liste.",
                "Concrètement : renseigne-toi sur la réglementation sénégalaise avant de t’inscrire. Cette page présente l’offre, elle ne remplace pas un avis juridique.",
            ]),
            ("Orange Money et Free Money pour déposer et retirer", [
                "Le guide BetWinner Sénégal indique Orange Money (le service le plus utilisé) et Free Money pour les dépôts et les retraits en francs CFA, en plus des cartes bancaires et des portefeuilles électroniques. "
                "Le dépôt se confirme sur ton téléphone avec ton code secret ; le retrait suit la même logique, après la vérification d’identité du premier retrait.",
                "Pour éviter les refus, utilise un numéro enregistré à ton nom et le même moyen pour déposer et retirer.",
            ]),
            ("Les paris populaires au Sénégal", [
                "Les Lions de la Teranga, champions d’Afrique 2021, concentrent l’attention à chaque rassemblement, mais les joueurs sénégalais misent surtout sur les championnats européens et sur la Ligue des champions. "
                "Le championnat local de Ligue 1 offre aussi des rencontres suivies le week-end.",
                "Aucune offre de bienvenue ne garantit de gagner : elle augmente le solde de départ sous conditions de mise.",
            ]),
        ],
        faq=[
            ("Peut-on déposer avec Orange Money au Sénégal sur BetWinner ?", "Oui, Orange Money est cité en premier dans le guide BetWinner Sénégal, avec Free Money. La caisse affiche les options exactes pour ton compte."),
            ("BetWinner est-il sur la liste de la LONASE ?", "Nous n’avons pas pu confirmer que BetWinner correspond au nom présent sur la liste LONASE de juillet 2026. Consulte la liste officielle et la réglementation avant de t’inscrire."),
            ("Quelle devise choisir au Sénégal ?", "Le franc CFA (XOF). Le bonus et les moyens de paiement locaux apparaissent dans cette devise."),
        ],
        risk="medium",
    ),
    dict(
        slug="burkina-faso", name="Burkina Faso", loc="au Burkina Faso", flag="🇧🇫", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-BF", status="publish",
        title="Code promo BetWinner Burkina Faso THD09 2026 : bonus et mobile money",
        desc="Code promo BetWinner Burkina Faso 2026 : THD09. Bonus 1er dépôt jusqu’à 200 % selon le pays, compte en XOF, dépôt et retrait par Wave et Moov Money.",
        lead="À Ouagadougou, Bobo-Dioulasso ou Koudougou : voici comment utiliser le code promo BetWinner THD09 au Burkina Faso, avec un compte en francs CFA et Wave ou Moov Money.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact en XOF affiché à la caisse)",
        local=[
            ("BetWinner au Burkina Faso : les faits", [
                "BetWinner dispose d’une page dédiée au Burkina Faso dans son guide officiel, signe que le marché est servi. Nous n’avons toutefois trouvé aucune licence locale burkinabè : l’opérateur s’appuie sur sa licence de Curaçao (Prevailer B.V., octroyée le 28 mars 2025). Cette absence de licence locale est un point à connaître avant de t’inscrire.",
                "La devise est le franc CFA de l’UEMOA (XOF).",
            ]),
            ("Wave et Moov Money au Burkina Faso", [
                "Parmi les moyens de paiement locaux cités par le guide BetWinner pour le Burkina Faso figurent Wave et Moov Money, à côté des cartes bancaires, des portefeuilles électroniques et d’autres solutions. "
                "Wave a l’avantage de la simplicité à la saisie du montant ; Moov Money convient si c’est ton opérateur principal.",
                "Vérifie dans la caisse les montants minimum et maximum de chaque moyen, ils sont affichés en XOF avant toute confirmation.",
            ]),
            ("Les Étalons et les paris du week-end", [
                "Les Étalons, finalistes de la CAN 2013, suscitent chaque fois un fort engouement, notamment à Ouagadougou et à Bobo-Dioulasso, où les maquis diffusent les grands matchs. "
                "Les joueurs burkinabè suivent surtout les championnats européens et la Ligue des champions ; le championnat national et la Coupe du Faso s’y ajoutent.",
                "Le bonus de bienvenue ne rend aucun pari gagnant : c’est un surplus de solde soumis à conditions de mise.",
            ]),
        ],
        faq=[
            ("Wave fonctionne-t-il sur BetWinner au Burkina Faso ?", "Wave est cité dans le guide BetWinner pour le Burkina Faso, avec Moov Money. La disponibilité exacte se vérifie dans la caisse de ton compte en XOF."),
            ("BetWinner a-t-il une licence au Burkina Faso ?", "Nous n’avons trouvé aucune licence locale. BetWinner met en avant sa licence de Curaçao. Informe-toi sur les règles applicables chez toi."),
            ("Comment retirer vers Moov Money ?", "Onglet « Retirer des fonds », choisis Moov Money si l’option apparaît, entre ton numéro et le montant, puis confirme. La vérification d’identité du premier retrait est obligatoire."),
        ],
    ),
    dict(
        slug="rd-congo", name="RD Congo", loc="en RD Congo", flag="🇨🇩", cur="CDF / USD", cur_name="franc congolais (CDF) ou dollar (USD)", hl="fr-CD", status="publish",
        title="Code promo BetWinner RDC THD09 2026 : bonus, Airtel et M-Pesa",
        desc="Code promo BetWinner RD Congo 2026 : THD09. Bonus et mobile money, compte en CDF ou USD, dépôt et retrait par Airtel Money et Vodacom M-Pesa.",
        lead="À Kinshasa, Lubumbashi, Goma ou Mbuji-Mayi : voici comment utiliser le code promo BetWinner THD09 en RD Congo, avec Airtel Money ou M-Pesa.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact en CDF/USD affiché à la caisse)",
        local=[
            ("BetWinner en RD Congo : ce qui est établi", [
                "BetWinner dispose d’un domaine local .cd et d’une page RDC dans son guide officiel. En revanche, aucune licence de jeu congolaise n’a pu être vérifiée lors de notre contrôle de novembre 2026 (seul un numéro de registre de commerce est cité). Prends cette information en compte avant de t’inscrire.",
                "Le guide indique des comptes en franc congolais (CDF), en euro, en dollar américain (USD) ou en cryptomonnaies ; pour la plupart des joueurs, le choix se fait entre CDF et USD.",
            ]),
            ("Airtel Money et Vodacom M-Pesa", [
                "Le guide BetWinner RDC présente six options principales de dépôt et de retrait, dont Airtel Money et Vodacom M-Pesa, avec des limites distinctes en CDF pour chaque moyen. "
                "Les minimums évoluent : lis le minimum affiché avant de confirmer.",
                "Si tu joues en USD, regarde si le moyen de paiement choisi accepte cette devise : le cours de change appliqué par l’opérateur est à vérifier avant le transfert.",
            ]),
            ("Les Léopards, le TP Mazembe et les paris en RDC", [
                "Les Léopards, deux fois champions d’Afrique (1968 et 1974), et les clubs TP Mazembe de Lubumbashi et AS Vita Club de Kinshasa alimentent des discussions de pronostics toute l’année. "
                "Comme ailleurs, les championnats européens et la Ligue des champions concentrent la plupart des mises.",
                "Aucune promotion ne garantit de gain.",
            ]),
        ],
        faq=[
            ("Peut-on utiliser M-Pesa sur BetWinner en RDC ?", "Le guide BetWinner RDC cite Vodacom M-Pesa et Airtel Money. Confirme la disponibilité dans la caisse de ton compte."),
            ("CDF ou USD pour le compte ?", "Les deux sont proposés. Choisis la devise dans laquelle tu veux déposer et retirer, car elle détermine les moyens de paiement et le bonus affichés."),
            ("BetWinner est-il autorisé en RDC ?", "Nous n’avons pas pu vérifier de licence congolaise. Informe-toi sur la réglementation applicable avant de t’inscrire."),
        ],
        risk="medium",
    ),
    dict(
        slug="mali", name="Mali", loc="au Mali", flag="🇲🇱", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-ML", status="publish",
        title="Code promo BetWinner Mali THD09 2026 : bonus, Orange et Moov",
        desc="Code promo BetWinner Mali 2026 : THD09. Bonus et mobile money, compte en XOF, dépôt et retrait par Orange Money et Moov Money.",
        lead="À Bamako, Sikasso, Ségou ou Kayes : voici comment utiliser le code promo BetWinner THD09 au Mali, avec un compte en francs CFA et Orange Money ou Moov Money.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact en XOF affiché à la caisse)",
        local=[
            ("BetWinner au Mali : le contexte", [
                "BetWinner a une page Mali dans son guide officiel. Aucune licence malienne n’a été trouvée lors de notre vérification de novembre 2026 ; l’opérateur met en avant sa licence de Curaçao. Comme pour tout opérateur offshore, vérifie les règles qui s’appliquent chez toi.",
                "Le compte se crée en francs CFA (XOF), ce qui évite les pertes de change sur les dépôts et retraits locaux.",
            ]),
            ("Orange Money et Moov Money au Mali", [
                "Le guide BetWinner Mali liste Orange Money et Moov Money comme moyens locaux. Les minimums et délais exacts s’affichent dans la caisse pour chaque moyen. "
                "Les cartes bancaires sont plus lentes au retrait (plusieurs jours possibles).",
                "Utilise un numéro à ton nom et attends la confirmation sur ton téléphone avant de quitter la page de paiement.",
            ]),
            ("Les Aigles et les paris au Mali", [
                "Les Aigles du Mali mobilisent les supporters à chaque CAN, et le championnat local (Stade Malien, Djoliba AC) passionne Bamako. Comme dans les autres pays, la majorité des paris concerne cependant les grands championnats européens et la Ligue des champions.",
                "Retiens que le bonus est un complément de solde conditionné, pas une assurance de gain.",
            ]),
        ],
        faq=[
            ("Quels moyens mobile money pour BetWinner au Mali ?", "Orange Money et Moov Money sont cités par le guide BetWinner Mali. La caisse de ton compte confirme les options disponibles."),
            ("Y a-t-il une licence malienne pour BetWinner ?", "Aucune licence locale n’a été trouvée. BetWinner indique une licence de Curaçao. Informe-toi sur la réglementation locale."),
            ("Combien de temps dure un retrait Orange Money ?", "Le guide parle de l’ordre de quelques minutes à quelques dizaines de minutes après approbation, mais aucun délai n’est garanti ; la première demande exige une vérification d’identité."),
        ],
        risk="medium",
    ),
    dict(
        slug="togo", name="Togo", loc="au Togo", flag="🇹🇬", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-TG", status="publish",
        title="Code promo BetWinner Togo THD09 2026 : bonus et mobile money",
        desc="Code promo BetWinner Togo 2026 : THD09. Offre de bienvenue et mobile money (Flooz, T-Money selon la caisse), compte en XOF, inscription pas à pas.",
        lead="À Lomé, Kara, Sokodé ou Atakpamé : voici comment utiliser le code promo BetWinner THD09 depuis le Togo, avec un compte en francs CFA.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact en XOF affiché à la caisse)",
        local=[
            ("BetWinner au Togo : disponibilité et cadre local", [
                "Au Togo, le jeu d’argent est encadré par la LONATO. Lors de notre vérification de novembre 2026, aucune autorisation togolaise de BetWinner n’a été trouvée ; le domaine betwinner.tg n’est pas un site officiel mais un site d’affilié. Les conditions de BetWinner ne listent toutefois pas le Togo parmi les territoires interdits.",
                "Cette page est rédigée de façon factuelle, sans promettre de licence locale. Vérifie la disponibilité et la réglementation qui s’applique chez toi avant de t’inscrire.",
            ]),
            ("Mobile money au Togo", [
                "Les deux grands portefeuilles du pays sont Flooz (Moov Africa) et T-Money (Togocom). Leur présence dans la caisse BetWinner n’a pas pu être vérifiée depuis l’extérieur : regarde l’onglet « Dépôt » de ton compte en XOF pour savoir lesquels sont proposés.",
            ]),
            ("Les Éperviers et les pronostics", [
                "Les Éperviers, la sélection nationale, et le championnat de Lomé et de Kara attirent un public fidèle, mais les paris portent surtout sur les compétitions européennes et la Ligue des champions.",
            ]),
        ],
        faq=[
            ("BetWinner est-il accessible depuis le Togo ?", "Le Togo ne figure pas parmi les pays interdits par les conditions de BetWinner, mais nous n’avons trouvé aucune autorisation togolaise. Informe-toi sur la réglementation de la LONATO."),
            ("Quel mobile money utiliser au Togo ?", "Flooz et T-Money sont les portefeuilles locaux ; leur disponibilité dans la caisse BetWinner s’affiche une fois connecté."),
        ],
        risk="high",
    ),
    dict(
        slug="benin", name="Bénin", loc="au Bénin", flag="🇧🇯", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-BJ", status="publish",
        title="Code promo BetWinner Bénin THD09 2026 : bonus et mobile money",
        desc="Code promo BetWinner Bénin 2026 : THD09. Offre de bienvenue et mobile money (MTN MoMo, Moov Money selon la caisse), compte en XOF.",
        lead="À Cotonou, Porto-Novo, Parakou ou Abomey-Calavi : voici comment utiliser le code promo BetWinner THD09 depuis le Bénin, avec un compte en francs CFA.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact en XOF affiché à la caisse)",
        local=[
            ("BetWinner au Bénin : disponibilité et cadre local", [
                "Au Bénin, les jeux de hasard sont encadrés par la Loterie nationale du Bénin (LNB). Aucune autorisation béninoise de BetWinner n’a été trouvée lors de notre vérification de novembre 2026, et le domaine betwinner.bj est un site d’affilié, pas le site officiel.",
                "Vérifie la disponibilité et la réglementation locale avant de t’inscrire.",
            ]),
            ("Mobile money au Bénin", [
                "MTN MoMo et Moov Money sont les portefeuilles les plus utilisés. Leur présence dans la caisse BetWinner s’affiche dans l’onglet « Dépôt » une fois connecté ; elle n’a pas pu être vérifiée de l’extérieur.",
            ]),
            ("Les Guépards et les paris", [
                "Les Guépards, la sélection béninoise, ont leur public à Cotonou ; les mises se concentrent toutefois sur les championnats européens et la Ligue des champions.",
            ]),
        ],
        faq=[
            ("BetWinner est-il accessible depuis le Bénin ?", "Le Bénin ne figure pas parmi les pays interdits par les conditions de BetWinner, mais aucune autorisation béninoise n’a été trouvée. Vérifie la réglementation de la LNB."),
            ("Quel mobile money au Bénin ?", "MTN MoMo et Moov Money sont les plus répandus ; la caisse BetWinner indique ceux qui sont disponibles pour ton compte."),
        ],
        risk="high",
    ),
    dict(
        slug="guinee", name="Guinée", loc="en Guinée", flag="🇬🇳", cur="GNF", cur_name="franc guinéen (GNF)", hl="fr-GN", status="publish",
        title="Code promo BetWinner Guinée THD09 2026 : bonus et Orange Money",
        desc="Code promo BetWinner Guinée 2026 : THD09. Offre de bienvenue, compte en GNF ou autre devise, mobile money Orange et MTN selon la caisse.",
        lead="À Conakry, Kankan, Labé ou Nzérékoré : voici comment utiliser le code promo BetWinner THD09 depuis la Guinée.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact affiché à la caisse)",
        local=[
            ("BetWinner en Guinée : ce qu’il faut vérifier", [
                "La Guinée n’est pas exclue par les conditions générales de BetWinner. En revanche, il n’y a ni domaine local, ni page pays dans le guide officiel, ni licence locale vérifiée lors de notre contrôle de novembre 2026. "
                "Vérifie directement sur le site officiel la disponibilité du marché et les règles qui s’appliquent chez toi avant de t’inscrire.",
            ]),
            ("Mobile money en Guinée", [
                "Orange Money et MTN MoMo sont les portefeuilles les plus utilisés dans le pays. Leur disponibilité sur BetWinner n’a pas pu être vérifiée depuis l’extérieur : regarde l’onglet « Dépôt » une fois connecté.",
            ]),
            ("Le Syli national et les paris", [
                "Le Syli national et le championnat guinéen intéressent les passionnés, mais les paris portent d’abord sur les compétitions européennes.",
            ]),
        ],
        faq=[
            ("BetWinner fonctionne-t-il en Guinée ?", "La Guinée n’est pas exclue par les conditions de BetWinner, mais nous n’avons trouvé ni domaine local ni page pays officielle. Vérifie directement sur le site."),
            ("Quelle devise en Guinée ?", "Le franc guinéen (GNF) si la caisse le propose ; sinon une devise internationale comme l’USD ou l’EUR."),
        ],
        risk="high",
    ),
    dict(
        slug="niger", name="Niger", loc="au Niger", flag="🇳🇪", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-NE", status="publish",
        title="Code promo BetWinner Niger THD09 2026 : bonus et mobile money",
        desc="Code promo BetWinner Niger 2026 : THD09. Bonus et mobile money, compte en XOF, inscription pas à pas, Orange Money / Moov / Airtel selon la caisse.",
        lead="À Niamey, Zinder, Maradi ou Agadez : voici comment utiliser le code promo BetWinner THD09 depuis le Niger, avec un compte en francs CFA.",
        welcome="Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact en XOF affiché à la caisse)",
        local=[
            ("BetWinner au Niger : les faits", [
                "Le Niger figure dans les marchés où BetWinner n’est pas explicitement interdit par ses conditions générales. Toutefois, aucune licence locale nigérienne n’a été trouvée lors de notre vérification de novembre 2026. L’opérateur s’appuie sur sa licence de Curaçao.",
                "La devise est le franc CFA de l’UEMOA (XOF), la même qu’en Côte d’Ivoire, au Sénégal et au Burkina Faso.",
            ]),
            ("Mobile money au Niger", [
                "Au Niger, les principaux portefeuilles sont Orange Money, Moov Money et Airtel Money. Leur disponibilité dans la caisse BetWinner s’affiche dans l’onglet « Dépôt » une fois ton compte créé en XOF.",
                "Utilise un numéro mobile money enregistré à ton nom pour éviter les blocages au retrait, et garde une capture d’écran de chaque transaction.",
            ]),
            ("Le Mena et les paris au Niger", [
                "Le Mena, la sélection nationale, mobilise les supporters à chaque grande compétition. Comme ailleurs, la majorité des paris porte sur les championnats européens et la Ligue des champions.",
                "Le bonus de bienvenue est un complément de solde soumis à conditions de mise ; il ne garantit aucun gain.",
            ]),
        ],
        faq=[
            ("BetWinner est-il accessible depuis le Niger ?", "Le Niger ne figure pas parmi les pays interdits par les conditions de BetWinner, mais aucune licence locale n’a été trouvée. Informe-toi sur la réglementation applicable."),
            ("Quel mobile money au Niger ?", "Orange Money, Moov Money et Airtel Money sont les portefeuilles les plus répandus. La caisse BetWinner indique ceux qui sont disponibles pour ton compte en XOF."),
            ("Le code THD09 fonctionne-t-il au Niger ?", "Oui, le code THD09 est valable pour tous les comptes BetWinner, y compris ceux créés depuis le Niger. Saisis-le à l’inscription ou passe par le lien de cette page."),
        ],
        risk="medium",
    ),
]


WALLETS = {
    "cote-divoire": "Orange Money, MTN MoMo, Wave ou Moov Money",
    "cameroun": "MTN MoMo ou Orange Money",
    "senegal": "Orange Money ou Free Money",
    "burkina-faso": "Wave ou Moov Money",
    "rd-congo": "Airtel Money ou Vodacom M-Pesa",
    "mali": "Orange Money ou Moov Money",
    "niger": "Orange Money, Moov Money ou Airtel Money",
    "togo": "Flooz ou T-Money (si proposés)",
    "benin": "MTN MoMo ou Moov Money (si proposés)",
    "guinee": "Orange Money ou MTN MoMo (si proposés)",
}


def _country_steps(c: dict) -> list:
    st = list(STEPS_FR)
    w = WALLETS[c["slug"]]
    st[2] = (f"Sélectionne {c['name']} comme pays et {c['cur_name']} comme devise : la devise du compte détermine les moyens de paiement proposés dans la caisse, "
             f"et c’est elle qui fait apparaître {w}.")
    st[6] = (f"Fais ton premier dépôt depuis l’onglet « Dépôt », par exemple avec {w} : tu confirmes sur ton téléphone avec ton code secret, "
             "puis le bonus de bienvenue est crédité automatiquement quand les conditions du bonus sont remplies.")
    return st


def _country_page(c: dict) -> Page:
    name, loc = c["name"], c["loc"]
    slug = c["slug"]
    s2 = f"code-promo-betwinner-{slug}"
    wallets = WALLETS[slug]
    welcome = c.get("welcome", "Jusqu’à 200 % selon le pays (ou 100 % standard ; plafond exact affiché à la caisse)")
    sections = [
        {"h2": f"Le bonus THD09 {loc} : ce que tu obtiens", "p": [
            OFFER_BLURB_FR,
            f"Pour un compte {loc}, le bonus et son plafond sont exprimés en {c['cur_name']}. {welcome}",
            TERMS_FR,
        ]},
    ]
    for h2, paras in c["local"]:
        sections.append({"h2": h2, "p": paras})
    sections.append({"h2": "Dépôt et retrait : checklist rapide", "p": [
        f"Avant de déposer {loc} : bonus accepté, profil complété, téléphone confirmé, devise {c['cur']} choisie. Avant de retirer vers {wallets} : vérification d’identité faite, condition de mise remplie si un bonus est actif, "
        "même moyen de paiement qu’au dépôt. Garde une capture d’écran de chaque opération.",
    ]})
    # Lien croisé vers /pays/{slug} (rendu via links dans le template si besoin ; texte clair ici)
    sections.append({"h2": f"Page pays BetandWin — {name}", "p": [
        f"Tu peux aussi consulter la fiche pays /pays/{slug} (1xBet & BetWinner {name}) pour un aperçu rapide, "
        f"ou rester sur cette page pour le guide complet du code {CODE} avec Mobile Money en {c['cur']}.",
    ], "ul": [f"Fiche pays : /pays/{slug}"]})
    faq = _faq_common_fr(loc, c["cur"]) + c["faq"] + [
        ("Le bonus est-il garanti ?", "Le bonus est une offre promotionnelle soumise à conditions (dépôt minimum, mise, durée). Il ne garantit aucun gain sur tes paris."),
    ]
    return Page(
        key=slug, path=f"/code-promo-betwinner/{slug}", lang="fr", hreflang=c["hl"], s2=s2,
        title=c["title"], description=c["desc"], h1=f"Code promo BetWinner {name} : THD09",
        lead=c["lead"], image="bonus-fr",
        image_alt=f"Visuel BetWinner THD09 2026 : bonus 1er dépôt et mobile money, {name}",
        og_image="og-fr.jpg", bonus_rows=BONUS_ROWS_FR, sections=sections, steps=_country_steps(c), faq=faq,
        status=c["status"], nav_label=name, breadcrumb=name, extra={"risk": c.get("risk", "low"), "flag": c["flag"]},
        comparison_table=comparison_fr(c["cur"], wallets, welcome),
    )


# --------------------------------------------------------------------- PT
def _pt() -> Page:
    s2 = "codigo-promocional-betwinner-mocambique"
    return Page(
        key="pt", path="/pt/codigo-promocional-betwinner-mocambique", lang="pt", hreflang="pt-MZ", s2=s2,
        title="Código promocional BetWinner THD09 2026 em Moçambique: bônus 100 %",
        description="Código promocional BetWinner THD09 2026 para Moçambique: bônus de 100 % no 1º depósito, conta em MZN, passo a passo do cadastro, depósito e saque.",
        h1="Código promocional BetWinner THD09 — Moçambique",
        lead=("Em Maputo, Matola, Beira ou Nampula, o código promocional BetWinner THD09 é o código de parceiro do canal BetandWin. Veja o que a oferta inclui, "
              "como se cadastrar com conta em meticais (MZN) e o que conferir antes de depositar."),
        image="bonus-pt",
        image_alt="Imagem BetWinner: bônus de 100 % no 1º depósito, 100 % toda quinta, cashback 3 %, código THD09",
        og_image="og-pt.jpg", bonus_rows=BONUS_ROWS_PT,
        sections=[
            {"h2": "O que o código THD09 oferece", "p": [
                "Com o código THD09, você ativa o cadastro de parceiro BetandWin. As ofertas verificadas (guia oficial BetWinner, nov. 2026) incluem: "
                "bônus de 100 % no 1º depósito esportivo (padrão internacional / Moçambique), recarga de quinta +100 % (equiv. até 100 €, rollover ×3 em 24 h), "
                "cashback esportivo semanal 3 %, +10 % Acumulador do dia, pacote cassino até 1 500 € + 150 free spins em 4 depósitos, loja de códigos promo e bônus de aniversário. "
                "O jogador escolhe UM único bônus de boas-vindas (esporte OU cassino). Os limites exatos em MZN aparecem no caixa no cadastro.",
                TERMS_PT,
                f"Nota: o código {CODE} também funciona na 1xBet. Esta página foca na BetWinner, mas você pode usar o mesmo código na 1xBet se preferir.",
            ]},
            {"h2": "BetWinner em Moçambique: o que podemos confirmar", "p": [
                "A BetWinner tem um domínio local (.co.mz), uma página dedicada a Moçambique no guia oficial e o nome aparece na lista de entidades licenciadas do Instituto Nacional de Jogos (IGJ) consultada em novembro de 2026. "
                "É, portanto, um dos mercados lusófonos mais bem documentados da marca. A conta em MZN permite ver o caixa e os limites em meticais.",
            ]},
            {"h2": "Depósito e saque em Moçambique", "p": [
                "No caixa, os meios de pagamento mudam conforme o país e a moeda: pode haver carteiras móveis, cartões e carteiras eletrônicas. Abra a aba « Depósito » depois de entrar para ver o que aparece para a sua conta; "
                "cada meio mostra o valor mínimo e o prazo. Os depósitos costumam ser instantâneos. Para sacar, use a aba « Retirar fundos »; o primeiro saque exige verificação de identidade, e carteiras eletrônicas costumam ser mais rápidas do que cartões, que podem levar dias.",
                "Dica: saque pelo mesmo meio usado no depósito e guarde a captura de tela de cada operação.",
            ]},
            {"h2": "Futebol e apostas para quem está em Moçambique", "p": [
                "Os Mambas e o Moçambola têm público fiel, mas muitos apostadores moçambicanos acompanham também a Liga Portuguesa (Benfica, Porto, Sporting), a Liga dos Campeões e as grandes ligas europeias. "
                "O bônus aumenta o saldo inicial, mas não garante resultado em nenhuma aposta.",
            ]},
            {"h2": "Nota importante: esta oferta não é para o Brasil", "p": [
                "Esta página se dirige a Moçambique. Ela não promove a BetWinner para quem está no Brasil, onde a oferta e a publicidade de apostas de cota fixa por operadores estrangeiros estão proibidas desde setembro de 2026.",
            ]},
        ],
        steps=STEPS_PT,
        faq=[
            ("Qual é o código promocional da BetWinner?", f"O código do canal BetandWin é {CODE}. Digite-o no campo « Código promocional » no cadastro ou use o botão desta página."),
            ("O código THD09 também funciona na 1xBet?", f"Sim, o código {CODE} também é válido na 1xBet. Esta página foca na BetWinner, que é o parceiro principal, mas você pode usar o mesmo código na 1xBet se preferir."),
            ("A BetWinner funciona em Moçambique?", "Sim: há domínio local .co.mz e o nome consta na lista de entidades licenciadas do IGJ consultada em novembro de 2026. Confirme sempre o endereço oficial antes de inserir seus dados."),
            ("Posso colocar o código depois de criar a conta?", "Não: o código promocional é inserido durante o cadastro. Em contas já criadas, em geral não é mais possível adicionar um."),
            ("Preciso aceitar o bônus antes de depositar?", "Sim. Segundo o guia da BetWinner, a oferta deve ser aceita antes do depósito, senão o bônus não é creditado."),
            ("O bônus garante lucro?", "Não. É uma oferta promocional com condições (depósito mínimo, rollover e prazo) e não garante ganho em nenhuma aposta."),
            ("O BetandWin é o site oficial da BetWinner?", "Não. É um site de afiliado independente que apresenta a oferta e redireciona para a BetWinner."),
        ],
        nav_label="Português (Moçambique)", breadcrumb="Moçambique",
        comparison_table=comparison_pt(),
    )


# --------------------------------------------------------------------- ES
def _es() -> Page:
    s2 = "codigo-promocional-betwinner"
    return Page(
        key="es", path="/es/codigo-promocional-betwinner", lang="es", hreflang="es-419", s2=s2,
        title="Código promocional BetWinner THD09 2026: bono de 100 % (Latinoamérica)",
        description="Código promocional BetWinner THD09 2026 para Latinoamérica: bono de 100 % en el primer depósito, 100 % los jueves y cashback 3 %. Registro y depósito paso a paso.",
        h1="Código promocional BetWinner THD09",
        lead=("Si vives en Latinoamérica, el código promocional BetWinner THD09 es el código de afiliado del canal BetandWin. Aquí tienes qué incluye la oferta, "
              "cómo registrarte sin errores y qué países quedan fuera de esta página."),
        image="bonus-es",
        image_alt="Imagen BetWinner: bono de 100 % en el primer depósito, 100 % cada jueves, cashback 3 %, código THD09",
        og_image="og-es.jpg", bonus_rows=BONUS_ROWS_ES,
        sections=[
            {"h2": "Qué incluye el código THD09", "p": [
                "Con el código THD09 activas el registro de afiliado BetandWin. Las ofertas verificadas (guía oficial BetWinner, nov. 2026) incluyen: "
                "bono del 100 % en el 1.er depósito deportivo (estándar internacional / LatAm), recarga de jueves +100 % (equiv. hasta 100 €, requisito ×3 en 24 h), "
                "cashback deportivo semanal 3 %, +10 % Acumulador del día, paquete casino hasta 1 500 € + 150 free spins en 4 depósitos, tienda de códigos promo y bono de cumpleaños. "
                "El jugador elige UN solo bono de bienvenida (deporte O casino). Los topes exactos en tu moneda aparecen en la caja al registrarte.",
                TERMS_ES,
                f"Nota: el código {CODE} también funciona en 1xBet. Esta página se centra en BetWinner, pero puedes usar el mismo código en 1xBet si lo prefieres.",
            ]},
            {"h2": "Para qué países es esta página", "p": [
                "BetWinner tiene páginas de ayuda para México y Argentina y sus condiciones no excluyen al resto de la región, pero no hemos encontrado una licencia local en ningún país latinoamericano. "
                "Por eso esta página no es una garantía de legalidad local: revisa la normativa de tu país antes de registrarte.",
                "Quedan fuera de esta página: España (territorio excluido por las condiciones de BetWinner), Colombia y Uruguay (la marca figura en las listas de sitios no autorizados de sus reguladores) y Brasil (prohibición legal de la oferta y de su publicidad desde septiembre de 2026).",
            ]},
            {"h2": "Depósito y retiro", "p": [
                "Los métodos de pago cambian según el país y la moneda de la cuenta: tarjetas, billeteras electrónicas y otras opciones locales. Entra en la pestaña « Depósito » para ver las que aparecen en tu cuenta; cada método muestra su mínimo y su plazo. "
                "Los depósitos suelen acreditarse al instante. Para retirar, usa « Retirar fondos »; el primer retiro exige verificación de identidad, y las billeteras suelen ser más rápidas que las tarjetas.",
                "Consejo: retira por el mismo método con el que depositaste y guarda captura de pantalla de cada operación.",
            ]},
            {"h2": "Fútbol y apuestas en la región", "p": [
                "La Copa Libertadores, la Copa Sudamericana, la Liga MX y la liga argentina concentran gran parte del interés de la región, junto con LaLiga, la Premier League y la Champions League. "
                "El bono sube el saldo de partida pero no cambia las cuotas ni asegura resultados.",
            ]},
        ],
        steps=STEPS_ES,
        faq=[
            ("¿Cuál es el código promocional de BetWinner?", f"El código del canal BetandWin es {CODE}. Escríbelo en el campo « Código promocional » al registrarte o usa el botón de esta página."),
            ("¿El código THD09 también funciona en 1xBet?", f"Sí, el código {CODE} también es válido en 1xBet. Esta página se centra en BetWinner, que es el socio principal, pero puedes usar el mismo código en 1xBet si lo prefieres."),
            ("¿Puedo poner el código después de crear la cuenta?", "No: el código se introduce durante el registro. En una cuenta ya creada normalmente no se puede añadir."),
            ("¿Tengo que aceptar el bono antes de depositar?", "Sí. Según la guía de BetWinner, la oferta debe aceptarse antes del depósito; si no, el bono no se acredita."),
            ("¿Esta oferta sirve en España, Colombia o Uruguay?", "No: esta página no está dirigida a esos países ni a Brasil. Las condiciones de BetWinner excluyen a España, y en Colombia y Uruguay la marca consta en listas de sitios no autorizados."),
            ("¿El bono asegura ganancias?", "No. Es una oferta promocional con condiciones (depósito mínimo, requisito de apuesta y plazo) y no garantiza ganancias."),
            ("¿BetandWin es el sitio oficial de BetWinner?", "No. Es un sitio de afiliado independiente que presenta la oferta y te redirige a BetWinner."),
        ],
        nav_label="Español (LatAm)", breadcrumb="Latinoamérica",
        comparison_table=comparison_es(),
    )


# ------------------------------------------------------------------ registre
PILLAR = _pillar()
COUNTRY_PAGES = [_country_page(c) for c in COUNTRIES]
PT_PAGE = _pt()
ES_PAGE = _es()
ALL_PAGES = [PILLAR] + COUNTRY_PAGES + [PT_PAGE, ES_PAGE]
PUBLISHED = [p for p in ALL_PAGES if p.status == "publish"]
BY_PATH = {p.path: p for p in PUBLISHED}


def get_page(path: str) -> Page | None:
    return BY_PATH.get(path)


def alternates() -> list[tuple[str, str]]:
    """Cluster hreflang commun à toutes les pages publiées (réciproque) + x-default = pilier."""
    out = [(p.hreflang, p.url) for p in PUBLISHED]
    out.append(("x-default", PILLAR.url))
    return out


def json_ld(p: Page) -> str:
    crumbs = [{"@type": "ListItem", "position": 1, "name": p.ui["home"], "item": SITE + "/"}]
    if p.key != "pillar" and p.lang == "fr":
        crumbs.append({"@type": "ListItem", "position": 2, "name": "Code promo BetWinner", "item": PILLAR.url})
        crumbs.append({"@type": "ListItem", "position": 3, "name": p.breadcrumb, "item": p.url})
    else:
        crumbs.append({"@type": "ListItem", "position": 2, "name": p.breadcrumb, "item": p.url})

    howto = {
        "@type": "HowTo",
        "@id": p.url + "#howto",
        "name": p.ui["steps"],
        "step": [
            {
                "@type": "HowToStep",
                "position": i + 1,
                "name": f"Étape {i + 1}" if p.lang == "fr" else (f"Passo {i + 1}" if p.lang == "pt" else f"Paso {i + 1}"),
                "text": step,
            }
            for i, step in enumerate(p.steps)
        ],
    }

    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "FAQPage", "@id": p.url + "#faq", "inLanguage": p.hreflang,
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in p.faq
                ],
            },
            howto,
            {"@type": "BreadcrumbList", "itemListElement": crumbs},
            {"@type": "WebPage", "@id": p.url, "url": p.url, "name": p.title, "inLanguage": p.hreflang,
             "primaryImageOfPage": f"{SITE}/static/img/{p.og_image}", "dateModified": "2026-11-13"},
        ],
    }
    return json.dumps(graph, ensure_ascii=False)
