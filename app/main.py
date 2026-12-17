from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import markdown
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import BackgroundTasks, Depends, FastAPI, Form, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from app.config import Settings, get_settings
from app.data.markets import all_markets, get_market, markets_by_region, priority_markets
from app.data.promo_pages import (
    ALL_PAGES,
    COUNTRY_PAGES,
    PUBLISHED,
    SITE as PROMO_SITE,
    TELEGRAM,
    alternates,
    get_page,
    json_ld,
)
from app.models.db import (
    Click,
    ContentPost,
    Conversion,
    PageView,
    Referral,
    SessionLocal,
    WeeklyRun,
    get_db,
    init_db,
)
from app.services.content_generator import week_key_for
from app.services.content_store import get_file_post, list_file_posts
from app.services.guides_store import get_guide, list_guides
from app.services.palpites_pt import page_payload as palpites_page_payload
from app.services.matches_store import (
    featured_today,
    get_match,
    list_matches,
    nearby_days,
    odds_meta,
    today_local,
)
from app.services.media_queue import (
    generate_whatsapp_card,
    list_affiches,
    list_tiktok,
    list_whatsapp,
    resolve_media,
)
from app.services.tips_store import get_tip, list_open_tips_for_day, list_tips, results_stats
from app.services.weekly_campaign import run_weekly_campaign

BASE_DIR = Path(__file__).resolve().parent


BANNED_COUNTRIES = [
    "bresil",
    "inde",
    "bangladesh",
    "colombie",
    "kazakhstan",
    "turquie",
    "uzbekistan",
    "nepal",
    "cuba",
    "vietnam",
]


def _public_markets():
    return [m for m in all_markets() if m.slug not in BANNED_COUNTRIES]


def _public_priority():
    return [m for m in priority_markets() if m.slug not in BANNED_COUNTRIES]


def _public_by_region():
    out = {}
    for region, markets_list in markets_by_region().items():
        filtered = [m for m in markets_list if m.slug not in BANNED_COUNTRIES]
        if filtered:
            out[region] = filtered
    return out


class _JinjaCompat(Jinja2Templates):
    """Ancien appel `(name, context)` + nouvel appel `(request, name, context)`."""

    def TemplateResponse(self, *args, **kwargs):  # type: ignore[override]
        if args and isinstance(args[0], str):
            name = args[0]
            context = args[1] if len(args) > 1 else kwargs.pop("context", {}) or {}
            request = context.get("request")
            return super().TemplateResponse(request, name, context, **kwargs)
        return super().TemplateResponse(*args, **kwargs)


templates = _JinjaCompat(directory=str(BASE_DIR / "templates"))


def _fmt_odd(value: object) -> str:
    if value is None or value == "":
        return "—"
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return "—"


templates.env.filters["odd"] = _fmt_odd

app = FastAPI(title="Affiliate Growth Engine", version="1.1.0")


@app.middleware("http")
async def track_page_views(request: Request, call_next):
    """Track page views in background (never blocks requests)."""
    # Process the request first
    response = await call_next(request)
    
    # Only track successful GET requests
    if request.method != "GET" or not (200 <= response.status_code < 300):
        return response
    
    path = request.url.path
    
    # Exclude non-page requests: static assets, admin, health checks, sitemaps, robots
    excluded_prefixes = ["/static/", "/media/", "/api/", "/dashboard", "/stats"]
    excluded_paths = ["/health", "/robots.txt", "/sitemap.xml"]
    excluded_suffixes = [".txt", ".xml", ".ico"]
    
    if any(path.startswith(p) for p in excluded_prefixes):
        return response
    if path in excluded_paths:
        return response
    if any(path.endswith(s) for s in excluded_suffixes):
        return response
    
    # Schedule background task to record the view
    user_agent = request.headers.get("user-agent")
    is_bot = _is_bot(user_agent)
    
    # Use BackgroundTasks to ensure proper task lifecycle management
    from starlette.background import BackgroundTask
    
    # Add background task to response (runs after response is sent)
    task = BackgroundTask(
        _record_page_view,
        path,
        request.query_params.get("src"),
        request.query_params.get("c"),
        request.headers.get("referer"),
        request.client.host if request.client else "",
        user_agent,
        is_bot,
        get_settings(),
    )
    response.background = task
    
    return response


class StaticFilesWithCacheControl(StaticFiles):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if hasattr(response, "headers"):
            qs = scope.get("query_string", b"") or b""
            if isinstance(qs, bytes):
                qs = qs.decode()
            if "v=" in qs:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                response.headers["Cache-Control"] = "public, max-age=3600"
        return response


app.mount("/static", StaticFilesWithCacheControl(directory=str(BASE_DIR / "templates" / "static")), name="static")

scheduler: BackgroundScheduler | None = None


def _hash_ip(ip: str, secret: str) -> str:
    return hashlib.sha256(f"{secret}:{ip}".encode()).hexdigest()[:32]


def _is_bot(user_agent: str | None) -> bool:
    """Detect common bots and uptime pingers by user agent."""
    # Treat empty or missing user agent as bot
    if not user_agent or not user_agent.strip():
        return True
    ua_lower = user_agent.lower()
    bot_patterns = [
        "bot", "crawl", "spider", "scrape", "curl", "wget",
        "python-requests", "python-urllib", "go-http-client",
        "uptimerobot", "pingdom", "newrelic", "monitis",
        "googlebot", "bingbot", "yandexbot", "ahrefsbot", "semrushbot",
        "dotbot", "mj12bot", "baiduspider", "duckduckbot",
        "render-healthcheck", "health-check", "kube-probe",
    ]
    return any(pattern in ua_lower for pattern in bot_patterns)


def _record_page_view(
    path: str,
    src: str | None,
    campaign: str | None,
    referrer: str | None,
    ip: str,
    user_agent: str | None,
    is_bot: bool,
    settings: Settings,
) -> None:
    """Record page view in background (never blocks the request)."""
    try:
        db = SessionLocal()
        try:
            ip_hash = _hash_ip(ip, settings.app_secret) if ip else None
            country = None  # Placeholder for GeoIP
            
            page_view = PageView(
                path=path[:512],
                src=src[:64] if src else None,
                campaign=campaign[:128] if campaign else None,
                referrer=referrer[:512] if referrer else None,
                country=country,
                ip_hash=ip_hash,
                user_agent=user_agent[:500] if user_agent else None,
                is_bot=1 if is_bot else 0,
            )
            db.add(page_view)
            db.commit()
            
            # Also log to stdout for persistence
            log_entry = {
                "event": "page_view",
                "timestamp": datetime.utcnow().isoformat(),
                "path": path,
                "src": src,
                "campaign": campaign,
                "referrer": referrer,
                "is_bot": is_bot,
            }
            print(f"PAGE_VIEW: {json.dumps(log_entry)}", flush=True)
        finally:
            db.close()
    except Exception as e:
        # Never fail silently - log the error
        print(f"Page view recording error: {e}", flush=True)


def _require_admin(
    request: Request,
    settings: Settings,
    x_admin_token: str | None = None,
    token: str | None = None,
) -> None:
    """Protège dashboard + API admin. En local (dev-secret) on laisse passer si host local."""
    expected = settings.effective_admin_token
    if not expected or expected == "dev-secret":
        host = (request.client.host if request.client else "") or ""
        if host in {"127.0.0.1", "::1", "localhost", "testclient"}:
            return
        # Render / prod sans token fort : on exige quand même le secret configuré
    provided = (
        x_admin_token
        or token
        or request.cookies.get("bw_admin")
        or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    )
    if not expected:
        raise HTTPException(status_code=503, detail="ADMIN_TOKEN / APP_SECRET non configuré")
    if not provided or not secrets.compare_digest(str(provided), expected):
        raise HTTPException(status_code=401, detail="Admin auth required")


@app.on_event("startup")
def on_startup() -> None:
    global scheduler
    init_db()
    settings = get_settings()
    scheduler = BackgroundScheduler(timezone=ZoneInfo(settings.content_tz))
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


def _track(settings: Settings, partner: str, src: str, campaign: str, ref: str = "") -> str:
    url = f"{_base(settings)}/r/{partner}?src={src}&c={campaign}"
    if ref:
        url += f"&ref={ref}"
    return url


def _track_page(page_slug: str) -> str:
    """Direct tracked link for promo pages with s1-s4 attribution."""
    return f"https://bwredir.com/1HZQ?p=%2Fregistration%2F&s1=website&s2={page_slug}&s3=registration&s4=thd09"


