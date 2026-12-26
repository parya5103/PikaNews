"""Deterministic, dependency-free topic classification tests for PikaNews."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.classification_rules import classify_article


def test_specific_title_signal_overrides_publisher_section():
    assert classify_article(
        "NASA discovers a new exoplanet", "The space agency announced the finding.",
        source_name="Variety", source_category="hollywood",
    ) == "science"


def test_topic_is_not_inferred_from_unrelated_publisher_brand():
    assert classify_article(
        "Central bank holds interest rates steady", "Officials cited inflation risks.",
        source_name="TechCrunch", source_category="technology",
    ) == "business"


def test_world_politics_and_health_topics_are_supported():
    assert classify_article("UN Security Council calls emergency meeting", "") == "politics"
    assert classify_article("WHO issues new public health guidance", "") == "health"


def test_sports_and_gaming_are_distinguished():
    assert classify_article("Champions League final ends in dramatic draw", "") == "sports"
    assert classify_article("Nintendo announces a new Switch game", "") == "gaming"


def test_source_category_is_only_a_fallback_when_text_has_no_signal():
    assert classify_article("A major announcement is expected soon", "", source_category="technology") == "technology"


def test_unknown_story_defaults_to_world_not_entertainment_or_trending():
    assert classify_article("Officials confirm an update", "") == "world"


def test_title_signal_outweighs_weak_summary_noise():
    assert classify_article(
        "Scientists publish a new astronomy study on climate",
        "The article mentions a business conference and a film premiere.",
    ) == "science"

def test_global_sources_are_enabled_and_do_not_reuse_remote_images():
    from scripts.fetch_news import RSS_FEEDS

    world = RSS_FEEDS["world"][0]
    science = RSS_FEEDS["science"][0]
    assert world["name"] == "UN Geneva"
    assert world["enabled"] is True
    assert world["region"] == "global"
    assert world["image_policy"] == "none"
    assert science["name"] == "NASA News Releases"
    assert science["enabled"] is True
    assert science["image_policy"] == "none"
    noaa = RSS_FEEDS["science"][1]
    assert noaa["name"] == "NOAA Climate.gov"
    assert noaa["enabled"] is True
    assert noaa["region"] == "global"
    assert noaa["image_policy"] == "none"
    assert "attribution" in noaa["reuse_policy"]


def test_eurostat_world_feeds_are_enabled_and_region_tagged():
    from scripts.fetch_news import RSS_FEEDS

    eurostat = RSS_FEEDS["world"][1:]
    assert [source["name"] for source in eurostat] == [
        "Eurostat Press Releases",
        "Eurostat News",
    ]
    assert all(source["enabled"] for source in eurostat)
    assert all(source["region"] == "europe" for source in eurostat)
    assert all(source["image_policy"] == "none" for source in eurostat)
    assert all("CC BY 4.0" in source["reuse_policy"] for source in eurostat)


def test_primary_source_image_policy_is_preserved_during_normalization():
    from scripts import fetch_news

    fetch_news.seen_hashes.clear()
    article = fetch_news.normalize_article(
        {
            "title": "NASA scientists publish a new exoplanet study",
            "url": "https://www.nasa.gov/news-release/example-story/",
            "date": "Fri, 21 Nov 2026 10:00:00 GMT",
            "description": "Researchers describe a new exoplanet observation.",
            "image_url": "https://www.nasa.gov/example.jpg",
        },
        {
            "name": "NASA News Releases",
            "category": "science",
            "url": "https://www.nasa.gov/news-release/feed/",
            "region": "global",
            "image_policy": "none",
        },
    )
    assert article is not None
    assert article["category"] == "science"
    assert article["region"] == "global"
    assert article["image_url"] is None
    assert article["image_policy"] == "none"


def test_category_pages_receive_eligible_stories_beyond_static_article_cap(tmp_path, monkeypatch):
    import json
    from scripts import generate_article_pages as generator

    data_dir = tmp_path / "data"
    news_dir = tmp_path / "frontend" / "news"
    data_dir.mkdir()
    articles = [
        {
            "id": "recent-tech-story",
            "title": "Recent technology story with enough title length",
            "summary": "A sufficiently detailed summary. " + ("Details " * 30),
            "category": "technology",
            "published_at": "2026-11-21T10:00:00+00:00",
            "thin": False,
        },
        {
            "id": "older-world-story",
            "title": "Older world affairs story with enough title length",
            "summary": "A sufficiently detailed international summary. " + ("Details " * 30),
            "category": "world",
            "published_at": "2026-11-18T10:00:00+00:00",
            "thin": False,
        },
    ]
    (data_dir / "all_articles.json").write_text(json.dumps(articles), encoding="utf-8")
    monkeypatch.setattr(generator, "NEWS_JSON_DIR", str(data_dir))
    monkeypatch.setattr(generator, "NEWS_DIR", str(news_dir))
    monkeypatch.setattr(generator, "REMOVED_ARTICLES_FILE", str(tmp_path / "removed_articles.json"))
    monkeypatch.setattr(generator, "MAX_ARTICLES", 1)
    monkeypatch.setattr(generator, "build_page", lambda *args, **kwargs: "<html></html>")
    monkeypatch.setattr(generator, "update_root_listing_robots", lambda items: None)
    captured = {}
    monkeypatch.setattr(
        generator,
        "write_category_pages",
        lambda items, slugs: captured.setdefault("articles", list(items)) and 0,
    )

    assert generator.generate_article_pages() == 2
    assert [article["category"] for article in captured["articles"]] == ["technology", "world"]


def test_world_and_science_category_pages_are_registered_with_robots_metadata():
    from pathlib import Path
    from scripts.generate_article_pages import CATEGORY_PAGE_FILTERS

    root = Path(__file__).resolve().parents[1] / "frontend"
    assert CATEGORY_PAGE_FILTERS["world"] == {"world", "politics", "health", "climate"}
    assert CATEGORY_PAGE_FILTERS["science"] == {"science", "climate"}
    for category in ("world", "science"):
        page = (root / f"{category}.html").read_text(encoding="utf-8")
        assert f'id="{category}-news"' in page
        assert '<meta name="robots"' in page


def test_gaming_feed_metadata_does_not_override_entertainment_story_signals():
    assert classify_article(
        "George R.R. Martin's 7 Best Non-Game of Thrones Books, Ranked",
        "From antebellum Mississippi vampires to cat-loving space traders.",
        source_category="gaming",
    ) == "entertainment"
    assert classify_article(
        "Gary Larson's 10 Greatest Far Side Comics, Ranked",
        "A retrospective on the classic comic strip.",
        source_category="gaming",
    ) == "entertainment"
    assert classify_article(
        "Goodbye Rings of Power, Prime Video's Legendary Fantasy Series Is Even Better",
        "A television series review.",
        source_category="gaming",
    ) == "entertainment"


def test_ambiguous_gaming_feed_headlines_do_not_become_gaming_without_game_evidence():
    assert classify_article(
        "5 Years Later, Yellowjackets Officially Solves One of Its Last Huge Mysteries",
        "The location where the Yellowjackets crash-landed has been a hot topic for years.",
        source_category="gaming",
    ) != "gaming"
    assert classify_article(
        "The game of the year is finally here",
        "Welcome to Installer, a weekly guide to technology and culture.",
        source_category="gaming",
    ) != "gaming"


def test_entertainment_story_is_not_classified_as_technology_from_feed_metadata():
    assert classify_article(
        "Lili Reinhart Circling Amazon MGM Studios and Mattel's Polly Pocket",
        "The actor is in talks to star in the upcoming film adaptation.",
        source_category="technology",
    ) == "entertainment"


def test_explicit_game_coverage_still_qualifies_for_gaming():
    assert classify_article(
        "Nintendo's Long History with GTA Seems to Have Met Its End",
        "Rockstar has brought L.A. Noire and Red Dead Redemption to Nintendo platforms.",
        source_category="gaming",
    ) == "gaming"


def test_existing_articles_are_reclassified_once_using_the_updated_topic_rules(tmp_path, monkeypatch):
    import json
    from scripts import fetch_news

    article = {
        "id": "polygon-book-story",
        "title": "George R.R. Martin's 7 Best Non-Game of Thrones Books, Ranked",
        "summary": "From antebellum Mississippi vampires to cat-loving space traders.",
        "category": "gaming",
        "source": "Polygon",
        "url": "https://www.polygon.com/books/example-story",
        "published_at": "2026-11-21T10:00:00+00:00",
    }
    (tmp_path / "all_articles.json").write_text(json.dumps([article]), encoding="utf-8")
    monkeypatch.setattr(fetch_news, "NEWS_JSON_DIR", str(tmp_path))
    monkeypatch.setattr(fetch_news, "RSS_FEEDS", {
        "gaming": [{"name": "Polygon", "category": "gaming", "url": "https://www.polygon.com/rss"}]
    })
    fetch_news.seen_hashes.clear()
    fetch_news.master_feed_needs_repair = False

    loaded = fetch_news.load_existing_articles()

    assert loaded[0]["category"] == "entertainment"
    assert loaded[0]["classification_version"] == 4
    assert fetch_news.master_feed_needs_repair is True


def test_trending_feed_label_is_not_used_as_an_article_topic():
    assert classify_article(
        "An unclassified headline with no topic evidence",
        "",
        source_category="trending",
    ) == "world"


def test_one_time_reclassification_preserves_manual_category_corrections(tmp_path, monkeypatch):
    import json
    from scripts import fetch_news

    article = {
        "id": "manually-corrected-story",
        "title": "A sufficiently descriptive headline about a technology story",
        "summary": "A detailed summary about software and cybersecurity. " * 5,
        "category": "sports",
        "source": "Polygon",
        "url": "https://www.polygon.com/example-story",
        "published_at": "2026-11-21T10:00:00+00:00",
    }
    (tmp_path / "all_articles.json").write_text(json.dumps([article]), encoding="utf-8")
    monkeypatch.setattr(fetch_news, "NEWS_JSON_DIR", str(tmp_path))
    monkeypatch.setattr(fetch_news, "RSS_FEEDS", {
        "gaming": [{"name": "Polygon", "category": "gaming", "url": "https://www.polygon.com/rss"}]
    })
    fetch_news.seen_hashes.clear()

    loaded = fetch_news.load_existing_articles()

    assert loaded[0]["category"] == "sports"
    assert loaded[0]["classification_version"] == 3


def test_generic_who_word_does_not_misclassify_stories_as_health():
    assert classify_article(
        "Who am I? Plus today's other quizzes",
        "Test your ball knowledge against today's Who Am I?, Five in Five and Brainteaser.",
        source_name="BBC Sport",
        source_category="sports",
    ) == "sports"
    assert classify_article(
        "‘SNL’: Watch Charli XCX Perform ‘Camera,’ Medley from ‘Wuthering Heights’",
        "The British singer-songwriter, who released two albums in 2026, makes her fourth SNL musical guest appearance.",
        source_name="Rolling Stone",
        source_category="entertainment",
    ) == "entertainment"


def test_ball_knowledge_is_sports_topic_evidence():
    assert classify_article(
        "Who am I? Plus today's other quizzes",
        "Test your ball knowledge against today's Who Am I?, Five in Five and Brainteaser.",
        source_category="entertainment",
    ) == "sports"


def test_legacy_health_false_positives_are_reclassified_from_configured_feed_topics(tmp_path, monkeypatch):
    import json
    from scripts import fetch_news

    articles = [
        {
            "id": "bbc-football-quiz",
            "title": "Who am I? Plus today's other quizzes",
            "summary": "Test your ball knowledge against today's Who Am I?, Five in Five and Brainteaser.",
            "category": "health",
            "source": "BBC Sport",
            "url": "https://www.bbc.co.uk/sport/football/articles/example",
            "published_at": "2026-12-26T06:27:25+00:00",
            "classification_version": 3,
        },
        {
            "id": "rolling-stone-music-performance",
            "title": "‘SNL’: Watch Charli XCX Perform ‘Camera,’ Medley from ‘Wuthering Heights’",
            "summary": "The British singer-songwriter, who released two albums in 2026, makes her fourth SNL musical guest appearance.",
            "category": "health",
            "source": "Rolling Stone",
            "url": "https://www.rollingstone.com/music/music-news/example",
            "published_at": "2026-12-20T08:17:17+00:00",
            "classification_version": 3,
        },
    ]
    (tmp_path / "all_articles.json").write_text(json.dumps(articles), encoding="utf-8")
    monkeypatch.setattr(fetch_news, "NEWS_JSON_DIR", str(tmp_path))
    fetch_news.seen_hashes.clear()
    fetch_news.master_feed_needs_repair = False

    loaded = fetch_news.load_existing_articles()
    by_id = {article["id"]: article for article in loaded}

    assert by_id["bbc-football-quiz"]["category"] == "sports"
    assert by_id["rolling-stone-music-performance"]["category"] == "entertainment"
    assert all(article["classification_version"] == 4 for article in loaded)
    assert fetch_news.master_feed_needs_repair is True


def test_bitcoin_quantum_headlines_are_business_not_science():
    assert classify_article(
        "Bitcoin's four-year cycle faces a major test in 2027 as rate hikes, quantum concerns challenge institutional demand",
        "Bitcoin investors weigh possible rate hikes and quantum computing concerns.",
        source_name="CNBC",
        source_category="business",
    ) == "business"
    assert classify_article(
        "Bitcoin rallies after Anthropic research appears to temper quantum jitters",
        "Findings appeared to ease investor fears about the Bitcoin network.",
        source_name="CNBC",
        source_category="business",
    ) == "business"


def test_forza_horizon_gameplay_story_is_gaming_not_science():
    assert classify_article(
        "Where to find the Sotoyama Ski Resort in Forza Horizon 6",
        "Find the location in Forza Horizon 6 to earn credit in your Discovery journal.",
        source_name="Polygon",
        source_category="gaming",
    ) == "gaming"


def test_legacy_science_feed_repairs_clear_bitcoin_and_forza_misclassifications(tmp_path, monkeypatch):
    import json
    from scripts import fetch_news

    articles = [
        {
            "id": "legacy-bitcoin-science",
            "title": "Bitcoin's four-year cycle faces a major test as quantum concerns challenge institutional demand",
            "summary": "Bitcoin investors weigh rate hikes and quantum computing concerns.",
            "category": "science",
            "source": "CNBC",
            "url": "https://www.cnbc.com/example-bitcoin-story",
            "published_at": "2026-12-25T10:00:00+00:00",
            "classification_version": 2,
        },
        {
            "id": "legacy-forza-science",
            "title": "Where to find the Sotoyama Ski Resort in Forza Horizon 6",
            "summary": "Find the location in Forza Horizon 6 to earn credit in your Discovery journal.",
            "category": "science",
            "source": "Polygon",
            "url": "https://www.polygon.com/example-forza-story",
            "published_at": "2026-12-25T11:00:00+00:00",
            "classification_version": 2,
        },
        {
            "id": "manual-science-correction",
            "title": "Forza Horizon 6: a manual science category correction",
            "summary": "This is a manually assigned science label.",
            "category": "science",
            "source": "Polygon",
            "url": "https://www.polygon.com/example-manual-correction",
            "published_at": "2026-12-25T12:00:00+00:00",
            "classification_version": 2,
            "category_override": True,
        },
    ]
    (tmp_path / "all_articles.json").write_text(json.dumps(articles), encoding="utf-8")
    monkeypatch.setattr(fetch_news, "NEWS_JSON_DIR", str(tmp_path))
    fetch_news.seen_hashes.clear()
    fetch_news.master_feed_needs_repair = False

    loaded = fetch_news.load_existing_articles()
    by_id = {article["id"]: article for article in loaded}

    assert by_id["legacy-bitcoin-science"]["category"] == "business"
    assert by_id["legacy-forza-science"]["category"] == "gaming"
    assert by_id["manual-science-correction"]["category"] == "science"
    assert all(article["classification_version"] == 4 for article in loaded)
    assert fetch_news.master_feed_needs_repair is True
