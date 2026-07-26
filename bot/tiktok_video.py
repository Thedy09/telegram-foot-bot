#!/usr/bin/env python3
"""
Vidéos courtes TikTok (9:16) à partir des wins / récap.

Génère un MP4 si imageio-ffmpeg est dispo, sinon un GIF animé.
Durée cible ~12–18 s — prêt à uploader manuellement (ou via CapCut).
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

try:
    import links as affiliate_links
except Exception:  # pragma: no cover
    affiliate_links = None

log = logging.getLogger("foot-bot.tiktok")

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "generated" / "tiktok"
CONFIG_PATH = BASE_DIR / "config.json"

# TikTok vertical
TW, TH = 1080, 1920
FPS = 24

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _font(size: int, bold: bool = True):
    for path in FONT_CANDIDATES:
        p = Path(path)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _cfg() -> dict:
    import json

    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _gradient_bg(accent=(212, 175, 55)) -> Image.Image:
    bg_top = (12, 16, 22)
    bg_bot = (18, 32, 24)
    img = Image.new("RGB", (TW, TH), bg_top)
    draw = ImageDraw.Draw(img)
    for y in range(TH):
        t = y / (TH - 1)
        r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
        draw.line([(0, y), (TW, y)], fill=(r, g, b))
    overlay = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([TW * 0.05, -TH * 0.1, TW * 1.1, TH * 0.45], fill=(*accent, 32))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def _fit(draw, text: str, font, max_w: int) -> str:
    if draw.textlength(text, font=font) <= max_w:
        return text
    ell = "…"
    while text and draw.textlength(text + ell, font=font) > max_w:
        text = text[:-1]
    return text + ell


def _slide_intro(brand: str, week_label: str, n_wins: int, hit_rate: float) -> Image.Image:
    img = _gradient_bg()
    draw = ImageDraw.Draw(img)
    accent = (212, 175, 55)
    ink = (245, 240, 230)
    muted = (168, 162, 148)
    margin = 64
    draw.rectangle([margin, margin, TW - margin, TH - margin], outline=accent, width=3)

    draw.text((TW // 2, 280), brand.upper(), font=_font(44), fill=accent, anchor="mt")
    draw.text((TW // 2, 380), "RÉCAP WINS", font=_font(72), fill=ink, anchor="mt")
    draw.text((TW // 2, 480), week_label, font=_font(36, False), fill=muted, anchor="mt")
    draw.text((TW // 2, 700), str(n_wins), font=_font(140), fill=ink, anchor="mt")
    draw.text((TW // 2, 860), "PRONOS VALIDÉS", font=_font(40), fill=accent, anchor="mt")
    draw.text(
        (TW // 2, 980),
        f"Taux · {hit_rate}%",
        font=_font(40, False),
        fill=muted,
        anchor="mt",
    )
    draw.text(
        (TW // 2, TH - 160),
        "18+ · Jouer responsable",
        font=_font(28, False),
        fill=muted,
        anchor="mt",
    )
    return img


def _slide_win(tip: dict, index: int, total: int) -> Image.Image:
    img = _gradient_bg()
    draw = ImageDraw.Draw(img)
    accent = (212, 175, 55)
    ink = (245, 240, 230)
    muted = (168, 162, 148)
    margin = 64
    draw.rectangle([margin, margin, TW - margin, TH - margin], outline=accent, width=3)

    draw.text(
        (TW // 2, 220),
        f"WIN {index}/{total}",
        font=_font(36),
        fill=accent,
        anchor="mt",
    )
    comp = _fit(draw, str(tip.get("competition", "FOOT")).upper(), _font(32, False), TW - 200)
    draw.text((TW // 2, 320), comp, font=_font(32, False), fill=muted, anchor="mt")

    home = _fit(draw, str(tip.get("home", "?")).upper(), _font(64), TW - 180)
    away = _fit(draw, str(tip.get("away", "?")).upper(), _font(64), TW - 180)
    draw.text((TW // 2, 480), home, font=_font(64), fill=ink, anchor="mt")
    draw.text((TW // 2, 580), "versus", font=_font(40, False), fill=accent, anchor="mt")
    draw.text((TW // 2, 680), away, font=_font(64), fill=ink, anchor="mt")

    pick = _fit(
        draw,
        str(tip.get("selection_label", "")).upper(),
        _font(48),
        TW - 200,
    )
    draw.rounded_rectangle(
        [120, 860, TW - 120, 1120],
        radius=28,
        fill=(28, 32, 30),
        outline=accent,
        width=2,
    )
    draw.text((TW // 2, 910), "SÉLECTION", font=_font(28, False), fill=muted, anchor="mt")
    draw.text((TW // 2, 990), pick, font=_font(44), fill=ink, anchor="mt")

    score = tip.get("score_label") or "VALIDÉ ✓"
    draw.text((TW // 2, 1280), str(score), font=_font(40), fill=accent, anchor="mt")
    return img


def _slide_cta(brand: str) -> Image.Image:
    img = _gradient_bg()
    draw = ImageDraw.Draw(img)
    accent = (212, 175, 55)
    ink = (245, 240, 230)
    muted = (168, 162, 148)
    margin = 64
    draw.rectangle([margin, margin, TW - margin, TH - margin], outline=accent, width=3)

    tokens = (
        affiliate_links.format_tokens(source="tiktok", campaign="video-recap")
        if affiliate_links is not None
        else {
            "telegram_channel_url": _cfg().get("telegram_channel_url", ""),
            "registration_link": _cfg().get("registration_link", ""),
        }
    )
    tg = tokens.get("telegram_channel_url") or "t.me/betandwin91"
    # Affiche un handle court plutôt que l'URL longue sur la vidéo
    tg_handle = tg.replace("https://", "").replace("http://", "")

    draw.text((TW // 2, 420), brand.upper(), font=_font(48), fill=accent, anchor="mt")
    draw.text((TW // 2, 560), "PRONOS GRATUITS", font=_font(64), fill=ink, anchor="mt")
    draw.text((TW // 2, 680), "chaque jour", font=_font(44, False), fill=muted, anchor="mt")
    draw.text((TW // 2, 900), "Telegram", font=_font(36, False), fill=muted, anchor="mt")
    draw.text((TW // 2, 980), tg_handle, font=_font(48), fill=ink, anchor="mt")
    draw.text((TW // 2, 1180), "1xBet & BetWinner", font=_font(40), fill=accent, anchor="mt")
    draw.text((TW // 2, 1260), "liens en bio 👇", font=_font(36, False), fill=muted, anchor="mt")
    draw.text(
        (TW // 2, TH - 160),
        "18+ · Jouer responsable",
        font=_font(28, False),
        fill=muted,
        anchor="mt",
    )
    return img


def _ken_burns(base: Image.Image, frame_i: int, n_frames: int) -> Image.Image:
    """Léger zoom progressif (présence sans bruit)."""
    t = frame_i / max(n_frames - 1, 1)
    scale = 1.0 + 0.04 * t
    nw, nh = int(TW * scale), int(TH * scale)
    resized = base.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - TW) // 2
    top = (nh - TH) // 2
    return resized.crop((left, top, left + TW, top + TH))


def _frames_for_stats(stats: dict[str, Any]) -> list[Image.Image]:
    brand = str(stats.get("brand", "BetAndWin91"))
    week_label = f"{stats.get('start', '')} → {stats.get('end', '')}"
    wins = list(stats.get("highlights") or stats.get("wins") or [])[:5]
    n_wins = int(stats.get("n_wins", len(wins)))
    hit = float(stats.get("hit_rate", 0))

    slides: list[tuple[Image.Image, float]] = [
        (_slide_intro(brand, week_label, n_wins, hit), 3.0),
    ]
    for i, tip in enumerate(wins, start=1):
        slides.append((_slide_win(tip, i, max(len(wins), 1)), 2.8))
    slides.append((_slide_cta(brand), 3.5))

    frames: list[Image.Image] = []
    for base, seconds in slides:
        n = max(int(seconds * FPS), 1)
        for i in range(n):
            frames.append(_ken_burns(base, i, n))
    return frames


def _encode_mp4(frames: list[Image.Image], out: Path) -> Path | None:
    """Encode via imageio-ffmpeg (binaire embarqué) ou ffmpeg système."""
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        import imageio.v2 as imageio
        import numpy as np

        writer = imageio.get_writer(
            str(out),
            fps=FPS,
            codec="libx264",
            quality=8,
            pixelformat="yuv420p",
            macro_block_size=1,
        )
        try:
            for fr in frames:
                writer.append_data(np.asarray(fr.convert("RGB")))
        finally:
            writer.close()
        if out.exists() and out.stat().st_size > 0:
            return out
    except Exception as e:
        log.warning("imageio MP4 échoué (%s) — tentative ffmpeg / GIF", e)

    # ffmpeg CLI si présent
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i, fr in enumerate(frames):
            fr.save(tmp_path / f"f_{i:05d}.png")
        cmd = [
            "ffmpeg",
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(tmp_path / "f_%05d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            if out.exists():
                return out
        except (FileNotFoundError, subprocess.CalledProcessError):
            pass
    return None


def _encode_gif(frames: list[Image.Image], out: Path) -> Path:
    """Fallback universel (TikTok préfère MP4 — à convertir / re-upload)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    # Sous-échantillonner pour taille raisonnable
    step = max(1, len(frames) // 60)
    slim = [frames[i].resize((540, 960), Image.Resampling.LANCZOS) for i in range(0, len(frames), step)]
    slim[0].save(
        out,
        save_all=True,
        append_images=slim[1:],
        duration=int(1000 / (FPS / step)),
        loop=0,
        optimize=True,
    )
    return out


def render_weekly_tiktok(stats: dict[str, Any]) -> Path:
    """Vidéo récap hebdo → generated/tiktok/recap_WEEK.mp4 (ou .gif)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    week = stats.get("week_key", "week")
    frames = _frames_for_stats(stats)
    mp4 = OUT_DIR / f"recap_{week}.mp4"
    path = _encode_mp4(frames, mp4)
    if path:
        log.info("Vidéo TikTok MP4 : %s (%d frames)", path, len(frames))
        return path
    gif = OUT_DIR / f"recap_{week}.gif"
    path = _encode_gif(frames, gif)
    log.info("Vidéo TikTok GIF (fallback) : %s", path)
    return path


def render_tip_tiktok(tip: dict[str, Any], *, won: bool = False) -> Path:
    """Clip court d'un seul prono (jour / win)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    brand = tip.get("brand") or _cfg().get("channel_id", "BetAndWin91").lstrip("@")
    stats = {
        "brand": brand,
        "week_key": tip.get("id", "tip"),
        "start": tip.get("when_label", "Aujourd'hui"),
        "end": "",
        "n_wins": 1 if won else 0,
        "hit_rate": 100.0 if won else 0.0,
        "highlights": [tip] if won or tip else [],
        "wins": [tip],
    }
    # Intro courte + slide tip + CTA
    frames: list[Image.Image] = []
    intro = _slide_intro(brand, tip.get("when_label", ""), 1 if won else 0, 100.0 if won else 0.0)
    for i in range(int(2.2 * FPS)):
        frames.append(_ken_burns(intro, i, int(2.2 * FPS)))
    win_slide = _slide_win(tip, 1, 1)
    for i in range(int(4.0 * FPS)):
        frames.append(_ken_burns(win_slide, i, int(4.0 * FPS)))
    cta = _slide_cta(brand)
    for i in range(int(3.0 * FPS)):
        frames.append(_ken_burns(cta, i, int(3.0 * FPS)))

    stem = f"tip_{tip.get('id', 'demo')}_{'win' if won else 'tip'}"
    mp4 = OUT_DIR / f"{stem}.mp4"
    path = _encode_mp4(frames, mp4)
    if path:
        return path
    return _encode_gif(frames, OUT_DIR / f"{stem}.gif")
