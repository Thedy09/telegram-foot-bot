from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import markdown
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from app.config import Settings, get_settings
from app.data.markets import all_markets, get_market, markets_by_region, priority_markets
from app.models.db import Click, ContentPost, Conversion, SessionLocal, WeeklyRun, get_db, init_db
from app.services.content_generator import week_key_for
from app.services.content_store import get_file_post, list_file_posts
from app.services.guides_store import get_guide, list_guides
from app.services.weekly_campaign import run_weekly_campaign

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="Affiliate Growth Engine", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "templates" / "static")), name="static")

scheduler: BackgroundScheduler | None = None


def _hash_ip(ip: str, secret: str) -> str:
    return hashlib.sha256(f"{secret}:{ip}".encode()).hexdigest()[:32]


@app.on_event("startup")
def on_startup() -> None:
    global scheduler
    init_db()
    settings = get_settings()
    scheduler = BackgroundScheduler(timezone=ZoneInfo(settings.content_tz))
    # Chaque lundi 09:00 — génère + publie la campagne de la semaine
    scheduler.add_job(
        _scheduled_weekly,
        CronTrigger(day_of_week="mon", hour=9, minute=0, timezone=settings.content_tz),
        id="weekly_campaign",
        replace_existing=True,
    )
    scheduler.start()


@app.on_event("shutdown")
def on_shutdown() -> None:
    global scheduler
    if scheduler:
        scheduler.shutdown(wait=False)


def _scheduled_weekly() -> None:
    db = SessionLocal()
    try:
        run_weekly_campaign(db, get_settings(), publish_telegram=True)
    finally:
        db.close()


def _base(settings: Settings) -> str:
    return settings.app_base_url.rstrip("/")


def _track(settings: Settings, partner: str, src: str, campaign: str) -> str:
    return f"{_base(settings)}/r/{partner}?src={src}&c={campaign}"


@app.get("/", response_class=HTMLResponse)
def seo_home(request: Request, settings: Settings = Depends(get_settings)):
    brand = settings.brand_name
    base = _base(settings)
    markets = all_markets()
    meta_title = f"{brand} — 1xBet & BetWinner | Pronos et inscription sécurisée"
    meta_description = (
        "BetandWin : inscription 1xBet et BetWinner, casino, code THD09, "
        "Binance Pay sans frais sur BetWinner, et pronos pour l'Afrique et +40 pays."
    )
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": brand,
            "url": base + "/",
            "description": meta_description,
            "potentialAction": {
                "@type": "SearchAction",
                "target": base + "/pays/{search_term_string}",
                "query-input": "required name=search_term_string",
            },
        },
        ensure_ascii=False,
    )
    return templates.TemplateResponse(
        "seo_home.html",
        {
            "request": request,
            "brand": brand,
            "meta_title": meta_title,
            "meta_description": meta_description,
            "canonical": base + "/",
            "json_ld": json_ld,
            "page_lang": "fr",
            "priority": priority_markets(),
            "markets": markets,
            "by_region": markets_by_region(),
            "url_1x": _track(settings, "1xbet", "seo-home", "hero"),
            "url_bw": _track(settings, "betwinner", "seo-home", "hero"),
            "telegram": "https://t.me/betandwin91",
            "promo_code": "THD09",
        },
    )


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    since = datetime.utcnow() - timedelta(days=30)
    clicks = db.query(func.count(Click.id)).filter(Click.created_at >= since).scalar() or 0
    conversions = db.query(func.count(Conversion.id)).filter(Conversion.created_at >= since).scalar() or 0
    revenue = db.query(func.coalesce(func.sum(Conversion.revenue), 0.0)).filter(
        Conversion.created_at >= since
    ).scalar() or 0.0

    by_partner = (
        db.query(Click.partner, func.count(Click.id))
        .filter(Click.created_at >= since)
        .group_by(Click.partner)
        .all()
    )
    by_source = (
        db.query(Click.source, func.count(Click.id))
        .filter(Click.created_at >= since)
        .group_by(Click.source)
        .order_by(func.count(Click.id).desc())
        .limit(8)
        .all()
    )
    recent_posts = (
        db.query(ContentPost).order_by(ContentPost.created_at.desc()).limit(12).all()
    )
    last_run = db.query(WeeklyRun).order_by(WeeklyRun.created_at.desc()).first()

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "week_key": week_key_for(),
            "clicks": clicks,
            "conversions": conversions,
            "revenue": revenue,
            "by_partner": by_partner,
            "by_source": by_source,
            "recent_posts": recent_posts,
            "last_run": last_run,
            "base_url": settings.app_base_url,
            "telegram_ok": bool(settings.telegram_bot_token and settings.telegram_channel_id),
        },
    )


