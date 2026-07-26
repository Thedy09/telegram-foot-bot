# Bot Foot — Veille + Pronos + Affiches

## Flux automatique

1. **Veille** ESPN : Premier League, La Liga, Serie A, Bundesliga, Ligue 1, UCL, Europa, CAF CL, amicaux
2. **Prono** sur une affiche chic → publié sur **Telegram**
3. Après le match, **validation du score**
4. Si le prono est **gagné** → post **Facebook** avec affiche « PRONO VALIDÉ »

## Commandes

```bash
python update_fixtures.py --daily   # rafraîchir les matchs
python bot.py --test-affiche        # génère PNG dans generated/affiches/
python bot.py --predictions         # pipeline seul
python bot.py --tick                # tick complet (Actions / cron)

python bot.py --seed-demo-wins      # wins fictifs (test)
python bot.py --tiktok              # vidéo récap 9:16
python bot.py --recap               # récap TG/FB + TikTok (force)
```

## Récap hebdo & TikTok

- Dimanche ≥ 18h : affiche récap + post Telegram (+ Facebook si wins)
- Vidéo courte 9:16 dans `generated/tiktok/` (MP4 si imageio-ffmpeg, sinon GIF)
- Sur chaque win : clip TikTok individuel aussi généré (`predictions.tiktok_on_win`)
- Upload TikTok manuel → lien en bio vers Telegram / landing

## Config clé (`config.json`)

- `fixtures_scraper.sources` — compétitions surveillées
- `predictions.max_tips_per_day` — quota (défaut 3)
- `predictions.facebook_only_wins` — FB uniquement si prono gagné
- `facebook.page_id` + secret `FB_PAGE_TOKEN`
- `channel_id` Telegram + secret `TELEGRAM_BOT_TOKEN`

État des pronos : `state/tips.json`.
