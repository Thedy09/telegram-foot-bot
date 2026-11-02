"""
À COLLER dans app/main.py (repo Thedy09/telegram-foot-bot) — NE PAS pousser avant validation de Théodore.

1) en haut de main.py :
       from app.data.promo_pages import (ALL_PAGES, COUNTRY_PAGES, PUBLISHED, SITE as PROMO_SITE, TELEGRAM,
                                         alternates, get_page, json_ld)
2) coller le bloc ci-dessous APRÈS la route /bonus-betwinner (avant /landing) ;
3) dans sitemap() : ajouter, après la liste `urls = [...]` :
       for _p in PUBLISHED:
           urls.append((_p.path, "0.9", "weekly"))
4) copier app/templates/promo_page.html, app/templates/static/promo.css, app/templates/static/img/*,
   appliquer seo_base.html.patch (3 blocs Jinja vides : og_image, head_extra, footer) ;
5) lien interne : dans home (seo_home.html) et /bonus-betwinner, ajouter un lien vers /code-promo-betwinner.
"""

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
    if not p:  # inconnu ou page « hold »
        return HTMLResponse("Page introuvable", status_code=404)
    return _render_promo(request, settings, p)


@app.get("/pt/codigo-promocional-betwinner-mocambique", response_class=HTMLResponse)
def promo_pt(request: Request, settings: Settings = Depends(get_settings)):
    return _render_promo(request, settings, get_page("/pt/codigo-promocional-betwinner-mocambique"))


@app.get("/es/codigo-promocional-betwinner", response_class=HTMLResponse)
def promo_es(request: Request, settings: Settings = Depends(get_settings)):
    return _render_promo(request, settings, get_page("/es/codigo-promocional-betwinner"))


# --- IndexNow (optionnel) : sert la clé à la racine pour que Bing/Yandex valident le ping ---
INDEXNOW_KEY = "ac08177dff1512435bd78b2e9b4caa73"


@app.get(f"/{INDEXNOW_KEY}.txt", response_class=PlainTextResponse)
def indexnow_key():
    return INDEXNOW_KEY