@app.get("/pays", response_class=HTMLResponse)
def seo_countries(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "seo_countries.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "meta_title": "Pays 1xBet & BetWinner — liste complète des marchés",
            "meta_description": (
                "Découvre tous les pays où tu peux t'inscrire à 1xBet et BetWinner "
                "via mon lien affilié : Afrique, Asie, Amérique latine…"
            ),
            "canonical": f"{base}/pays",
            "by_region": markets_by_region(),
            "page_lang": "fr",
            "json_ld": None,
        },
    )


@app.get("/pays/{slug}", response_class=HTMLResponse)
def seo_country(slug: str, request: Request, settings: Settings = Depends(get_settings)):
    market = get_market(slug)
    if not market:
        return HTMLResponse("Pays introuvable", status_code=404)
    base = _base(settings)
    brand = settings.brand_name
    h1 = f"1xBet & BetWinner {market.name} — Bonus, inscription & code promo"
    intro = (
        f"Tu es au {market.name} ? Inscris-toi sur 1xBet ou BetWinner avec mon lien partenaire, "
        f"en devise {market.currency}. Les deux bookmakers sont au même niveau — choisis celui que tu préfères."
    )
    meta_description = (
        f"Bonus 1xBet {market.name} et BetWinner {market.name}. "
        f"Inscription rapide, code promo THD09, pronos gratuits. Devise {market.currency}."
    )
    faq = [
        (
            f"1xBet est-il disponible au {market.name} ?",
            f"Oui pour de nombreux joueurs au {market.name}. Ouvre mon lien, choisis le pays "
            f"et la devise {market.currency}. La disponibilité finale dépend de ta connexion.",
        ),
        (
            f"BetWinner fonctionne-t-il au {market.name} ?",
            f"Oui — utilise mon lien BetWinner et le code THD09 si le champ code promo apparaît.",
        ),
        (
            "Quel bookmaker choisir ?",
            "1xBet et BetWinner sont tous les deux mes partenaires officiels, à importance égale.",
        ),
        (
            "Comment obtenir le bonus ?",
            "Inscris-toi via mon lien, dépose selon les conditions du bookmaker, et suis les pronos sur Telegram.",
        ),
    ]
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {"@type": "Answer", "text": a},
                }
                for q, a in faq
            ],
        },
        ensure_ascii=False,
    )
    related = [m for m in all_markets() if m.region == market.region and m.slug != market.slug][:8]
    return templates.TemplateResponse(
        "seo_country.html",
        {
            "request": request,
            "brand": brand,
            "market": market,
            "h1": h1,
            "intro": intro,
            "meta_title": f"{h1} | {brand}",
            "meta_description": meta_description,
            "canonical": f"{base}/pays/{market.slug}",
            "url_1x": _track(settings, "1xbet", "seo-country", market.slug),
            "url_bw": _track(settings, "betwinner", "seo-country", market.slug),
            "promo_code": "THD09",
            "faq": faq,
            "related": related,
            "json_ld": json_ld,
            "page_lang": "fr" if market.lang == "fr" else "en",
            "og_locale": "fr_FR" if market.lang == "fr" else "en_US",
        },
    )


@app.get("/guides", response_class=HTMLResponse)
def guides_index(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    guides = list_guides()
    return templates.TemplateResponse(
        "guides.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "guides": guides,
            "meta_title": f"Guides 1xBet & BetWinner — tutoriel, casino, Binance Pay | {settings.brand_name}",
            "meta_description": (
                "Tutoriel d'inscription, avantages 1xBet et BetWinner, casino en ligne, "
                "et recharge BetWinner avec Binance Pay sans frais. Code THD09."
            ),
            "canonical": f"{base}/guides",
            "url_1x": _track(settings, "1xbet", "guides", "index"),
            "url_bw": _track(settings, "betwinner", "guides", "index"),
            "promo_code": "THD09",
            "json_ld": None,
            "page_lang": "fr",
        },
    )


