# Déployer BetandWin sur Render (gratuit)

URL prévue : **https://betandwin.onrender.com**

## 1. Créer le service (2 min)

1. Va sur https://dashboard.render.com (compte GitHub)
2. **New** → **Blueprint**
3. Connecte le repo `Thedy09/telegram-foot-bot`
4. Render lit `render.yaml` → service `betandwin`
5. Avant Apply, renseigne les secrets :
   - `AFFILIATE_1XBET_URL` = ton lien reffpa
   - `AFFILIATE_BETWINNER_URL` = ton lien BetWinner
6. **Apply**

### Variante manuelle (sans Blueprint)

1. **New** → **Web Service**
2. Repo `Thedy09/telegram-foot-bot` · branche `main`
3. Runtime **Python 3**
4. Build : `pip install -r requirements-render.txt`
5. Start : `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
6. Plan **Free**
7. Variables d’environnement (voir ci-dessous)

## 2. Variables d’environnement

| Clé | Valeur |
|-----|--------|
| `BRAND_NAME` | `BetandWin` |
| `APP_BASE_URL` | `https://betandwin.onrender.com` |
| `USE_TRACKED_LINKS` | `true` |
| `EQUAL_PARTNERS` | `true` |
| `AFFILIATE_1XBET_URL` | ton lien 1xBet |
| `AFFILIATE_BETWINNER_URL` | ton lien BetWinner |
| `APP_SECRET` | chaîne longue aléatoire |
| `TELEGRAM_CHANNEL_ID` | `@betandwin91` |

## 3. Après le premier deploy

1. Ouvre https://betandwin.onrender.com
2. Teste https://betandwin.onrender.com/pays/togo
3. Teste un lien : https://betandwin.onrender.com/r/1xbet?src=test&c=render
4. Google Search Console → ajouter la propriété → sitemap `https://betandwin.onrender.com/sitemap.xml`
5. Secret GitHub Actions du bot : `APP_BASE_URL=https://betandwin.onrender.com` + `USE_TRACKED_LINKS=true`

## 4. Limites du plan Free

- Le site **s’endort** sans trafic (~15 min d’inactivité → ~50 s au réveil)
- Le disque SQLite est **éphémère** (stats clics reset au redeploy)
- Contenu paris : respecte les [ToS Render](https://render.com/docs/acceptable-use) — en cas de souci, bascule sur un VPS

## 4b. Empêcher le sommeil (liens `/r/…` instantanés)

Sur le plan **Free**, un clic Facebook/Telegram sur  
`https://betandwin.onrender.com/r/1xbet…` peut attendre ~50 s si le service dort.

### Option A — Keep-alive gratuit (déjà dans le repo)

Workflow GitHub Actions `.github/workflows/render-keepalive.yml` :
- ping `GET /health` **toutes les 10 minutes**
- réveille Render avant qu’il ne se couche

Après merge sur `main` : Actions → **Keep Render awake** → *Run workflow* une fois pour tester.  
Le secret `APP_BASE_URL` (déjà utilisé pour le bot) est utilisé s’il existe.

⚠️ Le keep-alive consomme tes **heures Free Render** (~750 h/mois).  
24 h/24 ≈ quasi tout le quota. Si tu satures, passe à l’option B ou limite le cron aux heures de pointe (ex. `*/10 7-22 * * *`).

### Option B — Plan Starter Render (~7 $/mois) — le plus fiable

Dashboard Render → service `betandwin` → **Settings → Plan** → **Starter**.  
Plus de spin-down : les redirects `/r/…` restent instantanés sans ping externe.

### Option C — Moniteur externe

[UptimeRobot](https://uptimerobot.com) (gratuit) ou [cron-job.org](https://cron-job.org) :  
HTTP GET toutes les 5–10 min sur `https://betandwin.onrender.com/health`.

## 5. Domaine custom (plus tard)

Render → ton service → **Settings → Custom Domains** → pointe un domaine acheté (Porkbun, etc.).
