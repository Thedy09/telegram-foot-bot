from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from pathlib import Path

import markdown
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from app.config import Settings, get_settings
from app.models.db import Click, ContentPost, Conversion, SessionLocal, WeeklyRun, get_db, init_db
from app.services.content_generator import week_key_for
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


@app.get("/", response_class=HTMLResponse)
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


@app.get("/landing", response_class=HTMLResponse)
def landing(request: Request, settings: Settings = Depends(get_settings)):
    return templates.TemplateResponse(
        "landing.html",
        {
            "request": request,
            "brand": settings.brand_name,
            "url_1x": f"{settings.app_base_url}/r/1xbet?src=landing&c=hero",
            "url_bw": f"{settings.app_base_url}/r/betwinner?src=landing&c=hero",
        },
    )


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
    posts = db.query(ContentPost).order_by(ContentPost.created_at.desc()).limit(50).all()
    return templates.TemplateResponse(
        "posts.html",
        {"request": request, "posts": posts, "brand": settings.brand_name},
    )


@app.get("/posts/{slug}", response_class=HTMLResponse)
def view_post(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    post = db.query(ContentPost).filter(ContentPost.slug == slug).first()
    if not post:
        return HTMLResponse("Post introuvable", status_code=404)
    html_body = markdown.markdown(post.body_md, extensions=["tables", "fenced_code"])
    return templates.TemplateResponse(
        "post_detail.html",
        {
            "request": request,
            "post": post,
            "html_body": html_body,
            "brand": settings.brand_name,
            "cta": f"{settings.app_base_url}/r/{post.partner}?src=blog&c={post.slug}",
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
        return RedirectResponse("/?ok=weekly", status_code=303)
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
        return RedirectResponse("/?ok=conversion", status_code=303)
    return {"ok": True, "id": row.id}


@app.get("/health")
def health():
    return {"status": "ok", "week": week_key_for()}