def _seo_ctx(
    request: Request,
    settings: Settings,
    *,
    meta_title: str,
    meta_description: str,
    canonical: str,
    json_ld: str | None = None,
    page_lang: str = "fr",
    **extra,
) -> dict:
    return {
        "request": request,
        "brand": settings.brand_name,
        "meta_title": meta_title,
        "meta_description": meta_description,
        "canonical": canonical,
        "json_ld": json_ld,
        "page_lang": page_lang,
        "telegram": settings.telegram_public_url,
        "promo_code": settings.promo_code,
        "ga4_id": settings.ga4_measurement_id,
        "meta_pixel_id": settings.meta_pixel_id,
        "tiktok_pixel_id": settings.tiktok_pixel_id,
        **extra,
    }


@app.get("/", response_class=HTMLResponse)
def seo_home(request: Request, settings: Settings = Depends(get_settings)):
    brand = settings.brand_name
    base = _base(settings)
    
    markets = _public_markets()
    
    meta_title = f"Code promo BetWinner {settings.promo_code} 2026 | {brand} — Pronos et inscription"
    meta_description = (
        f"Code promo BetWinner {settings.promo_code} : bonus jusqu'à 200 % selon le pays, 3 % cashback hebdo, Mobile Money Afrique. "
        f"Inscription BetWinner et 1xBet, pronos gratuits Telegram."
    )
    stats = results_stats()
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": brand,
            "url": base + "/",
            "description": meta_description,
        },
        ensure_ascii=False,
    )
    resp = templates.TemplateResponse(
        "seo_home.html",
        _seo_ctx(
            request,
            settings,
            meta_title=meta_title,
            meta_description=meta_description,
            canonical=base + "/",
            json_ld=json_ld,
            priority=_public_priority(),
            markets=markets,
            by_region=_public_by_region(),
            url_1x=_track(settings, "1xbet", "seo-home", "hero"),
            url_bw=_track(settings, "betwinner", "seo-home", "hero"),
            stats=stats,
            featured_matches=featured_today(4),
            featured_tips=list_open_tips_for_day(limit=4),
        ),
    )
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    token: str | None = Query(default=None),
):
    _require_admin(request, settings, x_admin_token, token)
    since = datetime.utcnow() - timedelta(days=30)
    # cookie posé plus bas si token query valide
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
    recent_posts = db.query(ContentPost).order_by(ContentPost.created_at.desc()).limit(12).all()
    last_run = db.query(WeeklyRun).order_by(WeeklyRun.created_at.desc()).first()
    referrals = db.query(Referral).order_by(Referral.clicks.desc()).limit(12).all()

    resp = templates.TemplateResponse(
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
            "tiktok_queue": list_tiktok(15),
            "whatsapp_queue": list_whatsapp(10),
            "affiches_queue": list_affiches(10),
            "referrals": referrals,
            "promo_code": settings.promo_code,
        },
    )
    provided = token or x_admin_token
    expected = settings.effective_admin_token
    if provided and expected and secrets.compare_digest(str(provided), expected):
        resp.set_cookie("bw_admin", expected, max_age=60 * 60 * 24 * 14, httponly=True, samesite="lax")
    return resp


STATS_COOKIE = "bw_stats"
STATS_TZ = ZoneInfo("Africa/Lome")  # Africa/Lome == UTC (pas de DST)


def _stats_token_ok(provided: str | None, expected: str) -> bool:
    if not provided or not expected:
        return False
    try:
        return secrets.compare_digest(str(provided), expected)
    except (TypeError, ValueError):
        return False


def _stats_cookie_secure(request: Request, settings: Settings) -> bool:
    """Secure derrière le TLS terminator Render (uvicorn voit souvent http)."""
    if request.url.scheme == "https":
        return True
    forwarded = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if forwarded == "https":
        return True
    return (settings.app_base_url or "").lower().startswith("https://")


def _set_stats_cookie(resp: Response, settings: Settings, request: Request) -> None:
    token = (settings.stats_token or "").strip()
    resp.set_cookie(
        STATS_COOKIE,
        token,
        max_age=60 * 60 * 24 * 30,
        httponly=True,
        samesite="lax",
        secure=_stats_cookie_secure(request, settings),
    )


def _extract_stats_token(
    request: Request,
    token: str | None = None,
    x_stats_token: str | None = None,
) -> str | None:
    """Première source valide parmi header / Bearer / query / cookie.

    Query avant cookie : un ?token= frais doit remplacer un bw_stats périmé
    (ex. après rotation de STATS_TOKEN) et déclencher la redirection.
    """
    auth = request.headers.get("authorization", "")
    bearer = auth.removeprefix("Bearer ").strip() if auth.lower().startswith("bearer ") else ""
    expected = (get_settings().stats_token or "").strip()
    for candidate in (x_stats_token, bearer, token, request.cookies.get(STATS_COOKIE)):
        if _stats_token_ok(candidate, expected):
            return candidate
    return x_stats_token or bearer or token or request.cookies.get(STATS_COOKIE)


def _stats_login_response(request: Request, settings: Settings, *, error: str | None = None) -> HTMLResponse:
    return templates.TemplateResponse(
        "stats_login.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "error": error,
        },
        status_code=401 if error else 200,
    )


def _day_key(dt: datetime | None) -> str:
    """Jour calendaire Africa/Lome (= UTC)."""
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(STATS_TZ).date().isoformat()


def _build_daily_stats(db: Session, since: datetime) -> list[dict]:
    """Table jour → vues humaines / bots + clics /r ventilés par src et campagne."""
    from collections import defaultdict

    human_by_day: dict[str, int] = defaultdict(int)
    bot_by_day: dict[str, int] = defaultdict(int)
    clicks_by_day: dict[str, int] = defaultdict(int)
    click_breakdown: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for is_bot, created_at in (
        db.query(PageView.is_bot, PageView.created_at)
        .filter(PageView.created_at >= since)
        .all()
    ):
        day = _day_key(created_at)
        if not day:
            continue
        if is_bot:
            bot_by_day[day] += 1
        else:
            human_by_day[day] += 1

    for source, campaign, created_at in (
        db.query(Click.source, Click.campaign, Click.created_at)
        .filter(Click.created_at >= since)
        .all()
    ):
        day = _day_key(created_at)
        if not day:
            continue
        clicks_by_day[day] += 1
        src = (source or "direct").strip() or "direct"
        camp = (campaign or "organic").strip() or "organic"
        click_breakdown[day][f"{src} / {camp}"] += 1

    days = sorted(
        set(human_by_day) | set(bot_by_day) | set(clicks_by_day),
        reverse=True,
    )
    rows: list[dict] = []
    for day in days:
        breakdown = click_breakdown.get(day) or {}
        breakdown_sorted = sorted(breakdown.items(), key=lambda x: (-x[1], x[0]))
        rows.append(
            {
                "day": day,
                "human_views": human_by_day.get(day, 0),
                "bot_views": bot_by_day.get(day, 0),
                "clicks": clicks_by_day.get(day, 0),
                "clicks_by_campaign": breakdown_sorted,
            }
        )
    return rows


