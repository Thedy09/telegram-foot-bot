# AGENTS.md

## Cursor Cloud specific instructions

Single Python app (Python 3.12 available; README states 3.11+): a Telegram bot that
publishes football (matchs amicaux) betting/promo posts to the channel in
`config.json` (`@betandwin91`), with optional AI copywriting and Facebook mirroring.
There is **no database, no Docker, no web server, and no configured lint or automated
test framework** — validation is done via the CLI flags on `bot.py` and the manual
`test_post.py` script (see `README.md` for the full command list).

Dependencies (`requests`, `schedule`) are installed by the startup update script; no
manual install is normally needed.

Non-obvious gotchas:

- `bot.py` calls `raise SystemExit(...)` **at import time** if no Telegram token is
  found (`TELEGRAM_BOT_TOKEN` env var, or `bot_token` in `config.json`). This means
  *anything* that imports `bot` — including `test_post.py`, `python bot.py --test-gen`,
  and `python bot.py --tick` — fails immediately without a token, even for operations
  that never publish. To exercise generation logic without real credentials, set a
  dummy token and call the builders directly, e.g.
  `TELEGRAM_BOT_TOKEN=dummy python3 -c "import bot; print(bot.build_message('prono_du_jour'))"`.
  This builds the real post text (from `fixtures.json`/`posts.json`) without any
  network call, because nothing invokes `send`/`_post_*`.
- Actually **publishing to Telegram requires a real bot token AND the bot must be an
  admin of the target channel** (`config.json` → `channel_id`). Those are external
  credentials the agent cannot self-provision.
- `OPENROUTER_API_KEY` (AI posts) and `FB_PAGE_TOKEN` (Facebook) are optional; without
  them the bot logs a warning and falls back to `fixtures.json` + `posts.json` content.
- `update_fixtures.py` needs **no secrets** (it scrapes the public ESPN API). Use
  `python3 update_fixtures.py --dry-run` when testing so you don't rewrite the
  committed `fixtures.json`.
- Runtime state lives in `state/*.json` (rotation/dedupe). In one-shot `--tick` mode
  each run is a fresh process, so this persisted state is what prevents re-posting the
  same content.
