"""Rend les pages avec le vrai gabarit (seo_base patché) vers ../preview/*.html pour relecture hors-ligne."""
import sys, json, re, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from jinja2 import Environment, FileSystemLoader, select_autoescape
from app.data import promo_pages as pp

tpl_dir = ROOT / "app" / "templates"
prev = ROOT / "preview"
import os, tempfile
tmp = pathlib.Path(tempfile.mkdtemp())
# base = seo_base.html du repo (avec les 3 blocs du patch) ; chemin du fichier déjà patché via SEO_BASE_PATCHED
(tmp / "seo_base.html").write_text(pathlib.Path(os.environ.get("SEO_BASE_PATCHED", "/workspace/audit/repo/app/templates/seo_base.html")).read_text())
env = Environment(loader=FileSystemLoader([str(tmp), str(tpl_dir)]), autoescape=select_autoescape(["html"]))
IMG = {"bonus-fr": (640, 640), "bonus-pt": (560, 749), "bonus-es": (560, 749)}
out = []
for p in pp.ALL_PAGES:
    w, h = IMG[p.image]
    others = [x for x in pp.PUBLISHED if x.key != p.key and (x.key in ("pillar", "pt", "es") or x.lang == p.lang)]
    ctx = dict(request=None, brand="BetandWin", meta_title=p.title, meta_description=p.description, canonical=p.url,
               json_ld=pp.json_ld(p), page_lang=p.lang, og_locale=p.ui["locale"], telegram=pp.TELEGRAM,
               promo_code="THD09", ga4_id="", meta_pixel_id="", tiktok_pixel_id="",
               p=p, site=pp.SITE, alternates=pp.alternates(), country_pages=[c for c in pp.COUNTRY_PAGES if c.status == "publish"],
               other_pages=others, telegram_url=pp.TELEGRAM, img_w=w, img_h=h)
    html = env.get_template("promo_page.html").render(**ctx)
    name = ("hold-" if p.status == "hold" else "") + p.path.strip("/").replace("/", "_") + ".html"
    (prev / name).write_text(html)
    out.append((p.path, p.status, name, len(html)))
for o in out: print(o)
# sitemap des pages publiées
urls = "".join(f"<url><loc>{p.url}</loc><lastmod>2026-10-31</lastmod><changefreq>weekly</changefreq><priority>0.9</priority></url>\n" for p in pp.PUBLISHED)
(ROOT / "sitemap-additions.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '</urlset>\n')
