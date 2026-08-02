#!/usr/bin/env python3
"""Affiches matchday BetandWin — design premium stade + bandeau sélection + code promo."""

from __future__ import annotations

import math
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

# Palette BetandWin × BetWinner — vert nuit + or (aligné marque & site)
GOLD = (201, 162, 39)        # #c9a227
GOLD_SOFT = (228, 199, 107)  # #e4c76b
GOLD_BRIGHT = (242, 196, 48) # code promo / accents punchy
GOLD_DARK = (140, 110, 24)
PITCH = (12, 36, 26)         # vert forêt BetWinner
INK = (8, 18, 14)
CREAM = (251, 250, 247)
MUTED = (176, 188, 178)
DARK = (6, 14, 10)
PANEL = (10, 24, 18)
PANEL_GOLD = (22, 20, 10)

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


def _split_team(name: str) -> tuple[str, str]:
    """Découpe 'PSV Eindhoven' → ('PSV', 'EINDHOVEN')."""
    parts = str(name).strip().split()
    if not parts:
        return "?", ""
    if len(parts) == 1:
        return parts[0].upper(), ""
    return parts[0].upper(), " ".join(parts[1:]).upper()


def _stadium_base(*, won: bool = False) -> Image.Image:
    """Fond stade cinématique + voile vert nuit + glow or."""
    if STADIUM.exists():
        bg = Image.open(STADIUM).convert("RGB")
        bg = ImageOps.fit(bg, (W, H), method=Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=4))
    else:
        bg = Image.new("RGB", (W, H), DARK)

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    # Voile vertical vert nuit (teinte BetWinner)
    for y in range(H):
        t = y / (H - 1)
        a = int(150 + 80 * t)
        od.line([(0, y), (W, y)], fill=(INK[0], INK[1], INK[2], a))

    # Halo pitch subtil (vert) derrière le matchup
    od.ellipse(
        [-W * 0.1, 160, W * 1.1, 780],
        fill=(PITCH[0], PITCH[1], PITCH[2], 70),
    )

    # Glow or symétrique (gauche / droite) — sans bleu hors-marque
    for x in range(W):
        dx = abs((x - W / 2) / (W / 2))
        strength = int(42 * (1 - dx) ** 2 + 12)
        od.line([(x, 180), (x, 720)], fill=(*GOLD, strength))

    # Streak central (VS)
    for i, a in enumerate((70, 40, 18)):
        x0 = W // 2 - 2 + i
        od.line([(x0, 200), (x0, 700)], fill=(*GOLD_SOFT, a), width=2)

    # Halo or haut
    gold_a = 52 if won else 30
    od.ellipse([-W * 0.15, -H * 0.32, W * 1.15, H * 0.42], fill=(*GOLD, gold_a))
    if won:
        od.rectangle([0, 0, W, 8], fill=(*GOLD_BRIGHT, 230))

    return Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")


def _draw_brand(draw: ImageDraw.ImageDraw, brand: str, xy: tuple[int, int], font) -> None:
    """BETAND en crème + WIN (ou suffixe) en or — langage BetWinner."""
    text = brand.upper().replace(" ", "")
    x, y = xy
    if "WIN" in text:
        i = text.index("WIN")
        left, right = text[:i], text[i:]
        draw.text((x, y), left, font=font, fill=CREAM)
        w = draw.textlength(left, font=font)
        draw.text((x + w, y), right, font=font, fill=GOLD_BRIGHT)
    else:
        draw.text((x, y), text, font=font, fill=GOLD)


def _rounded_panel(
    base: Image.Image,
    box: tuple[int, int, int, int],
    *,
    fill: tuple[int, int, int, int],
    border: tuple[int, int, int] | None = None,
    radius: int = 18,
    border_width: int = 2,
) -> Image.Image:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle(box, radius=radius, fill=fill)
    if border:
        ld.rounded_rectangle(box, radius=radius, outline=(*border, 255), width=border_width)
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def _draw_target_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 14) -> None:
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GOLD, width=2)
    draw.ellipse([cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2], outline=GOLD, width=2)
    draw.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=GOLD)


