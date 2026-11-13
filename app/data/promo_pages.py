"""
Pages SEO « code promo BetWinner THD09 » — à copier dans app/data/ du repo Thedy09/telegram-foot-bot.

Contenu : 1 page pilier FR, 6 pages pays FR (publish) + 3 pages FR « hold » (Togo, Bénin, Guinée),
1 page PT (Moçambique) et 1 page ES (Amérique latine hors ES/CO/UY/BR).

Sources des faits (aucun montant inventé) :
  - visuels officiels THD09 : 200 % 1er dépôt, 100 % chaque jeudi, 50 % chaque lundi, bonus paris quotidiens, bonus d'anniversaire ;
  - guidebook.betwinner.com (inscription, dépôt/retrait, conditions du bonus de 1er dépôt, pages pays) ;
  - betwinner-countries-2026-10-20.json (domaines officiels, licences, statuts).
Règles de rédaction : aucune mention d'âge ni de jeu responsable, aucune promesse de gain.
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
        "updated": "Mis à jour : 31 octobre 2026",
    },
    "pt": {
        "code_label": "Código promocional",
        "cta": "Cadastrar com o código THD09",
        "cta_note": "Link de parceiro: digite o código THD09 no campo « Código promocional » se ele for solicitado.",
        "tg": "Entrar no canal do Telegram",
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
    },
    "es": {
        "code_label": "Código promocional",
        "cta": "Registrarme con el código THD09",
        "cta_note": "Enlace de afiliado: escribe el código THD09 en el campo « Código promocional » si te lo piden.",
        "tg": "Unirse al canal de Telegram",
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
    },
}

# Comparison table data
COMPARISON_FR = [
    ("Bonus 1er dépôt", "100 %", "200 %"),
    ("Bonus jeudi", "—", "100 %"),
    ("Cashback hebdo sport", "—", "3 %"),
    ("Boost accumulateur jour", "—", "+10 %"),
    ("Pack casino 4 dépôts", "Standard", "Jusqu'à 1 500 € + 150 FS"),
    ("Boutique codes promo", "—", "✓"),
    ("Bonus anniversaire", "—", "✓"),
]

COMPARISON_PT = [
    ("Bônus 1º depósito", "100 %", "200 %"),
    ("Bônus quinta-feira", "—", "100 %"),
    ("Cashback semanal esporte", "—", "3 %"),
    ("Boost acumulador do dia", "—", "+10 %"),
    ("Pacote cassino 4 depósitos", "Padrão", "Até 1 500 € + 150 FS"),
    ("Loja de códigos promo", "—", "✓"),
    ("Bônus de aniversário", "—", "✓"),
]

COMPARISON_ES = [
    ("Bono 1.er depósito", "100 %", "200 %"),
    ("Bono jueves", "—", "100 %"),
    ("Cashback semanal deporte", "—", "3 %"),
    ("Boost acumulador del día", "—", "+10 %"),
    ("Paquete casino 4 depósitos", "Estándar", "Hasta 1 500 € + 150 FS"),
    ("Tienda de códigos promo", "—", "✓"),
    ("Bono de cumpleaños", "—", "✓"),
]


@dataclass
class Page:
    key: str               # identifiant interne
    path: str              # chemin public (sans domaine)
    lang: str              # fr | pt | es
    hreflang: str          # fr | fr-CI | pt-MZ | es-419 ...
    s2: str                # valeur s2 du lien suivi
    title: str
    description: str
    h1: str
    lead: str
    image: str             # nom de base dans /static/img/ (jpg + webp)
    image_alt: str
    og_image: str          # fichier dans /static/img/
    bonus_rows: list       # [(libellé, valeur)]
    sections: list         # [{"h2":..., "p":[...], "ul":[...]}]
    steps: list
    faq: list              # [(q, a)]
    status: str = "publish"   # publish | hold
    nav_label: str = ""
    breadcrumb: str = ""
    extra: dict = field(default_factory=dict)
    comparison_table: list = field(default_factory=list)  # [(feature, sans_code, avec_thd09)]

    @property
    def url(self) -> str:
        return f"{SITE}{self.path}"

    @property
    def link(self) -> str:
        return tracked(self.s2)

    @property
    def ui(self) -> dict:
        return UI[self.lang]


# ------------------------------------------------------- blocs communs (FR)
BONUS_ROWS_FR = [
    ("1er dépôt", "Bonus de 200 %"),
    ("Chaque jeudi", "Bonus de 100 %"),
    ("Chaque lundi", "Bonus de 50 %"),
    ("Paris de chaque jour", "Bonus sur tes paris quotidiens"),
    ("Anniversaire", "Bonus d’anniversaire"),
]
BONUS_ROWS_PT = [
    ("1º depósito", "Bônus de 200 %"),
    ("Toda quinta-feira", "Bônus de 100 %"),
    ("Toda segunda-feira", "Bônus de 50 %"),
    ("Apostas diárias", "Bônus nas apostas do dia"),
    ("Aniversário", "Bônus de aniversário"),
]
BONUS_ROWS_ES = [
    ("1.er depósito", "Bono de 200 %"),
    ("Cada jueves", "Bono de 100 %"),
    ("Cada lunes", "Bono de 50 %"),
    ("Apuestas diarias", "Bonos en apuestas diarias"),
    ("Cumpleaños", "Bono de cumpleaños"),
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
    return Page(
        key="pillar", path="/code-promo-betwinner", lang="fr", hreflang="fr", s2=s2,
        title="Code promo BetWinner THD09 2026 : bonus 200 % et inscription",
        description="Code promo BetWinner THD09 : bonus de 200 % au 1er dépôt, 100 % le jeudi, 3 % cashback hebdo sport. Inscription pas à pas, mobile money Afrique, FAQ 2026.",
        h1="Code promo BetWinner THD09",
        lead=("Le code promo BetWinner THD09 est le code partenaire du canal BetandWin. Cette page explique ce que contient l’offre de bienvenue, "
              "comment t’inscrire sans te tromper, comment déposer et retirer avec ton mobile money en Afrique francophone, et ce qu’il faut "
              "vérifier avant de valider."),
        image="bonus-fr", image_alt="Visuel BetWinner : bonus 200 % au premier dépôt, 100 % le jeudi, 50 % le lundi, code promo THD09",
        og_image="og-fr.jpg", bonus_rows=BONUS_ROWS_FR,
        sections=[
            {"h2": "Le bonus BetWinner avec THD09, expliqué simplement", "p": [
                "Avec le code THD09, l’offre mise en avant sur le visuel officiel du partenaire se compose de cinq éléments : un bonus de 200 % sur le premier dépôt, "
                "un bonus de 100 % chaque jeudi, un bonus de 50 % chaque lundi, un bonus sur tes paris de chaque jour et un bonus d’anniversaire.",
                "Le bonus de 200 % est celui qui compte le plus à l’inscription : il s’applique à ton premier dépôt, dans la devise de ton compte. Le plafond et le dépôt "
                "minimum dépendent de ta devise et sont affichés par BetWinner au moment de l’inscription ; je ne les recopie pas ici parce qu’ils changent d’un pays à l’autre.",
                f"À noter : le code {CODE} est également valide sur 1xBet. Cette page se concentre sur BetWinner, mais tu peux utiliser le même code sur 1xBet si c'est ta préférence.",
                "Les promotions hebdomadaires du jeudi (100 %) et du lundi (50 %) s’appliquent selon les conditions de la promotion en cours : consulte la rubrique « Promotions » de ton compte pour connaître le plafond, le dépôt minimum et les dates.",
                TERMS_FR,
                f"À noter : le code {CODE} est également valide sur 1xBet. Cette page se concentre sur BetWinner, mais tu peux utiliser le même code sur 1xBet si c'est ta préférence.",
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
            ("Que donne le code THD09 ?", "Le visuel partenaire annonce un bonus de 200 % au premier dépôt, 100 % chaque jeudi, 50 % chaque lundi, un bonus sur les paris de chaque jour et un bonus d’anniversaire. Les plafonds et conditions sont affichés par BetWinner dans ta devise."),
            ("Puis-je mettre le code après l’inscription ?", "Non : un code promo se saisit pendant l’inscription. Sur un compte déjà créé, il n’est en général plus possible d’en ajouter un."),
            ("Faut-il accepter le bonus avant de déposer ?", "Oui. D’après le guide BetWinner, l’offre doit être acceptée avant le dépôt, sinon le bonus n’est pas crédité."),
            ("Comment retirer mes gains avec Orange Money, MTN, Wave ou Moov ?", "Onglet « Retirer des fonds », choisis ton moyen mobile money, saisis le montant et ton numéro, puis confirme. La première fois, une vérification d’identité est demandée, et la condition de mise du bonus doit être remplie s’il est actif."),
            ("Quels sont les frais de dépôt ?", "BetWinner indique chercher à ne pas facturer les dépôts ; ton opérateur mobile money peut en revanche appliquer ses propres frais. Vérifie le détail avant de confirmer."),
            ("BetandWin est-il le site officiel de BetWinner ?", "Non. BetandWin est un site d’affilié indépendant : il présente l’offre et te redirige vers BetWinner. Les informations officielles sont celles affichées sur BetWinner."),
        ],
        nav_label="Code promo BetWinner", breadcrumb="Code promo BetWinner THD09",
        comparison_table=COMPARISON_FR,
    )


# ------------------------------------------------------------- PAGES PAYS FR
COUNTRIES = [
    dict(
        slug="cote-divoire", name="Côte d’Ivoire", loc="en Côte d’Ivoire", flag="🇨🇮", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-CI", status="publish",
        title="Code promo BetWinner Côte d’Ivoire THD09 : bonus 200 %",
        desc="Code promo BetWinner Côte d’Ivoire : THD09. Bonus 200 % au 1er dépôt, inscription en XOF, dépôt et retrait Orange Money, MTN, Wave et Moov Money.",
        lead="Tu joues depuis Abidjan, Bouaké ou San-Pédro ? Voici comment utiliser le code promo BetWinner THD09 en Côte d’Ivoire, avec ton compte en francs CFA et ton mobile money.",
        local=[
            ("BetWinner en Côte d’Ivoire : ce qu’on peut vérifier", [
                "BetWinner dispose d’un domaine local .ci, et l’opérateur figure dans la liste des opérateurs publiée par l’ARJH, l’autorité ivoirienne des jeux (société DIGITAL FUTURE LLC, marque Betwinner) lors de notre vérification du 20 octobre 2026. C’est un des marchés francophones les mieux documentés pour BetWinner.",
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
            ("BetWinner est-il accessible en Côte d’Ivoire ?", "Oui : BetWinner propose un domaine local .ci et figure dans la liste des opérateurs de l’ARJH consultée le 20 octobre 2026. Vérifie toujours l’adresse officielle affichée avant de saisir tes informations."),
            ("Peut-on déposer avec Wave ou Orange Money en Côte d’Ivoire ?", "Les guides BetWinner et les pages d’aide ivoiriennes citent Orange Money, MTN MoMo, Wave et Moov Money pour les comptes en XOF. La liste exacte dépend de ta caisse."),
            ("Quelle devise choisir pour le bonus de 200 % ?", "Le franc CFA (XOF) est la devise naturelle pour un joueur en Côte d’Ivoire : le bonus et son plafond sont alors exprimés en XOF."),
        ],
    ),
    dict(
        slug="cameroun", name="Cameroun", loc="au Cameroun", flag="🇨🇲", cur="XAF", cur_name="franc CFA (XAF)", hl="fr-CM", status="publish",
        title="Code promo BetWinner Cameroun THD09 : bonus 200 % et MTN MoMo",
        desc="Code promo BetWinner Cameroun : THD09. Bonus de 200 % au 1er dépôt, compte en XAF, dépôt et retrait par MTN Mobile Money et Orange Money.",
        lead="À Douala, Yaoundé, Garoua ou Bafoussam : voici comment profiter du code promo BetWinner THD09 au Cameroun, avec un compte en francs CFA (XAF) et MTN MoMo ou Orange Money.",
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
        title="Code promo BetWinner Sénégal THD09 : bonus 200 % et Orange Money",
        desc="Code promo BetWinner Sénégal : THD09. Bonus de 200 % au 1er dépôt, compte en XOF, dépôt et retrait par Orange Money et Free Money, inscription pas à pas.",
        lead="De Dakar à Thiès, Saint-Louis ou Touba : voici comment utiliser le code promo BetWinner THD09 au Sénégal, avec un compte en francs CFA et Orange Money ou Free Money.",
        local=[
            ("BetWinner au Sénégal : ce qu’il faut savoir avant de t’inscrire", [
                "BetWinner propose un domaine local .sn. Le cadre juridique des jeux d’argent en ligne est particulier au Sénégal : la LONASE publie une liste de plateformes autorisées et qualifie les autres de non autorisées. À la date de notre vérification (20 octobre 2026), nous n’avons pas pu confirmer la correspondance entre BetWinner et le nom présent sur cette liste.",
                "Concrètement : renseigne-toi sur la réglementation sénégalaise avant de t’inscrire. Cette page présente l’offre, elle ne remplace pas un avis juridique.",
            ]),
            ("Orange Money et Free Money pour déposer et retirer", [
                "Le guide BetWinner Sénégal indique Orange Money (le service le plus utilisé) et Free Money pour les dépôts et les retraits en francs CFA, en plus des cartes bancaires et des portefeuilles électroniques. "
                "Le dépôt se confirme sur ton téléphone avec ton code secret ; le retrait suit la même logique, après la vérification d’identité du premier retrait.",
                "Pour éviter les refus, utilise un numéro enregistré à ton nom et le même moyen pour déposer et retirer.",
            ]),
            ("Les paris populaires au Sénégal", [
                "Les Lions de la Teranga, champions d’Afrique 2021, concentrent l’attention à chaque rassemblement, mais les joueurs sénégalais misent surtout sur les championnats européens et sur la Ligue des champions, où évoluent plusieurs internationaux sénégalais. "
                "Le championnat local de Ligue 1 offre aussi des rencontres suivies le week-end.",
                "Aucune offre, même de 200 %, ne garantit de gagner : elle augmente le solde de départ sous conditions de mise.",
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
        title="Code promo BetWinner Burkina Faso THD09 : bonus 200 %",
        desc="Code promo BetWinner Burkina Faso : THD09. Bonus de 200 % au 1er dépôt, compte en XOF, dépôt et retrait par Wave et Moov Money, inscription pas à pas.",
        lead="À Ouagadougou, Bobo-Dioulasso ou Koudougou : voici comment utiliser le code promo BetWinner THD09 au Burkina Faso, avec un compte en francs CFA et Wave ou Moov Money.",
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
        title="Code promo BetWinner RDC THD09 : bonus 200 %, Airtel et M-Pesa",
        desc="Code promo BetWinner RD Congo : THD09. Bonus de 200 % au 1er dépôt, compte en CDF ou USD, dépôt et retrait par Airtel Money et Vodacom M-Pesa.",
        lead="À Kinshasa, Lubumbashi, Goma ou Mbuji-Mayi : voici comment utiliser le code promo BetWinner THD09 en RD Congo, avec Airtel Money ou M-Pesa.",
        local=[
            ("BetWinner en RD Congo : ce qui est établi", [
                "BetWinner dispose d’un domaine local .cd et d’une page RDC dans son guide officiel. En revanche, aucune licence de jeu congolaise n’a pu être vérifiée lors de notre contrôle du 20 octobre 2026 (seul un numéro de registre de commerce est cité). Prends cette information en compte avant de t’inscrire.",
                "Le guide indique des comptes en franc congolais (CDF), en euro, en dollar américain (USD) ou en cryptomonnaies ; pour la plupart des joueurs, le choix se fait entre CDF et USD.",
            ]),
            ("Airtel Money et Vodacom M-Pesa", [
                "Le guide BetWinner RDC présente six options principales de dépôt et de retrait, dont Airtel Money et Vodacom M-Pesa, avec des limites distinctes en CDF pour chaque moyen. "
                "Les minimums sont bas, mais ils évoluent : lis le minimum affiché avant de confirmer.",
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
        title="Code promo BetWinner Mali THD09 : bonus 200 %, Orange et Moov",
        desc="Code promo BetWinner Mali : THD09. Bonus de 200 % au 1er dépôt, compte en XOF, dépôt et retrait par Orange Money et Moov Money, inscription pas à pas.",
        lead="À Bamako, Sikasso, Ségou ou Kayes : voici comment utiliser le code promo BetWinner THD09 au Mali, avec un compte en francs CFA et Orange Money ou Moov Money.",
        local=[
            ("BetWinner au Mali : le contexte", [
                "BetWinner a une page Mali dans son guide officiel. Aucune licence malienne n’a été trouvée lors de notre vérification du 20 octobre 2026 ; l’opérateur met en avant sa licence de Curaçao. Comme pour tout opérateur offshore, vérifie les règles qui s’appliquent chez toi.",
                "Le compte se crée en francs CFA (XOF), ce qui évite les pertes de change sur les dépôts et retraits locaux.",
            ]),
            ("Orange Money et Moov Money au Mali", [
                "Le guide BetWinner Mali liste Orange Money et Moov Money comme moyens locaux, avec des minimums de l’ordre de quelques centaines à un millier de francs CFA selon dépôt ou retrait et des délais allant de l’instantané à quelques dizaines de minutes pour le mobile money. "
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
    # --- pages en attente : preuve insuffisante que BetWinner accepte les joueurs ---
    dict(
        slug="togo", name="Togo", loc="au Togo", flag="🇹🇬", cur="XOF", cur_name="franc CFA (XOF)", hl="fr-TG", status="publish",
        title="Code promo BetWinner Togo THD09 : bonus 200 % et mobile money",
        desc="Code promo BetWinner Togo : THD09. Offre de bienvenue de 200 %, compte en XOF, dépôt et retrait par mobile money (Flooz, T-Money selon la caisse), inscription pas à pas.",
        lead="À Lomé, Kara, Sokodé ou Atakpamé : voici comment utiliser le code promo BetWinner THD09 depuis le Togo, avec un compte en francs CFA.",
        local=[
            ("Le cas du Togo : à lire avant de publier", [
                "Au Togo, le jeu d’argent est encadré par la LONATO. Lors de notre vérification du 20 octobre 2026, aucune autorisation togolaise de BetWinner n’a été trouvée ; le domaine betwinner.tg n’est pas un site officiel mais un site d’affilié. Les conditions de BetWinner ne listent toutefois pas le Togo parmi les territoires interdits.",
                "Cette page est donc rédigée de façon factuelle, sans promettre de licence locale.",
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
        title="Code promo BetWinner Bénin THD09 : bonus 200 % et mobile money",
        desc="Code promo BetWinner Bénin : THD09. Offre de bienvenue de 200 %, compte en XOF, dépôt et retrait par mobile money (MTN MoMo, Moov Money selon la caisse).",
        lead="À Cotonou, Porto-Novo, Parakou ou Abomey-Calavi : voici comment utiliser le code promo BetWinner THD09 depuis le Bénin, avec un compte en francs CFA.",
        local=[
            ("Le cas du Bénin : à lire avant de publier", [
                "Au Bénin, les jeux de hasard sont encadrés par la Loterie nationale du Bénin (LNB). Aucune autorisation béninoise de BetWinner n’a été trouvée lors de notre vérification du 20 octobre 2026, et le domaine betwinner.bj est un site d’affilié, pas le site officiel.",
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
        title="Code promo BetWinner Guinée THD09 : bonus 200 % et Orange Money",
        desc="Code promo BetWinner Guinée : THD09. Offre de bienvenue de 200 %, compte en GNF ou autre devise, mobile money Orange et MTN selon la caisse, inscription pas à pas.",
        lead="À Conakry, Kankan, Labé ou Nzérékoré : voici comment utiliser le code promo BetWinner THD09 depuis la Guinée.",
        local=[
            ("Le cas de la Guinée : à lire avant de publier", [
                "La Guinée figure seulement dans la catégorie « non exclue par les conditions de BetWinner » : il n’y a ni domaine local, ni page pays dans le guide officiel, ni licence trouvée. Rien ne prouve donc que le marché est activement servi.",
            ]),
            ("Mobile money en Guinée", [
                "Orange Money et MTN MoMo sont les portefeuilles les plus utilisés dans le pays. Leur disponibilité sur BetWinner n’a pas pu être vérifiée.",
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
        title="Code promo BetWinner Niger THD09 : bonus 200 % et mobile money",
        desc="Code promo BetWinner Niger : THD09. Bonus de 200 % au 1er dépôt, compte en XOF, inscription pas à pas, mobile money pour dépôts et retraits.",
        lead="À Niamey, Zinder, Maradi ou Agadez : voici comment utiliser le code promo BetWinner THD09 depuis le Niger, avec un compte en francs CFA.",
        local=[
            ("BetWinner au Niger : les faits", [
                "Le Niger figure dans les marchés où BetWinner n'est pas explicitement interdit par ses conditions générales. Toutefois, aucune licence locale nigérienne n'a été trouvée lors de notre vérification de novembre 2026. L'opérateur s'appuie sur sa licence de Curaçao.",
                "La devise est le franc CFA de l'UEMOA (XOF), la même qu'en Côte d'Ivoire, au Sénégal et au Burkina Faso.",
            ]),
            ("Mobile money au Niger", [
                "Au Niger, les principaux portefeuilles sont Orange Money, Moov Money et Airtel Money. Leur disponibilité dans la caisse BetWinner s'affiche dans l'onglet « Dépôt » une fois ton compte créé en XOF.",
                "Utilise un numéro mobile money enregistré à ton nom pour éviter les blocages au retrait, et garde une capture d'écran de chaque transaction.",
            ]),
            ("Le Mena et les paris au Niger", [
                "Le Mena, la sélection nationale, mobilise les supporters à chaque grande compétition. Comme ailleurs, la majorité des paris porte sur les championnats européens et la Ligue des champions.",
                "Le bonus de bienvenue est un complément de solde soumis à conditions de mise ; il ne garantit aucun gain.",
            ]),
        ],
        faq=[
            ("BetWinner est-il accessible depuis le Niger ?", "Le Niger ne figure pas parmi les pays interdits par les conditions de BetWinner, mais aucune licence locale n'a été trouvée. Informe-toi sur la réglementation applicable."),
            ("Quel mobile money au Niger ?", "Orange Money, Moov Money et Airtel Money sont les portefeuilles les plus répandus. La caisse BetWinner indique ceux qui sont disponibles pour ton compte en XOF."),
            ("Le code THD09 fonctionne-t-il au Niger ?", "Oui, le code THD09 est valable pour tous les comptes BetWinner, y compris ceux créés depuis le Niger. Saisis-le à l'inscription ou passe par le lien de cette page."),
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
    sections = [
        {"h2": f"Le bonus THD09 {loc} : ce que tu obtiens", "p": [
            f"Avec le code THD09, le visuel partenaire annonce un bonus de 200 % sur le premier dépôt, 100 % chaque jeudi, 50 % chaque lundi, un bonus sur les paris de chaque jour et un bonus d’anniversaire. "
            f"Le bonus et son plafond sont exprimés dans la devise de ton compte ({c['cur_name']}) et le détail exact s’affiche sur BetWinner au moment de l’inscription.",
            TERMS_FR,
        ]},
    ]
    for h2, paras in c["local"]:
        sections.append({"h2": h2, "p": paras})
    sections.append({"h2": "Dépôt et retrait : checklist rapide", "p": [
        f"Avant de déposer {loc} : bonus accepté, profil complété, téléphone confirmé, devise {c['cur']} choisie. Avant de retirer vers {WALLETS[c['slug']]} : vérification d’identité faite, condition de mise remplie si un bonus est actif, "
        "même moyen de paiement qu’au dépôt. Garde une capture d’écran de chaque opération.",
    ]})
    faq = _faq_common_fr(loc, c["cur"]) + c["faq"] + [
        ("Le bonus est-il garanti ?", "Le bonus est une offre promotionnelle soumise à conditions (dépôt minimum, mise, durée). Il ne garantit aucun gain sur tes paris."),
    ]
    return Page(
        key=slug, path=f"/code-promo-betwinner/{slug}", lang="fr", hreflang=c["hl"], s2=s2,
        title=c["title"], description=c["desc"], h1=f"Code promo BetWinner {name} : THD09",
        lead=c["lead"], image="bonus-fr", image_alt=f"Visuel BetWinner THD09 : bonus 200 % au 1er dépôt, {name}",
        og_image="og-fr.jpg", bonus_rows=BONUS_ROWS_FR, sections=sections, steps=_country_steps(c), faq=faq,
        status=c["status"], nav_label=name, breadcrumb=name, extra={"risk": c.get("risk", "low"), "flag": c["flag"]},
        comparison_table=COMPARISON_FR,
    )


# --------------------------------------------------------------------- PT
def _pt() -> Page:
    s2 = "codigo-promocional-betwinner-mocambique"
    return Page(
        key="pt", path="/pt/codigo-promocional-betwinner-mocambique", lang="pt", hreflang="pt-MZ", s2=s2,
        title="Código promocional BetWinner THD09 em Moçambique: bônus 200 %",
        description="Código promocional BetWinner THD09 para Moçambique: bônus de 200 % no 1º depósito, conta em MZN, passo a passo do cadastro, depósito e saque.",
        h1="Código promocional BetWinner THD09 — Moçambique",
        lead=("Em Maputo, Matola, Beira ou Nampula, o código promocional BetWinner THD09 é o código de parceiro do canal BetandWin. Veja o que a oferta inclui, "
              "como se cadastrar com conta em meticais (MZN) e o que conferir antes de depositar."),
        image="bonus-pt", image_alt="Imagem BetWinner: bônus de 200 % no 1º depósito, 100 % toda quinta, 50 % toda segunda, código THD09",
        og_image="og-pt.jpg", bonus_rows=BONUS_ROWS_PT,
        sections=[
            {"h2": "O que o código THD09 oferece", "p": [
                "A imagem oficial do parceiro destaca cinco vantagens: bônus de 200 % no primeiro depósito, bônus de 100 % toda quinta-feira, bônus de 50 % toda segunda-feira, bônus nas apostas diárias e bônus de aniversário. "
                "O limite máximo e o depósito mínimo dependem da moeda da conta e aparecem na BetWinner no momento do cadastro; por isso não os copiamos aqui.",
                TERMS_PT,
                f"Nota: o código {CODE} também funciona na 1xBet. Esta página foca na BetWinner, mas você pode usar o mesmo código na 1xBet se preferir.",
            ]},
            {"h2": "BetWinner em Moçambique: o que podemos confirmar", "p": [
                "A BetWinner tem um domínio local (.co.mz), uma página dedicada a Moçambique no guia oficial e o nome aparece na lista de entidades licenciadas do Instituto Nacional de Jogos (IGJ) consultada em 20 de outubro de 2026. "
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
            ("A BetWinner funciona em Moçambique?", "Sim: há domínio local .co.mz e o nome consta na lista de entidades licenciadas do IGJ consultada em 20 de outubro de 2026. Confirme sempre o endereço oficial antes de inserir seus dados."),
            ("Posso colocar o código depois de criar a conta?", "Não: o código promocional é inserido durante o cadastro. Em contas já criadas, em geral não é mais possível adicionar um."),
            ("Preciso aceitar o bônus antes de depositar?", "Sim. Segundo o guia da BetWinner, a oferta deve ser aceita antes do depósito, senão o bônus não é creditado."),
            ("O bônus garante lucro?", "Não. É uma oferta promocional com condições (depósito mínimo, rollover e prazo) e não garante ganho em nenhuma aposta."),
            ("O BetandWin é o site oficial da BetWinner?", "Não. É um site de afiliado independente que apresenta a oferta e redireciona para a BetWinner."),
        ],
        nav_label="Português (Moçambique)", breadcrumb="Moçambique",
        comparison_table=COMPARISON_PT,
    )


# --------------------------------------------------------------------- ES
def _es() -> Page:
    s2 = "codigo-promocional-betwinner"
    return Page(
        key="es", path="/es/codigo-promocional-betwinner", lang="es", hreflang="es-419", s2=s2,
        title="Código promocional BetWinner THD09: bono de 200 % (Latinoamérica)",
        description="Código promocional BetWinner THD09 para Latinoamérica: bono de 200 % en el primer depósito, 100 % los jueves y 50 % los lunes. Registro y depósito paso a paso.",
        h1="Código promocional BetWinner THD09",
        lead=("Si vives en Latinoamérica, el código promocional BetWinner THD09 es el código de afiliado del canal BetandWin. Aquí tienes qué incluye la oferta, "
              "cómo registrarte sin errores y qué países quedan fuera de esta página."),
        image="bonus-es", image_alt="Imagen BetWinner: bono de 200 % en el primer depósito, 100 % cada jueves, 50 % cada lunes, código THD09",
        og_image="og-es.jpg", bonus_rows=BONUS_ROWS_ES,
        sections=[
            {"h2": "Qué incluye el código THD09", "p": [
                "La imagen oficial del afiliado destaca cinco ventajas: bono de 200 % en el primer depósito, bono de 100 % cada jueves, bono de 50 % cada lunes, bonos en apuestas diarias y bono de cumpleaños. "
                "El tope y el depósito mínimo dependen de la moneda de tu cuenta y los muestra BetWinner al registrarte; por eso no los copiamos aquí.",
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
        comparison_table=COMPARISON_ES,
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
    
    # HowTo schema for registration steps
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