@app.get("/stats", response_class=HTMLResponse)
def stats_page(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    token: str | None = Query(default=None),
    x_stats_token: str | None = Header(default=None, alias="X-Stats-Token"),
):
    """Stats protégées. Préférer cookie / header ; ?token= legacy (redirige + pose cookie)."""
    stats_token = (settings.stats_token or "").strip()
    if not stats_token:
        raise HTTPException(status_code=503, detail="STATS_TOKEN not configured")

    # Query token d'abord : retire le secret de l'URL même si un vieux cookie existe
    if token and _stats_token_ok(token, stats_token):
        resp = RedirectResponse("/stats", status_code=303)
        _set_stats_cookie(resp, settings, request)
        return resp

    provided = _extract_stats_token(request, token=None, x_stats_token=x_stats_token)
    if not _stats_token_ok(provided, stats_token):
        return _stats_login_response(request, settings)

    since = datetime.utcnow() - timedelta(days=30)
    daily = _build_daily_stats(db, since)

    page_views_by_src = (
        db.query(func.coalesce(PageView.src, "direct"), func.count(PageView.id))
        .filter(PageView.created_at >= since, PageView.is_bot == 0)
        .group_by(PageView.src)
        .order_by(func.count(PageView.id).desc())
        .limit(20)
        .all()
    )
    clicks_by_src = (
        db.query(Click.source, func.count(Click.id))
        .filter(Click.created_at >= since)
        .group_by(Click.source)
        .order_by(func.count(Click.id).desc())
        .limit(20)
        .all()
    )
    clicks_by_campaign = (
        db.query(Click.source, Click.campaign, func.count(Click.id))
        .filter(Click.created_at >= since)
        .group_by(Click.source, Click.campaign)
        .order_by(func.count(Click.id).desc())
        .limit(30)
        .all()
    )
    top_pages = (
        db.query(PageView.path, func.count(PageView.id))
        .filter(PageView.created_at >= since, PageView.is_bot == 0)
        .group_by(PageView.path)
        .order_by(func.count(PageView.id).desc())
        .limit(20)
        .all()
    )

    total_human = sum(r["human_views"] for r in daily)
    total_bot = sum(r["bot_views"] for r in daily)
    total_clicks = sum(r["clicks"] for r in daily)

    resp = templates.TemplateResponse(
        "stats.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "total_page_views": total_human,
            "total_bot_views": total_bot,
            "total_clicks": total_clicks,
            "daily_rows": daily,
            "page_views_by_src": page_views_by_src,
            "clicks_by_src": clicks_by_src,
            "clicks_by_campaign": clicks_by_campaign,
            "top_pages": top_pages,
            "since": since.strftime("%Y-%m-%d"),
            "tz_label": "Africa/Lome (UTC)",
        },
    )
    cookie_val = request.cookies.get(STATS_COOKIE)
    if not _stats_token_ok(cookie_val, stats_token):
        _set_stats_cookie(resp, settings, request)
    return resp


@app.post("/stats/login", response_class=HTMLResponse)
def stats_login(
    request: Request,
    settings: Settings = Depends(get_settings),
    token: str = Form(...),
):
    """Formulaire de connexion : pose un cookie httponly (pas de token dans les logs d’accès)."""
    stats_token = (settings.stats_token or "").strip()
    if not stats_token:
        raise HTTPException(status_code=503, detail="STATS_TOKEN not configured")
    if not _stats_token_ok(token, stats_token):
        return _stats_login_response(request, settings, error="Jeton invalide")
    resp = RedirectResponse("/stats", status_code=303)
    _set_stats_cookie(resp, settings, request)
    return resp


@app.post("/stats/logout")
def stats_logout():
    resp = RedirectResponse("/stats", status_code=303)
    resp.delete_cookie(STATS_COOKIE)
    return resp


@app.get("/pays", response_class=HTMLResponse)
def seo_countries(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "seo_countries.html",
        _seo_ctx(
            request,
            settings,
            meta_title="Pays BetWinner & 1xBet — liste complète des marchés",
            meta_description=(
                "Découvre tous les pays où tu peux t'inscrire à BetWinner (partenaire principal) et 1xBet "
                "via mon lien affilié : Afrique et +40 marchés."
            ),
            canonical=f"{base}/pays",
            by_region=_public_by_region(),
        ),
    )


@app.get("/pays/{slug}", response_class=HTMLResponse)
def seo_country(slug: str, request: Request, settings: Settings = Depends(get_settings)):
    # Banned countries - return 404 immediately
    if slug in BANNED_COUNTRIES:
        return HTMLResponse("Page non disponible", status_code=404)
    
    market = get_market(slug)
    if not market:
        return HTMLResponse("Pays introuvable", status_code=404)
    
    base = _base(settings)
    brand = settings.brand_name
    h1 = f"BetWinner & 1xBet {market.name} — Bonus, inscription & code promo"
    intro = (
        f"Tu es au {market.name} ? Inscris-toi sur BetWinner (partenaire principal) avec mon lien et le code {settings.promo_code}, "
        f"ou sur 1xBet en option, en devise {market.currency}."
    )
    meta_description = (
        f"Bonus BetWinner {market.name} (code {settings.promo_code}) et 1xBet {market.name}. "
        f"Inscription rapide, Mobile Money, pronos gratuits. Devise {market.currency}."
    )
    faq = [
        (
            f"BetWinner fonctionne-t-il au {market.name} ?",
            f"Oui pour de nombreux joueurs au {market.name}. Utilise mon lien BetWinner et le code {settings.promo_code} si le champ code promo apparaît. Devise {market.currency}.",
        ),
        (
            f"1xBet est-il disponible au {market.name} ?",
            f"Oui pour de nombreux joueurs au {market.name}. Ouvre mon lien, choisis le pays "
            f"et la devise {market.currency}. La disponibilité finale dépend de ta connexion.",
        ),
        (
            "Quel bookmaker choisir ?",
            f"BetWinner est le partenaire principal de BetandWin ; 1xBet est l'option secondaire. Le code {settings.promo_code} fonctionne sur les deux.",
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
    related = [
        m for m in _public_markets()
        if m.region == market.region and m.slug != market.slug
    ][:8]
    
    # Check if a promo page exists for this country
    promo_page_path = f"/code-promo-betwinner/{market.slug}"
    promo_page = get_page(promo_page_path) if market.lang == "fr" else None
    
    return templates.TemplateResponse(
        "seo_country.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"{h1} | {brand}",
            meta_description=meta_description,
            canonical=f"{base}/pays/{market.slug}",
            json_ld=json_ld,
            page_lang="fr" if market.lang == "fr" else "en",
            market=market,
            h1=h1,
            intro=intro,
            url_1x=_track(settings, "1xbet", "seo-country", market.slug),
            url_bw=_track(settings, "betwinner", "seo-country", market.slug),
            faq=faq,
            related=related,
            og_locale="fr_FR" if market.lang == "fr" else "en_US",
            promo_page=promo_page,
        ),
    )


@app.get("/guides", response_class=HTMLResponse)
def guides_index(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "guides.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"Guides 1xBet & BetWinner — tutoriel, casino, Binance Pay | {settings.brand_name}",
            meta_description=(
                "Tutoriel d'inscription, avantages 1xBet et BetWinner, casino en ligne, "
                f"et recharge BetWinner avec Binance Pay sans frais. Code {settings.promo_code}."
            ),
            canonical=f"{base}/guides",
            guides=list_guides(),
            url_1x=_track(settings, "1xbet", "guides", "index"),
            url_bw=_track(settings, "betwinner", "guides", "index"),
        ),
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
        _seo_ctx(
            request,
            settings,
            meta_title=f"{guide.title} | {settings.brand_name}",
            meta_description=guide.description
            or f"{guide.title} — guides BetandWin 1xBet & BetWinner.",
            canonical=f"{base}/guides/{guide.slug}",
            guide=guide,
            html_body=html_body,
            related=related,
            url_1x=_track(settings, "1xbet", "guide", guide.slug),
            url_bw=_track(settings, "betwinner", "guide", guide.slug),
        ),
    )


@app.get("/bonus-1xbet", response_class=HTMLResponse)
def seo_1xbet(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "seo_brand.html",
        _seo_ctx(
            request,
            settings,
            meta_title="Bonus 1xBet 2026 — lien partenaire & inscription par pays",
            meta_description=(
                f"Lien d'affiliation 1xBet, bonus bienvenue et code {settings.promo_code} "
                "(également valable sur BetWinner, partenaire principal). Guide d'inscription Afrique 2026."
            ),
            canonical=f"{base}/bonus-1xbet",
            h1="Bonus 1xBet — inscription via mon lien partenaire",
            intro=(
                f"1xBet est le partenaire secondaire de BetandWin (BetWinner est le partenaire principal). "
                f"Le code {settings.promo_code} fonctionne sur 1xBet et sur BetWinner. "
                "Choisis ton pays, crée ton compte via mon lien et profite du bonus bienvenue. "
                "Guide complet : /code-promo-1xbet · APK : /apk-1xbet."
            ),
            cta_url=_track(settings, "1xbet", "seo-brand", "1xbet"),
            cta_label="Ouvrir 1xBet",
            priority=_public_priority(),
            promo_code=settings.promo_code,
            extra_links=[
                {"url": "/code-promo-1xbet", "label": "Guide code promo 1xBet THD09"},
                {"url": "/apk-1xbet", "label": "Télécharger APK 1xBet"},
                {"url": "/code-promo-betwinner", "label": "Code BetWinner THD09 (partenaire principal)"},
            ],
        ),
    )