def _draw_laurel_badge(draw: ImageDraw.ImageDraw, cx: int, cy: int) -> None:
    """Emblème trophée stylisé (cercle + coupe)."""
    r = 42
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GOLD, width=3)
    draw.ellipse([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], outline=GOLD_SOFT, width=1)
    # Coupe
    draw.polygon(
        [(cx - 12, cy - 8), (cx + 12, cy - 8), (cx + 8, cy + 10), (cx - 8, cy + 10)],
        outline=GOLD,
        width=2,
    )
    draw.line([(cx, cy + 10), (cx, cy + 18)], fill=GOLD, width=2)
    draw.line([(cx - 10, cy + 18), (cx + 10, cy + 18)], fill=GOLD, width=2)
    # Petites feuilles
    for side in (-1, 1):
        for i in range(3):
            ang = math.radians(40 + i * 28)
            x1 = cx + side * int((r - 6) * math.sin(ang))
            y1 = cy + int((r - 6) * math.cos(ang))
            x2 = cx + side * int((r + 10) * math.sin(ang))
            y2 = cy + int((r + 4) * math.cos(ang))
            draw.line([(x1, y1), (x2, y2)], fill=GOLD_SOFT, width=2)


def _draw_footer_icons(draw: ImageDraw.ImageDraw, cols: list[tuple[int, str, str]], y: int) -> None:
    f_title = _font(18, weight="bold")
    f_sub = _font(15, weight="regular")
    for cx, title, sub in cols:
        # Petit pictogramme géométrique
        draw.rounded_rectangle([cx - 16, y - 6, cx + 16, y + 26], radius=6, outline=GOLD, width=2)
        draw.text((cx, y + 44), title, font=f_title, fill=GOLD, anchor="mt")
        draw.text((cx, y + 68), sub, font=f_sub, fill=MUTED, anchor="mt")


