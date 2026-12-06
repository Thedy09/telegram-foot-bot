#!/usr/bin/env python3
"""Affiches matchday BetandWin — night ticket sombre, logos clubs, 1xBet + BetWinner."""

from __future__ import annotations

import io
import json
import logging
import math
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from espn_client import ESPN_HEADERS, summary_url

log = logging.getLogger("foot-bot.affiche")

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "generated" / "affiches"
LOGO_DIR = BASE_DIR / "generated" / "logos"
ASSETS = BASE_DIR / "assets"
STADIUM = ASSETS / "stadium.jpg"
FONTS = ASSETS / "fonts"
FIXTURES_PATH = BASE_DIR / "fixtures.json"

# Portrait Instagram / Facebook
W, H = 1080, 1350

# Palette « night ticket » — fond quasi noir, texte clair lisible, or en accent
GOLD = (212, 175, 55)        # #d4af37
GOLD_SOFT = (230, 200, 110)
GOLD_BRIGHT = (245, 205, 70)
GOLD_DARK = (120, 95, 30)
PITCH = (14, 22, 18)
XBET_BLUE = (30, 100, 190)
XBET_BLUE_SOFT = (90, 155, 230)
INK = (6, 7, 10)             # noir bleuté
CREAM = (236, 232, 224)      # ivoire (jamais sur fond clair / stade nu)
MUTED = (152, 158, 168)      # gris lisible sur noir
DARK = (8, 9, 12)
PANEL = (16, 18, 24)         # charcoal opaque
PANEL_GOLD = (28, 24, 14)
PANEL_DEEP = (12, 13, 18)
RULE = (48, 52, 62)
ESPN_LOGO = "https://a.espncdn.com/i/teamlogos/soccer/500/{team_id}.png"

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
    """Découpe un nom de club en (ligne principale, sous-ligne).

    Ex. 'PSV Eindhoven' → ('PSV', 'EINDHOVEN')
        '1. FC Union Berlin' → ('UNION', 'BERLIN')  — ignore le préfixe '1. FC'
        'Aris Limassol' → ('ARIS', 'LIMASSOL')
    """
    raw = str(name).strip()
    if not raw:
        return "?", ""
    # Normalise préfixes fréquents (Allemagne, etc.)
    cleaned = raw
    for prefix in (
        "1. FC ",
        "1.FC ",
        "1. FSV ",
        "1.FSV ",
        "FC ",
        "CF ",
        "AC ",
        "AS ",
        "SC ",
        "SV ",
        "SS ",
        "US ",
        "CD ",
        "RC ",
        "BK ",
        "IF ",
        "FK ",
        "NK ",
        "SK ",
    ):
        if cleaned.upper().startswith(prefix.upper()):
            cleaned = cleaned[len(prefix) :].strip()
            break
    # Préfixe numérique seul : "1. Foo" / "1899 Hoffenheim"
    parts = cleaned.split()
    if parts and parts[0].rstrip(".").isdigit():
        parts = parts[1:]
    if not parts:
        parts = raw.split()
    if len(parts) == 1:
        return parts[0].upper(), ""
    # 2 mots : premier / second. 3+ : premier mot principal, reste en sous-ligne
    # sauf si 1er mot très court (≤3) et 2e significatif → garder 2 premiers
    if len(parts) >= 3 and len(parts[0]) <= 3:
        return f"{parts[0]} {parts[1]}".upper(), " ".join(parts[2:]).upper()
    return parts[0].upper(), " ".join(parts[1:]).upper()


def _logo_candidates(team_id: str | None, logo_url: str | None = None) -> list[str]:
    """URLs logo à essayer (CDN ESPN parfois 404 selon l'id, club ou sélection)."""
    seen: set[str] = set()
    out: list[str] = []
    tid = str(team_id or "").strip()
    for u in (
        (logo_url or "").strip(),
        ESPN_LOGO.format(team_id=tid) if tid else "",
        f"https://a.espncdn.com/i/teamlogos/soccer/500-dark/{tid}.png" if tid else "",
        f"https://a.espncdn.com/i/teamlogos/countries/500/{tid}.png" if tid else "",
    ):
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _mean_luma(img: Image.Image) -> float:
    """Luminance moyenne des pixels visibles (0 = invisible sur fond noir)."""
    samples = [c for c in img.convert("RGBA").getdata() if c[3] > 40]
    if len(samples) < 80:
        return 0.0
    return sum(0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b, _a in samples) / len(samples)


_FAILED_LOGO_URLS: set[str] = set()
_FIXTURES_LOGO_CACHE: tuple[tuple[str, int, int] | None, dict[str, tuple[dict[str, str], dict[str, str]]]] = (
    None,
    {},
)


def _fetch_logo_image(url: str) -> Image.Image | None:
    if url in _FAILED_LOGO_URLS:
        return None
    try:
        req = urllib.request.Request(url, headers=dict(ESPN_HEADERS))
        with urllib.request.urlopen(req, timeout=8) as resp:
            raw = resp.read()
        return Image.open(io.BytesIO(raw)).convert("RGBA")
    except (urllib.error.URLError, OSError, ValueError):
        _FAILED_LOGO_URLS.add(url)
        return None


def _prefer_readable(img: Image.Image, team_id: str) -> Image.Image:
    """Un crest quasi noir (ex. cygne Swansea) disparaît sur le night-ticket.

    ESPN expose alors une variante claire via ``500-dark``.
    """
    if not team_id or team_id == "x" or _mean_luma(img) >= 40:
        return img
    alt = _fetch_logo_image(
        f"https://a.espncdn.com/i/teamlogos/soccer/500-dark/{team_id}.png"
    )
    if alt is not None and _mean_luma(alt) > _mean_luma(img) + 30:
        return alt
    return img


