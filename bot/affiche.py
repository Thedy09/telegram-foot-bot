#!/usr/bin/env python3
"""Génère des affiches chic pour les pronostics (Telegram + Facebook)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "generated" / "affiches"

# Portrait Instagram / Facebook
W, H = 1080, 1350

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    preferred = FONT_CANDIDATES[0] if bold else FONT_CANDIDATES[1]
    for path in [preferred, *FONT_CANDIDATES]:
        p = Path(path)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    """Tronque avec ellipse si trop long."""
    if draw.textlength(text, font=font) <= max_width:
        return text
    ell = "…"
    while text and draw.textlength(text + ell, font=font) > max_width:
        text = text[:-1]
    return text + ell


def _accent_from_id(tip_id: str) -> tuple[int, int, int]:
    """Accent doré / champagne stable par tip (évite le violet générique)."""
    dig = int(hashlib.sha256(tip_id.encode()).hexdigest()[:6], 16)
    variants = [
        (212, 175, 55),   # or
        (232, 196, 120),  # champagne
        (186, 148, 74),   # bronze chic
        (245, 222, 160),  # sand gold
    ]
    return variants[dig % len(variants)]


def render_tip_affiche(tip: dict[str, Any], *, won: bool = False) -> Path:
    """Crée une affiche chic et renvoie le chemin PNG."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tip_id = tip.get("id") or "tip"
    accent = _accent_from_id(tip_id)
    ink = (245, 240, 230)
    muted = (168, 162, 148)
    bg_top = (12, 16, 22)
    bg_bot = (22, 28, 24) if not won else (18, 32, 24)

    img = Image.new("RGB", (W, H), bg_top)
    draw = ImageDraw.Draw(img)

    # Fond dégradé vertical
    for y in range(H):
        t = y / (H - 1)
        r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # Voile radial discret (ellipse)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([W * 0.15, -H * 0.15, W * 1.05, H * 0.55], fill=(*accent, 28))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Cadre fin
    margin = 48
    draw.rectangle(
        [margin, margin, W - margin, H - margin],
        outline=(*accent,),
        width=2,
    )
    draw.rectangle(
        [margin + 10, margin + 10, W - margin - 10, H - margin - 10],
        outline=(70, 68, 60),
        width=1,
    )

    brand = tip.get("brand", "BetAndWin91")
    competition = tip.get("competition", "Football")
    home = tip.get("home", "Home")
    away = tip.get("away", "Away")
    when = tip.get("when_label", "")
    selection = tip.get("selection_label", tip.get("selection", ""))
    confidence = tip.get("confidence", "")
    footer = tip.get("footer_short", "18+ · Jouer responsable")

    f_brand = _font(36, bold=True)
    f_comp = _font(28, bold=False)
    f_team = _font(64, bold=True)
    f_vs = _font(40, bold=False)
    f_label = _font(26, bold=False)
    f_pick = _font(48, bold=True)
    f_meta = _font(30, bold=False)
    f_foot = _font(22, bold=False)

    y = margin + 56
    draw.text((W // 2, y), brand.upper(), font=f_brand, fill=accent, anchor="mt")
    y += 56
    badge = "PRONO VALIDÉ ✓" if won else "PRONO DU JOUR"
    draw.text((W // 2, y), badge, font=f_comp, fill=ink if won else muted, anchor="mt")
    y += 48

    # Ligne or
    draw.line([(W * 0.28, y), (W * 0.72, y)], fill=accent, width=2)
    y += 40

    comp_txt = _fit_text(draw, competition.upper(), f_comp, W - 2 * margin - 80)
    draw.text((W // 2, y), comp_txt, font=f_comp, fill=muted, anchor="mt")
    y += 70

    home_txt = _fit_text(draw, home.upper(), f_team, W - 2 * margin - 60)
    away_txt = _fit_text(draw, away.upper(), f_team, W - 2 * margin - 60)
    draw.text((W // 2, y), home_txt, font=f_team, fill=ink, anchor="mt")
    y += 78
    draw.text((W // 2, y), "versus", font=f_vs, fill=accent, anchor="mt")
    y += 70
    draw.text((W // 2, y), away_txt, font=f_team, fill=ink, anchor="mt")
    y += 90

    if when:
        draw.text((W // 2, y), when, font=f_meta, fill=muted, anchor="mt")
        y += 56

    # Carte sélection
    card_top = y
    card_bot = y + 220
    draw.rounded_rectangle(
        [margin + 40, card_top, W - margin - 40, card_bot],
        radius=24,
        fill=(28, 32, 30),
        outline=accent,
        width=2,
    )
    draw.text(
        (W // 2, card_top + 36),
        "SÉLECTION",
        font=f_label,
        fill=muted,
        anchor="mt",
    )
    pick = _fit_text(draw, selection.upper(), f_pick, W - 2 * margin - 120)
    draw.text((W // 2, card_top + 100), pick, font=f_pick, fill=ink, anchor="mt")
    if confidence:
        draw.text(
            (W // 2, card_top + 168),
            f"Confiance · {confidence}",
            font=f_meta,
            fill=accent,
            anchor="mt",
        )

    # Pied
    draw.text(
        (W // 2, H - margin - 70),
        footer,
        font=f_foot,
        fill=muted,
        anchor="mt",
    )
    if won:
        draw.text(
            (W // 2, H - margin - 110),
            "RÉSULTAT CONFIRMÉ",
            font=f_label,
            fill=accent,
            anchor="mt",
        )

    suffix = "win" if won else "tip"
    out = OUT_DIR / f"{tip_id}_{suffix}.png"
    img.save(out, "PNG", optimize=True)
    return out


def render_weekly_recap(stats: dict[str, Any]) -> Path:
    """Affiche chic du récap hebdo (wins / taux)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    week = stats.get("week_key", "week")
    accent = (212, 175, 55)
    ink = (245, 240, 230)
    muted = (168, 162, 148)
    bg_top = (12, 16, 22)
    bg_bot = (18, 32, 24)

    img = Image.new("RGB", (W, H), bg_top)
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([W * 0.1, -H * 0.2, W * 1.1, H * 0.5], fill=(*accent, 30))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    margin = 48
    draw.rectangle([margin, margin, W - margin, H - margin], outline=accent, width=2)

    brand = str(stats.get("brand", "BetAndWin91"))
    f_brand = _font(36, bold=True)
    f_title = _font(52, bold=True)
    f_stat = _font(72, bold=True)
    f_label = _font(26, bold=False)
    f_row = _font(30, bold=True)
    f_meta = _font(28, bold=False)
    f_foot = _font(22, bold=False)

    y = margin + 50
    draw.text((W // 2, y), brand.upper(), font=f_brand, fill=accent, anchor="mt")
    y += 58
    draw.text((W // 2, y), "RÉCAP DE LA SEMAINE", font=f_title, fill=ink, anchor="mt")
    y += 56
    draw.text(
        (W // 2, y),
        f"{stats.get('start', '')} → {stats.get('end', '')}",
        font=f_meta,
        fill=muted,
        anchor="mt",
    )
    y += 40
    draw.line([(W * 0.28, y), (W * 0.72, y)], fill=accent, width=2)
    y += 50

    # Stats cards
    card_h = 160
    gap = 24
    cards = [
        (str(stats.get("n_wins", 0)), "WINS"),
        (f"{stats.get('hit_rate', 0)}%", "RÉUSSITE"),
        (str(stats.get("n_losses", 0)), "PERTES"),
    ]
    card_w = (W - 2 * margin - 80 - 2 * gap) // 3
    x0 = margin + 40
    for i, (val, label) in enumerate(cards):
        x = x0 + i * (card_w + gap)
        draw.rounded_rectangle(
            [x, y, x + card_w, y + card_h],
            radius=20,
            fill=(28, 32, 30),
            outline=accent,
            width=2,
        )
        draw.text((x + card_w // 2, y + 40), val, font=f_stat, fill=ink, anchor="mt")
        draw.text((x + card_w // 2, y + 115), label, font=f_label, fill=muted, anchor="mt")

    y += card_h + 50
    draw.text((W // 2, y), "TOP WINS", font=f_meta, fill=accent, anchor="mt")
    y += 40

    highlights = stats.get("highlights") or []
    if not highlights:
        draw.text(
            (W // 2, y + 40),
            "Aucun win cette semaine",
            font=f_row,
            fill=muted,
            anchor="mt",
        )
    else:
        for t in highlights[:5]:
            line = f"{t.get('home', '?')} vs {t.get('away', '?')}"
            line = _fit_text(draw, line, f_row, W - 2 * margin - 100)
            pick = _fit_text(
                draw,
                str(t.get("selection_label", "")),
                f_label,
                W - 2 * margin - 100,
            )
            draw.text((W // 2, y), line, font=f_row, fill=ink, anchor="mt")
            y += 36
            draw.text((W // 2, y), pick, font=f_label, fill=muted, anchor="mt")
            y += 44

    draw.text(
        (W // 2, H - margin - 70),
        "18+ · Jouer responsable",
        font=f_foot,
        fill=muted,
        anchor="mt",
    )
    out = OUT_DIR / f"recap_{week}.png"
    img.save(out, "PNG", optimize=True)
    return out

