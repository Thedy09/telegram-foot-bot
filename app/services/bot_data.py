"""Lecture des JSON bot (pronos, fixtures, cotes) avec fetch distant optionnel.

Sur Render Free, les commits d'état bot ne redéploient plus le site. Pour
afficher des données fraîches sans redeploy, on peut tirer les fichiers depuis
raw.githubusercontent.com (repo public) avec un cache court, en retombant sur
les fichiers locaux du checkout déployé.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings

ROOT = Path(__file__).resolve().parents[2]

_cache: dict[str, tuple[float, Any]] = {}
_lock = threading.Lock()


def invalidate_bot_data_cache() -> None:
    with _lock:
        _cache.clear()


def load_bot_json(rel_path: str, *, default: Any = None) -> Any:
    """Charge un JSON relatif à la racine du repo (ex. bot/state/tips.json)."""
    settings = get_settings()
    ttl = max(5, int(settings.bot_data_cache_seconds or 60))
    now = time.monotonic()

    with _lock:
        hit = _cache.get(rel_path)
        if hit is not None and (now - hit[0]) < ttl:
            return hit[1]

    data = _fetch_remote(rel_path)
    if data is None:
        data = _read_local(rel_path, default=default)

    with _lock:
        _cache[rel_path] = (now, data)
    return data


def _fetch_remote(rel_path: str) -> Any | None:
    base = (get_settings().bot_data_base_url or "").rstrip("/")
    if not base:
        return None
    url = f"{base}/{rel_path.lstrip('/')}"
    try:
        with httpx.Client(timeout=5.0, follow_redirects=True) as client:
            response = client.get(url, headers={"User-Agent": "betandwin-site/1.0"})
            if response.status_code != 200:
                return None
            return response.json()
    except Exception as exc:
        print(f"bot_data remote fetch failed for {rel_path}: {exc}", flush=True)
        return None


def _read_local(rel_path: str, *, default: Any = None) -> Any:
    path = ROOT / rel_path
    if not path.exists():
        return {} if default is None else default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {} if default is None else default