@app.get("/guides/{slug}", response_class=HTMLResponse)
def guide_detail(slug: str, request: Request, settings: Settings = Depends(get_settings)):
    guide = get_guide(slug)
    if not guide:
        return HTMLResponse("Guide introuvable", status_code=404)
    base = _base(settings)
    html_body = markdown.markdown(guide.body_md, extensions=["tables", "fenced_code"])
    related = [g for g in list_guides() if g.slug != slug][:4]
    return templates.TemplateResponse(
        "guide_detail.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "guide": guide,
            "html_body": html_body,
            "related": related,
            "meta_title": f"{guide.title} | {settings.brand_name}",
            "meta_description": guide.description
            or f"{guide.title} — guides BetandWin 1xBet & BetWinner.",
            "canonical": f"{base}/guides/{guide.slug}",
            "url_1x": _track(settings, "1xbet", "guide", guide.slug),
            "url_bw": _track(settings, "betwinner", "guide", guide.slug),
            "promo_code": "THD09",
            "json_ld": None,
            "page_lang": "fr",
        },
    )


@app.get("/bonus-1xbet", response_class=HTMLResponse)
def seo_1xbet(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "seo_brand.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "h1": "Bonus 1xBet — inscription via mon lien partenaire",
            "intro": (
                "1xBet est l’un de mes deux partenaires officiels (avec BetWinner). "
                "Choisis ton pays, crée ton compte via mon lien et profite du bonus bienvenue."
            ),
            "meta_title": "Bonus 1xBet — lien partenaire & inscription par pays",
            "meta_description": (
                "Lien d'affiliation 1xBet, bonus bienvenue et guide d'inscription "
                "pour Togo, CI, Sénégal, Nigeria et +40 pays."
            ),
            "canonical": f"{base}/bonus-1xbet",
            "cta_url": _track(settings, "1xbet", "seo-brand", "1xbet"),
            "cta_label": "Ouvrir 1xBet",
            "priority": priority_markets(),
            "promo_code": None,
            "json_ld": None,
            "page_lang": "fr",
        },
    )


@app.get("/bonus-betwinner", response_class=HTMLResponse)
def seo_betwinner(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "seo_brand.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "h1": "Bonus BetWinner — code promo THD09",
            "intro": (
                "BetWinner est mon partenaire au même niveau que 1xBet. "
                "Inscris-toi via mon lien, utilise le code THD09, "
                "et recharge avec Binance Pay sans frais quand l’option est disponible. "
                "Sport et casino sur le même compte."
            ),
            "meta_title": "Bonus BetWinner — code THD09 & Binance Pay sans frais",
            "meta_description": (
                "Code promo BetWinner THD09, Binance Pay sans frais, casino et sport. "
                "Lien partenaire pour Togo, Afrique de l'Ouest, Nigeria…"
            ),
            "canonical": f"{base}/bonus-betwinner",
            "cta_url": _track(settings, "betwinner", "seo-brand", "betwinner"),
            "cta_label": "Ouvrir BetWinner",
            "priority": priority_markets(),
            "promo_code": "THD09",
            "json_ld": None,
            "page_lang": "fr",
        },
    )


@app.get("/landing", response_class=HTMLResponse)
def landing(request: Request, settings: Settings = Depends(get_settings)):
    return templates.TemplateResponse(
        "landing.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "url_1x": _track(settings, "1xbet", "landing", "hero"),
            "url_bw": _track(settings, "betwinner", "landing", "hero"),
        },
    )


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots(settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /dashboard\n"
        "Disallow: /api/\n"
        f"Sitemap: {base}/sitemap.xml\n"
    )


@app.get("/sitemap.xml")
def sitemap(settings: Settings = Depends(get_settings)):
    base = _base(settings)
    urls = [
        ("/", "1.0", "daily"),
        ("/pays", "0.9", "weekly"),
        ("/guides", "0.95", "weekly"),
        ("/bonus-1xbet", "0.9", "weekly"),
        ("/bonus-betwinner", "0.9", "weekly"),
        ("/landing", "0.8", "weekly"),
        ("/posts", "0.7", "daily"),
    ]
    for g in list_guides():
        urls.append((f"/guides/{g.slug}", "0.85", "weekly"))
    for m in all_markets():
        urls.append((f"/pays/{m.slug}", "0.8", "weekly"))
    today = datetime.utcnow().strftime("%Y-%m-%d")
    body = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path, prio, freq in urls:
        body += [
            "<url>",
            f"<loc>{base}{path}</loc>",
            f"<lastmod>{today}</lastmod>",
            f"<changefreq>{freq}</changefreq>",
            f"<priority>{prio}</priority>",
            "</url>",
        ]
    body.append("</urlset>")
    return Response("\n".join(body), media_type="application/xml")


