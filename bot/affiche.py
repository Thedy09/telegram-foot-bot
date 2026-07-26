#!/usr/bin/env python3
"""Affiches matchday BetandWin — fond stade, typo forte, bandeau ticket."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "generated" / "affiches"
ASSETS = BASE_DIR / "assets"
STADIUM = ASSETS / "stadium.jpg"
FONTS = ASSETS / "fonts"

# Portrait Instagram / Facebook
W, H = 1080, 1350

# Palette BetandWin
GOLD = (201, 162, 39)
GOLD_SOFT = (228, 199, 107)
INK = (18, 21, 28)
CREAM = (251, 250, 247)
MUTED = (180, 176, 168)
DARK = (12, 14, 18)

FONT_FALLBACKS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def _font(size: int, *, weight: str = "regular") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """weight: regular | medium | bold"""
    bundled = {
        "bold": FONTS / "SpaceGrotesk-Bold.ttf",
        "medium": FONTS / "SpaceGrotesk-Medium.ttf",
        "regular": FONTS / "SpaceGrotesk.ttf",
    }
    body = {
        "bold": FONTS / "Lato-Bold.ttf",
        "medium": FONTS / "Lato-Regular.ttf",
        "regular": FONTS / "Lato-Regular.ttf",
    }
    # Display sizes → Space Grotesk ; petites tailles → Lato
    primary = bundled.get(weight) if size >= 28 else body.get(weight)
    candidates = [primary, bundled.get(weight), body.get(weight), *FONT_FALLBACKS]
    for path in candidates:
        if path is None:
            continue
        p = Path(path)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    if draw.textlength(text, font=font) <= max_width:
        return text
    ell = "…"
    while text and draw.textlength(text + ell, font=font) > max_width:
        text = text[:-1]
    return text + ell


def _stadium_base(*, won: bool = False) -> Image.Image:
    """Fond stade flouté + voile nuit (or léger si win)."""
    if STADIUM.exists():
        bg = Image.open(STADIUM).convert("RGB")
        bg = ImageOps.fit(bg, (W, H), method=Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=6))
    else:
        bg = Image.new("RGB", (W, H), DARK)

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Dégradé vertical sombre
    for y in range(H):
        t = y / (H - 1)
        # Plus clair en haut-centre, plus sombre en bas (bandeau ticket)
        a = int(155 + 70 * t)
        od.line([(0, y), (W, y)], fill=(INK[0], INK[1], INK[2], a))
    # Halo or discret en haut
    gold_a = 40 if won else 22
    od.ellipse([-W * 0.2, -H * 0.35, W * 1.2, H * 0.45], fill=(*GOLD, gold_a))
    if won:
        od.rectangle([0, 0, W, 8], fill=(*GOLD, 220))

    return Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")


def render_tip_affiche(tip: dict[str, Any], *, won: bool = False) -> Path:
    """Affiche matchday — renvoie le chemin PNG."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tip_id = tip.get("id") or "tip"

    img = _stadium_base(won=won)
    draw = ImageDraw.Draw(img)

    brand = str(tip.get("brand", "BetandWin"))
    competition = tip.get("competition", "Football")
    home = tip.get("home", "Home")
    away = tip.get("away", "Away")
    when = tip.get("when_label", "")
    selection = tip.get("selection_label", tip.get("selection", ""))
    confidence = tip.get("confidence", "")
    footer = tip.get("footer_short", "18+ · Jouer responsable")

    f_brand = _font(42, weight="bold")
    f_badge = _font(24, weight="medium")
    f_comp = _font(26, weight="regular")
    f_team = _font(68, weight="bold")
    f_x = _font(44, weight="medium")
    f_when = _font(28, weight="regular")
    f_pick_label = _font(22, weight="medium")
    f_pick = _font(52, weight="bold")
    f_conf = _font(26, weight="regular")
    f_foot = _font(20, weight="regular")

    pad = 64
    max_w = W - 2 * pad

    # —— Header marque
    y = 72
    draw.text((pad, y), brand.upper(), font=f_brand, fill=GOLD)
    badge = "PRONO VALIDÉ" if won else "PRONO DU JOUR"
    bw = draw.textlength(badge, font=f_badge) + 36
    bx0 = W - pad - bw
    draw.rounded_rectangle([bx0, y + 4, W - pad, y + 48], radius=6, fill=GOLD if won else (40, 38, 32))
    draw.text(
        ((bx0 + W - pad) / 2, y + 26),
        badge,
        font=f_badge,
        fill=INK if won else CREAM,
        anchor="mm",
    )

    # Fine ligne or
    y = 140
    draw.line([(pad, y), (W - pad, y)], fill=GOLD, width=2)

    # Compétition + horaire
    y = 168
    comp_txt = _fit_text(draw, str(competition).upper(), f_comp, max_w)
    draw.text((pad, y), comp_txt, font=f_comp, fill=MUTED)
    if when:
        draw.text((W - pad, y), when, font=f_when, fill=MUTED, anchor="rt")

    # —— Match (centre)
    y = 320
    home_txt = _fit_text(draw, str(home).upper(), f_team, max_w)
    away_txt = _fit_text(draw, str(away).upper(), f_team, max_w)
    draw.text((W // 2, y), home_txt, font=f_team, fill=CREAM, anchor="mt")
    y += 100
    draw.text((W // 2, y), "×", font=f_x, fill=GOLD, anchor="mt")
    y += 88
    draw.text((W // 2, y), away_txt, font=f_team, fill=CREAM, anchor="mt")

    # —— Bandeau ticket bas
    strip_top = H - 340
    base_rgba = img.convert("RGBA")
    strip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(strip)
    sd.rectangle([0, strip_top, W, H], fill=(14, 16, 20, 235))
    sd.rectangle([0, strip_top, W, strip_top + 4], fill=(*GOLD, 255))
    for x in range(40, W - 20, 28):
        sd.ellipse([x, strip_top - 6, x + 12, strip_top + 6], fill=(*DARK, 255))
    img = Image.alpha_composite(base_rgba, strip).convert("RGB")
    draw = ImageDraw.Draw(img)

    ty = strip_top + 36
    draw.text((pad, ty), "SÉLECTION", font=f_pick_label, fill=GOLD)
    ty += 44
    pick = _fit_text(draw, str(selection).upper(), f_pick, max_w)
    draw.text((pad, ty), pick, font=f_pick, fill=CREAM)
    if confidence:
        ty += 70
        draw.text((pad, ty), f"Confiance  ·  {confidence}", font=f_conf, fill=GOLD_SOFT)

    draw.text((W // 2, H - 48), footer, font=f_foot, fill=MUTED, anchor="mt")
    if won:
        draw.text((W - pad, strip_top + 36), "CONFIRMÉ", font=f_pick_label, fill=GOLD, anchor="rt")

    suffix = "win" if won else "tip"
    out = OUT_DIR / f"{tip_id}_{suffix}.png"
    img.save(out, "PNG", optimize=True)
    return out


def render_weekly_recap(stats: dict[str, Any]) -> Path:
    """Récap hebdo — même langage visuel matchday."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    week = stats.get("week_key", "week")

    img = _stadium_base(won=True)
    draw = ImageDraw.Draw(img)

    brand = str(stats.get("brand", "BetandWin"))
    f_brand = _font(42, weight="bold")
    f_title = _font(48, weight="bold")
    f_stat = _font(64, weight="bold")
    f_label = _font(22, weight="medium")
    f_row = _font(28, weight="bold")
    f_meta = _font(26, weight="regular")
    f_foot = _font(20, weight="regular")

    pad = 64
    y = 72
    draw.text((pad, y), brand.upper(), font=f_brand, fill=GOLD)
    y = 140
    draw.line([(pad, y), (W - pad, y)], fill=GOLD, width=2)
    y = 170
    draw.text((pad, y), "RÉCAP DE LA SEMAINE", font=f_title, fill=CREAM)
    y += 56
    draw.text(
        (pad, y),
        f"{stats.get('start', '')}  →  {stats.get('end', '')}",
        font=f_meta,
        fill=MUTED,
    )

    # Stats en rangée (pas de cartes bordées)
    y = 320
    cards = [
        (str(stats.get("n_wins", 0)), "WINS"),
        (f"{stats.get('hit_rate', 0)}%", "RÉUSSITE"),
        (str(stats.get("n_losses", 0)), "PERTES"),
    ]
    col_w = (W - 2 * pad) // 3
    for i, (val, label) in enumerate(cards):
        cx = pad + i * col_w + col_w // 2
        draw.text((cx, y), val, font=f_stat, fill=CREAM, anchor="mt")
        draw.text((cx, y + 78), label, font=f_label, fill=GOLD, anchor="mt")

    y = 480
    draw.line([(pad, y), (W - pad, y)], fill=(60, 58, 52), width=1)
    y = 520
    draw.text((pad, y), "TOP WINS", font=f_label, fill=GOLD)
    y += 48

    highlights = stats.get("highlights") or []
    if not highlights:
        draw.text((pad, y), "Aucun win cette semaine", font=f_row, fill=MUTED)
    else:
        for t in highlights[:5]:
            line = f"{t.get('home', '?')}  ×  {t.get('away', '?')}"
            line = _fit_text(draw, line, f_row, W - 2 * pad)
            pick = _fit_text(draw, str(t.get("selection_label", "")), f_meta, W - 2 * pad)
            draw.text((pad, y), line, font=f_row, fill=CREAM)
            y += 34
            draw.text((pad, y), pick, font=f_meta, fill=MUTED)
            y += 48

    draw.text((W // 2, H - 48), "18+ · Jouer responsable", font=f_foot, fill=MUTED, anchor="mt")
    out = OUT_DIR / f"recap_{week}.png"
    img.save(out, "PNG", optimize=True)
    return out
