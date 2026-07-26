# Mise en production — Affiliate / telegram-foot-bot

## 1. Secrets GitHub (Settings → Secrets and variables → Actions)

| Secret | Obligatoire | Description |
|--------|-------------|-------------|
| `TELEGRAM_BOT_TOKEN` | ✅ | Token @BotFather |
| `OPENROUTER_API_KEY` | recommandé | Posts IA |
| `FB_PAGE_TOKEN` | optionnel | Page Facebook |
| `ADMIN_USER_IDS` | optionnel | IDs Telegram admins (photos) |
| `AFFILIATE_1XBET_URL` | recommandé | Lien reffpa 1xBet |
| `AFFILIATE_BETWINNER_URL` | recommandé | Lien BetWinner (même importance) |
| `APP_BASE_URL` | ✅ (prod) | `https://betandwin.onrender.com` |
| `USE_TRACKED_LINKS` | ✅ (prod) | `true` |

## 2. Permissions Actions

Settings → Actions → General → **Read and write permissions** → Save  
(nécessaire pour committer `bot/state/` et `fixtures.json`)

## 3. Lancer

1. Onglet **Actions** → workflow **Foot Bot** → **Run workflow** → `tick`
2. Vérifie `@betandwin91` : un prono / post doit partir selon le créneau
3. Workflow **Scraper matchs** se lance aussi tout seul

## 4. TikTok

Les MP4 sont générées dans `bot/generated/tiktok/` pendant les runs (éphémère sur Actions).  
Pour garder les vidéos : lance en local `python bot.py --tiktok` ou `--recap`, puis upload manuel.

## 5. Dashboard + SEO (recommandé)

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Puis mets `APP_BASE_URL` + `USE_TRACKED_LINKS=true` dans les secrets.

### SEO public
| URL | Rôle |
|-----|------|
| `/` | Hub SEO (pays + bonus) |
| `/pays` | Liste des marchés |
| `/pays/togo` | Page SEO par pays |
| `/bonus-1xbet` · `/bonus-betwinner` | Pages marque |
| `/sitemap.xml` · `/robots.txt` | Indexation Google |
| `/dashboard` | Admin clics / campagnes |

### Google Search Console (à faire une fois)

1. [Search Console](https://search.google.com/search-console) → **Ajouter une propriété**
2. Type **Préfixe d’URL** → `https://betandwin.onrender.com` → valider
3. **Sitemaps** → entrer `sitemap.xml` → **Envoyer**  
   URL : `https://betandwin.onrender.com/sitemap.xml` (`robots.txt` la déclare déjà)

### Secrets bot (prod)

Repo → **Settings → Secrets and variables → Actions** :

```
APP_BASE_URL=https://betandwin.onrender.com
USE_TRACKED_LINKS=true
```

```bash
gh secret set APP_BASE_URL --body "https://betandwin.onrender.com" --repo Thedy09/telegram-foot-bot
gh secret set USE_TRACKED_LINKS --body "true" --repo Thedy09/telegram-foot-bot
```

## 6. Render (BetandWin)

Voir **[RENDER.md](./RENDER.md)** — URL : `https://betandwin.onrender.com`
