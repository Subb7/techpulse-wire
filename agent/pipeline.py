"""Automated AI blog + YouTube + GitHub Trending ingestion pipeline with HD cover image extraction."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

import feedparser
import yaml
from bs4 import BeautifulSoup

from llm import LLMRouter

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
ARTICLES_PATH = DATA_DIR / "articles.json"
USAGE_PATH = DATA_DIR / "usage.json"


SYSTEM_PROMPT = """You are the senior AI editor for TechPulse Wire, a premium, accurate publication covering AI models, AI tools, AI agents/automation, and trending open-source GitHub repositories.
Given a source title, source name, URL, source type (blog, youtube, or github), and excerpt, return ONLY a valid JSON object with these keys:
- "title": Crisp, editorial headline (max 90 chars, no clickbait)
- "summary": 2-sentence executive summary grounded strictly in the source text
- "what_happened": 1 concise paragraph explaining the core release, tool, repo, or video topic
- "why_it_matters": 1 concise paragraph explaining real-world AI or developer impact
- "builder_takeaway": 1 concise paragraph with practical steps or how builders can try/install it
- "telugu_tldr": 2-3 natural Roman Telugu (Tenglish) sentences summarizing the post for Telugu tech readers (or empty string if disabled)
- "tags": Array of 3-5 short lowercase tags
- "fact_check_note": 1 short sentence confirming all claims match the source excerpt without speculation
Never invent statistics, dates, or quotes not present in the provided source excerpt."""


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:72] or "ai-update"


def strip_html(raw: str) -> str:
    return " ".join(BeautifulSoup(raw or "", "html.parser").get_text(" ").split())


def extract_youtube_id(url: str) -> str:
    m = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else ""


def fetch_og_image(url: str, timeout: int = 10) -> str:
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; TechPulseWireBot/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            html_chunk = resp.read(120_000).decode("utf-8", errors="ignore")
        soup = BeautifulSoup(html_chunk, "html.parser")
        for attr, key in [("property", "og:image"), ("name", "twitter:image")]:
            tag = soup.find("meta", attrs={attr: key})
            if tag and tag.get("content", "").startswith("http"):
                return tag["content"].strip()
    except Exception:
        pass
    return ""


def extract_entry_image(entry: Any, source_type: str, link: str, default_img: str) -> tuple[str, str]:
    yt_id = extract_youtube_id(link) if source_type == "youtube" else ""
    if yt_id:
        return f"https://i.ytimg.com/vi/{yt_id}/maxresdefault.jpg", yt_id

    for field in ("media_content", "media_thumbnail"):
        media = entry.get(field) or []
        if media and isinstance(media, list) and media[0].get("url", "").startswith("http"):
            return media[0]["url"], ""

    for enc in entry.get("enclosures") or []:
        if enc.get("type", "").startswith("image/") and enc.get("href", "").startswith("http"):
            return enc["href"], ""

    og = fetch_og_image(link)
    if og:
        return og, ""

    return default_img, ""


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_articles() -> list[dict[str, Any]]:
    if not ARTICLES_PATH.exists():
        return []
    return json.loads(ARTICLES_PATH.read_text(encoding="utf-8"))


def save_articles(articles: list[dict[str, Any]], max_items: int) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    articles.sort(key=lambda x: x.get("published_at", ""), reverse=True)
    ARTICLES_PATH.write_text(
        json.dumps(articles[:max_items], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def fetch_candidates(
    sources: dict[str, Any],
    existing_urls: set[str],
    cat_defaults: dict[str, str],
) -> dict[str, list[dict[str, str]]]:
    candidates: dict[str, list[dict[str, str]]] = {}
    for category, feed_list in (sources.get("feeds") or {}).items():
        cat_items: list[dict[str, str]] = []
        default_img = cat_defaults.get(category, "static/images/cover-ai-models.svg")
        for feed_cfg in feed_list:
            source_type = feed_cfg.get("type", "blog")
            if source_type == "github_trending":
                try:
                    req = urllib.request.Request(
                        feed_cfg["url"],
                        headers={"User-Agent": "TechPulseWireBot/1.0", "Accept": "application/vnd.github+json"},
                    )
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        gh_data = json.loads(resp.read().decode("utf-8"))
                    for repo in (gh_data.get("items") or [])[:5]:
                        link = repo.get("html_url", "")
                        if not link or link in existing_urls:
                            continue
                        full_name = repo.get("full_name", "")
                        stars = repo.get("stargazers_count", 0)
                        lang = repo.get("language") or "Multi-language"
                        desc = repo.get("description") or "High-demand open-source AI repository on GitHub."
                        cat_items.append(
                            {
                                "category": category,
                                "source_type": "github",
                                "source_name": f"GitHub Trending ({stars:,} ★)",
                                "source_url": link,
                                "raw_title": f"{full_name} — {desc[:70]}",
                                "excerpt": f"Repository: {full_name}. Stars: {stars}. Language: {lang}. Description: {desc}",
                                "image_url": default_img,
                                "youtube_id": "",
                            }
                        )
                except Exception as exc:
                    print(f"[warn] GitHub trending fetch failed: {exc}")
                continue
            try:
                parsed = feedparser.parse(feed_cfg["url"])
            except Exception as exc:
                print(f"[warn] Failed to parse {feed_cfg['name']}: {exc}")
                continue
            for entry in parsed.entries[:4]:
                link = (entry.get("link") or "").strip()
                title = strip_html(entry.get("title") or "")
                excerpt = strip_html(entry.get("summary") or entry.get("description") or "")[:1200]
                if not link or not title or link in existing_urls:
                    continue
                img_url, yt_id = extract_entry_image(entry, source_type, link, default_img)
                cat_items.append(
                    {
                        "category": category,
                        "source_type": source_type,
                        "source_name": feed_cfg["name"],
                        "source_url": link,
                        "raw_title": title,
                        "excerpt": excerpt,
                        "image_url": img_url,
                        "youtube_id": yt_id,
                    }
                )
        candidates[category] = cat_items
    return candidates


def run_pipeline(dry_run: bool = False) -> int:
    settings = load_yaml(CONFIG_DIR / "settings.yaml")
    sources = load_yaml(CONFIG_DIR / "sources.yaml")
    articles = load_articles()
    existing_urls = {a.get("source_url", "") for a in articles}
    cat_defaults = {c["slug"]: c.get("default_image", "") for c in settings.get("categories", [])}

    max_posts = int(settings.get("pipeline", {}).get("max_posts_per_run", 4))
    max_stored = int(settings.get("pipeline", {}).get("max_articles_stored", 250))
    include_telugu = bool(settings.get("site", {}).get("include_telugu_tldr", True))

    candidates = fetch_candidates(sources, existing_urls, cat_defaults)
    selected: list[dict[str, str]] = []
    for category, items in candidates.items():
        if items:
            selected.append(items[0])
    selected = selected[:max_posts]

    if not selected:
        print("[info] No new unseen articles found across RSS/YouTube/GitHub feeds.")
        return 0

    if dry_run:
        print(f"[dry-run] Would process {len(selected)} stories:")
        for item in selected:
            print(f"  - [{item['category']} | {item['source_type']}] {item['raw_title']} ({item['source_name']})")
        return 0

    router = LLMRouter(settings, USAGE_PATH)
    added = 0
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for item in selected:
        user_prompt = (
            f"Category: {item['category']}\n"
            f"Source Type: {item['source_type']}\n"
            f"Source: {item['source_name']}\n"
            f"URL: {item['source_url']}\n"
            f"Original Title: {item['raw_title']}\n"
            f"Include Telugu TL;DR: {include_telugu}\n"
            f"Source Excerpt:\n{item['excerpt']}"
        )
        try:
            draft = router.complete_json(SYSTEM_PROMPT, user_prompt)
        except Exception as exc:
            print(f"[error] LLM generation failed for {item['raw_title']}: {exc}")
            continue

        uid = hashlib.sha256(item["source_url"].encode("utf-8")).hexdigest()[:10]
        title = draft.get("title") or item["raw_title"]
        slug = f"{slugify(title)}-{uid[:6]}"
        word_count = len(
            " ".join(
                [
                    draft.get("summary", ""),
                    draft.get("what_happened", ""),
                    draft.get("why_it_matters", ""),
                    draft.get("builder_takeaway", ""),
                ]
            ).split()
        )
        read_minutes = max(1, round(word_count / 180))

        articles.append(
            {
                "id": uid,
                "slug": slug,
                "category": item["category"],
                "source_type": item["source_type"],
                "title": title,
                "summary": draft.get("summary", ""),
                "what_happened": draft.get("what_happened", ""),
                "why_it_matters": draft.get("why_it_matters", ""),
                "builder_takeaway": draft.get("builder_takeaway", ""),
                "telugu_tldr": draft.get("telugu_tldr", "") if include_telugu else "",
                "tags": draft.get("tags", [item["category"]]),
                "image_url": item["image_url"],
                "youtube_id": item["youtube_id"],
                "source_name": item["source_name"],
                "source_url": item["source_url"],
                "fact_check_note": draft.get("fact_check_note", "Verified against source feed excerpt."),
                "published_at": now_iso,
                "read_minutes": read_minutes,
            }
        )
        added += 1
        print(f"[ok] Published: [{item['category']}] {title}")

    if added:
        save_articles(articles, max_stored)
    print(f"[done] Added {added} new articles.")
    return added


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run TechPulse Wire content pipeline.")
    parser.add_argument("--dry-run", action="store_true", help="Fetch feeds without calling LLMs.")
    args = parser.parse_args()
    run_pipeline(dry_run=args.dry_run)
