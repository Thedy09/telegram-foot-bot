# SEO & Tracking Improvements - November 2026

## Summary

This update addresses SEO issues, adds comprehensive traffic tracking, improves the sitemap, and increases visibility of the Telegram channel across key pages.

## Changes Implemented

### 1. Thin Content SEO Fix

**Problem**: 105 auto-generated `/posts/{slug}` pages (~2.3 KB each) were creating thin content that could hurt Google indexing.

**Solution**: 
- Added `noindex, follow` meta tag to auto-generated posts from `content/weekly/`
- Removed `/posts/{slug}` URLs from sitemap (105 URLs removed)
- Kept the `/posts` index page indexable
- Posts remain accessible via direct links and internal navigation

**Files modified**:
- `app/main.py`: Added `noindex=is_file_post` flag to post detail view
- `app/templates/seo_base.html`: Conditional robots meta tag
- Sitemap generation: Removed posts loop

### 2. Traffic Measurement & Analytics

**New Features**:
- Page view tracking middleware (logs all non-static, non-API requests)
- Enhanced `/r/{partner}` redirect tracking with `src` and `c` parameters
- Protected `/stats` endpoint showing traffic analytics
- Persistent logging to stdout in JSON format (survives Render free-tier restarts)

**Database**:
- New `PageView` table with columns:
  - `path` - URL path visited
  - `src` - Traffic source (from query param)
  - `campaign` - Campaign identifier (from `c` query param)
  - `referrer` - HTTP Referer header
  - `country` - Country code (placeholder for future GeoIP)
  - `ip_hash` - Hashed IP for privacy
  - `user_agent` - Browser/device info
  - `created_at` - Timestamp

**Stats Endpoint**:
- URL: `/stats?token=YOUR_STATS_TOKEN`
- Protected by `STATS_TOKEN` env var (required)
- Shows:
  - Total page views and /r clicks (last 30 days)
  - Daily breakdowns
  - Top sources
  - Top pages

**Files modified**:
- `app/models/db.py`: Added `PageView` model
- `app/config.py`: Added `stats_token` field
- `app/main.py`: Added middleware and `/stats` endpoint
- `app/templates/stats.html`: New analytics dashboard template

### 3. Accurate Sitemap Lastmod Dates

**Problem**: All sitemap entries used the same hardcoded date (2026-11-13).

**Solution**:
- Dynamic dates based on file modification times
- Guide pages: use `content/guides/{slug}.md` mtime
- Promo pages: use `app/data/promo_pages.py` mtime
- Country pages: use `app/data/markets.py` mtime
- Static pages: use current date
- Fallback to current date if file not found

**Files modified**:
- `app/main.py`: `sitemap()` function with `get_file_lastmod()` helper

### 4. Telegram Channel Visibility

**Added prominent banners** to key pages linking to https://t.me/Betandwin91:
- Promo pages (`/code-promo-betwinner/*`)
- Country pages (`/pays/{slug}`)
- Guide pages (`/guides/{slug}`)

**Design**: Blue gradient banner with emoji, centered text, and CTA button.

**Files modified**:
- `app/templates/promo_page.html`
- `app/templates/seo_country.html`
- `app/templates/guide_detail.html`

Note: Home page already had Telegram link in hero section.

## Environment Variables

### New Required Variable

```bash
STATS_TOKEN=your_secure_random_token_here
```

Generate a secure token:
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

### Usage

Access stats dashboard:
```
https://betandwin.onrender.com/stats?token=YOUR_STATS_TOKEN
```

## Data Persistence

- **Database**: SQLite at `data/affiliate.db`
- **Render Free Tier**: Ephemeral disk, data lost on restart/redeploy
- **Mitigation**: All page views also logged to stdout as JSON:
  ```json
  PAGE_VIEW: {"event": "page_view", "timestamp": "2026-11-20T10:30:00", "path": "/", "src": "google", "campaign": "organic", "referrer": "https://google.com", "country": null}
  ```
- **Recovery**: Parse Render logs to reconstruct historical data if needed

## Testing

Run validation tests:
```bash
python3 test_improvements.py
```

Tests verify:
- Config changes
- Database model structure
- Template modifications
- Route additions

## Content Rules Compliance

All added French copy follows the specified rules:
- ✅ No 18+ warnings
- ✅ No World Cup 2026 mentions
- ✅ No "garanti" or winning promises
- ✅ Telegram channel: https://t.me/Betandwin91

## Sitemap Changes

**Before** (main branch): 174 URLs
- 15 core pages
- 13 promo pages
- 5 guides
- 36 country pages
- 105 /posts detail pages (thin content)

**After** (this PR): 69 URLs
- Same core, promo, guides, and country pages
- 105 /posts detail pages removed

**Removed**:
- 105 `/posts/{slug}` detail pages (auto-generated thin content)
- `/resultats/*` and `/matchs/*` detail pages were already excluded

**Kept** (69 URLs total):
- 15 core pages: home, countries list, guides list, bonus pages, APK pages, landing, posts index, resultats, matchs, cotes, conditions, contact
- 13 promo pages (`/code-promo-betwinner/*`)
- 5 guide pages (`/guides/{slug}`)
- 36 country pages (`/pays/{slug}`)

## Next Steps

1. Set `STATS_TOKEN` in Render dashboard (Environment > Secret Files)
2. Monitor `/stats` to verify tracking works
3. Check Render logs for `PAGE_VIEW:` JSON entries
4. Submit updated sitemap to Google Search Console
5. Monitor Google indexing improvements over 2-4 weeks

## Files Changed

```
app/config.py                      # Added stats_token
app/models/db.py                   # Added PageView model
app/main.py                        # Middleware, stats endpoint, sitemap fixes, noindex
app/templates/seo_base.html        # Conditional noindex meta tag
app/templates/stats.html           # New analytics dashboard
app/templates/promo_page.html      # Telegram banner
app/templates/seo_country.html     # Telegram banner
app/templates/guide_detail.html    # Telegram banner
test_improvements.py               # Validation tests (new)
IMPROVEMENTS_NOV2026.md            # This file (new)
```

## Rollback Plan

If issues arise:
1. Remove middleware: Comment out `@app.middleware("http")` decorator
2. Disable stats: Return 404 from `/stats` endpoint
3. Revert sitemap: Restore original dates and post URLs
4. Remove noindex: Pass `noindex=False` to all templates

No database migrations required - new table is created automatically on first run.