@app.get("/r/{partner}")
def redirect_partner(
    partner: str,
    request: Request,
    src: str = "direct",
    c: str = "organic",
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    try:
        dest = settings.partner_url(partner)
    except ValueError:
        return RedirectResponse("/", status_code=302)

    ip = request.client.host if request.client else ""
    db.add(
        Click(
            partner=partner.lower(),
            source=src[:64],
            campaign=c[:128],
            ip_hash=_hash_ip(ip, settings.app_secret) if ip else None,
            user_agent=(request.headers.get("user-agent") or "")[:500],
        )
    )
    db.commit()
    # UTM pour analytics bookmaker si supporté
    sep = "&" if "?" in dest else "?"
    dest = f"{dest}{sep}utm_source={src}&utm_campaign={c}&utm_medium=affiliate"
    return RedirectResponse(dest, status_code=302)


@app.get("/posts", response_class=HTMLResponse)
def list_posts(request: Request, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    # Priorité aux .md versionnés (fiable sur Render) ; fallback SQLite local
    file_posts = list_file_posts(60)
    if file_posts:
        posts = file_posts
    else:
        posts = db.query(ContentPost).order_by(ContentPost.created_at.desc()).limit(50).all()
    base = _base(settings)
    return templates.TemplateResponse(
        "posts.html",
        {
            "request": request,
            "posts": posts,
            "brand": settings.brand_name,
            "meta_title": f"Pronos & analyses — {settings.brand_name}",
            "meta_description": "Pronos foot et analyses BetandWin avec liens 1xBet et BetWinner.",
            "canonical": f"{base}/posts",
            "json_ld": None,
            "page_lang": "fr",
        },
    )


@app.get("/posts/{slug}", response_class=HTMLResponse)
def view_post(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    post = get_file_post(slug)
    if post is None:
        post = db.query(ContentPost).filter(ContentPost.slug == slug).first()
    if not post:
        return HTMLResponse("Post introuvable", status_code=404)
    html_body = markdown.markdown(post.body_md, extensions=["tables", "fenced_code"])
    partner = getattr(post, "partner", None) or "1xbet"
    base = _base(settings)
    title = getattr(post, "title", post.slug)
    return templates.TemplateResponse(
        "post_detail.html",
        {
            "request": request,
            "post": post,
            "html_body": html_body,
            "brand": settings.brand_name,
            "cta": f"{base}/r/{partner}?src=blog&c={post.slug}",
            "meta_title": f"{title} — {settings.brand_name}",
            "meta_description": f"Prono et analyse : {title}",
            "canonical": f"{base}/posts/{post.slug}",
            "json_ld": None,
            "page_lang": "fr",
        },
    )


@app.post("/api/weekly/run")
def api_weekly_run(
    request: Request,
    publish_telegram: str = Form("true"),
    force: str = Form("false"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    result = run_weekly_campaign(
        db,
        settings,
        publish_telegram=publish_telegram.lower() in {"1", "true", "yes", "on"},
        force=force.lower() in {"1", "true", "yes", "on"},
    )
    accept = request.headers.get("accept", "")
    if "text/html" in accept or "application/x-www-form-urlencoded" in (
        request.headers.get("content-type") or ""
    ):
        return RedirectResponse("/dashboard?ok=weekly", status_code=303)
    return result


@app.post("/api/conversions")
def api_add_conversion(
    request: Request,
    partner: str = Form(...),
    revenue: float = Form(0.0),
    player_ref: str = Form(""),
    source: str = Form("manual"),
    campaign: str = Form("organic"),
    note: str = Form(""),
    db: Session = Depends(get_db),
):
    row = Conversion(
        partner=partner.lower(),
        revenue=revenue,
        player_ref=player_ref,
        source=source,
        campaign=campaign,
        note=note or None,
    )
    db.add(row)
    db.commit()
    if "application/x-www-form-urlencoded" in (request.headers.get("content-type") or ""):
        return RedirectResponse("/dashboard?ok=conversion", status_code=303)
    return {"ok": True, "id": row.id}


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    """Liveness pour Render + UptimeRobot.

    UptimeRobot (plan gratuit) envoie un HEAD par défaut sur les monitors HTTP.
    Sans HEAD → 405 Method Not Allowed → moniteur « Down » alors que GET marche.
    """
    return {"status": "ok", "week": week_key_for()}
