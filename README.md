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
- Dashboard : http://localhost:8000/dashboard  
- Landing : http://localhost:8000/landing  
- Sitemap : http://localhost:8000/sitemap.xml  
- Redirect tracké : http://localhost:8000/r/1xbet?src=telegram&c=test  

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

## Croissance (ce que le code ne peut pas faire seul)

1. **WhatsApp Status / Communautés** — souvent #1 en Afrique de l’Ouest  
2. **Boost Facebook payant** (5–10 € ciblé Togo/CI/SN) — l’organique ne pousse presque plus les liens gambling  
3. **TikTok / Reels** « prono du jour » → lien bio = landing  
4. **Invite 20–50 personnes/semaine** dans `@betandwin91` (amis, groupes foot)  
5. **Note les FTD** du back-office 1xBet dans le dashboard (formulaire conversion)

## Conformité

18+ · jeu responsable · pas de spam groupes tiers · respect ToS 1xBet / BetWinner / Meta / Telegram.