def render_tip_affiche(tip: dict[str, Any], *, won: bool = False) -> Path:
    """Affiche matchday premium — renvoie le chemin PNG."""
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
    promo_code = str(tip.get("promo_code") or "").strip()
    footer = tip.get("footer_short", "18+ · Jouer responsable")

    f_brand = _font(40, weight="bold")
    f_badge = _font(22, weight="bold")
    f_meta = _font(24, weight="medium")
    f_team_main = _font(56, weight="bold")
    f_team_sub = _font(28, weight="bold")
    f_vs = _font(72, weight="bold")
    f_sel_label = _font(22, weight="bold")
    f_pick = _font(40, weight="bold")
    f_conf = _font(24, weight="medium")
    f_promo_label = _font(20, weight="bold")
    f_promo_code = _font(48, weight="bold")
    f_promo_hint = _font(20, weight="regular")
    f_foot = _font(18, weight="regular")
    f_age = _font(16, weight="bold")

    pad = 48
    max_w = W - 2 * pad

    # —— Header marque + badge
    y = 56
    _draw_brand(draw, brand, (pad, y), f_brand)

    badge = "PRONO VALIDÉ" if won else "PRONO DU JOUR"
    bw = draw.textlength(badge, font=f_badge) + 44
    bx0, by0 = W - pad - bw, y + 2
    bx1, by1 = W - pad, y + 46
    draw.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=8,
        outline=GOLD if not won else None,
        fill=GOLD if won else PANEL_GOLD,
        width=2,
    )
    draw.text(
        ((bx0 + bx1) / 2, (by0 + by1) / 2),
        badge,
        font=f_badge,
        fill=INK if won else GOLD,
        anchor="mm",
    )

    # —— Ligne compétition + horaire
    y = 120
    # Pastille compétition
    draw.ellipse([pad, y + 6, pad + 14, y + 20], fill=GOLD)
    comp_txt = _fit_text(draw, str(competition).upper(), f_meta, max_w // 2 - 24)
    draw.text((pad + 24, y), comp_txt, font=f_meta, fill=MUTED)
    if when:
        when_txt = _fit_text(draw, when.upper(), f_meta, max_w // 2)
        tw = draw.textlength(when_txt, font=f_meta)
        # Petite horloge géométrique
        hx = W - pad - tw - 28
        draw.ellipse([hx, y + 2, hx + 20, y + 22], outline=MUTED, width=2)
        draw.line([(hx + 10, y + 12), (hx + 10, y + 7)], fill=MUTED, width=2)
        draw.line([(hx + 10, y + 12), (hx + 15, y + 12)], fill=MUTED, width=2)
        draw.text((W - pad, y), when_txt, font=f_meta, fill=MUTED, anchor="rt")

    # —— Matchup VS (gauche / droite)
    home_main, home_sub = _split_team(home)
    away_main, away_sub = _split_team(away)
    mid_y = 380

    # Initiales cercles — accents or des deux côtés (marque unique)
    for side, main, accent in ((-1, home_main, GOLD), (1, away_main, GOLD_SOFT)):
        cx = W // 2 + side * 280
        cy = mid_y - 70
        draw.ellipse([cx - 52, cy - 52, cx + 52, cy + 52], outline=accent, width=3)
        initials = (main[:3] if len(main) >= 3 else main)[:3]
        draw.text((cx, cy), initials, font=_font(28, weight="bold"), fill=CREAM, anchor="mm")

    left_x = W // 2 - 280
    right_x = W // 2 + 280
    home_main_t = _fit_text(draw, home_main, f_team_main, 360)
    away_main_t = _fit_text(draw, away_main, f_team_main, 360)
    draw.text((left_x, mid_y + 10), home_main_t, font=f_team_main, fill=CREAM, anchor="mt")
    draw.text((right_x, mid_y + 10), away_main_t, font=f_team_main, fill=CREAM, anchor="mt")
    if home_sub:
        draw.text(
            (left_x, mid_y + 72),
            _fit_text(draw, home_sub, f_team_sub, 360),
            font=f_team_sub,
            fill=GOLD,
            anchor="mt",
        )
    if away_sub:
        draw.text(
            (right_x, mid_y + 72),
            _fit_text(draw, away_sub, f_team_sub, 360),
            font=f_team_sub,
            fill=GOLD_SOFT,
            anchor="mt",
        )

    # VS métallique
    draw.text((W // 2 + 2, mid_y + 2), "VS", font=f_vs, fill=(40, 44, 55), anchor="mm")
    draw.text((W // 2, mid_y), "VS", font=f_vs, fill=CREAM, anchor="mm")

    # —— Bandeau SÉLECTION
    sel_top, sel_bot = 560, 760
    img = _rounded_panel(
        img,
        (pad, sel_top, W - pad, sel_bot),
        fill=(*PANEL, 225),
        border=GOLD,
        radius=20,
        border_width=2,
    )
    draw = ImageDraw.Draw(img)

    # Label SÉLECTION + cible
    label = "SÉLECTION"
    lw = draw.textlength(label, font=f_sel_label)
    lx = (W - lw) / 2 + 18
    _draw_target_icon(draw, int(lx - 28), sel_top + 36, r=12)
    draw.text((lx, sel_top + 36), label, font=f_sel_label, fill=GOLD, anchor="lm")

    _draw_laurel_badge(draw, pad + 78, (sel_top + sel_bot) // 2 + 10)

    pick = _fit_text(draw, str(selection).upper(), f_pick, W - 2 * pad - 220)
    # « VICTOIRE » blanc + reste or si présent
    pick_x = pad + 170
    pick_y = (sel_top + sel_bot) // 2 + 4
    words = pick.split()
    if words and words[0] in {"VICTOIRE", "NUL", "DOUBLE", "PLUS", "MOINS"}:
        draw.text((pick_x, pick_y), words[0], font=f_pick, fill=CREAM, anchor="lm")
        rest = " ".join(words[1:])
        if rest:
            w0 = draw.textlength(words[0] + " ", font=f_pick)
            draw.text((pick_x + w0, pick_y), rest, font=f_pick, fill=GOLD, anchor="lm")
    else:
        draw.text((pick_x, pick_y), pick, font=f_pick, fill=CREAM, anchor="lm")

    if confidence:
        conf_y = sel_bot - 36
        conf_txt = f"Confiance : {str(confidence).capitalize()}"
        cw = draw.textlength(conf_txt, font=f_conf)
        sx = int(W // 2 - cw / 2 - 22)
        # Étoile à 4 branches (sans glyphe Unicode)
        draw.polygon(
            [(sx + 8, conf_y - 10), (sx + 10, conf_y - 2), (sx + 18, conf_y),
             (sx + 10, conf_y + 2), (sx + 8, conf_y + 10), (sx + 6, conf_y + 2),
             (sx - 2, conf_y), (sx + 6, conf_y - 2)],
            fill=GOLD,
        )
        draw.text((W // 2 + 8, conf_y), conf_txt, font=f_conf, fill=GOLD_SOFT, anchor="mm")

    # —— Zone CODE PROMO
    promo_top, promo_bot = 788, 940
    img = _rounded_panel(
        img,
        (pad, promo_top, W - pad, promo_bot),
        fill=(*PANEL_GOLD, 240),
        border=GOLD,
        radius=18,
        border_width=2,
    )
    draw = ImageDraw.Draw(img)

    # Bande or fine en haut du bloc
    draw.rectangle([pad + 2, promo_top + 2, W - pad - 2, promo_top + 6], fill=GOLD_BRIGHT)

    draw.text(
        (W // 2, promo_top + 32),
        "CODE PROMO BETWINNER",
        font=f_promo_label,
        fill=GOLD,
        anchor="mt",
    )

    code_display = promo_code.upper() if promo_code else "—"
    # Pill du code — jaune marque (comme les affiches BetWinner)
    code_w = draw.textlength(code_display, font=f_promo_code) + 64
    cx0 = (W - code_w) / 2
    cy0, cy1 = promo_top + 58, promo_top + 118
    draw.rounded_rectangle(
        [cx0, cy0, cx0 + code_w, cy1],
        radius=12,
        fill=DARK,
        outline=GOLD_BRIGHT,
        width=2,
    )
    draw.text(
        (W // 2, (cy0 + cy1) / 2),
        code_display,
        font=f_promo_code,
        fill=GOLD_BRIGHT,
        anchor="mm",
    )
    draw.text(
        (W // 2, promo_bot - 22),
        "À saisir à l'inscription · Bonus bienvenue",
        font=f_promo_hint,
        fill=MUTED,
        anchor="mm",
    )

    # —— Footer 3 colonnes
    foot_y = 980
    rule = (48, 62, 52)
    draw.line([(pad, foot_y), (W - pad, foot_y)], fill=rule, width=1)
    col_w = (W - 2 * pad) // 3
    cols = [
        (pad + col_w // 2, "ANALYSE EXPERTE", "Données & stats à jour"),
        (pad + col_w + col_w // 2, "PRONOS QUOTIDIENS", "Sélections fiables"),
        (pad + 2 * col_w + col_w // 2, "JEU RESPONSABLE", "Gardez le contrôle"),
    ]
    # Séparateurs verticaux
    for i in (1, 2):
        x = pad + i * col_w
        draw.line([(x, foot_y + 24), (x, foot_y + 130)], fill=rule, width=1)

    _draw_footer_icons(draw, cols, foot_y + 36)

    # 18+
    age_y = H - 52
    draw.ellipse([pad, age_y - 14, pad + 36, age_y + 22], outline=GOLD, width=2)
    draw.text((pad + 18, age_y + 4), "18+", font=f_age, fill=GOLD, anchor="mm")
    draw.text((pad + 48, age_y + 4), str(footer).upper(), font=f_foot, fill=MUTED, anchor="lm")

    if won:
        draw.text((W - pad, sel_top + 36), "CONFIRMÉ", font=f_sel_label, fill=GOLD, anchor="rt")

    suffix = "win" if won else "tip"
    out = OUT_DIR / f"{tip_id}_{suffix}.png"
    img.save(out, "PNG", optimize=True)
    return out


def render_promo_affiche(promo: dict[str, Any]) -> Path:
    """Affiche acquisition / promo — même langage visuel, focus code promo."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    promo_id = promo.get("id") or "promo"

    tip_like = {
        "id": promo_id,
        "brand": promo.get("brand", "BetandWin"),
        "competition": promo.get("headline", "Bonus & inscription"),
        "home": promo.get("home", "1xBet"),
        "away": promo.get("away", "BetWinner"),
        "when_label": promo.get("when_label", "Offre du moment"),
        "selection_label": promo.get(
            "selection_label",
            promo.get("offer", "BONUS BIENVENUE"),
        ),
        "confidence": promo.get("tagline", "Inscris-toi maintenant"),
        "promo_code": promo.get("promo_code", ""),
        "footer_short": promo.get("footer_short", "18+ · Jouer responsable"),
    }
    # Réutilise le rendu tip (badge PROMO)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tip_id = tip_like["id"]

    img = _stadium_base(won=False)
    draw = ImageDraw.Draw(img)

    brand = str(tip_like["brand"])
    competition = tip_like["competition"]
    home = tip_like["home"]
    away = tip_like["away"]
    when = tip_like["when_label"]
    selection = tip_like["selection_label"]
    confidence = tip_like["confidence"]
    promo_code = str(tip_like.get("promo_code") or "").strip()
    footer = tip_like["footer_short"]

    f_brand = _font(40, weight="bold")
    f_badge = _font(22, weight="bold")
    f_meta = _font(24, weight="medium")
    f_team_main = _font(52, weight="bold")
    f_vs = _font(64, weight="bold")
    f_sel_label = _font(22, weight="bold")
    f_pick = _font(38, weight="bold")
    f_conf = _font(24, weight="medium")
    f_promo_label = _font(20, weight="bold")
    f_promo_code = _font(52, weight="bold")
    f_promo_hint = _font(20, weight="regular")
    f_foot = _font(18, weight="regular")
    f_age = _font(16, weight="bold")

    pad = 48

    y = 56
    _draw_brand(draw, brand, (pad, y), f_brand)
    badge = "OFFRE PROMO"
    bw = draw.textlength(badge, font=f_badge) + 44
    bx0, by0 = W - pad - bw, y + 2
    bx1, by1 = W - pad, y + 46
    draw.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=8,
        outline=GOLD,
        fill=PANEL_GOLD,
        width=2,
    )
    draw.text(((bx0 + bx1) / 2, (by0 + by1) / 2), badge, font=f_badge, fill=GOLD, anchor="mm")

    y = 120
    draw.ellipse([pad, y + 6, pad + 14, y + 20], fill=GOLD)
    draw.text(
        (pad + 24, y),
        _fit_text(draw, str(competition).upper(), f_meta, W // 2 - 24),
        font=f_meta,
        fill=MUTED,
    )
    if when:
        when_txt = _fit_text(draw, str(when).upper(), f_meta, W // 2)
        tw = draw.textlength(when_txt, font=f_meta)
        hx = W - pad - tw - 28
        draw.ellipse([hx, y + 2, hx + 20, y + 22], outline=MUTED, width=2)
        draw.line([(hx + 10, y + 12), (hx + 10, y + 7)], fill=MUTED, width=2)
        draw.line([(hx + 10, y + 12), (hx + 15, y + 12)], fill=MUTED, width=2)
        draw.text((W - pad, y), when_txt, font=f_meta, fill=MUTED, anchor="rt")

    mid_y = 360
    draw.text((W // 2 - 220, mid_y), str(home).upper(), font=f_team_main, fill=CREAM, anchor="mm")
    draw.text((W // 2, mid_y), "&", font=f_vs, fill=GOLD_BRIGHT, anchor="mm")
    draw.text((W // 2 + 220, mid_y), str(away).upper(), font=f_team_main, fill=CREAM, anchor="mm")

    sel_top, sel_bot = 480, 660
    img = _rounded_panel(
        img,
        (pad, sel_top, W - pad, sel_bot),
        fill=(*PANEL, 225),
        border=GOLD,
        radius=20,
        border_width=2,
    )
    draw = ImageDraw.Draw(img)
    _draw_target_icon(draw, W // 2 - 90, sel_top + 36, r=12)
    draw.text((W // 2, sel_top + 36), "OFFRE", font=f_sel_label, fill=GOLD, anchor="mm")
    pick = _fit_text(draw, str(selection).upper(), f_pick, W - 2 * pad - 80)
    draw.text((W // 2, (sel_top + sel_bot) // 2 + 8), pick, font=f_pick, fill=CREAM, anchor="mm")
    if confidence:
        draw.text(
            (W // 2, sel_bot - 36),
            str(confidence),
            font=f_conf,
            fill=GOLD_SOFT,
            anchor="mm",
        )

    # Code promo — bloc dominant
    promo_top, promo_bot = 700, 920
    img = _rounded_panel(
        img,
        (pad, promo_top, W - pad, promo_bot),
        fill=(*PANEL_GOLD, 245),
        border=GOLD,
        radius=20,
        border_width=3,
    )
    draw = ImageDraw.Draw(img)
    draw.rectangle([pad + 2, promo_top + 2, W - pad - 2, promo_top + 8], fill=GOLD_BRIGHT)
    draw.text(
        (W // 2, promo_top + 40),
        "TON CODE PROMO",
        font=f_promo_label,
        fill=GOLD,
        anchor="mt",
    )
    code_display = promo_code.upper() if promo_code else "—"
    code_w = draw.textlength(code_display, font=f_promo_code) + 80
    cx0 = (W - code_w) / 2
    cy0, cy1 = promo_top + 78, promo_top + 160
    draw.rounded_rectangle(
        [cx0, cy0, cx0 + code_w, cy1],
        radius=14,
        fill=DARK,
        outline=GOLD_BRIGHT,
        width=3,
    )
    draw.text(
        (W // 2, (cy0 + cy1) / 2),
        code_display,
        font=f_promo_code,
        fill=GOLD_BRIGHT,
        anchor="mm",
    )
    draw.text(
        (W // 2, promo_bot - 36),
        "BetWinner · À saisir à l'inscription",
        font=f_promo_hint,
        fill=MUTED,
        anchor="mm",
    )

    foot_y = 960
    rule = (48, 62, 52)
    draw.line([(pad, foot_y), (W - pad, foot_y)], fill=rule, width=1)
    col_w = (W - 2 * pad) // 3
    cols = [
        (pad + col_w // 2, "ANALYSE EXPERTE", "Données & stats à jour"),
        (pad + col_w + col_w // 2, "PRONOS QUOTIDIENS", "Sélections fiables"),
        (pad + 2 * col_w + col_w // 2, "JEU RESPONSABLE", "Gardez le contrôle"),
    ]
    for i in (1, 2):
        x = pad + i * col_w
        draw.line([(x, foot_y + 24), (x, foot_y + 130)], fill=rule, width=1)
    _draw_footer_icons(draw, cols, foot_y + 36)

    age_y = H - 52
    draw.ellipse([pad, age_y - 14, pad + 36, age_y + 22], outline=GOLD, width=2)
    draw.text((pad + 18, age_y + 4), "18+", font=f_age, fill=GOLD, anchor="mm")
    draw.text((pad + 48, age_y + 4), str(footer).upper(), font=f_foot, fill=MUTED, anchor="lm")

    out = OUT_DIR / f"{tip_id}_promo.png"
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
    f_promo = _font(36, weight="bold")

    pad = 64
    y = 72
    _draw_brand(draw, brand, (pad, y), f_brand)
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
        for t in highlights[:4]:
            line = f"{t.get('home', '?')}  ×  {t.get('away', '?')}"
            line = _fit_text(draw, line, f_row, W - 2 * pad)
            pick = _fit_text(draw, str(t.get("selection_label", "")), f_meta, W - 2 * pad)
            draw.text((pad, y), line, font=f_row, fill=CREAM)
            y += 34
            draw.text((pad, y), pick, font=f_meta, fill=MUTED)
            y += 48

    # Code promo en bas du récap
    code = str(stats.get("promo_code") or "").strip()
    if code:
        box_top = H - 220
        img = _rounded_panel(
            img,
            (pad, box_top, W - pad, H - 80),
            fill=(*PANEL_GOLD, 235),
            border=GOLD,
            radius=16,
            border_width=2,
        )
        draw = ImageDraw.Draw(img)
        draw.text((W // 2, box_top + 28), "CODE PROMO", font=f_label, fill=GOLD, anchor="mt")
        draw.text((W // 2, box_top + 78), code.upper(), font=f_promo, fill=GOLD_BRIGHT, anchor="mt")
    else:
        draw.text((W // 2, H - 48), "18+ · Jouer responsable", font=f_foot, fill=MUTED, anchor="mt")

    out = OUT_DIR / f"recap_{week}.png"
    img.save(out, "PNG", optimize=True)
    return out
