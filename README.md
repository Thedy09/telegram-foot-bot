# Affiliate Growth Engine + Foot Bot

Fusion de :
- **[telegram-foot-bot](https://github.com/Thedy09/telegram-foot-bot)** — publication auto Telegram + Facebook + IA + fixtures ESPN
- **Dashboard Affiliate** — landing, liens trackés, clics / conversions / revenus

## Pipeline pronos (nouveau)

```
Veille ESPN (ligues + UCL + CAF + amicaux)
        ↓
Prono + affiche chic → Telegram
        ↓
Match terminé → score vérifié
        ↓
Si GAGNÉ → Facebook (affiche « PRONO VALIDÉ »)
```

Créneaux quotidiens (heure de Lomé, `schedule` dans `bot/config.json`) :

| Heure | Post |
|-------|------|
| 08:00 | **Programme du jour** — matchs du calendrier (ligues suivies d'abord) |
| 09:00 | **Pronos du jour** — digest des tips du moteur |
| 12:00 / 20:00 | Poster promo |
| 16:00 | Promo joueur |

Les statistiques (score, tirs, corners, possession…) sont publiées **match par
match, à la fin de chaque match** (pipeline `match_stats`, tick de 30 min) :
un post Telegram + Facebook par match terminé des compétitions suivies,
jamais de récap groupé. Réglages : `match_stats` dans `bot/config.json`.

```bash
cd bot
python bot.py --test-affiche     # génère 2 PNG chic (ne publie pas)
python bot.py --predictions      # pipeline seul
python update_fixtures.py --daily  # rafraîchit toutes les compétitions

# Récap hebdo + TikTok
python bot.py --seed-demo-wins   # 3 wins fictifs pour tester
python bot.py --tiktok           # vidéo 9:16 (MP4/GIF) sans publier
python bot.py --recap            # publie récap TG/FB + génère TikTok
```

- Récap auto : **dimanche 18h** (Lomé) via le tick Actions  
- Vidéos : `bot/generated/tiktok/` → à poster manuellement sur TikTok (lien bio = landing / Telegram)  
- Réglages : `predictions`, `weekly_recap`, `fixtures_scraper.sources`

## Pourquoi « poster sans résultat » ?

Le bot savait **publier**. Il ne mesurait pas et ne créait pas d’audience.

| Problème | Correctif dans cette fusion |
|----------|-----------------------------|
| Un seul bookmaker mis en avant | **1xBet & BetWinner à égalité** (rotation d’ordre, toujours les 2 liens) |
| Aucun tracking de clics | Redirect `/r/1xbet` + dashboard |
| Facebook organique faible | Funnel FB → **Telegram** puis inscription |
| Pas de page de conversion | Landing `/landing` |
| Publication ≠ croissance | Voir section « Croissance » ci-dessous |

## Structure

```
Affiliate/
├── app/                 # Dashboard FastAPI + tracking + landing
├── bot/                 # Ancien telegram-foot-bot (fusionné)
│   ├── bot.py
│   ├── facebook.py
│   ├── generator.py
│   ├── links.py         # 1xBet/BetWinner + tracking
│   ├── config.json
│   └── …
├── .github/workflows/   # Actions (tick 30 min + scraper ESPN)
└── scripts/
```

## Lien 1xBet configuré

```
https://reffpa.com/L?tag=d_4692570m_97c_&site=4692570&ad=97
```

Présent dans `.env`, `bot/config.json` et `bot/links.py`.

## Démarrage dashboard

```bash
cd /home/thedy/Affiliate
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Hub SEO : http://localhost:8000  
- Pays : http://localhost:8000/pays · http://localhost:8000/pays/togo  
- Résultats (pronos validés) : http://localhost:8000/resultats  
- Landing conversion : http://localhost:8000/landing?src=tiktok&c=bio  
- Invite / parrainage : http://localhost:8000/invite/CODE  
- Dashboard (protégé) : http://localhost:8000/dashboard?token=APP_SECRET  
- Sitemap : http://localhost:8000/sitemap.xml  
- Redirect tracké : http://localhost:8000/r/1xbet?src=telegram&c=test  

Tests smoke growth : `python scripts/test_growth.py`

## Bot (comme avant)

```bash
cd bot
export TELEGRAM_BOT_TOKEN="..."
export OPENROUTER_API_KEY="..."   # optionnel
export FB_PAGE_TOKEN="..."        # optionnel
python bot.py --tick
```

### GitHub Actions (24/7)

Pousse ce repo (ou mets à jour l’ancien) et configure les secrets :

| Secret | Obligatoire |
|--------|-------------|
| `TELEGRAM_BOT_TOKEN` | ✅ |
| `OPENROUTER_API_KEY` | recommandé |
| `FB_PAGE_TOKEN` | optionnel |
| `AFFILIATE_1XBET_URL` | recommandé (sinon config.json) |
| `APP_BASE_URL` | quand le dashboard est en ligne |
| `USE_TRACKED_LINKS` | `true` une fois dashboard public |

Workflows :
- **Foot Bot** — toutes les 30 min
- **Scraper matchs** — ESPN quotidien

## Activer le tracking (recommandé)

1. Déploie `uvicorn app.main:app` (VPS, Railway, Render…).
2. Secrets GitHub : `APP_BASE_URL=https://ton-domaine.com` + `USE_TRACKED_LINKS=true`.
3. Les posts utiliseront `https://ton-domaine.com/r/1xbet?src=telegram&c=…`.
4. Tu verras enfin **quels posts / canaux** amènent des clics.

Sans déploiement : le bot utilise directement ton lien reffpa (toujours OK pour convertir).

## Croissance (produit + distribution)

Déjà dans le code :
- **`/resultats`** — archive publique des wins/losses  
- **Landing** complète (CTAs, code promo, wins, pays)  
- **File TikTok / WhatsApp** dans le dashboard (+ carte share générée)  
- **`/invite/{code}`** parrainage  
- **Pixels** GA4 / Meta / TikTok via env (`GA4_MEASUREMENT_ID`, `META_PIXEL_ID`, `TIKTOK_PIXEL_ID`)  
- Posters avec **liens trackés** + repli affiche promo  

Ce que le code ne peut pas faire seul :
1. Poster 1 clip TikTok/Reels par jour (bio → `/landing?src=tiktok`)  
2. Partager les cartes WhatsApp Status  
3. Boost Facebook ciblé Togo/CI/SN  
4. Inviter 20–50 personnes/semaine dans `@betandwin91`  
5. Noter les FTD affiliés dans le dashboard (formulaire conversion + `click_id`)

## Conformité

18+ · jeu responsable · pas de spam groupes tiers · respect ToS 1xBet / BetWinner / Meta / Telegram.
