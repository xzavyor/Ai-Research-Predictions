"""Lightweight headline discovery through public Google News RSS."""
import re
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

import requests


RSS_URL = "https://news.google.com/rss/search"


def _plain_text(value):
    value = unescape(value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def search_news(query, limit=15):
    """Return headline metadata and links; this does not verify article claims."""
    query = str(query or "").strip()
    if not query:
        raise ValueError("Enter a topic or market name to search.")
    limit = min(max(int(limit), 1), 30)

    response = requests.get(
        RSS_URL,
        params={"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"},
        headers={"User-Agent": "KalshiAIResearch/1.0 (news headline discovery)"},
        timeout=20,
    )
    response.raise_for_status()

    try:
        root = ET.fromstring(response.content)
    except ET.ParseError as error:
        raise RuntimeError("The news feed returned an unreadable response.") from error

    articles = []
    seen = set()
    for item in root.findall("./channel/item"):
        title = _plain_text(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        source_node = item.find("source")
        source_name = _plain_text(source_node.text if source_node is not None else "")
        source_url = source_node.get("url", "") if source_node is not None else ""
        domain = urlparse(source_url or link).netloc.lower()
        published_raw = item.findtext("pubDate") or ""
        summary = _plain_text(item.findtext("description"))

        if not title or not link or link in seen:
            continue
        seen.add(link)

        try:
            published = parsedate_to_datetime(published_raw).astimezone().isoformat()
        except (TypeError, ValueError, OverflowError):
            published = ""

        articles.append({
            "title": title,
            "link": link,
            "source_name": source_name or domain or "Unknown source",
            "source_domain": domain,
            "published_at": published,
            "summary": summary[:320],
        })
        if len(articles) >= limit:
            break

    return articles