@app.get("/bonus-betwinner", response_class=HTMLResponse)
def seo_betwinner(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "seo_brand.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"Bonus BetWinner 2026 — code {settings.promo_code} & Binance Pay sans frais",
            meta_description=(
                f"Code promo BetWinner {settings.promo_code} 2026, Binance Pay sans frais, casino et sport. "
                "Lien partenaire principal pour Togo, Afrique de l'Ouest, Nigeria…"
            ),
            canonical=f"{base}/bonus-betwinner",
            h1=f"Bonus BetWinner — code promo {settings.promo_code}",
            intro=(
                "BetWinner est le partenaire principal de BetandWin (1xBet en option secondaire). "
                f"Inscris-toi via mon lien, utilise le code {settings.promo_code}, "
                "et recharge avec Binance Pay sans frais quand l’option est disponible. "
                "Sport et casino sur le même compte. Guide complet : /code-promo-betwinner · APK : /apk-betwinner."
            ),
            cta_url=_track(settings, "betwinner", "seo-brand", "betwinner"),
            cta_label="Ouvrir BetWinner",
            priority=_public_priority(),
            promo_code=settings.promo_code,
            extra_links=[
                {"url": "/code-promo-betwinner", "label": "Guide code promo BetWinner THD09"},
                {"url": "/apk-betwinner", "label": "Télécharger APK BetWinner"},
            ],
        ),
    )


@app.get("/code-promo-1xbet", response_class=HTMLResponse)
def promo_1xbet_page(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    meta_title = "Code promo 1xBet THD09 2026 : bonus et inscription"
    meta_desc = f"Code promo 1xBet {settings.promo_code} : bonus de bienvenue, inscription pas à pas, Mobile Money Afrique, FAQ. Le code THD09 fonctionne sur 1xBet et BetWinner."
    
    faq = [
        ("Le code THD09 fonctionne-t-il sur 1xBet ?", f"Oui, le code {settings.promo_code} est valable sur 1xBet ET sur BetWinner. Saisis-le à l'inscription dans le champ « Code promo »."),
        ("Quel est le bonus de bienvenue avec THD09 sur 1xBet ?", "Le bonus varie selon le pays. Le code THD09 te donne accès à l'offre partenaire. Les détails (plafond, dépôt minimum) s'affichent sur 1xBet au moment de l'inscription."),
        ("Comment s'inscrire sur 1xBet avec le code THD09 ?", "Clique sur le bouton de cette page, remplis le formulaire d'inscription, saisis THD09 dans le champ « Code promo », et valide. Le code est pris en compte immédiatement."),
        ("Peut-on utiliser le code après l'inscription ?", "Non. Le code promo se saisit pendant l'inscription. Sur un compte déjà créé, il n'est généralement plus possible d'en ajouter un."),
        ("Le code THD09 est-il meilleur que d'autres codes 1xBet ?", "THD09 est le code partenaire du canal BetandWin. Il donne accès aux mêmes offres que les autres codes partenaires officiels de 1xBet."),
        ("Quelle est la différence entre 1xBet et BetWinner ?", "1xBet et BetWinner sont deux bookmakers distincts avec des offres similaires. Le code THD09 fonctionne sur les deux. BetWinner est le partenaire principal de ce site, mais tu peux utiliser 1xBet si tu préfères."),
    ]
    
    json_ld_data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in faq
                ]
            },
            {
                "@type": "HowTo",
                "name": "Comment s'inscrire sur 1xBet avec le code THD09",
                "step": [
                    {"@type": "HowToStep", "position": 1, "name": "Étape 1", "text": "Clique sur le bouton « S'inscrire avec THD09 » de cette page pour ouvrir 1xBet."},
                    {"@type": "HowToStep", "position": 2, "name": "Étape 2", "text": "Choisis ta méthode d'inscription : téléphone, email, en un clic, ou réseaux sociaux."},
                    {"@type": "HowToStep", "position": 3, "name": "Étape 3", "text": "Sélectionne ton pays et ta devise (XOF, XAF, NGN, etc.)."},
                    {"@type": "HowToStep", "position": 4, "name": "Étape 4", "text": "Saisis THD09 dans le champ « Code promo »."},
                    {"@type": "HowToStep", "position": 5, "name": "Étape 5", "text": "Valide l'inscription et complète ton profil."},
                    {"@type": "HowToStep", "position": 6, "name": "Étape 6", "text": "Accepte le bonus avant de faire ton premier dépôt."},
                ]
            },
            {
                "@type": "WebPage",
                "url": f"{base}/code-promo-1xbet",
                "name": meta_title,
                "dateModified": "2026-11-13",
            },
        ],
    }
    
    return templates.TemplateResponse(
        "promo_1xbet.html",
        _seo_ctx(
            request, settings,
            meta_title=meta_title,
            meta_description=meta_desc,
            canonical=f"{base}/code-promo-1xbet",
            json_ld=json.dumps(json_ld_data, ensure_ascii=False),
            page_lang="fr",
            promo_code=settings.promo_code,
            url_1x=_track(settings, "1xbet", "code-promo-1xbet", "registration"),
            url_bw=_track(settings, "betwinner", "code-promo-1xbet", "registration"),
            faq=faq,
        ),
    )


# --- Promo pages for BetWinner THD09 ---
_IMG_SIZE = {"bonus-fr": (640, 640), "bonus-pt": (560, 749), "bonus-es": (560, 749)}


def _render_promo(request: Request, settings: Settings, p) -> HTMLResponse:
    w, h = _IMG_SIZE[p.image]
    others = [x for x in PUBLISHED if x.key != p.key and (x.key in ("pillar", "pt", "es") or x.lang == p.lang)]
    return templates.TemplateResponse(
        "promo_page.html",
        _seo_ctx(
            request,
            settings,
            meta_title=p.title,
            meta_description=p.description,
            canonical=p.url,
            json_ld=json_ld(p),
            page_lang=p.lang,
            og_locale=p.ui["locale"],
            p=p,
            site=PROMO_SITE,
            alternates=alternates(),
            country_pages=[c for c in COUNTRY_PAGES if c.status == "publish"],
            other_pages=others,
            telegram_url=TELEGRAM,
            img_w=w,
            img_h=h,
        ),
    )


@app.get("/code-promo-betwinner", response_class=HTMLResponse)
def promo_pillar(request: Request, settings: Settings = Depends(get_settings)):
    return _render_promo(request, settings, get_page("/code-promo-betwinner"))


@app.get("/code-promo-betwinner/{slug}", response_class=HTMLResponse)
def promo_country(slug: str, request: Request, settings: Settings = Depends(get_settings)):
    p = get_page(f"/code-promo-betwinner/{slug}")
    if not p:
        return HTMLResponse("Page introuvable", status_code=404)
    return _render_promo(request, settings, p)


@app.get("/pt/codigo-promocional-betwinner-mocambique", response_class=HTMLResponse)
def promo_pt(request: Request, settings: Settings = Depends(get_settings)):
    return _render_promo(request, settings, get_page("/pt/codigo-promocional-betwinner-mocambique"))


@app.get("/pt/codigo-promocional-betwinner", response_class=HTMLResponse)
def promo_pt_br(request: Request, settings: Settings = Depends(get_settings)):
    """Landing SEO pt-BR para a busca «código promocional betwinner THD09»."""
    base = _base(settings)
    path = "/pt/codigo-promocional-betwinner"
    canonical = f"{base}{path}"
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y")
    bonus_rows = [
        ("Bônus esporte (1º depósito)", "100 % até 500 R$ no 1º depósito"),
        ("Pack cassino", "Até 7.500 R$ + 150 giros (à escolha entre esporte e cassino)"),
        ("Recarga", "+100 % toda quinta"),
        ("Cashback esporte", "3 % por semana"),
        ("Acumulador do dia", "+10 % nas cotas do Acumulador do dia"),
    ]
    steps = [
        "Abra o botão « Cadastrar com o código THD09 » desta página (ele passa pelo redirecionamento do site).",
        "Na página de cadastro da BetWinner, preencha os dados pedidos.",
        "No campo « Código promocional », digite THD09 (ou deixe o valor se já estiver preenchido).",
        "Conclua o cadastro e, se a oferta de boas-vindas for proposta, escolha esporte ou cassino conforme a tabela acima.",
    ]
    meta_title = "Código promocional BetWinner THD09 — bônus e cadastro (pt-BR)"
    meta_desc = (
        "Código promocional BetWinner THD09: bônus esporte 100 % até 500 R$, pack cassino até 7.500 R$ + 150 giros, "
        "recarga +100 % às quintas, cashback 3 % e +10 % no Acumulador do dia. Copie o código e cadastre-se."
    )
    json_ld_data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": canonical,
                "url": canonical,
                "name": meta_title,
                "description": meta_desc,
                "inLanguage": "pt-BR",
                "dateModified": datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat(),
            },
            {
                "@type": "HowTo",
                "@id": f"{canonical}#howto",
                "name": "Como usar o código THD09 no cadastro",
                "step": [
                    {"@type": "HowToStep", "position": i + 1, "name": f"Passo {i + 1}", "text": step}
                    for i, step in enumerate(steps)
                ],
            },
        ],
    }
    return templates.TemplateResponse(
        "promo_pt_br.html",
        _seo_ctx(
            request,
            settings,
            meta_title=meta_title,
            meta_description=meta_desc,
            canonical=canonical,
            json_ld=json.dumps(json_ld_data, ensure_ascii=False),
            page_lang="pt-BR",
            og_locale="pt_BR",
            site=base,
            h1="Código promocional BetWinner THD09",
            lead=(
                "O código promocional BetWinner THD09 é o código de parceiro do canal BetandWin. "
                "Nesta página você encontra o código em destaque, a oferta resumida e o passo a passo para digitá-lo no cadastro."
            ),
            updated_label=f"Atualizado em {today}",
            bonus_rows=bonus_rows,
            steps=steps,
            cta_url=_track(settings, "betwinner", "seo-pt", "pt-codigo-1216"),
            image="bonus-pt",
            image_alt="Código promocional BetWinner THD09 — oferta de bônus",
            og_image="og-pt.jpg",
            img_w=560,
            img_h=749,
        ),
    )


