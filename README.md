# Bot Telegram Foot ⚽️ — Matchs amicaux

Bot qui publie **automatiquement sur TON propre canal** des posts de pronostics
et de promo, avec ton lien d'affiliation BetWinner. Focus : **matchs amicaux**
et **acquisition de nouveaux joueurs**.

> ⚠️ Ce bot poste **uniquement sur ton canal** (où il est admin).
> Il ne poste PAS dans des groupes tiers — ça fait bannir le compte et c'est interdit par Telegram.

---

## 1. Créer le bot (5 min)

1. Sur Telegram, ouvre **@BotFather**.
2. Tape `/newbot`, choisis un nom et un identifiant (`@xxx_bot`).
3. BotFather te donne un **token** → copie-le.

## 2. Préparer ton canal

1. Crée ton canal Telegram (ou utilise l'existant).
2. Ajoute ton bot comme **administrateur** du canal (droit « Publier des messages »).
3. Note l'identifiant du canal : `@nom_du_canal` (s'il est public).

## 3. Configurer

Ouvre `config.json` et remplis :
- `bot_token` → le token de BotFather
- `channel_id` → `@nom_du_canal`
- `affiliate_link` → ton lien d'affiliation BetWinner
- `timezone` → ton fuseau (ex: `Africa/Lome`)
- `schedule` → les heures et catégories de publication

## 4. Clé IA gratuite (OpenRouter)

Les posts sont rédigés automatiquement par une IA via **OpenRouter** (gratuit).

1. Crée une clé gratuite sur https://openrouter.ai/keys
2. Mets-la dans ton environnement avant de lancer le bot :

```bash
export OPENROUTER_API_KEY="sk-or-..."
```

Le modèle utilisé est défini dans `config.json` (`ai.model`), par défaut un
modèle gratuit. Si l'IA est indisponible, le bot retombe sur les modèles de
`posts.json`.

## 5. Installer & tester

```bash
cd Telegram-Foot-Bot
pip install -r requirements.txt

# Le token se lit dans l'environnement (ne le mets plus dans config.json)
export TELEGRAM_BOT_TOKEN="123456:AA..."   # token de @BotFather

# Test : génère un post IA et l'envoie tout de suite
python test_post.py
```

Va voir ton canal : le post doit apparaître.

## 6. Lancer en automatique (sur ton ordi)

```bash
python bot.py
```

Le bot tourne en continu et publie aux heures définies dans `config.json`.
⚠️ Il ne publie que tant que ton ordi est allumé et le script lancé.

---

## 7. Héberger GRATUITEMENT 24/7 avec GitHub Actions ☁️

Pas besoin de serveur ni de carte bancaire. GitHub exécute le bot toutes les
30 minutes et publie les posts arrivés à échéance.

### a) Mets le projet sur GitHub

```bash
cd Telegram-Foot-Bot
git init
git add .
git commit -m "Bot Foot — matchs amicaux"
```

Crée un dépôt **privé** sur https://github.com/new (privé recommandé), puis :

```bash
git remote add origin https://github.com/TON_PSEUDO/telegram-foot-bot.git
git branch -M main
git push -u origin main
```

### b) Ajoute tes secrets (token, clés)

Sur GitHub : **Settings → Secrets and variables → Actions → New repository secret**.
Crée ces secrets (le `bot_token` ne doit JAMAIS être dans le code) :

| Nom du secret          | Valeur                                              | Obligatoire |
|------------------------|----------------------------------------------------|-------------|
| `TELEGRAM_BOT_TOKEN`   | le token de @BotFather                              | ✅ oui       |
| `OPENROUTER_API_KEY`   | ta clé OpenRouter (posts générés par IA)            | optionnel   |
| `FB_PAGE_TOKEN`        | ton token de page Facebook                          | optionnel   |

### c) Autorise le workflow à écrire dans le dépôt

**Settings → Actions → General → Workflow permissions** →
coche **« Read and write permissions »** → Save.
(Cela permet au bot de sauvegarder l'état des envois pour ne rien doubler.)

### d) Active et teste

- Onglet **Actions** → active les workflows si demandé.
- Ouvre le workflow **« Foot Bot »** → **Run workflow** pour un test immédiat.
- Ensuite il tourne tout seul toutes les 30 min.

> ℹ️ Le cron GitHub n'est pas à la minute près (quelques minutes de retard
> possibles, parfois plus quand GitHub est chargé). La fenêtre de tolérance de
> 6h garantit qu'aucun post prévu n'est sauté pour autant.

---

## Personnaliser le contenu

Tout le contenu est dans `posts.json`, classé par catégorie
(`prono_du_jour`, `promo_joueur`, `gros_match`). Ajoute autant de posts que
tu veux dans chaque catégorie — le bot en choisit un au hasard à chaque fois.

### Scraper quotidien des matchs

Le calendrier des **matchs amicaux** est scanné **chaque jour** :

```bash
python update_fixtures.py --daily
```

- Sources : API ESPN `fifa.friendly` (nations) + `club.friendly` (clubs), fenêtre glissante, scan jour-par-jour sur 21 j
- GitHub Actions : workflow **« Scraper matchs (quotidien) »** à 05:00 + rafraîchissement toutes les 6 h
- Le bot relance aussi le scan avant chaque tick
- État du dernier scan : `state/scraper_state.json`

La catégorie `promo_joueur` (16h) est dédiée à **attirer de nouveaux joueurs**
(bonus, inscription, tutoriel).

---

## ⚠️ Important — la croissance

Ce bot gère la **publication**, pas la **croissance**. Sans abonnés, le canal
reste vide. Pour attirer de vrais joueurs :
- partage des analyses sur TikTok / X / Instagram,
- apporte de la valeur dans des communautés (sans spammer),
- mise sur la régularité et la transparence de tes résultats.
