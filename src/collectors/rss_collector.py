"""RSS feed collector for news and blog sources."""

import asyncio
from datetime import datetime
from typing import Any

import aiohttp
import feedparser

from .base import Article, BaseCollector
from ..config import RSSFeed


class RSSCollector(BaseCollector):
    """Collector for RSS feeds."""

    def __init__(self, feeds: list[RSSFeed]):
        super().__init__(name="RSS", source_type="news")
        self.feeds = feeds

    async def collect(self) -> list[Article]:
        """Collect articles from all configured RSS feeds."""
        articles = []

        async with aiohttp.ClientSession() as session:
            tasks = [self._fetch_feed(session, feed) for feed in self.feeds]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    print(f"RSS fetch error: {result}")
                    continue
                articles.extend(result)

        return articles

    async def _fetch_feed(
        self, session: aiohttp.ClientSession, feed: RSSFeed
    ) -> list[Article]:
        """Fetch and parse a single RSS feed."""
        articles = []

        try:
            async with session.get(
                feed.url,
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"User-Agent": "AIEdTechNewsBot/1.0"},
            ) as response:
                if response.status != 200:
                    print(f"RSS feed {feed.name} returned status {response.status}")
                    return []

                content = await response.text()
                parsed = feedparser.parse(content)

                for entry in parsed.entries[:20]:  # Limit per feed
                    article = self._parse_entry(entry, feed)
                    if article:
                        articles.append(article)

        except asyncio.TimeoutError:
            print(f"Timeout fetching RSS feed: {feed.name}")
        except Exception as e:
            print(f"Error fetching RSS feed {feed.name}: {e}")

        return articles

    def _parse_entry(self, entry: Any, feed: RSSFeed) -> Article | None:
        """Parse a feedparser entry into an Article."""
        title = entry.get("title", "").strip()
        link = entry.get("link", "").strip()

        if not title or not link:
            return None

        # Parse published date
        published_date = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            try:
                published_date = datetime(*entry.published_parsed[:6])
            except (TypeError, ValueError):
                pass
        elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
            try:
                published_date = datetime(*entry.updated_parsed[:6])
            except (TypeError, ValueError):
                pass

        # Get author
        author = entry.get("author", None)
        if not author and hasattr(entry, "authors") and entry.authors:
            author = entry.authors[0].get("name", None)

        # Get content/summary
        raw_content = ""
        if hasattr(entry, "content") and entry.content:
            raw_content = entry.content[0].get("value", "")
        elif hasattr(entry, "summary"):
            raw_content = entry.summary or ""

        # Clean up HTML from content
        raw_content = self._strip_html(raw_content)

        return Article(
            title=title,
            url=link,
            source=feed.name,
            source_type="news",
            author=author,
            published_date=published_date,
            raw_content=raw_content[:5000] if raw_content else None,
            metadata={
                "feed_category": feed.category,
                "feed_url": feed.url,
            },
        )

    def _strip_html(self, html: str) -> str:
        """Remove HTML tags from content."""
        import re
        # Remove HTML tags
        clean = re.sub(r"<[^>]+>", " ", html)
        # Remove extra whitespace
        clean = re.sub(r"\s+", " ", clean)
        return clean.strip()