@app.get("/pt/palpites-do-dia", response_class=HTMLResponse)
def palpites_do_dia(request: Request, settings: Settings = Depends(get_settings)):
    """Palpites do dia (pt-BR) — dados vivos de bot/state/tips.json."""
    base = _base(settings)
    path = "/pt/palpites-do-dia"
    canonical = f"{base}{path}"
    payload = palpites_page_payload()
    day_label = payload["day_label"]
    meta_title = f"Palpites do dia — {day_label} | BetandWin"
    meta_desc = (
        f"Palpites de futebol de {day_label} do canal @Betandwin91: mercado, seleção, "
        "hora de publicação e resultado (acertou/errou) com placar. Histórico recente e código THD09."
    )
    json_ld_data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": canonical,
                "url": canonical,
                "name": meta_title,
                "description": meta_desc,
                "inLanguage": "pt-BR",
                "dateModified": payload["day_iso"],
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{canonical}#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Início", "item": f"{base}/"},
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "Código promocional BetWinner",
                        "item": f"{base}/pt/codigo-promocional-betwinner",
                    },
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "name": "Palpites do dia",
                        "item": canonical,
                    },
                ],
            },
        ],
    }
    return templates.TemplateResponse(
        "palpites_do_dia.html",
        _seo_ctx(
            request,
            settings,
            meta_title=meta_title,
            meta_description=meta_desc,
            canonical=canonical,
            json_ld=json.dumps(json_ld_data, ensure_ascii=False),
            page_lang="pt-BR",
            og_locale="pt_BR",
            site=base,
            cta_url=_track(settings, "betwinner", "seo-pt", "palpites-do-dia"),
            day_label=day_label,
            day_iso=payload["day_iso"],
            today_tips=payload["today_tips"],
            has_today=payload["has_today"],
            history=payload["history"],
            tally=payload["tally"],
        ),
    )


@app.get("/es/codigo-promocional-betwinner", response_class=HTMLResponse)
def promo_es(request: Request, settings: Settings = Depends(get_settings)):
    return _render_promo(request, settings, get_page("/es/codigo-promocional-betwinner"))


@app.get("/apk-betwinner", response_class=HTMLResponse)
def apk_betwinner(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    meta_title = "APK BetWinner 2026 : télécharger l'app Android & iOS avec THD09"
    meta_desc = "Télécharger APK BetWinner officiel pour Android et installer l'app iOS. Code THD09 dans l'app, Mobile Money Afrique (Orange, MTN, Wave), guide pas à pas 2026."
    
    mobile_money_table = [
        ("Côte d'Ivoire", "Orange Money, MTN MoMo, Wave, Moov Money"),
        ("Cameroun", "MTN MoMo, Orange Money"),
        ("Sénégal", "Orange Money, Free Money"),
        ("Burkina Faso", "Wave, Moov Money"),
        ("RD Congo", "Airtel Money, Vodacom M-Pesa"),
        ("Mali", "Orange Money, Moov Money"),
        ("Niger", "Orange Money, Moov Money, Airtel Money"),
        ("Nigeria", "Plusieurs opérateurs locaux"),
        ("Kenya", "M-Pesa, Airtel Money"),
    ]
    
    faq = [
        ("Où télécharger l'APK BetWinner officiel ?", "Sur le site officiel BetWinner uniquement. Évite les sites tiers et les mirrors APK non officiels qui peuvent contenir des versions modifiées."),
        ("Comment entrer le code THD09 dans l'application ?", "À l'inscription : ouvre l'app, clique sur « S'inscrire », remplis le formulaire et saisis THD09 dans le champ « Code promo » avant de valider."),
        ("L'app mobile offre-t-elle les mêmes bonus que le site ?", "Oui, le code THD09 fonctionne identiquement sur l'app et sur le site mobile. Les bonus (jusqu'à 200 % au 1er dépôt selon le pays, 100 % le jeudi, 3 % cashback hebdo) sont les mêmes."),
        ("Peut-on déposer par Mobile Money dans l'app ?", "Oui, Orange Money, MTN, Wave, M-Pesa et autres portefeuilles mobiles sont disponibles dans la caisse de l'app, selon ton pays et ta devise."),
        ("Pourquoi le code THD09 n'est pas pris en compte ?", "Le code doit être saisi AVANT de valider l'inscription. Sur un compte déjà créé, il n'est généralement plus possible d'ajouter un code promo."),
        ("L'APK est-il sûr ?", "L'APK officiel du site BetWinner est sûr. N'installe jamais d'APK provenant de sources tierces non vérifiées."),
    ]
    
    json_ld_data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "SoftwareApplication",
                "name": "BetWinner App",
                "operatingSystem": "Android, iOS",
                "applicationCategory": "SportsApplication",
                "offers": {
                    "@type": "Offer",
                    "price": "0",
                    "priceCurrency": "USD"
                }
            },
            {
                "@type": "HowTo",
                "name": "Comment télécharger et installer l'APK BetWinner",
                "step": [
                    {"@type": "HowToStep", "position": 1, "name": "Étape 1", "text": "Va sur le site officiel BetWinner depuis ton navigateur mobile Android."},
                    {"@type": "HowToStep", "position": 2, "name": "Étape 2", "text": "Clique sur le bouton de téléchargement de l'app Android."},
                    {"@type": "HowToStep", "position": 3, "name": "Étape 3", "text": "Autorise l'installation depuis des sources inconnues dans les paramètres Android si demandé."},
                    {"@type": "HowToStep", "position": 4, "name": "Étape 4", "text": "Ouvre le fichier APK téléchargé et installe l'application."},
                    {"@type": "HowToStep", "position": 5, "name": "Étape 5", "text": "Lance l'app, inscris-toi et saisis le code THD09 dans le champ Code promo."},
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in faq
                ]
            },
        ],
    }
    
    return templates.TemplateResponse(
        "apk_page.html",
        _seo_ctx(
            request, settings,
            meta_title=meta_title,
            meta_description=meta_desc,
            canonical=f"{base}/apk-betwinner",
            json_ld=json.dumps(json_ld_data, ensure_ascii=False),
            page_lang="fr",
            brand_name="BetWinner",
            promo_code=settings.promo_code,
            apk_url=_track_page("apk-betwinner"),
            mobile_money_table=mobile_money_table,
            faq=faq,
        ),
    )


