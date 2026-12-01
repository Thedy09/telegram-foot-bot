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

### Solution en place — UptimeRobot (gratuit)

[UptimeRobot](https://uptimerobot.com) ping `GET https://betandwin.onrender.com/health` toutes les **5 min**.  
Ça garde Render éveillé **sans consommer** les minutes GitHub Actions.

Config monitor :
- Type : **HTTP(s)**
- URL : `https://betandwin.onrender.com/health`
- Intervalle : **5 minutes**

> UptimeRobot Free envoie un **HEAD** (pas un GET). L’endpoint `/health` accepte
> les deux. Si le moniteur reste rouge après un redeploy, utilise un moniteur
> **Keyword** (GET) avec mot-clé `ok`, ou vérifie l’URL exacte.

### Alternative payante — Plan Starter Render (~7 $/mois)

Dashboard Render → service `betandwin` → **Settings → Plan** → **Starter**.  
Plus de spin-down, sans moniteur externe.

⚠️ Le keep-alive (UptimeRobot ou autre) consomme tes **heures Free Render** (~750 h/mois).  
24 h/24 ≈ quasi tout le quota. Si tu satures, passe au Starter.

Les commits d'état du bot (`bot/state`, `bot/fixtures.json`) partent toutes les
quelques minutes. Un deploy Render à chaque commit se chevauche avec le
précédent : le port est ouvert, mais Render abandonne au bout d'environ
15 min (`Port scan timeout`). `scripts/ci_publish_lock.sh` n'ajoute
`[skip render]` que lorsque le dernier commit déployable a moins de 20 min.
Le site se met à jour au plus une fois par 20 min, et les commits sautés
sont inclus dans le deploy suivant.

## 5. Domaine custom (plus tard)

Render → ton service → **Settings → Custom Domains** → pointe un domaine acheté (Porkbun, etc.).
