"""Regression checks for the public PikaNews reader guide."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
GUIDE = FRONTEND / "verify-news-online.html"


def test_reader_guide_is_canonical_indexable_and_not_a_news_article():
    html = GUIDE.read_text(encoding="utf-8")
    assert '<meta name="robots" content="index,follow,max-image-preview:large">' in html
    assert '<link rel="canonical" href="https://gogocompany.in/pikanews/verify-news-online.html">' in html
    assert "<title>How to Verify News Online Before Sharing | PikaNews</title>" in html
    assert "<h1 class=\"page-title\">How to Verify News Online Before Sharing</h1>" in html
    assert '"@type": "WebPage"' in html
    assert '"@type": "NewsArticle"' not in html
    assert "PikaNews does not claim to have independently checked every statement" in html
    assert "https://www.pib.gov.in/FAQ_fact.aspx?lang=1&amp;reg=1" in html


def test_homepage_links_to_reader_guide():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert 'href="verify-news-online.html"' in html
    assert "Before You Share a Viral Claim" in html


def test_regular_sitemap_generator_includes_reader_guide():
    import sys
    sys.path.insert(0, str(ROOT))
    from scripts import generate_sitemap

    original = generate_sitemap.SITEMAP_PATH
    try:
        generate_sitemap.SITEMAP_PATH = str(FRONTEND / "sitemap.xml")
        generate_sitemap.generate_sitemap()
        root = ET.parse(FRONTEND / "sitemap.xml").getroot()
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [node.text for node in root.findall("sm:url/sm:loc", ns)]
        assert "https://gogocompany.in/pikanews/verify-news-online.html" in locs
    finally:
        generate_sitemap.SITEMAP_PATH = original
