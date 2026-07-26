#!/usr/bin/env python3
"""Lance manuellement la campagne hebdomadaire (cron / systemd / GitHub Actions)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.models.db import SessionLocal, init_db  # noqa: E402
from app.services.weekly_campaign import run_weekly_campaign  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Campagne affiliée hebdomadaire")
    parser.add_argument("--week", default=None, help="ex: 2026-W30")
    parser.add_argument("--no-telegram", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    init_db()
    settings = get_settings()
    db = SessionLocal()
    try:
        result = run_weekly_campaign(
            db,
            settings,
            week_key=args.week,
            publish_telegram=not args.no_telegram,
            force=args.force,
        )
    finally:
        db.close()

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") in {"done", "already_done"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