def _load_cached_logo(team_id: str | None, logo_url: str | None = None) -> Image.Image | None:
    """Télécharge/cache un logo club ESPN (RGBA), lisible sur fond sombre."""
    candidates = _logo_candidates(team_id, logo_url)
    if not candidates:
        return None
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    tid = str(team_id or "").strip()
    cache = LOGO_DIR / f"{tid or 'x'}.png"
    if cache.exists():
        try:
            cached = Image.open(cache).convert("RGBA")
            readable = _prefer_readable(cached, tid)
            if readable is not cached:
                readable.save(cache, "PNG")
                return Image.open(cache).convert("RGBA")
            return cached
        except OSError:
            cache.unlink(missing_ok=True)

    last_err: Exception | None = None
    for url in candidates:
        img = _fetch_logo_image(url)
        if img is None:
            last_err = OSError(url)
            continue
        img = _prefer_readable(img, tid)
        img.save(cache, "PNG")
        return Image.open(cache).convert("RGBA")
    log.warning("Logo indisponible (%s): %s", candidates[0], last_err)
    return None


def _logos_from_fixtures(event_id: str) -> tuple[dict[str, str], dict[str, str]]:
    """Retrouve home/away ids+logos dans fixtures.json (index mis en cache)."""
    global _FIXTURES_LOGO_CACHE
    empty = ({}, {})
    if not event_id or not FIXTURES_PATH.exists():
        return empty
    try:
        st = FIXTURES_PATH.stat()
        sig = (str(FIXTURES_PATH), st.st_mtime_ns, st.st_size)
    except OSError:
        return empty

    cached_sig, index = _FIXTURES_LOGO_CACHE
    if cached_sig != sig:
        try:
            data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return empty
        index = {}
        for m in data.get("matches") or []:
            mid = str(m.get("id") or "")
            if not mid:
                continue
            home = {
                "team_id": str(m.get("home_team_id") or ""),
                "logo": str(m.get("home_logo") or ""),
            }
            away = {
                "team_id": str(m.get("away_team_id") or ""),
                "logo": str(m.get("away_logo") or ""),
            }
            index[mid] = (home, away)
        _FIXTURES_LOGO_CACHE = (sig, index)

    return index.get(str(event_id), empty)


def _logos_from_espn(event_id: str, source: str) -> tuple[dict[str, str], dict[str, str]]:
    """Fallback summary ESPN si fixtures sans logo."""
    empty = ({}, {})
    if not event_id:
        return empty
    slug = (source or "club.friendly").strip() or "club.friendly"
    url = f"{summary_url(slug)}?event={event_id}"
    try:
        req = urllib.request.Request(url, headers=dict(ESPN_HEADERS))
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, OSError, json.JSONDecodeError, ValueError) as e:
        log.warning("ESPN logos summary échoué (%s): %s", event_id, e)
        return empty
    comps = (data.get("header") or {}).get("competitions") or []
    if not comps:
        return empty
    home: dict[str, str] = {}
    away: dict[str, str] = {}
    for c in comps[0].get("competitors") or []:
        team = c.get("team") or {}
        tid = str(team.get("id") or "").strip()
        logo = (team.get("logo") or "").strip()
        if not logo:
            for item in team.get("logos") or []:
                href = (item.get("href") or "").strip()
                if href:
                    logo = href
                    break
        if not logo and tid:
            logo = ESPN_LOGO.format(team_id=tid)
        payload = {"team_id": tid, "logo": logo}
        if c.get("homeAway") == "home":
            home = payload
        else:
            away = payload
    return home, away


def _resolve_side_logos(tip: dict[str, Any]) -> tuple[Image.Image | None, Image.Image | None]:
    """Résout logos home/away : tip → fixtures → ESPN summary."""
    home_id = tip.get("home_team_id") or ""
    away_id = tip.get("away_team_id") or ""
    home_url = tip.get("home_logo") or ""
    away_url = tip.get("away_logo") or ""

    if not (home_id or home_url) or not (away_id or away_url):
        fx_home, fx_away = _logos_from_fixtures(str(tip.get("event_id") or ""))
        home_id = home_id or fx_home.get("team_id", "")
        away_id = away_id or fx_away.get("team_id", "")
        home_url = home_url or fx_home.get("logo", "")
        away_url = away_url or fx_away.get("logo", "")

    if not (home_id or home_url) or not (away_id or away_url):
        es_home, es_away = _logos_from_espn(
            str(tip.get("event_id") or ""),
            str(tip.get("source") or ""),
        )
        home_id = home_id or es_home.get("team_id", "")
        away_id = away_id or es_away.get("team_id", "")
        home_url = home_url or es_home.get("logo", "")
        away_url = away_url or es_away.get("logo", "")

    return (
        _load_cached_logo(str(home_id) or None, str(home_url) or None),
        _load_cached_logo(str(away_id) or None, str(away_url) or None),
    )


