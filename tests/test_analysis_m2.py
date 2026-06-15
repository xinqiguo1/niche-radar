"""M2 parse/analysis tests — no network."""
from niche_radar.analysis.complaints import theme_counts, themes_for
from niche_radar.analysis.demand_clusters import tokenize
from niche_radar.core.locale import LocaleRegistry
from niche_radar.sources.apple_reviews import scrape_app
from niche_radar.sources.reddit_demand import parse_feed


# --- demand tokenization: latin splits, cjk keeps short non-ascii runs ---

def test_tokenize_latin_drops_short_and_stopwords():
    de = LocaleRegistry().market("de").locale
    toks = tokenize("beste app für rezepte a", de)
    assert "rezepte" in toks
    assert "app" not in toks and "beste" not in toks   # stop words
    assert "a" not in toks                              # trivially short latin


def test_tokenize_cjk_keeps_short_runs():
    jp = LocaleRegistry().market("jp").locale
    toks = tokenize("配当 管理 アプリ", jp)
    assert "配当" in toks
    assert "アプリ" not in toks                          # stop word


# --- complaints theme matching (substring; CJK has no spaces) ---

def test_theme_counts_cjk_and_universal():
    jp = LocaleRegistry().market("jp")
    reviews = [
        {"app": "X", "body": "広告が多すぎる"},        # ja ads
        {"app": "X", "body": "アプリがすぐ落ちる"},     # ja crash
        {"app": "Y", "body": "too many ads and it will crash"},  # universal en
    ]
    counts, samples = theme_counts(reviews, themes_for(jp))
    assert counts["ads"] == 2          # ja 広告 + en "ads"
    assert counts["crash"] == 2        # ja 落ち + en "crash"
    assert "ads" in samples


def test_themes_for_merges_universal_with_locale():
    de = themes_for(LocaleRegistry().market("de"))
    assert "werbung" in de["ads"]      # locale
    assert "ads" in de["ads"]          # universal


# --- reddit Atom parsing ---

REDDIT_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>t3_aaa</id>
    <category term="AppIdeas"/>
    <title>Is there an app that tracks rent?</title>
    <content type="html">&lt;p&gt;I really &lt;b&gt;wish&lt;/b&gt; one existed&lt;/p&gt;</content>
    <link href="https://reddit.com/r/AppIdeas/aaa"/>
    <published>2026-06-01T00:00:00Z</published>
  </entry>
  <entry>
    <id>nocat</id>
    <title>community recommendation</title>
    <content type="html">spam</content>
  </entry>
</feed>"""


def test_parse_feed_keeps_posts_drops_categoryless():
    recs = parse_feed(REDDIT_ATOM, "search:test")
    assert len(recs) == 1               # the category-less entry is dropped
    r = recs[0]
    assert r["id"] == "t3_aaa"
    assert r["subreddit"] == "AppIdeas"
    assert "wish" in r["body"] and "<b>" not in r["body"]   # html stripped


def test_parse_feed_bad_xml():
    assert parse_feed("not xml", "x") == []


# --- apple_reviews serialized-server-data extraction ---

def _product_page(server_data: dict) -> str:
    import json
    return ('<html><script type="application/json" id="serialized-server-data">'
            + json.dumps(server_data) + "</script></html>")


def test_scrape_app_parses_reviews_and_histogram():
    page = _product_page({"data": [{"data": {"shelfMapping": {
        "allProductReviews": {"items": [
            {"review": {"rating": 1, "title": "bad", "contents": "crashes", "dateText": "Jun 1"}},
        ]},
        "productRatings": {"items": [
            {"ratingCounts": [800, 50, 30, 20, 100], "totalNumberOfRatings": 1000,
             "ratingAverage": 4.2},
        ]},
    }}}]})

    class Http:
        def get_text(self, url, params=None, timeout=30):
            return page

    rec = scrape_app(Http(), "jp", "123")
    assert rec["rating_avg"] == 4.2
    assert rec["histogram_5to1"] == [800, 50, 30, 20, 100]
    assert rec["low_star_share"] == 0.12      # (20 + 100) / 1000
    assert rec["reviews"][0]["body"] == "crashes"


def test_scrape_app_no_data_returns_none():
    class Http:
        def get_text(self, url, params=None, timeout=30):
            return "<html>no embedded json</html>"

    assert scrape_app(Http(), "jp", "123") is None