@app.get("/apk-1xbet", response_class=HTMLResponse)
def apk_1xbet(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    meta_title = "APK 1xBet 2026 : télécharger l'app Android & iOS"
    meta_desc = "Télécharger APK 1xBet officiel pour Android et installer l'app iOS. Code THD09, Mobile Money Afrique, guide d'installation pas à pas 2026."
    
    mobile_money_table = [
        ("Côte d'Ivoire", "Orange Money, MTN MoMo, Wave"),
        ("Cameroun", "MTN MoMo, Orange Money"),
        ("Sénégal", "Orange Money, Free Money"),
        ("Nigeria", "Plusieurs opérateurs locaux"),
        ("Kenya", "M-Pesa, Airtel Money"),
    ]
    
    faq = [
        ("Où télécharger l'APK 1xBet officiel ?", "Sur le site officiel 1xBet uniquement. Évite les mirrors APK non officiels."),
        ("Le code THD09 fonctionne-t-il sur 1xBet ?", "Oui, le code THD09 est valable sur 1xBet et sur BetWinner. Saisis-le à l'inscription dans l'app."),
        ("L'APK 1xBet est-il gratuit ?", "Oui, le téléchargement et l'utilisation de l'app sont entièrement gratuits."),
        ("Pourquoi le code THD09 n'est pas pris en compte ?", "Le code doit être saisi AVANT de valider l'inscription. Sur un compte déjà créé, il n'est généralement plus possible d'ajouter un code promo."),
        ("Peut-on déposer par Mobile Money dans l'app ?", "Oui, Orange Money, MTN, Wave, M-Pesa et autres portefeuilles mobiles sont disponibles dans la caisse de l'app, selon ton pays et ta devise."),
    ]
    
    json_ld_data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "SoftwareApplication",
                "name": "1xBet App",
                "operatingSystem": "Android, iOS",
                "applicationCategory": "SportsApplication",
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}
            },
            {
                "@type": "HowTo",
                "name": "Comment télécharger et installer l'APK 1xBet",
                "step": [
                    {"@type": "HowToStep", "position": 1, "name": "Étape 1", "text": "Va sur le site officiel 1xBet depuis ton navigateur mobile Android."},
                    {"@type": "HowToStep", "position": 2, "name": "Étape 2", "text": "Clique sur le bouton de téléchargement de l'app Android."},
                    {"@type": "HowToStep", "position": 3, "name": "Étape 3", "text": "Autorise l'installation depuis des sources inconnues dans les paramètres Android si demandé."},
                    {"@type": "HowToStep", "position": 4, "name": "Étape 4", "text": "Ouvre le fichier APK téléchargé et installe l'application."},
                    {"@type": "HowToStep", "position": 5, "name": "Étape 5", "text": "Lance l'app, inscris-toi et saisis le code THD09 dans le champ Code promo."},
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in faq
                ]
            },
        ],
    }
    
    return templates.TemplateResponse(
        "apk_page.html",
        _seo_ctx(
            request, settings,
            meta_title=meta_title,
            meta_description=meta_desc,
            canonical=f"{base}/apk-1xbet",
            json_ld=json.dumps(json_ld_data, ensure_ascii=False),
            page_lang="fr",
            brand_name="1xBet",
            promo_code=settings.promo_code,
            apk_url=_track(settings, "1xbet", "apk-1xbet", "download"),
            mobile_money_table=mobile_money_table,
            faq=faq,
        ),
    )


# --- IndexNow key route ---
INDEXNOW_KEY = "ac08177dff1512435bd78b2e9b4caa73"


@app.get(f"/{INDEXNOW_KEY}.txt", response_class=PlainTextResponse)
def indexnow_key():
    return INDEXNOW_KEY


@app.get("/landing", response_class=HTMLResponse)
def landing(
    request: Request,
    settings: Settings = Depends(get_settings),
    src: str = "landing",
    c: str = "hero",
    ref: str = "",
):
    base = _base(settings)
    stats = results_stats()
    src = (src or "landing")[:64]
    campaign = (c or "hero")[:128]
    return templates.TemplateResponse(
        "landing.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"{settings.brand_name} — Bonus BetWinner & 1xBet + pronos gratuits",
            meta_description=(
                f"Inscris-toi sur BetWinner (code {settings.promo_code}) ou 1xBet, "
                "rejoins Telegram pour les pronos validés."
            ),
            canonical=f"{base}/landing",
            url_1x=_track(settings, "1xbet", src, campaign, ref),
            url_bw=_track(settings, "betwinner", src, campaign, ref),
            stats=stats,
            recent_wins=stats.get("recent_wins") or [],
            priority=_public_priority()[:8],
            src=src,
            campaign=campaign,
            ref=ref,
        ),
    )


@app.get("/resultats", response_class=HTMLResponse)
def resultats_index(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    stats = results_stats()
    tips = list_tips(settled_only=True, limit=40)
    return templates.TemplateResponse(
        "resultats.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"Pronos validés & résultats — {settings.brand_name}",
            meta_description=(
                f"Archives des pronos BetandWin : {stats['n_wins']} wins / "
                f"{stats['n_settled']} settled · taux {stats['hit_rate']}%."
            ),
            canonical=f"{base}/resultats",
            tips=tips,
            stats=stats,
            url_1x=_track(settings, "1xbet", "resultats", "index"),
            url_bw=_track(settings, "betwinner", "resultats", "index"),
        ),
    )


@app.get("/resultats/{tip_id}", response_class=HTMLResponse)
def resultats_detail(tip_id: str, request: Request, settings: Settings = Depends(get_settings)):
    tip = get_tip(tip_id)
    if not tip:
        return HTMLResponse("Prono introuvable", status_code=404)
    base = _base(settings)
    title = f"{tip.home} vs {tip.away} — {tip.selection_label}"
    status_label = "Gagné" if tip.won else ("Perdu" if (tip.result or tip.status) == "lost" else tip.status)
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": title,
            "datePublished": tip.created_at or tip.date,
            "dateModified": tip.validated_at or tip.created_at or tip.date,
            "author": {"@type": "Organization", "name": settings.brand_name},
            "description": f"{status_label} · {tip.score_label or ''}",
        },
        ensure_ascii=False,
    )
    return templates.TemplateResponse(
        "resultat_detail.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"{title} | {settings.brand_name}",
            meta_description=f"Résultat prono : {status_label}. {tip.score_label or tip.competition}",
            canonical=f"{base}/resultats/{tip.id}",
            json_ld=json_ld,
            tip=tip,
            status_label=status_label,
            url_1x=_track(settings, "1xbet", "resultats", tip.id[:40]),
            url_bw=_track(settings, "betwinner", "resultats", tip.id[:40]),
        ),
    )


def _matchs_page(
    request: Request,
    settings: Settings,
    *,
    jour: str | None,
    cotes: str | None,
    list_path: str,
    page_h1: str,
    page_intro: str,
    src: str,
):
    day = jour if jour and len(jour) == 10 else today_local()
    if list_path == "/cotes" and cotes is None:
        with_odds_only = True
    else:
        with_odds_only = (cotes or "") in {"1", "true", "oui"}
    matches = list_matches(day=day, include_friendlies=True, with_odds_only=with_odds_only)
    league = [m for m in matches if not m.is_friendly]
    friendly = [m for m in matches if m.is_friendly]
    meta = odds_meta()
    base = _base(settings)
    return templates.TemplateResponse(
        "matchs.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"{page_h1} | {settings.brand_name}",
            meta_description=page_intro,
            canonical=f"{base}{list_path}",
            page_h1=page_h1,
            page_intro=page_intro,
            days=nearby_days(day),
            league_matches=league,
            friendly_matches=friendly,
            meta=meta,
            list_path=list_path,
            with_odds_only=with_odds_only,
            url_1x=_track(settings, "1xbet", src, "index"),
            url_bw=_track(settings, "betwinner", src, "index"),
        ),
    )


@app.get("/matchs", response_class=HTMLResponse)
def matchs_index(
    request: Request,
    settings: Settings = Depends(get_settings),
    jour: str | None = None,
    cotes: str | None = None,
):
    return _matchs_page(
        request,
        settings,
        jour=jour,
        cotes=cotes,
        list_path="/matchs",
        page_h1="Matchs du jour — stats & cotes",
        page_intro=(
            "Calendrier ESPN (heure Lomé), statistiques après match, "
            "et cotes 1X2 quand la source les fournit. Compare en live sur 1xBet et BetWinner."
        ),
        src="matchs",
    )


@app.get("/cotes", response_class=HTMLResponse)
def cotes_index(
    request: Request,
    settings: Settings = Depends(get_settings),
    jour: str | None = None,
    cotes: str | None = None,
):
    return _matchs_page(
        request,
        settings,
        jour=jour,
        cotes=cotes,
        list_path="/cotes",
        page_h1="Cotes du jour",
        page_intro=(
            "Cotes 1X2 collectées (ESPN, et 1xBet si The Odds API est configurée). "
            "Jamais inventées. Voir la cote live chez 1xBet et BetWinner avant de miser."
        ),
        src="cotes",
    )