def _paste_club_logo(
    base: Image.Image,
    logo: Image.Image | None,
    *,
    cx: int,
    cy: int,
    r: int = 52,
    ring: tuple[int, int, int] = GOLD,
    fallback_text: str = "?",
) -> Image.Image:
    """Colle un logo circulaire sur disque noir + anneau or ; sinon initiales."""
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    # Disque charcoal opaque (meilleur contraste que le crème)
    ld.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*PANEL_DEEP, 250))
    if logo is not None:
        size = int(r * 2 * 0.82)
        crest = ImageOps.contain(logo, (size, size), method=Image.Resampling.LANCZOS)
        mask = Image.new("L", crest.size, 0)
        ImageDraw.Draw(mask).ellipse([0, 0, crest.size[0] - 1, crest.size[1] - 1], fill=255)
        px = cx - crest.size[0] // 2
        py = cy - crest.size[1] // 2
        layer.paste(crest, (px, py), mask)
    else:
        initials = (fallback_text[:3] if fallback_text else "?").upper()
        ld.text((cx, cy), initials, font=_font(28, weight="bold"), fill=(*CREAM, 255), anchor="mm")
    ld.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*ring, 255), width=3)
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def _draw_partners_block(
    base: Image.Image,
    *,
    top: int,
    bot: int,
    pad: int,
    promo_code: str,
) -> Image.Image:
    """Bloc dual 1xBet + BetWinner (code promo BetWinner si présent)."""
    img = _rounded_panel(
        base,
        (pad, top, W - pad, bot),
        fill=(*PANEL_DEEP, 250),
        border=GOLD,
        radius=14,
        border_width=2,
    )
    draw = ImageDraw.Draw(img)

    f_label = _font(18, weight="bold")
    f_partner = _font(28, weight="bold")
    f_code = _font(42, weight="bold")
    f_hint = _font(18, weight="regular")

    # Label centré qui coupe le bord (évite la barre or flottante)
    label = "PARTENAIRES"
    lw = draw.textlength(label, font=f_label)
    lx0 = (W - lw) / 2 - 12
    lx1 = (W + lw) / 2 + 12
    draw.rectangle([lx0, top - 2, lx1, top + 6], fill=PANEL_DEEP)
    draw.text((W // 2, top), label, font=f_label, fill=GOLD, anchor="mm")

    mid = W // 2
    gap = 18
    # Chips un peu plus hautes pour centrer le libellé sans le coller au bord
    chip_top, chip_bot = top + 50, top + 118
    left_box = (pad + 20, chip_top, mid - gap // 2, chip_bot)
    right_box = (mid + gap // 2, chip_top, W - pad - 20, chip_bot)

    # 1xBet
    draw.rounded_rectangle(left_box, radius=10, fill=(10, 22, 40), outline=XBET_BLUE_SOFT, width=2)
    draw.text(
        ((left_box[0] + left_box[2]) / 2, (left_box[1] + left_box[3]) / 2 + 1),
        "1xBet",
        font=f_partner,
        fill=CREAM,
        anchor="mm",
    )
    # BetWinner
    draw.rounded_rectangle(right_box, radius=10, fill=PANEL_GOLD, outline=GOLD_BRIGHT, width=2)
    draw.text(
        ((right_box[0] + right_box[2]) / 2, (right_box[1] + right_box[3]) / 2 + 1),
        "BetWinner",
        font=f_partner,
        fill=GOLD_BRIGHT,
        anchor="mm",
    )

    code = promo_code.upper().strip() if promo_code else ""
    if code:
        code_w = draw.textlength(code, font=f_code) + 64
        cx0 = (W - code_w) / 2
        cy0, cy1 = top + 130, top + 188
        draw.rounded_rectangle(
            [cx0, cy0, cx0 + code_w, cy1],
            radius=12,
            fill=DARK,
            outline=GOLD_BRIGHT,
            width=2,
        )
        draw.text((W // 2, (cy0 + cy1) / 2), code, font=f_code, fill=GOLD_BRIGHT, anchor="mm")
        draw.text(
            (W // 2, bot - 18),
            "Code BetWinner · Bonus 1xBet & BetWinner",
            font=f_hint,
            fill=GOLD_SOFT,
            anchor="mm",
        )
    else:
        draw.text(
            (W // 2, bot - 28),
            "Bonus bienvenue · 1xBet & BetWinner",
            font=f_hint,
            fill=GOLD_SOFT,
            anchor="mm",
        )
    return img


def _stadium_base(*, won: bool = False, height: int | None = None) -> Image.Image:
    """Fond night-ticket : quasi noir, stade très assombri, cadre or fin."""
    canvas_h = height or H
    canvas = Image.new("RGB", (W, canvas_h), DARK)

    if STADIUM.exists():
        stadium = Image.open(STADIUM).convert("RGB")
        stadium = ImageOps.fit(stadium, (W, canvas_h), method=Image.Resampling.LANCZOS)
        stadium = stadium.filter(ImageFilter.GaussianBlur(radius=8))
        # Stade à faible opacité — texture seulement, jamais sous le texte
        canvas = Image.blend(canvas, stadium, alpha=0.18)

    overlay = Image.new("RGBA", (W, canvas_h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    # Voile noir dense (lisibilité absolue)
    for y in range(canvas_h):
        t = y / max(canvas_h - 1, 1)
        a = int(210 + 35 * t)
        od.line([(0, y), (W, y)], fill=(INK[0], INK[1], INK[2], a))

    # Vignette coins
    od.rectangle([0, 0, W, canvas_h], outline=None)
    od.ellipse([-W * 0.2, -canvas_h * 0.15, W * 1.2, canvas_h * 0.55], fill=(0, 0, 0, 40))

    # Lueur or très discrète en haut (pas un wash)
    od.ellipse(
        [W * 0.15, -canvas_h * 0.12, W * 0.85, canvas_h * 0.18],
        fill=(*GOLD_DARK, 28 if won else 16),
    )

    # Cadre or intérieur
    inset = 22
    od.rectangle(
        [inset, inset, W - inset, canvas_h - inset],
        outline=(*GOLD, 160),
        width=2,
    )
    od.rectangle(
        [inset + 6, inset + 6, W - inset - 6, canvas_h - inset - 6],
        outline=(*GOLD_DARK, 90),
        width=1,
    )

    if won:
        od.rectangle([inset, inset, W - inset, inset + 6], fill=(*GOLD_BRIGHT, 230))

    return Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")


def _draw_brand(draw: ImageDraw.ImageDraw, brand: str, xy: tuple[int, int], font) -> None:
    """BETAND en ivoire + WIN en or — lisible sur fond noir."""
    text = brand.upper().replace(" ", "")
    x, y = xy
    if "WIN" in text:
        i = text.index("WIN")
        left, right = text[:i], text[i:]
        draw.text((x, y), left, font=font, fill=CREAM)
        w = draw.textlength(left, font=font)
        draw.text((x + w, y), right, font=font, fill=GOLD_BRIGHT)
    else:
        draw.text((x, y), text, font=font, fill=GOLD_BRIGHT)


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


def _draw_footer_glyph(draw: ImageDraw.ImageDraw, kind: str, cx: int, cy: int) -> None:
    """Pictogramme rempli (pas un cadre vide) pour le footer 3 colonnes."""
    box = [cx - 18, cy - 18, cx + 18, cy + 18]
    draw.rounded_rectangle(box, radius=8, outline=GOLD, width=2, fill=PANEL_DEEP)

    if kind == "analyse":
        # Mini histogramme
        base = cy + 10
        bars = [(-10, 10), (-2, 18), (6, 14)]
        for x_off, h in bars:
            draw.rectangle(
                [cx + x_off, base - h, cx + x_off + 6, base],
                fill=GOLD_BRIGHT,
            )
        draw.line([(cx - 12, base), (cx + 12, base)], fill=GOLD_SOFT, width=2)
    elif kind == "pronos":
        # Cible / focus
        draw.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], outline=GOLD, width=2)
        draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], outline=GOLD_SOFT, width=2)
        draw.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=GOLD_BRIGHT)
    else:
        # Bouclier jeu responsable
        shield = [
            (cx, cy - 12),
            (cx + 12, cy - 6),
            (cx + 10, cy + 6),
            (cx, cy + 13),
            (cx - 10, cy + 6),
            (cx - 12, cy - 6),
        ]
        draw.polygon(shield, outline=GOLD, fill=PANEL_GOLD)
        draw.line([(cx, cy - 6), (cx, cy + 6)], fill=GOLD_BRIGHT, width=2)
        draw.line([(cx - 5, cy), (cx + 5, cy)], fill=GOLD_BRIGHT, width=2)


def _footer_columns(pad: int, col_w: int, *, for_facebook: bool) -> list[tuple[int, str, str]]:
    """Pied d'affiche. Facebook : aucun mot lié aux paris."""
    second = (
        ("MATCHS DU JOUR", "Coups d'envoi")
        if for_facebook
        else ("PRONOS QUOTIDIENS", "Sélections fiables")
    )
    return [
        (pad + col_w // 2, "ANALYSE EXPERTE", "Données & stats à jour"),
        (pad + col_w + col_w // 2, second[0], second[1]),
        (pad + 2 * col_w + col_w // 2, "RÉSULTATS", "Scores du jour"),
    ]


def _draw_footer_icons(draw: ImageDraw.ImageDraw, cols: list[tuple[int, str, str]], y: int) -> None:
    f_title = _font(18, weight="bold")
    f_sub = _font(15, weight="regular")
    kinds = ("analyse", "pronos", "responsable")
    for (cx, title, sub), kind in zip(cols, kinds):
        _draw_footer_glyph(draw, kind, cx, y + 8)
        draw.text((cx, y + 44), title, font=f_title, fill=GOLD, anchor="mt")
        draw.text((cx, y + 68), sub, font=f_sub, fill=GOLD_SOFT, anchor="mt")


def tip_banner(tip: dict[str, Any], *, won: bool, for_facebook: bool) -> tuple[str, str]:
    """Badge + ligne principale. Sur Facebook, un prono gagné reste lisible."""
    selection = str(tip.get("selection_label") or tip.get("selection") or "").strip()
    when = str(tip.get("when_label") or "").strip()
    competition = str(tip.get("competition") or "Football").strip()
    if won:
        return "PRONO VALIDÉ", (selection or competition).upper()
    if for_facebook:
        return "MATCH", (when or competition).upper()
    return "PRONO DU JOUR", (selection or competition).upper()


def _public_clock(raw: str) -> str:
    """Libellé affiché : GMT, jamais « heure de Lomé »."""
    text = str(raw or "")
    for old in (
        "(heure de Lomé)",
        "(Heure de Lomé)",
        "(heure Lomé)",
        "(Heure Lomé)",
        "heure de Lomé",
        "Heure de Lomé",
        "heure Lomé",
        "Heure Lomé",
    ):
        text = text.replace(old, "GMT")
    return " ".join(text.split())


def render_tip_affiche(
    tip: dict[str, Any], *, won: bool = False, for_facebook: bool = False
) -> Path:
    """Affiche matchday premium — renvoie le chemin PNG."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tip_id = tip.get("id") or "tip"

    # Facebook n'a pas le bloc bookmaker : carte plus courte, pas un bas vide.
    canvas_h = 980 if for_facebook else H
    img = _stadium_base(won=won, height=canvas_h)
    draw = ImageDraw.Draw(img)

    brand = str(tip.get("brand", "BetandWin"))
    competition = tip.get("competition", "Football")
    home = tip.get("home", "Home")
    away = tip.get("away", "Away")
    when = _public_clock(str(tip.get("when_label", "")))
    promo_code = "" if for_facebook else str(tip.get("promo_code") or "").strip()

    f_brand = _font(40, weight="bold")
    f_badge = _font(22, weight="bold")
    f_meta = _font(24, weight="medium")
    f_team_main = _font(56, weight="bold")
    f_team_sub = _font(28, weight="bold")
    f_vs = _font(72, weight="bold")
    f_sel_label = _font(22, weight="bold")
    f_pick = _font(40, weight="bold")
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

    badge, shown_pick = tip_banner(tip, won=won, for_facebook=for_facebook)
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

    # —— Matchup VS (gauche / droite) + logos clubs
    home_main, home_sub = _split_team(home)
    away_main, away_sub = _split_team(away)
    mid_y = 380
    home_logo, away_logo = _resolve_side_logos(tip)

    left_x = W // 2 - 280
    right_x = W // 2 + 280
    logo_y = mid_y - 70
    img = _paste_club_logo(
        img,
        home_logo,
        cx=left_x,
        cy=logo_y,
        r=54,
        ring=GOLD,
        fallback_text=home_main,
    )
    img = _paste_club_logo(
        img,
        away_logo,
        cx=right_x,
        cy=logo_y,
        r=54,
        ring=GOLD_SOFT,
        fallback_text=away_main,
    )
    draw = ImageDraw.Draw(img)

    def _team_font(name: str):
        """Réduit la taille si le nom est trop long pour éviter GALATASAR…"""
        for size in (56, 48, 40, 34):
            font = _font(size, weight="bold")
            if draw.textlength(name, font=font) <= 360:
                return font, name
        font = _font(34, weight="bold")
        return font, _fit_text(draw, name, font, 360)

    home_font, home_main_t = _team_font(home_main)
    away_font, away_main_t = _team_font(away_main)
    draw.text((left_x, mid_y + 10), home_main_t, font=home_font, fill=CREAM, anchor="mt")
    draw.text((right_x, mid_y + 10), away_main_t, font=away_font, fill=CREAM, anchor="mt")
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
    draw.text((W // 2 + 2, mid_y + 2), "VS", font=f_vs, fill=PANEL_DEEP, anchor="mm")
    draw.text((W // 2, mid_y), "VS", font=f_vs, fill=GOLD_BRIGHT, anchor="mm")

    # —— Bandeau SÉLECTION (un peu plus compact pour laisser place aux partenaires)
    sel_top, sel_bot = 540, 700
    img = _rounded_panel(
        img,
        (pad, sel_top, W - pad, sel_bot),
        fill=(*PANEL, 250),
        border=GOLD,
        radius=14,
        border_width=2,
    )
    draw = ImageDraw.Draw(img)

    # Facebook avant le match : l'horaire. Prono gagné : la sélection reste visible.
    label = "LE MATCH" if for_facebook and not won else "SÉLECTION"
    lw = draw.textlength(label, font=f_sel_label)
    lx = (W - lw) / 2 + 18
    _draw_target_icon(draw, int(lx - 28), sel_top + 30, r=12)
    draw.text((lx, sel_top + 30), label, font=f_sel_label, fill=GOLD, anchor="lm")

    _draw_laurel_badge(draw, pad + 78, (sel_top + sel_bot) // 2 + 8)

    shown = shown_pick
    pick = _fit_text(draw, shown, f_pick, W - 2 * pad - 220)
    score_line = ""
    if (
        won
        and tip.get("score_home") is not None
        and tip.get("score_away") is not None
    ):
        score_line = f"{tip.get('score_home')} – {tip.get('score_away')}"
    # « VICTOIRE » blanc + reste or si présent
    pick_x = pad + 170
    pick_y = (sel_top + sel_bot) // 2 + (2 if not score_line else -18)
    words = pick.split()
    if words and words[0] in {"VICTOIRE", "NUL", "DOUBLE", "PLUS", "MOINS"}:
        draw.text((pick_x, pick_y), words[0], font=f_pick, fill=CREAM, anchor="lm")
        rest = " ".join(words[1:])
        if rest:
            w0 = draw.textlength(words[0] + " ", font=f_pick)
            draw.text((pick_x + w0, pick_y), rest, font=f_pick, fill=GOLD, anchor="lm")
    else:
        draw.text((pick_x, pick_y), pick, font=f_pick, fill=CREAM, anchor="lm")
    if score_line:
        draw.text(
            (pick_x, pick_y + 46),
            score_line,
            font=_font(32, weight="bold"),
            fill=GOLD,
            anchor="lm",
        )

    # —— Zone partenaires (Telegram seulement). Facebook : pas de bookmaker.
    if not for_facebook:
        promo_top, promo_bot = 720, 930
        img = _draw_partners_block(
            img,
            top=promo_top,
            bot=promo_bot,
            pad=pad,
            promo_code=promo_code,
        )
        draw = ImageDraw.Draw(img)

    # —— Footer 3 colonnes
    foot_y = 740 if for_facebook else 960
    draw.line([(pad, foot_y), (W - pad, foot_y)], fill=RULE, width=1)
    col_w = (W - 2 * pad) // 3
    cols = _footer_columns(pad, col_w, for_facebook=for_facebook)
    # Séparateurs verticaux
    for i in (1, 2):
        x = pad + i * col_w
        draw.line([(x, foot_y + 24), (x, foot_y + 130)], fill=RULE, width=1)

    _draw_footer_icons(draw, cols, foot_y + 36)

    if won:
        draw.text((W - pad, sel_top + 36), "CONFIRMÉ", font=f_sel_label, fill=GOLD, anchor="rt")

    suffix = "win" if won else "tip"
    if for_facebook:
        suffix += "_fb"
    out = OUT_DIR / f"{tip_id}_{suffix}.png"
    img.save(out, "PNG", optimize=True)
    return out


def render_promo_affiche(promo: dict[str, Any]) -> Path:
    """Affiche acquisition — 1xBet & BetWinner à égalité + code promo."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tip_id = promo.get("id") or "promo"

    brand = str(promo.get("brand", "BetandWin"))
    competition = promo.get("headline", "Bonus & inscription")
    when = _public_clock(str(promo.get("when_label", "Offre du moment")))
    selection = promo.get("selection_label", promo.get("offer", "BONUS BIENVENUE"))
    confidence = promo.get("tagline", "Inscris-toi maintenant")
    promo_code = str(promo.get("promo_code") or "").strip()

    img = _stadium_base(won=False)
    draw = ImageDraw.Draw(img)

    f_brand = _font(40, weight="bold")
    f_badge = _font(22, weight="bold")
    f_meta = _font(24, weight="medium")
    f_team_main = _font(52, weight="bold")
    f_vs = _font(64, weight="bold")
    f_sel_label = _font(22, weight="bold")
    f_pick = _font(38, weight="bold")
    f_conf = _font(24, weight="medium")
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

    # 1xBet (bleu) & BetWinner (or) — partenaires égaux
    mid_y = 340
    draw.text((W // 2 - 220, mid_y), "1XBET", font=f_team_main, fill=XBET_BLUE_SOFT, anchor="mm")
    draw.text((W // 2, mid_y), "&", font=f_vs, fill=GOLD_BRIGHT, anchor="mm")
    draw.text((W // 2 + 220, mid_y), "BETWINNER", font=f_team_main, fill=GOLD_BRIGHT, anchor="mm")

    sel_top, sel_bot = 430, 600
    img = _rounded_panel(
        img,
        (pad, sel_top, W - pad, sel_bot),
        fill=(*PANEL, 250),
        border=GOLD,
        radius=14,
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

    # Partenaires + code
    promo_top, promo_bot = 630, 860
    img = _draw_partners_block(
        img,
        top=promo_top,
        bot=promo_bot,
        pad=pad,
        promo_code=promo_code,
    )
    draw = ImageDraw.Draw(img)

    foot_y = 900
    draw.line([(pad, foot_y), (W - pad, foot_y)], fill=RULE, width=1)
    col_w = (W - 2 * pad) // 3
    cols = _footer_columns(pad, col_w, for_facebook=False)
    for i in (1, 2):
        x = pad + i * col_w
        draw.line([(x, foot_y + 24), (x, foot_y + 130)], fill=RULE, width=1)
    _draw_footer_icons(draw, cols, foot_y + 36)

    out = OUT_DIR / f"{tip_id}_promo.png"
    img.save(out, "PNG", optimize=True)
    return out


def render_weekly_recap(stats: dict[str, Any], *, for_facebook: bool = False) -> Path:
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
    draw.line([(pad, y), (W - pad, y)], fill=RULE, width=1)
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
    code = "" if for_facebook else str(stats.get("promo_code") or "").strip()
    if code:
        box_top = H - 220
        img = _rounded_panel(
            img,
            (pad, box_top, W - pad, H - 80),
            fill=(*PANEL_DEEP, 250),
            border=GOLD,
            radius=14,
            border_width=2,
        )
        draw = ImageDraw.Draw(img)
        draw.text((W // 2, box_top + 22), "1xBET & BETWINNER", font=f_label, fill=GOLD, anchor="mt")
        draw.text((W // 2, box_top + 70), code.upper(), font=f_promo, fill=GOLD_BRIGHT, anchor="mt")
    out = OUT_DIR / f"recap_{week}{'_fb' if for_facebook else ''}.png"
    img.save(out, "PNG", optimize=True)
    return out


def render_stats_affiche(tip: dict[str, Any], *, for_facebook: bool = False) -> Path:
    """Affiche stats du match : clubs individuels + colonnes totaux."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tip_id = tip.get("id") or "stats"
    ms = tip.get("match_stats") or {}
    rows = list(ms.get("rows") or [])

    img = _stadium_base(won=bool(tip.get("result") == "won"))
    draw = ImageDraw.Draw(img)

    brand = str(tip.get("brand", "BetandWin"))
    home = str(tip.get("home", "Domicile"))
    away = str(tip.get("away", "Extérieur"))
    competition = tip.get("competition", "Football")
    score_h = tip.get("score_home")
    score_a = tip.get("score_away")
    promo_code = "" if for_facebook else str(tip.get("promo_code") or "").strip()

    f_brand = _font(36, weight="bold")
    f_badge = _font(20, weight="bold")
    f_meta = _font(22, weight="medium")
    f_team = _font(34, weight="bold")
    f_score = _font(64, weight="bold")
    f_col = _font(18, weight="bold")
    f_val = _font(28, weight="bold")
    f_label = _font(22, weight="medium")
    f_total = _font(24, weight="bold")
    f_foot = _font(18, weight="regular")
    f_age = _font(16, weight="bold")

    pad = 48
    y = 48
    _draw_brand(draw, brand, (pad, y), f_brand)

    if for_facebook and tip.get("result") == "won":
        badge = "PRONO VALIDÉ"
    elif for_facebook:
        badge = "SCORE"
    else:
        badge = "STATS DU MATCH"
    winning_pick = ""
    if tip.get("result") == "won":
        winning_pick = str(tip.get("selection_label") or tip.get("selection") or "").strip()
    bw = draw.textlength(badge, font=f_badge) + 36
    bx0, by0 = W - pad - bw, y + 4
    draw.rounded_rectangle(
        [bx0, by0, W - pad, by0 + 40],
        radius=8,
        outline=GOLD,
        fill=PANEL_GOLD,
        width=2,
    )
    draw.text(
        ((bx0 + W - pad) / 2, by0 + 20),
        badge,
        font=f_badge,
        fill=GOLD,
        anchor="mm",
    )

    y = 108
    draw.ellipse([pad, y + 4, pad + 12, y + 16], fill=GOLD)
    draw.text(
        (pad + 22, y),
        _fit_text(draw, str(competition).upper(), f_meta, W - 2 * pad - 22),
        font=f_meta,
        fill=MUTED,
    )
    if winning_pick:
        draw.text(
            (pad, y + 36),
            _fit_text(draw, winning_pick.upper(), f_meta, W - 2 * pad),
            font=f_meta,
            fill=GOLD,
        )

    # Logos + score
    home_logo, away_logo = _resolve_side_logos(tip)
    home_main, _ = _split_team(home)
    away_main, _ = _split_team(away)
    mid_y = 250
    left_x, right_x = W // 2 - 300, W // 2 + 300
    img = _paste_club_logo(
        img, home_logo, cx=left_x, cy=mid_y - 10, r=48, ring=GOLD, fallback_text=home_main
    )
    img = _paste_club_logo(
        img, away_logo, cx=right_x, cy=mid_y - 10, r=48, ring=GOLD_SOFT, fallback_text=away_main
    )
    draw = ImageDraw.Draw(img)

    score_txt = (
        f"{score_h}-{score_a}"
        if score_h is not None and score_a is not None
        else "—"
    )
    draw.text((W // 2, mid_y - 10), score_txt, font=f_score, fill=CREAM, anchor="mm")
    draw.text(
        (left_x, mid_y + 55),
        _fit_text(draw, home.upper(), f_team, 300),
        font=f_team,
        fill=CREAM,
        anchor="mt",
    )
    draw.text(
        (right_x, mid_y + 55),
        _fit_text(draw, away.upper(), f_team, 300),
        font=f_team,
        fill=CREAM,
        anchor="mt",
    )

    if not rows:
        draw.text(
            (W // 2, 420),
            "SCORE FINAL",
            font=_font(28, weight="bold"),
            fill=GOLD,
            anchor="mm",
        )
        out = OUT_DIR / f"{tip_id}_stats{'_fb' if for_facebook else ''}.png"
        img.save(out, "PNG", optimize=True)
        return out

    # Tableau stats
    table_top = 360
    table_bot = 1120 if promo_code else 1180
    img = _rounded_panel(
        img,
        (pad, table_top, W - pad, table_bot),
        fill=(*PANEL_DEEP, 252),
        border=GOLD,
        radius=14,
        border_width=2,
    )
    draw = ImageDraw.Draw(img)

    # En-têtes colonnes (noms clubs + total)
    col_home_x = pad + 120
    col_label_x = W // 2
    col_away_x = W - pad - 140
    col_tot_x = W - pad - 40
    header_y = table_top + 28
    home_h = _fit_text(draw, home.upper(), f_col, 200)
    away_h = _fit_text(draw, away.upper(), f_col, 200)
    draw.text((col_home_x, header_y), home_h, font=f_col, fill=GOLD, anchor="mm")
    draw.text((col_label_x, header_y), "STATISTIQUE", font=f_col, fill=MUTED, anchor="mm")
    draw.text((col_away_x, header_y), away_h, font=f_col, fill=GOLD, anchor="mm")
    draw.text((col_tot_x, header_y), "TOTAL", font=f_col, fill=GOLD_BRIGHT, anchor="mm")
    draw.line(
        [(pad + 24, header_y + 22), (W - pad - 24, header_y + 22)],
        fill=RULE,
        width=1,
    )

    # Limiter aux lignes utiles pour tenir dans le cadre
    max_rows = 10
    visible = rows[:max_rows]
    row_area_top = header_y + 36
    row_area_bot = table_bot - 24
    row_h = (row_area_bot - row_area_top) / max(len(visible), 1)

    for i, row in enumerate(visible):
        cy = row_area_top + row_h * i + row_h / 2
        if i % 2 == 0:
            draw.rectangle(
                [pad + 10, cy - row_h / 2 + 2, W - pad - 10, cy + row_h / 2 - 2],
                fill=PANEL,
            )
        hv, av, tv = row.get("home"), row.get("away"), row.get("total")
        hv_s = "—" if hv is None else str(hv)
        av_s = "—" if av is None else str(av)
        tv_s = "—" if tv is None else str(tv)

        # Mettre en avant le club leader (y compris possession %)
        home_fill = CREAM
        away_fill = CREAM
        if hv is not None and av is not None:
            try:
                h_cmp, a_cmp = float(hv), float(av)
            except (TypeError, ValueError):
                h_cmp = a_cmp = None
            if h_cmp is not None and a_cmp is not None:
                if h_cmp > a_cmp:
                    home_fill = GOLD_BRIGHT
                elif a_cmp > h_cmp:
                    away_fill = GOLD_BRIGHT

        draw.text((col_home_x, cy), hv_s, font=f_val, fill=home_fill, anchor="mm")
        draw.text(
            (col_label_x, cy),
            str(row.get("label", "")),
            font=f_label,
            fill=GOLD_SOFT,
            anchor="mm",
        )
        draw.text((col_away_x, cy), av_s, font=f_val, fill=away_fill, anchor="mm")
        draw.text((col_tot_x, cy), tv_s, font=f_total, fill=GOLD_SOFT, anchor="mm")

    # Mini bande partenaires / code
    if promo_code:
        y = table_bot + 24
        draw.text((W // 2, y), "1xBet & BetWinner", font=f_col, fill=GOLD, anchor="mt")
        draw.text(
            (W // 2, y + 28),
            f"CODE {promo_code.upper()}",
            font=_font(28, weight="bold"),
            fill=GOLD_BRIGHT,
            anchor="mt",
        )

    out = OUT_DIR / f"{tip_id}_stats{'_fb' if for_facebook else ''}.png"
    img.save(out, "PNG", optimize=True)
    return out


def _draw_versus_badge(draw: ImageDraw.ImageDraw, cx: int, cy: int) -> None:
    """Pastille VS : les deux clubs se font face."""
    font = _font(20, weight="bold")
    label = "VS"
    tw = draw.textlength(label, font=font)
    bw = int(tw) + 26
    bh = 36
    box = [cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2]
    draw.rounded_rectangle(box, radius=bh // 2, fill=PANEL_GOLD, outline=GOLD, width=2)
    draw.text((cx, cy + 1), label, font=font, fill=GOLD_BRIGHT, anchor="mm")


def _slate_stage(item: dict[str, Any]) -> str:
    return str(item.get("stage") or item.get("competition") or "Football")


def _safe_slate_id(slate_id: str) -> str:
    raw = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in slate_id)
    return raw.strip("-")[:80] or "slate"


def render_slate_affiche(
    items: list[dict[str, Any]],
    *,
    kind: str = "programme",
    title: str = "PROGRAMME DU JOUR",
    subtitle: str = "",
    brand: str = "BetandWin",
    footer: str = "",
    promo_code: str = "",
    slate_id: str = "slate",
    for_facebook: bool = False,
) -> Path | None:
    """Affiche liste (programme ou pronos) avec le logo de chaque club.

    Retourne None s'il n'y a aucun match : on ne produit pas une image vide.
    """
    if for_facebook:
        promo_code = ""
        footer = ""
    rows = [it for it in items if it.get("home") and it.get("away")]
    if not rows:
        return None

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    is_prono = kind == "pronos"
    pad = 48
    header_h = 200
    section_h = 46
    row_h = 128 if is_prono else 100
    footer_h = 160

    title_key = str(title).strip().upper()
    sections = 0
    prev: str | None = None
    for item in rows:
        stage = _slate_stage(item)
        # Le titre est déjà la compétition : pas de second bandeau identique.
        if stage != prev and stage.strip().upper() != title_key:
            sections += 1
            prev = stage

    # Hauteur collée au contenu : le footer suit la dernière ligne, pas un cadre vide.
    content_end = header_h + sections * section_h + len(rows) * row_h
    canvas_h = content_end + footer_h
    img = _stadium_base(won=False, height=canvas_h)
    draw = ImageDraw.Draw(img)

    f_brand = _font(40, weight="bold")
    f_badge = _font(20, weight="bold")
    f_sub = _font(22, weight="medium")
    f_section = _font(20, weight="bold")
    f_time = _font(22, weight="bold")
    f_team = _font(26, weight="bold")
    f_pick = _font(20, weight="medium")
    f_foot = _font(18, weight="regular")
    f_age = _font(16, weight="bold")
    f_code = _font(28, weight="bold")

    y = 52
    _draw_brand(draw, brand, (pad, y), f_brand)
    if is_prono:
        badge = "PRONOS"
    elif for_facebook:
        badge = "MATCHS"
    else:
        badge = "PROGRAMME"
    bw = draw.textlength(badge, font=f_badge) + 40
    bx0, by0 = W - pad - bw, y + 4
    draw.rounded_rectangle(
        [bx0, by0, W - pad, by0 + 42],
        radius=8,
        outline=GOLD,
        fill=PANEL_GOLD,
        width=2,
    )
    draw.text(((bx0 + W - pad) / 2, by0 + 21), badge, font=f_badge, fill=GOLD, anchor="mm")

    y = 118
    draw.text((pad, y), str(title).upper(), font=_font(34, weight="bold"), fill=CREAM)
    if subtitle:
        y = 164
        draw.text(
            (pad, y),
            _fit_text(draw, _public_clock(str(subtitle)), f_sub, W - 2 * pad),
            font=f_sub,
            fill=MUTED,
        )

    y = header_h
    prev = None
    logo_r = 32
    for item in rows:
        stage = _slate_stage(item)
        if stage != prev:
            prev = stage
            if stage.strip().upper() != title_key:
                draw = ImageDraw.Draw(img)
                draw.text((pad, y + 8), stage.upper(), font=f_section, fill=GOLD)
                draw.line([(pad, y + 36), (W - pad, y + 36)], fill=RULE, width=1)
                y += section_h

        home = str(item.get("home") or "")
        away = str(item.get("away") or "")
        home_main, _home_sub = _split_team(home)
        away_main, _away_sub = _split_team(away)
        cy = y + (row_h // 2) - (16 if is_prono else 0)
        home_im, away_im = _resolve_side_logos(
            {
                "home": home,
                "away": away,
                "home_team_id": item.get("home_team_id") or "",
                "away_team_id": item.get("away_team_id") or "",
                "home_logo": item.get("home_logo") or "",
                "away_logo": item.get("away_logo") or "",
                "event_id": item.get("event_id") or item.get("id") or "",
                "source": item.get("source") or "",
            }
        )
        if home_im is None:
            log.warning("Logo domicile introuvable : %s", home)
        if away_im is None:
            log.warning("Logo extérieur introuvable : %s", away)

        # Heure à gauche, puis domicile | VS | extérieur : logos face à face.
        time_col = pad + 118
        zone_right = W - pad
        vs_cx = (time_col + zone_right) // 2
        badge_half = 34
        home_cx = vs_cx - (badge_half + 14 + logo_r)
        away_cx = vs_cx + (badge_half + 14 + logo_r)
        home_name_right = home_cx - logo_r - 12
        away_name_left = away_cx + logo_r + 12
        home_name_w = max(80, home_name_right - time_col)
        away_name_w = max(80, zone_right - away_name_left)
        img = _paste_club_logo(
            img, home_im, cx=home_cx, cy=cy, r=logo_r, ring=GOLD, fallback_text=home_main
        )
        img = _paste_club_logo(
            img,
            away_im,
            cx=away_cx,
            cy=cy,
            r=logo_r,
            ring=GOLD_SOFT,
            fallback_text=away_main,
        )
        draw = ImageDraw.Draw(img)
        when = _fit_text(draw, str(item.get("time") or "—"), f_time, 110)
        draw.text((pad, cy), when, font=f_time, fill=GOLD, anchor="lm")
        draw.text(
            (home_name_right, cy),
            _fit_text(draw, home, f_team, home_name_w),
            font=f_team,
            fill=CREAM,
            anchor="rm",
        )
        draw.line(
            [(home_cx + logo_r + 6, cy), (away_cx - logo_r - 6, cy)],
            fill=GOLD_DARK,
            width=2,
        )
        _draw_versus_badge(draw, vs_cx, cy)
        draw.text(
            (away_name_left, cy),
            _fit_text(draw, away, f_team, away_name_w),
            font=f_team,
            fill=CREAM,
            anchor="lm",
        )
        if is_prono:
            pick = str(item.get("selection_label") or item.get("selection") or "").strip()
            if pick:
                draw.text(
                    (pad, cy + 36),
                    _fit_text(draw, pick, f_pick, W - 2 * pad),
                    font=f_pick,
                    fill=GOLD_SOFT,
                    anchor="lm",
                )
        y += row_h

    foot_y = content_end + 20
    if promo_code and not for_facebook:
        draw.text(
            (W // 2, foot_y),
            f"CODE {str(promo_code).upper()} · 1xBet & BetWinner",
            font=f_code,
            fill=GOLD_BRIGHT,
            anchor="mt",
        )
        foot_y += 52
    draw.line([(pad, foot_y), (W - pad, foot_y)], fill=RULE, width=1)

    out = OUT_DIR / f"{_safe_slate_id(slate_id)}_{kind}{'_fb' if for_facebook else ''}.png"
    img.save(out, "PNG", optimize=True)
    return out


def render_community_card(
    *,
    title: str,
    subtitle: str = "",
    brand: str = "BetandWin",
    slate_id: str = "club",
) -> Path | None:
    """Ancienne carte sans match. On ne la produit plus : elle partait vide sur Facebook."""
    del title, subtitle, brand
    log.info("Carte club ignorée (%s) : aucun match à afficher.", slate_id)
    return None
