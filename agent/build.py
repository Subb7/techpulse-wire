"""Static site generator for TechPulse Wire Premium (HTML, RSS 2.0, Sitemap, JSON API)."""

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
    urls = [f"  <url><loc>{html.escape(base_url)}/</loc></url>"]
    for a in articles:
        urls.append(f"  <url><loc>{html.escape(base_url)}/posts/{html.escape(a['slug'])}.html</loc></url>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )


def build_site() -> None:
    settings = load_yaml(CONFIG_DIR / "settings.yaml")
    site = settings["site"]
    categories = settings["categories"]
    cat_map = {c["slug"]: c for c in categories}

    articles_path = DATA_DIR / "articles.json"
    articles: list[dict[str, Any]] = json.loads(articles_path.read_text(encoding="utf-8")) if articles_path.exists() else []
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
            ),
            encoding="utf-8",
        )

    (DIST_DIR / "rss.xml").write_text(build_rss(site, articles), encoding="utf-8")
    (DIST_DIR / "sitemap.xml").write_text(build_sitemap(site, articles), encoding="utf-8")
    (DIST_DIR / "api" / "v1" / "latest.json").write_text(
        json.dumps(
            {
                "site": site["name"],
                "generated_at": built_at,
                "count": len(articles),
                "articles": articles[:50],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(f"[build] Generated {len(articles)} posts + featured hero + RSS + sitemap + JSON API in {DIST_DIR}")


if __name__ == "__main__":
    build_site()
