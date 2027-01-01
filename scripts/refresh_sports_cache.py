"""Refresh a small public sports-news cache for the dashboard."""
from datetime import datetime, timezone
import json
from pathlib import Path

from research import search_news

TOPICS = {
    "College Football": "college football latest news injuries schedule",
    "NFL": "NFL latest news injuries team updates",
    "NBA": "NBA latest news injuries team updates",
    "MLB": "MLB latest news injuries team updates",
    "NHL": "NHL latest news injuries team updates",
    "Soccer": "soccer football latest news injuries",
    "College Basketball": "college basketball latest news injuries",
    "Tennis": "tennis ATP WTA latest news",
}


def main():
    feeds = {}
    failures = []
    for sport, query in TOPICS.items():
        try:
            feeds[sport] = search_news(query, limit=10)
        except Exception as error:
            failures.append(f"{sport}: {type(error).__name__}")
            feeds[sport] = []

    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "refresh_interval_minutes": 30,
        "feeds": feeds,
        "failures": failures,
        "source": "Google News RSS; headlines only, not verified reporting",
    }
    output = Path("data/sports_news.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total = sum(len(items) for items in feeds.values())
    print(f"Refreshed {total} headlines across {len(TOPICS)} sports directories; {len(failures)} feed failures.")


if __name__ == "__main__":
    main()