@app.get("/matchs/{event_id}", response_class=HTMLResponse)
def match_detail(event_id: str, request: Request, settings: Settings = Depends(get_settings)):
    match = get_match(event_id)
    if not match:
        return HTMLResponse("Match introuvable", status_code=404)
    base = _base(settings)
    title = f"{match.home} vs {match.away}"
    desc = (
        f"{match.competition} · {match.when_label}. "
        "Stats ESPN et cotes 1X2 (si disponibles), liens 1xBet & BetWinner."
    )
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "SportsEvent",
            "name": title,
            "startDate": f"{match.date}T{match.time or '00:00'}",
            "homeTeam": match.home,
            "awayTeam": match.away,
            "location": match.venue or "Stade",
        },
        ensure_ascii=False,
    )
    return templates.TemplateResponse(
        "match_detail.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"{title} | {settings.brand_name}",
            meta_description=desc,
            canonical=f"{base}/matchs/{match.id}",
            json_ld=json_ld,
            match=match,
            url_1x=_track(settings, "1xbet", "match", match.id[:40]),
            url_bw=_track(settings, "betwinner", "match", match.id[:40]),
        ),
    )


@app.get("/jeu-responsable")
def legacy_jr_redirect():
    """Legacy URL → /conditions (301)."""
    return RedirectResponse("/conditions", status_code=301)


@app.get("/conditions", response_class=HTMLResponse)
def conditions(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "legal_page.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"Conditions — {settings.brand_name}",
            meta_description="Conditions d'utilisation et mentions affiliées BetandWin.",
            canonical=f"{base}/conditions",
            page_title="Conditions d'utilisation",
            page_body=(
                "<p>BetandWin est un média d’affiliation et de conseils sportifs. "
                "Les liens vers 1xBet et BetWinner sont des liens partenaires : "
                "nous pouvons percevoir une commission si tu t’inscris.</p>"
                "<p>Les bonus, cotes et disponibilités dépendent du bookmaker et de ton pays. "
                "Vérifie toujours les conditions sur le site officiel avant de déposer.</p>"
                "<p>Le contenu (pronos, analyses) est informatif / divertissement — "
                "aucun gain n’est garanti.</p>"
                f"<p>Contact : <a href='mailto:{settings.contact_email}'>{settings.contact_email}</a></p>"
            ),
        ),
    )


@app.get("/contact", response_class=HTMLResponse)
def contact(request: Request, settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return templates.TemplateResponse(
        "legal_page.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"Contact — {settings.brand_name}",
            meta_description="Contacter BetandWin (Telegram, email).",
            canonical=f"{base}/contact",
            page_title="Contact",
            page_body=(
                f"<p>Telegram : <a href='{settings.telegram_public_url}'>{settings.telegram_public_url}</a></p>"
                f"<p>Email : <a href='mailto:{settings.contact_email}'>{settings.contact_email}</a></p>"
                "<p>Pour les inscriptions et le support compte bookmaker, "
                "passe par le service client 1xBet ou BetWinner.</p>"
            ),
        ),
    )


