# betandwin.onrender.com — audit & plan (2026-10-31)

Repo: **Thedy09/telegram-foot-bot** (private, branch `main`) — FastAPI + Jinja2 (uvicorn), Render free plan (Frankfurt), SQLite, APScheduler.
Key files: `app/main.py` (routes, sitemap, `/r/{partner}` redirect), `app/data/markets.py`, `app/templates/seo_base.html`, `seo_country.html`, `app/config.py`, `render.yaml`.

## Audit (live, 31 Oct 2026)
| Check | Result |
|---|---|
| Status / speed | `/` 200, ~0.8 s warm, 10.8 KB gzip, Cloudflare in front. Render **free tier sleeps after ~15 min idle** → cold start (tens of seconds) is a real risk for Googlebot. |
| Pages | 306 URLs in sitemap: 13 core, 5 guides, ~44 `/pays/*`, ~50 `/posts/*`, ~100 `/resultats/*`, ~40 `/matchs/*`. |
| Titles/meta | Present, unique per template, canonical OK, `robots index,follow`, Google site-verification meta present (Search Console property exists). |
| Missing | **No og:image / twitter:image**, no hreflang, no BreadcrumbList; only WebSite/FAQPage JSON-LD; home has no `<h2>` about the BetWinner code (THD09 only in a tagline). |
| robots.txt / sitemap | OK, but every `<lastmod>` = today and `changefreq` hourly/daily for static pages (fake freshness; Google ignores/distrusts). |
| Indexing | `site:betandwin.onrender.com` returned **no results** in my search tool (not conclusive, but consistent with "not indexed yet"). Needs GSC check by Théodore. |
| THD09 | Present on home, `/bonus-betwinner`, every `/pays/*`. Never with the bonus facts (200 % / 100 % jeudi / 50 % lundi). No bonus image anywhere. |
| Tracking | CTAs go to `/r/betwinner?src=seo-country&c=<slug>` → 302 to `https://bwredir.com/1HZS?p=%2Fmobile%2F&utm_*` — **different tracker id (1HZS, not 1HZQ), lands on /mobile/, and carries no s1/s2/s3/s4**. Per-page attribution in BetWinner's dashboard is therefore impossible. (Source: env `AFFILIATE_BETWINNER_URL` on Render; the code default is the 1HZQ registration link.) |
| Content quality | `/pays/<slug>` pages are one Jinja template with the country name swapped (same 4 FAQ answers, same steps) → thin/duplicate; ~44 pages. |
| Compliance flags | Site has `/pays` pages for **Brésil, Inde, Colombie, Kazakhstan, Turquie, Ouzbékistan** etc., which our own 2026-10-20 country research marks as banned/blacklisted (Brazil MP 1.394/2026 bans betting *and* advertising). Togo/Bénin/Guinée have no evidence BetWinner serves players. |
| Languages | FR + EN country pages only; no PT/ES. |

## What I'd change (priority order)
1. **Fix tracking (biggest win, 5 min)** — set Render env `AFFILIATE_BETWINNER_URL` to the 1HZQ registration link, and add a per-page link builder so each page sends `s1=website&s2=<page-slug>&s3=registration&s4=thd09`. The new pages already use direct tracked links (`rel="sponsored nofollow"`). For old pages: in `main.py:_track()` for partner `betwinner`, build the bwredir URL with `s2=<campaign>` instead of the generic `/r/` hop (or keep `/r/` for click logging and append s1–s4 in `redirect_partner`).
2. **Add the 9 new pages** in this folder (pillar `/code-promo-betwinner`, 6 FR country pages, PT Mozambique, ES LatAm) + sitemap entries + internal links from home, nav, `/bonus-betwinner`.
3. **Remove or `noindex` the pages for banned/blacklisted markets** (Brésil, Inde, Colombie, Kazakhstan, Turquie, Ouzbékistan; consider Pakistan/Bangladesh/Philippines) and drop them from sitemap + home chips. Hold Togo/Bénin/Guinée until BetWinner's availability is confirmed.
4. **Stop the cannibalisation**: `/pays/<slug>` (1xBet+BetWinner) and `/code-promo-betwinner/<slug>` target similar intent. Link old → new, and add `rel=canonical`/`noindex` on old country pages that overlap, or rewrite them with unique text.
5. **Sitemap hygiene**: real `lastmod` (post/file date), remove `changefreq`, exclude `/matchs/*` and `/resultats/*` detail pages from the sitemap (thin, volatile) or noindex them.
6. **Rendering/speed**: keep-alive ping on `/health` (UptimeRobot/cron-job.org free) so Render doesn't sleep; `Cache-Control: public, max-age=3600` on HTML, long cache on `/static` (currently none); self-host fonts or `font-display: swap` is already set.
7. **Open Graph/Twitter image** in `seo_base.html` (done for new pages via `og_image` block).
8. **Search Console** (needs Théodore's Google account, property already verified by the meta tag): submit `sitemap.xml`, URL-Inspect → Request indexing for the 9 new URLs + home. **IndexNow** (Bing/Yandex) script is ready (`tools/indexnow_ping.py`) but needs the key file served first (route in `promo_routes_snippet.py`).
9. **Domain**: `*.onrender.com` is a weak SEO host; a free alternative doesn't exist for a real domain — decide later (no purchase done).

## Files in this folder (nothing pushed)
- `app/data/promo_pages.py` — all page content + tracked-link builder, hreflang cluster, JSON-LD (FAQPage + BreadcrumbList + WebPage).
- `app/templates/promo_page.html`, `app/templates/static/promo.css`, `app/templates/static/img/*` (webp+jpg, OG 1200×630).
- `app/templates/seo_base.html.patch` — adds 3 empty Jinja blocks (`og_image`, `head_extra`, `footer`); old pages unchanged.
- `app/promo_routes_snippet.py` — routes + sitemap + IndexNow key route, with paste instructions.
- `sitemap-additions.xml`, `tools/indexnow_ping.py`, `tools/build_preview.py`, `preview/*.html` (rendered pages for review; `hold-*` = not for publishing).

## Page decisions
- **Published set (9):** pillar FR; Côte d'Ivoire, Cameroun, Sénégal*, Burkina Faso, RD Congo*, Mali (FR); Mozambique (PT-MZ); LatAm (ES-419). `*` = medium risk (licence/allow-list not confirmed — page says so factually).
- **Brazil PT page NOT built**: Brazil bans fixed-odds betting *and its advertising*, incl. foreign operators (MP 1.394/2026, in force); our research excludes it. Replaced with a Portuguese page for **Mozambique** (IGJ-listed, `.co.mz`, PT guidebook page). The page states it is not for Brazil.
- **ES page**: LatAm general; explicitly excludes Spain (T&C-forbidden), Colombia, Uruguay (regulator blacklists) and Brazil.
- **Togo / Bénin / Guinée**: drafted but `status="hold"` (not routed, not in sitemap) — no official domain/guidebook page/licence found; Togo is also an LONATO monopoly. Flip `status` to `"publish"` to enable.
- Copy rules respected: scan found no 18+/responsible-gambling/age wording, no guaranteed-win claims. Amounts only from the official creatives; guidebook T&C (5× combo, 3 selections ≥1.40, 30 days, opt-in) quoted as "per BetWinner guide".
- Caveats: nav in `seo_base.html` is French on PT/ES pages; `betwinner.com` is geo-blocked from the box so the 200 % terms couldn't be read on BetWinner's own pages (only the creatives and the guidebook).
