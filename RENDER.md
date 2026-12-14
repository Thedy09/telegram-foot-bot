# Déployer BetandWin sur Render (gratuit)

URL prévue : **https://betandwin.onrender.com**

## 1. Créer le service (2 min)

1. Va sur https://dashboard.render.com (compte GitHub)
2. **New** → **Blueprint**
3. Connecte le repo `Thedy09/telegram-foot-bot`
4. Render lit `render.yaml` → service `betandwin`
5. Avant Apply, renseigne les secrets (voir §2)
6. **Apply**

### Variante manuelle (sans Blueprint)

1. **New** → **Web Service**
2. Repo `Thedy09/telegram-foot-bot` · branche `main`
3. Runtime **Python 3**
4. Build : `pip install -r requirements-render.txt`
5. Start : `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
6. Plan **Free**
7. Variables d’environnement (voir ci-dessous)
8. **Settings → Build Filters** : ignorer `bot/state/**` et `bot/fixtures.json`

## 2. Variables d’environnement (owner)

| Clé | Obligatoire | Valeur |
|-----|-------------|--------|
| `AFFILIATE_1XBET_URL` | ✅ | ton lien 1xBet |
| `AFFILIATE_BETWINNER_URL` | ✅ | ton lien BetWinner |
| `APP_SECRET` | ✅ | chaîne longue aléatoire (ou `generateValue`) |
| `STATS_TOKEN` | ✅ pour `/stats` | jeton long aléatoire (**ne pas** le mettre dans une URL partagée / commit) |
| `DATABASE_URL` | ✅ prod | **Postgres Neon free** (voir §3). Ne pas laisser SQLite en prod. |
| `BOT_DATA_BASE_URL` | recommandé | `https://raw.githubusercontent.com/Thedy09/telegram-foot-bot/main` |
| `BOT_DATA_CACHE_SECONDS` | optionnel | `90` |
| `BRAND_NAME` | | `BetandWin` |
| `APP_BASE_URL` | | `https://betandwin.onrender.com` |
| `USE_TRACKED_LINKS` | | `true` |
| `CONTENT_TZ` | | `Africa/Lome` |

## 3. Stats durables — Neon Postgres (gratuit)

Le disque Render Free est **éphémère** : SQLite `./data/affiliate.db` est effacé à chaque deploy, restart ou spin-down. Les compteurs `/stats` doivent vivre ailleurs.

### À faire une fois (owner)

1. Crée un projet free sur [Neon](https://neon.tech) (ou autre Postgres free : Supabase, etc.).
2. Copie la connection string **pooled** (`…-pooler…`, `sslmode=require`).
3. Render → service `betandwin` → **Environment** → `DATABASE_URL` = cette URL  
   (format `postgresql://…` ; `postgres://` est accepté et normalisé).
4. Définis aussi `STATS_TOKEN` (valeur longue aléatoire).
5. Redeploy manuel une fois pour prendre la nouvelle DB (tables créées au démarrage).

Sans Neon, stopper les redeploys bot (ci-dessous) limite déjà les pertes, mais un spin-down ou un deploy code **efface encore** SQLite.

### Auth `/stats` (sans fuite dans les logs)

- **Recommandé** : ouvrir `/stats` → formulaire → cookie httponly `bw_stats`
- Ou header `X-Stats-Token: …` / `Authorization: Bearer …`
- Legacy : `/stats?token=…` fonctionne encore, mais **redirige immédiatement** vers `/stats` en posant le cookie (le token ne reste pas dans l’URL)

## 4. Plus de redeploy sur les commits d’état bot

Avant : ~36–59 deploys/jour → wipe SQLite + timeouts Free.

**Deux filets (code + Render) :**

1. Commits bot : message toujours `… [skip ci] [skip render]` (`scripts/ci_publish_lock.sh`)
2. `render.yaml` → `buildFilter.ignoredPaths` : `bot/state/**`, `bot/fixtures.json`

Le site lit pronos / calendrier / cotes **à la requête** via `BOT_DATA_BASE_URL` (raw GitHub, cache ~90 s), avec repli sur les fichiers du dernier deploy.

Les commits qui touchent `app/`, `content/`, etc. (ex. contenus hebdo) **déploient toujours**.

### Si le Blueprint n’a pas encore sync le `buildFilter`

Dashboard → service → **Settings → Build** → Build Filters → Ignored paths :

- `bot/state/**`
- `bot/fixtures.json`

## 5. Après le premier deploy

1. Ouvre https://betandwin.onrender.com
2. Teste https://betandwin.onrender.com/pays/togo
3. Teste un lien : https://betandwin.onrender.com/r/1xbet?src=test&c=render
4. Stats : https://betandwin.onrender.com/stats (formulaire + cookie)
5. Google Search Console → sitemap `https://betandwin.onrender.com/sitemap.xml`
6. Secret GitHub Actions : `APP_BASE_URL=https://betandwin.onrender.com` + `USE_TRACKED_LINKS=true`

## 6. Limites du plan Free

- Le site **s’endort** sans trafic (~15 min → ~50 s au réveil)
- SQLite local = **éphémère** → utiliser Neon pour les stats
- Contenu paris : [ToS Render](https://render.com/docs/acceptable-use)

## 6b. Empêcher le sommeil (liens `/r/…` instantanés)

[UptimeRobot](https://uptimerobot.com) ping `GET https://betandwin.onrender.com/health` toutes les **5 min**.

Config monitor :
- Type : **HTTP(s)**
- URL : `https://betandwin.onrender.com/health`
- Intervalle : **5 minutes**

> UptimeRobot Free envoie un **HEAD**. `/health` accepte GET et HEAD.

### Alternative payante — Plan Starter Render (~7 $/mois)

Dashboard → `betandwin` → **Settings → Plan** → **Starter**.

## 7. Domaine custom (plus tard)

Render → ton service → **Settings → Custom Domains**.

## Trade-offs (résumé)

| Approche | Coût | Effet |
|----------|------|--------|
| `[skip render]` + `buildFilter` | 0 | Plus de wipe stats / timeouts à chaque tick bot ; site à jour via raw GitHub |
| Neon `DATABASE_URL` | 0 (free tier) | Stats survivent aussi aux deploys code et spin-downs |
| Disk Render persistant | payant | Non retenu (plan Free) |
| Garder SQLite seul | 0 | Stats encore perdues au spin-down / deploy code |