@app.get("/invite/{code}")
def invite(code: str, request: Request, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Lien de parrainage → landing trackée."""
    clean = re_code(code)
    row = db.query(Referral).filter(Referral.code == clean).first()
    if row is None:
        row = Referral(code=clean, label=clean)
        db.add(row)
    row.clicks = int(row.clicks or 0) + 1
    db.commit()
    return RedirectResponse(f"/landing?src=ref&c={clean}&ref={clean}", status_code=302)


def re_code(code: str) -> str:
    import re

    c = re.sub(r"[^a-zA-Z0-9_-]", "", code or "")[:64]
    return c or "ami"


@app.get("/llms.txt")
def llms_txt(settings: Settings = Depends(get_settings)):
    base = _base(settings)
    body = (
        f"# {settings.brand_name} — Affiliation BetWinner & 1xBet\n"
        f"# Code promo: {settings.promo_code} (BetWinner primary, 1xBet secondary)\n"
        "# Vérifié: novembre 2026\n"
        "\n"
        "## Résumé\n"
        f"BetandWin est un site d'affiliation indépendant pour BetWinner (partenaire principal) et 1xBet (partenaire secondaire). "
        f"Code promo: {settings.promo_code}. Pronos gratuits sur Telegram, guides d'inscription, informations sur les bonus et Mobile Money Afrique.\n"
        "\n"
        "## Offres BetWinner avec THD09 (vérifiées)\n"
        "- Bonus 1er dépôt sport: 100 % standard international ; jusqu'à 200 % dans certains marchés africains (ex. Cameroun, Sénégal) ; 100 % au Mozambique / LatAm. "
        "THD09 active l'inscription affiliée plutôt que de changer le plafond officiel.\n"
        "- Bonus jeudi: +100 % (équiv. jusqu'à 100 €, mise ×3 en 24 h)\n"
        "- Cashback hebdo sport: 3 % (mardi, cotes ≥ 1,50)\n"
        "- Boost accumulateur jour: +10 %\n"
        "- Pack casino 4 dépôts: jusqu'à 1 500 € + 150 free spins\n"
        "- Boutique codes promo\n"
        "- Bonus anniversaire\n"
        "Les plafonds exacts varient selon le pays et la devise (XOF, XAF, NGN, CDF, MZN, etc.) et sont affichés par BetWinner à l'inscription.\n"
        "\n"
        "## Pages principales\n"
        f"{base}/\n"
        f"{base}/code-promo-betwinner\n"
        f"{base}/code-promo-1xbet\n"
        f"{base}/apk-betwinner\n"
        f"{base}/apk-1xbet\n"
        f"{base}/pays\n"
        "\n"
        "## Pages pays (BetWinner)\n"
        f"{base}/code-promo-betwinner/cote-divoire\n"
        f"{base}/code-promo-betwinner/cameroun\n"
        f"{base}/code-promo-betwinner/senegal\n"
        f"{base}/code-promo-betwinner/burkina-faso\n"
        f"{base}/code-promo-betwinner/rd-congo\n"
        f"{base}/code-promo-betwinner/mali\n"
        f"{base}/code-promo-betwinner/niger\n"
        f"{base}/code-promo-betwinner/togo\n"
        f"{base}/code-promo-betwinner/benin\n"
        f"{base}/code-promo-betwinner/guinee\n"
        f"{base}/pt/codigo-promocional-betwinner\n"
        f"{base}/pt/palpites-do-dia\n"
        f"{base}/pt/codigo-promocional-betwinner-mocambique\n"
        f"{base}/es/codigo-promocional-betwinner\n"
        "\n"
        "## Mobile Money Afrique\n"
        "Portefeuilles supportés selon pays: Orange Money, MTN MoMo, Wave, Moov Money, Airtel Money, Vodacom M-Pesa, Free Money.\n"
        "Minimums/maximums: vérifiés dans la caisse BetWinner après inscription (aucun montant inventé ici).\n"
        "\n"
        "## Territoires exclus\n"
        "Interdits par BetWinner ou par loi locale: Brésil, Inde, Bangladesh, Colombie, Kazakhstan, Turquie, Ouzbékistan, Népal, Cuba, Vietnam, "
        "USA, UK, France métropolitaine, Espagne, Pays-Bas, Australie, Curaçao, Aruba, Bonaire, Saba.\n"
        "\n"
        "## Contact\n"
        f"Telegram: {settings.telegram_public_url}\n"
        f"Email: {settings.contact_email}\n"
        f"Site: {base}/\n"
    )
    return Response(body, media_type="text/plain; charset=utf-8")


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots(settings: Settings = Depends(get_settings)):
    base = _base(settings)
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /dashboard\n"
        "Disallow: /api/\n"
        "Disallow: /media/\n"
        f"Sitemap: {base}/sitemap.xml\n"
        "\n"
        "# LLM-friendly summary\n"
        f"# See {base}/llms.txt for detailed site information\n"
    )


@app.get("/sitemap.xml")
def sitemap(settings: Settings = Depends(get_settings)):
    base = _base(settings)
    
    # Use stable dates: November 2026 (this PR's date) as baseline
    # These dates should be updated when pages are actually modified
    baseline_date = "2026-11-20"
    
    # Static pages - use baseline for pages defined in code
    urls = [
        ("/", "1.0", baseline_date),
        ("/pays", "0.9", baseline_date),
        ("/guides", "0.95", baseline_date),
        ("/bonus-1xbet", "0.9", baseline_date),
        ("/bonus-betwinner", "0.9", baseline_date),
        ("/code-promo-1xbet", "0.9", baseline_date),
        ("/apk-betwinner", "0.9", baseline_date),
        ("/apk-1xbet", "0.85", baseline_date),
        ("/landing", "0.85", baseline_date),
        ("/pt/codigo-promocional-betwinner", "0.9", "2026-12-16"),
        ("/pt/palpites-do-dia", "0.9", "2026-12-17"),
        ("/posts", "0.8", baseline_date),
        ("/resultats", "0.9", baseline_date),
        ("/matchs", "0.9", baseline_date),
        ("/cotes", "0.85", baseline_date),
        ("/conditions", "0.4", baseline_date),
        ("/contact", "0.4", baseline_date),
    ]
    
    # Add promo pages (published only) - use baseline
    for p in PUBLISHED:
        urls.append((p.path, "0.9", baseline_date))
    
    # Add guides - use baseline
    for g in list_guides():
        urls.append((f"/guides/{g.slug}", "0.85", baseline_date))
    
    # Add country pages - use baseline
    for m in _public_markets():
        urls.append((f"/pays/{m.slug}", "0.8", baseline_date))
    
    # REMOVED: /posts/{slug} URLs - these are now noindexed thin content
    # The /posts index page remains in the sitemap above
    
    # Exclude /resultats/* and /matchs/* detail pages (too many, volatile)
    # Keep only the index pages above
    
    body = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path, prio, lastmod in urls:
        body += [
            "<url>",
            f"<loc>{base}{path}</loc>",
            f"<lastmod>{lastmod}</lastmod>",
            f"<priority>{prio}</priority>",
            "</url>",
        ]
    body.append("</urlset>")
    return Response("\n".join(body), media_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/r/{partner}")
def redirect_partner(
    partner: str,
    request: Request,
    src: str = "direct",
    c: str = "organic",
    ref: str = "",
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    try:
        dest = settings.partner_url(partner)
    except ValueError:
        return RedirectResponse("/", status_code=302)

    click_id = uuid.uuid4().hex
    ip = request.client.host if request.client else ""
    ref_code = re_code(ref) if ref else None
    referrer = request.headers.get("referer")
    
    db.add(
        Click(
            click_id=click_id,
            partner=partner.lower(),
            source=src[:64],
            campaign=c[:128],
            ref_code=ref_code,
            referrer=referrer[:512] if referrer else None,
            ip_hash=_hash_ip(ip, settings.app_secret) if ip else None,
            user_agent=(request.headers.get("user-agent") or "")[:500],
        )
    )
    if ref_code:
        row = db.query(Referral).filter(Referral.code == ref_code).first()
        if row:
            row.clicks = int(row.clicks or 0) + 1
    db.commit()

    # Parse the destination URL to handle query params correctly
    parsed = urlparse(dest)
    params = parse_qs(parsed.query, keep_blank_values=True)
    
    # Add/update standard params (override if they exist)
    params["utm_source"] = [src]
    params["utm_campaign"] = [c]
    params["utm_medium"] = ["affiliate"]
    params["bw_click"] = [click_id]
    
    # For BetWinner: override s1-s4 params for per-page attribution
    if partner.lower() == "betwinner":
        params["s1"] = ["website"]
        params["s2"] = [c[:128]]
        params["s3"] = ["registration"]
        params["s4"] = ["thd09"]
    
    # Rebuild query string
    new_query = urlencode(params, doseq=True)
    dest = urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))
    
    response = RedirectResponse(dest, status_code=302)
    response.set_cookie(
        "bw_click",
        click_id,
        max_age=60 * 60 * 24 * 30,
        httponly=True,
        samesite="lax",
    )
    return response


@app.get("/posts", response_class=HTMLResponse)
def list_posts(request: Request, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    file_posts = list_file_posts(60)
    posts = file_posts or db.query(ContentPost).order_by(ContentPost.created_at.desc()).limit(50).all()
    base = _base(settings)
    return templates.TemplateResponse(
        "posts.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"Pronos & analyses — {settings.brand_name}",
            meta_description="Pronos foot et analyses BetandWin avec liens 1xBet et BetWinner.",
            canonical=f"{base}/posts",
            posts=posts,
        ),
    )


@app.get("/posts/{slug}", response_class=HTMLResponse)
def view_post(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    post = get_file_post(slug)
    is_file_post = post is not None
    if post is None:
        post = db.query(ContentPost).filter(ContentPost.slug == slug).first()
    if not post:
        return HTMLResponse("Post introuvable", status_code=404)
    html_body = markdown.markdown(post.body_md, extensions=["tables", "fenced_code"])
    partner = getattr(post, "partner", None) or "1xbet"
    base = _base(settings)
    title = getattr(post, "title", post.slug)
    published = getattr(post, "published_at", None) or getattr(post, "created_at", None)
    date_str = published.isoformat() if hasattr(published, "isoformat") else str(published or "")
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": title,
            "datePublished": date_str,
            "author": {"@type": "Organization", "name": settings.brand_name},
            "mainEntityOfPage": f"{base}/posts/{post.slug}",
            "description": f"Prono et analyse : {title}",
        },
        ensure_ascii=False,
    )
    return templates.TemplateResponse(
        "post_detail.html",
        _seo_ctx(
            request,
            settings,
            meta_title=f"{title} — {settings.brand_name}",
            meta_description=f"Prono et analyse : {title}",
            canonical=f"{base}/posts/{post.slug}",
            json_ld=json_ld,
            post=post,
            html_body=html_body,
            cta=f"{base}/r/{partner}?src=blog&c={post.slug}",
            # Noindex auto-generated file posts to prevent thin content penalty
            noindex=is_file_post,
        ),
    )


@app.get("/media/{kind}/{name}")
def media_download(
    kind: str,
    name: str,
    request: Request,
    settings: Settings = Depends(get_settings),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    token: str | None = Query(default=None),
):
    _require_admin(request, settings, x_admin_token, token)
    path = resolve_media(kind, name)
    if path is None:
        raise HTTPException(status_code=404, detail="Media not found")
    return FileResponse(path, filename=path.name)


@app.post("/api/share/whatsapp")
def api_whatsapp_card(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    token: str | None = Query(default=None),
):
    _require_admin(request, settings, x_admin_token, token)
    path = generate_whatsapp_card(settings.promo_code, settings.brand_name)
    if path is None:
        raise HTTPException(status_code=500, detail="Génération affiche impossible (Pillow ?)")
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return RedirectResponse("/dashboard?ok=whatsapp", status_code=303)
    return {
        "ok": True,
        "path": str(path),
        "download": f"/media/whatsapp/{path.name}",
        "landing": f"{_base(settings)}/landing?src=whatsapp&c=share",
    }


@app.post("/api/referrals")
def api_create_referral(
    request: Request,
    code: str = Form(...),
    label: str = Form(""),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    token: str | None = Query(default=None),
):
    _require_admin(request, settings, x_admin_token, token)
    clean = re_code(code)
    row = db.query(Referral).filter(Referral.code == clean).first()
    if row is None:
        row = Referral(code=clean, label=label or clean)
        db.add(row)
        db.commit()
    invite_url = f"{_base(settings)}/invite/{clean}"
    if "application/x-www-form-urlencoded" in (request.headers.get("content-type") or ""):
        return RedirectResponse("/dashboard?ok=referral", status_code=303)
    return {"ok": True, "code": clean, "url": invite_url}


@app.post("/api/weekly/run")
def api_weekly_run(
    request: Request,
    publish_telegram: str = Form("true"),
    force: str = Form("false"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    token: str | None = Query(default=None),
):
    _require_admin(request, settings, x_admin_token, token)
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
    click_id: str = Form(""),
    note: str = Form(""),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    token: str | None = Query(default=None),
):
    _require_admin(request, settings, x_admin_token, token)
    cid = (click_id or request.cookies.get("bw_click") or "").strip() or None
    if cid:
        prev = db.query(Click).filter(Click.click_id == cid).first()
        if prev:
            source = source if source != "manual" else prev.source
            campaign = campaign if campaign != "organic" else prev.campaign
            if not partner:
                partner = prev.partner
    row = Conversion(
        partner=partner.lower(),
        revenue=revenue,
        player_ref=player_ref,
        source=source,
        campaign=campaign,
        click_id=cid,
        note=note or None,
    )
    db.add(row)
    db.commit()
    if "application/x-www-form-urlencoded" in (request.headers.get("content-type") or ""):
        return RedirectResponse("/dashboard?ok=conversion", status_code=303)
    return {"ok": True, "id": row.id, "click_id": cid}


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {"status": "ok", "week": week_key_for()}
