"""File d'attente TikTok / WhatsApp — assets générés prêts à poster."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TIKTOK_DIR = ROOT / "bot" / "generated" / "tiktok"
AFFICHES_DIR = ROOT / "bot" / "generated" / "affiches"
SHARE_DIR = ROOT / "bot" / "generated" / "share"


@dataclass
class MediaItem:
    name: str
    path: str
    kind: str  # tiktok | affiche | whatsapp
    size_kb: int
    mtime: float

    @property
    def download_url(self) -> str:
        return f"/media/{self.kind}/{self.name}"


def _scan(directory: Path, kind: str, patterns: tuple[str, ...] = ("*.mp4", "*.gif", "*.png", "*.jpg")) -> list[MediaItem]:
    if not directory.exists():
        return []
    items: list[MediaItem] = []
    for pattern in patterns:
        for p in directory.glob(pattern):
            if not p.is_file():
                continue
            items.append(
                MediaItem(
                    name=p.name,
                    path=str(p),
                    kind=kind,
                    size_kb=max(1, p.stat().st_size // 1024),
                    mtime=p.stat().st_mtime,
                )
            )
    items.sort(key=lambda m: m.mtime, reverse=True)
    return items


def list_tiktok(limit: int = 20) -> list[MediaItem]:
    return _scan(TIKTOK_DIR, "tiktok", ("*.mp4", "*.gif"))[:limit]


def list_affiches(limit: int = 20) -> list[MediaItem]:
    return _scan(AFFICHES_DIR, "affiche", ("*.png",))[:limit]


def list_whatsapp(limit: int = 20) -> list[MediaItem]:
    return _scan(SHARE_DIR, "whatsapp", ("*.png",))[:limit]


def resolve_media(kind: str, name: str) -> Path | None:
    safe = Path(name).name
    if kind == "tiktok":
        base = TIKTOK_DIR
    elif kind == "affiche":
        base = AFFICHES_DIR
    elif kind == "whatsapp":
        base = SHARE_DIR
    else:
        return None
    path = (base / safe).resolve()
    if not str(path).startswith(str(base.resolve())):
        return None
    return path if path.is_file() else None


def generate_whatsapp_card(promo_code: str = "THD09", brand: str = "BetandWin") -> Path | None:
    """Génère une carte share WhatsApp via le module affiche du bot."""
    SHARE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        import sys

        bot_dir = str(ROOT / "bot")
        if bot_dir not in sys.path:
            sys.path.insert(0, bot_dir)
        import affiche as affiche_mod
    except Exception:
        return None

    out = affiche_mod.render_promo_affiche(
        {
            "id": "whatsapp-share",
            "brand": brand,
            "headline": "Bonus & inscription",
            "home": "1xBet",
            "away": "BetWinner",
            "when_label": "Partage WhatsApp",
            "offer": "BONUS BIENVENUE",
            "tagline": "Inscris-toi avec le code",
            "promo_code": promo_code,
            "footer_short": "18+ · Jouer responsable",
        }
    )
    dest = SHARE_DIR / "whatsapp_promo.png"
    dest.write_bytes(out.read_bytes())
    return dest
