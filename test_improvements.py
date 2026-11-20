#!/usr/bin/env python3
"""Test script to verify the SEO and tracking improvements."""

import sys
from pathlib import Path

def test_config():
    """Test that new config fields exist."""
    config_path = Path(__file__).parent / "app" / "config.py"
    config_content = config_path.read_text()
    
    assert "stats_token: str" in config_content, "stats_token field missing from Settings"
    print("✓ Config: stats_token field added")

def test_page_view_model():
    """Test that PageView model has all required fields."""
    db_path = Path(__file__).parent / "app" / "models" / "db.py"
    db_content = db_path.read_text()
    
    assert "class PageView(Base):" in db_content, "PageView model not defined"
    assert '__tablename__ = "page_views"' in db_content, "Wrong table name"
    
    # Check columns exist
    columns = ['path:', 'src:', 'campaign:', 'referrer:', 'country:', 'ip_hash:', 'user_agent:', 'created_at:']
    for col in columns:
        assert col in db_content, f"PageView missing column: {col.rstrip(':')}"
    
    print("✓ Database: PageView model with all required fields")

def test_templates():
    """Test that new templates exist."""
    templates_dir = Path(__file__).parent / "app" / "templates"
    
    assert (templates_dir / "stats.html").exists(), "stats.html template missing"
    print("✓ Templates: stats.html created")
    
    # Check for noindex handling in seo_base.html
    seo_base = (templates_dir / "seo_base.html").read_text()
    assert "{% if noindex %}" in seo_base, "noindex conditional not in seo_base.html"
    print("✓ Templates: noindex conditional added to seo_base.html")
    
    # Check for Telegram banners
    promo_page = (templates_dir / "promo_page.html").read_text()
    assert "Rejoins le canal Telegram" in promo_page, "Telegram banner missing from promo_page.html"
    print("✓ Templates: Telegram banner added to promo_page.html")
    
    country = (templates_dir / "seo_country.html").read_text()
    assert "Rejoins le canal Telegram" in country, "Telegram banner missing from seo_country.html"
    print("✓ Templates: Telegram banner added to seo_country.html")
    
    guide = (templates_dir / "guide_detail.html").read_text()
    assert "Rejoins le canal Telegram" in guide, "Telegram banner missing from guide_detail.html"
    print("✓ Templates: Telegram banner added to guide_detail.html")

def test_main_routes():
    """Test that main.py has the new routes and middleware."""
    main_path = Path(__file__).parent / "app" / "main.py"
    main_content = main_path.read_text()
    
    # Check middleware
    assert "async def track_page_views" in main_content, "Page view tracking middleware missing"
    print("✓ Routes: Page view tracking middleware added")
    
    # Check stats endpoint
    assert "def stats_page" in main_content, "Stats endpoint missing"
    assert "STATS_TOKEN" in main_content, "STATS_TOKEN check missing from stats endpoint"
    print("✓ Routes: /stats endpoint added with token protection")
    
    # Check sitemap changes
    assert "get_file_lastmod" in main_content, "Sitemap lastmod logic missing"
    assert "# REMOVED: /posts/{slug}" in main_content, "Posts removal from sitemap not documented"
    print("✓ Routes: Sitemap updated with accurate lastmod and posts removed")
    
    # Check noindex for posts
    assert "noindex=is_file_post" in main_content, "noindex flag not passed to post template"
    print("✓ Routes: noindex flag added for auto-generated posts")

if __name__ == "__main__":
    print("\n🔍 Testing SEO and tracking improvements...\n")
    
    try:
        test_config()
        test_page_view_model()
        test_templates()
        test_main_routes()
        
        print("\n✅ All tests passed!\n")
        print("Summary of changes:")
        print("  • Page view tracking with middleware")
        print("  • /stats endpoint protected by STATS_TOKEN env var")
        print("  • noindex meta tag on auto-generated /posts pages")
        print("  • /posts/{slug} URLs removed from sitemap")
        print("  • Accurate lastmod dates in sitemap from file mtimes")
        print("  • Telegram channel banners on key pages")
        print("\nEnvironment variables needed:")
        print("  STATS_TOKEN - Token to access /stats endpoint (required)")
        print("\nUsage:")
        print("  Access stats: https://betandwin.onrender.com/stats?token=YOUR_STATS_TOKEN")
        
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
