"""Static site generator for TechPulse Wire Premium (HTML, GEO llms.txt, JSON-LD, RSS 2.0, Sitemap, JSON API)."""

from __future__ import annotations

import datetime as dt
import html
import json
import shutil
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
SITE_DIR = ROOT / "site"
DIST_DIR = ROOT / "dist"


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def format_date(iso_str: str) -> str:
    try:
        parsed = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return parsed.strftime("%b %d, %Y")
    except ValueError:
        return iso_str[:10]


def resolve_img(img_url: str, fallback: str, is_post_page: bool) -> str:
    chosen = img_url or fallback
    if chosen.startswith("http"):
        return chosen
    return f"../{chosen}" if is_post_page else chosen


def build_rss(site: dict[str, Any], articles: list[dict[str, Any]]) -> str:
    base_url = site["base_url"].rstrip("/")
    items = []
    for a in articles[:30]:
        link = f"{base_url}/posts/{a['slug']}.html"
        items.append(
            f"""    <item>
      <title>{html.escape(a['title'])}</title>
      <link>{html.escape(link)}</link>
      <guid>{html.escape(link)}</guid>
      <pubDate>{html.escape(a['published_at'])}</pubDate>
      <description>{html.escape(a['summary'])}</description>
      <category>{html.escape(a['category'])}</category>
    </item>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{html.escape(site['name'])}</title>
    <link>{html.escape(base_url)}</link>
    <description>{html.escape(site['description'])}</description>
{chr(10).join(items)}
  </channel>
</rss>
"""


def build_sitemap(site: dict[str, Any], articles: list[dict[str, Any]]) -> str:
    base_url = site["base_url"].rstrip("/")
    urls = [
        f"  <url><loc>{html.escape(base_url)}/</loc></url>",
        f"  <url><loc>{html.escape(base_url)}/about.html</loc></url>",
        f"  <url><loc>{html.escape(base_url)}/privacy.html</loc></url>",
        f"  <url><loc>{html.escape(base_url)}/contact.html</loc></url>",
        f"  <url><loc>{html.escape(base_url)}/disclaimer.html</loc></url>",
        f"  <url><loc>{html.escape(base_url)}/llms.txt</loc></url>",
    ]
    for a in articles:
        urls.append(f"  <url><loc>{html.escape(base_url)}/posts/{html.escape(a['slug'])}.html</loc></url>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )



def build_robots_txt(site: dict[str, Any]) -> str:
    base_url = site["base_url"].rstrip("/")
    return (
        "User-agent: *\n"
        "Allow: /\n\n"
        "User-agent: Googlebot\n"
        "Allow: /\n\n"
        "User-agent: Bingbot\n"
        "Allow: /\n\n"
        "User-agent: OAI-SearchBot\n"
        "Allow: /\n\n"
        "User-agent: GPTBot\n"
        "Allow: /\n\n"
        "User-agent: PerplexityBot\n"
        "Allow: /\n\n"
        "User-agent: ClaudeBot\n"
        "Allow: /\n\n"
        f"Sitemap: {base_url}/sitemap.xml\n"
    )


def build_llms_txt(site: dict[str, Any], categories: list[dict[str, Any]], articles: list[dict[str, Any]]) -> str:
    base_url = site["base_url"].rstrip("/")
    lines = [
        f"# {site['name']}",
        "",
        f"> {site['description']}",
        "",
        "## Editorial Standards & Feeds",
        f"- [Home]({base_url}/): Featured AI briefing and searchable archive.",
        f"- [About & Editorial Standards]({base_url}/about.html): Two-source fact-checking methodology and coverage scope.",
        f"- [RSS Feed]({base_url}/rss.xml): Latest briefings in RSS 2.0 format.",
        f"- [Sitemap]({base_url}/sitemap.xml): XML sitemap of all published pages.",
        f"- [Latest JSON API]({base_url}/api/v1/latest.json): Structured JSON feed of recent briefings.",
        "",
        "## Coverage Pillars",
    ]
    for c in categories:
        lines.append(f"- **{c['name']}** (`{c['slug']}`)")
    lines.extend(["", "## Latest Verified Briefings"])
    for a in articles[:50]:
        url = f"{base_url}/posts/{a['slug']}.html"
        lines.append(
            f"- [{a['title']}]({url}) ({a['display_date']} · {a['category_name']}): {a['summary']} [Primary Source: {a['source_name']}]({a['source_url']})"
        )
    lines.append("")
    return "\n".join(lines)


def build_website_json_ld(site: dict[str, Any]) -> str:
    base_url = site["base_url"].rstrip("/")
    payload = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": site["name"],
        "url": f"{base_url}/",
        "description": site["description"],
        "publisher": {
            "@type": "Organization",
            "name": site["name"],
            "url": f"{base_url}/",
        },
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def build_about_json_ld(site: dict[str, Any]) -> str:
    base_url = site["base_url"].rstrip("/")
    payload = {
        "@context": "https://schema.org",
        "@type": "AboutPage",
        "name": f"About & Editorial Standards — {site['name']}",
        "url": f"{base_url}/about.html",
        "mainEntity": {
            "@type": "Organization",
            "name": site["name"],
            "url": f"{base_url}/",
            "description": site["description"],
        },
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def build_article_json_ld(site: dict[str, Any], article: dict[str, Any]) -> str:
    base_url = site["base_url"].rstrip("/")
    payload = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": article["title"],
        "description": article["summary"],
        "datePublished": article["published_at"],
        "dateModified": article["published_at"],
        "author": {
            "@type": "Organization",
            "name": f"{site['name']} Editorial Desk",
            "url": f"{base_url}/about.html",
        },
        "publisher": {
            "@type": "Organization",
            "name": site["name"],
            "url": f"{base_url}/",
        },
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": article["canonical_url"],
        },
        "articleSection": article["category_name"],
        "keywords": ", ".join(article.get("tags", [])),
        "citation": article["source_url"],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def build_faq_json_ld(article: dict[str, Any]) -> str:
    faqs = article.get("faqs") or []
    if not faqs:
        return ""
    payload = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"],
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": item["a"],
                },
            }
            for item in faqs
            if item.get("q") and item.get("a")
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def build_site() -> None:
    settings = load_yaml(CONFIG_DIR / "settings.yaml")
    site = settings["site"]
    base_url = site["base_url"].rstrip("/")
    categories = settings["categories"]
    cat_map = {c["slug"]: c for c in categories}

    articles_path = DATA_DIR / "articles.json"
    raw_articles: list[dict[str, Any]] = json.loads(articles_path.read_text(encoding="utf-8")) if articles_path.exists() else []
    articles_dir = DATA_DIR / "articles"
    if articles_dir.exists():
        for extra_file in sorted(articles_dir.glob("*.json")):
            item = json.loads(extra_file.read_text(encoding="utf-8"))
            if isinstance(item, dict) and item.get("slug"):
                raw_articles.append(item)
    seen_slugs: dict[str, dict[str, Any]] = {}
    for item in raw_articles:
        seen_slugs[item["slug"]] = item
    articles = list(seen_slugs.values())
    articles.sort(key=lambda x: x.get("published_at", ""), reverse=True)

    for a in articles:
        a["display_date"] = format_date(a.get("published_at", ""))
        cat = cat_map.get(
            a.get("category", ""),
            {"name": "AI", "color": "#3b82f6", "default_image": "static/images/cover-ai-models.svg"},
        )
        a["category_name"] = cat["name"]
        a["category_color"] = cat["color"]
        a["fallback_image"] = cat["default_image"]
        a["index_image"] = resolve_img(a.get("image_url", ""), cat["default_image"], False)
        a["post_image"] = resolve_img(a.get("image_url", ""), cat["default_image"], True)
        a["canonical_url"] = f"{base_url}/posts/{a['slug']}.html"

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    (DIST_DIR / "posts").mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "api" / "v1").mkdir(parents=True, exist_ok=True)
    shutil.copytree(SITE_DIR / "static", DIST_DIR / "static")

    env = Environment(
        loader=FileSystemLoader(str(SITE_DIR / "templates")),
        autoescape=select_autoescape(["html", "xml"]),
    )
    built_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    featured = articles[0] if articles else None
    rest = articles[1:] if len(articles) > 1 else []

    index_tpl = env.get_template("index.html")
    (DIST_DIR / "index.html").write_text(
        index_tpl.render(
            site=site,
            categories=categories,
            featured=featured,
            articles=rest,
            all_count=len(articles),
            built_at=built_at,
            asset_prefix="static",
            website_json_ld=build_website_json_ld(site),
        ),
        encoding="utf-8",
    )

    about_tpl = env.get_template("about.html")
    (DIST_DIR / "about.html").write_text(
        about_tpl.render(
            site=site,
            categories=categories,
            built_at=built_at,
            asset_prefix="static",
            about_json_ld=build_about_json_ld(site),
        ),
        encoding="utf-8",
    )

    for static_page in ("privacy.html", "contact.html", "disclaimer.html"):
        page_tpl = env.get_template(static_page)
        (DIST_DIR / static_page).write_text(
            page_tpl.render(
                site=site,
                categories=categories,
                built_at=built_at,
                asset_prefix="static",
            ),
            encoding="utf-8",
        )

    post_tpl = env.get_template("post.html")
    for a in articles:
        related = [x for x in articles if x["slug"] != a["slug"]][:3]
        (DIST_DIR / "posts" / f"{a['slug']}.html").write_text(
            post_tpl.render(
                site=site,
                categories=categories,
                article=a,
                related=related,
                built_at=built_at,
                asset_prefix="../static",
                article_json_ld=build_article_json_ld(site, a),
                faq_json_ld=build_faq_json_ld(a),
            ),
            encoding="utf-8",
        )

    (DIST_DIR / "llms.txt").write_text(build_llms_txt(site, categories, articles), encoding="utf-8")
    (DIST_DIR / "robots.txt").write_text(build_robots_txt(site), encoding="utf-8")
    (DIST_DIR / "rss.xml").write_text(build_rss(site, articles), encoding="utf-8")
    (DIST_DIR / "sitemap.xml").write_text(build_sitemap(site, articles), encoding="utf-8")
    (DIST_DIR / "api" / "v1" / "latest.json").write_text(
        json.dumps(
            {
                "site": site["name"],
                "generated_at": built_at,
                "count": len(articles),
                "articles": [
                    {
                        "id": a["id"],
                        "slug": a["slug"],
                        "category": a["category"],
                        "category_name": a["category_name"],
                        "source_type": a.get("source_type", ""),
                        "title": a["title"],
                        "summary": a["summary"],
                        "tags": a.get("tags", []),
                        "source_name": a.get("source_name", ""),
                        "source_url": a.get("source_url", ""),
                        "published_at": a.get("published_at", ""),
                        "display_date": a["display_date"],
                        "read_minutes": a.get("read_minutes", 5),
                        "canonical_url": a["canonical_url"],
                    }
                    for a in articles[:50]
                ],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(f"[build] Generated {len(articles)} posts + about.html + llms.txt + JSON-LD + RSS + sitemap + JSON API in {DIST_DIR}")


def verify_dist():
    """Verify all generated HTML, XML, JSON-LD, FAQs, and tracking tags in dist/."""
    import xml.etree.ElementTree as ET
    from html.parser import HTMLParser

    class AuditParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = set()
            self.links = []
            self.json_ld = []
            self._in_ld = False
            self._buf = []
        def handle_starttag(self, tag, attrs):
            d = dict(attrs)
            if "id" in d:
                self.ids.add(d["id"])
            if tag == "a" and "href" in d:
                self.links.append(d["href"])
            if tag == "script" and d.get("type") == "application/ld+json":
                self._in_ld = True
                self._buf = []
        def handle_data(self, data):
            if self._in_ld:
                self._buf.append(data)
        def handle_endtag(self, tag):
            if tag == "script" and self._in_ld:
                self._in_ld = False
                self.json_ld.append("".join(self._buf).strip())

    ET.parse(DIST_DIR / "sitemap.xml")
    ET.parse(DIST_DIR / "rss.xml")
    json.loads((DIST_DIR / "api" / "v1" / "latest.json").read_text(encoding="utf-8"))

    html_files = list(DIST_DIR.glob("*.html")) + list((DIST_DIR / "posts").glob("*.html"))
    for hf in html_files:
        text = hf.read_text(encoding="utf-8")
        assert "GTM-TXMNNGXP" in text, f"Missing GTM-TXMNNGXP in {hf}"
        assert "T7UCh2yocWcrAO7tminUyYXYKM-CrC05VhOILXjSwwk" in text, f"Missing GSC tag in {hf}"
        assert "<p>['" not in text and '<p>["' not in text, f"Unrendered list repr in {hf}"
        assert "<h3></h3>" not in text, f"Empty FAQ heading in {hf}"
        p = AuditParser()
        p.feed(text)
        for raw_ld in p.json_ld:
            obj = json.loads(raw_ld)
            if obj.get("@type") == "FAQPage":
                assert len(obj.get("mainEntity", [])) >= 3, f"Empty FAQPage schema in {hf}"
        bad_anchors = [l for l in p.links if l.startswith("#") and len(l) > 1 and l[1:] not in p.ids]
        assert not bad_anchors, f"Broken anchors in {hf.name}: {bad_anchors}"
    print(f"[verify] Verified {len(html_files)} HTML pages, XML feeds, JSON-LD schemas, FAQs, and GTM/GSC tags with 0 errors.")


if __name__ == "__main__":
    build_site()
    verify_dist()
