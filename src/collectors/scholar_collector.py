"""Semantic Scholar API collector for academic papers."""

import asyncio
from datetime import datetime, timedelta
from typing import Any

import aiohttp

from .base import Article, BaseCollector
from ..config import SemanticScholarConfig, APIKeys


class SemanticScholarCollector(BaseCollector):
    """Collector for academic papers via Semantic Scholar API."""

    BASE_URL = "https://api.semanticscholar.org/graph/v1"

    def __init__(self, config: SemanticScholarConfig, api_keys: APIKeys):
        super().__init__(name="Semantic Scholar", source_type="paper")
        self.config = config
        self.api_key = api_keys.semantic_scholar

    async def collect(self) -> list[Article]:
        """Collect recent papers from Semantic Scholar."""
        articles = []

        async with aiohttp.ClientSession() as session:
            for keyword in self.config.keywords:
                try:
                    papers = await self._search_papers(session, keyword)
                    articles.extend(papers)
                except Exception as e:
                    print(f"Semantic Scholar error for '{keyword}': {e}")

                # Rate limiting: wait between requests (free tier is strict)
                await asyncio.sleep(5)

        # Deduplicate by paper ID
        seen_ids = set()
        unique_articles = []
        for article in articles:
            paper_id = article.metadata.get("paper_id")
            if paper_id and paper_id not in seen_ids:
                seen_ids.add(paper_id)
                unique_articles.append(article)

        return unique_articles

    async def _search_papers(
        self,
        session: aiohttp.ClientSession,
        keyword: str,
    ) -> list[Article]:
        """Search for papers matching a keyword."""
        articles = []

        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=self.config.days_back)

        headers = {"User-Agent": "AIEdTechNewsBot/1.0"}
        if self.api_key:
            headers["x-api-key"] = self.api_key

        params = {
            "query": keyword,
            "limit": min(self.config.limit, 100),
            "fields": "paperId,title,abstract,authors,year,publicationDate,url,citationCount,venue,openAccessPdf",
        }

        try:
            async with session.get(
                f"{self.BASE_URL}/paper/search",
                params=params,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as response:
                if response.status == 429:
                    print("Semantic Scholar rate limit hit")
                    return []

                if response.status != 200:
                    print(f"Semantic Scholar API error: {response.status}")
                    return []

                data = await response.json()

                for paper in data.get("data", []):
                    article = self._paper_to_article(paper)
                    if article:
                        # Filter by date if publication date available
                        if article.published_date:
                            if article.published_date < start_date:
                                continue
                        articles.append(article)

        except asyncio.TimeoutError:
            print(f"Timeout searching Semantic Scholar for '{keyword}'")
        except Exception as e:
            print(f"Error searching Semantic Scholar: {e}")

        return articles

    def _paper_to_article(self, paper: dict[str, Any]) -> Article | None:
        """Convert Semantic Scholar paper to Article."""
        title = paper.get("title")
        paper_id = paper.get("paperId")

        if not title or not paper_id:
            return None

        # Build URL
        url = paper.get("url") or f"https://www.semanticscholar.org/paper/{paper_id}"

        # Format authors
        authors = paper.get("authors", [])
        author_names = [a.get("name", "") for a in authors[:3]]
        author_str = ", ".join(author_names)
        if len(authors) > 3:
            author_str += " et al."

        # Parse publication date
        pub_date = None
        if paper.get("publicationDate"):
            try:
                pub_date = datetime.strptime(paper["publicationDate"], "%Y-%m-%d")
            except ValueError:
                pass
        elif paper.get("year"):
            try:
                pub_date = datetime(int(paper["year"]), 1, 1)
            except (ValueError, TypeError):
                pass

        # Get PDF URL if available
        pdf_url = None
        if paper.get("openAccessPdf"):
            pdf_url = paper["openAccessPdf"].get("url")

        return Article(
            title=title,
            url=url,
            source="Semantic Scholar",
            source_type="paper",
            author=author_str if author_str else None,
            published_date=pub_date,
            raw_content=paper.get("abstract"),
            metadata={
                "paper_id": paper_id,
                "venue": paper.get("venue"),
                "citation_count": paper.get("citationCount", 0),
                "pdf_url": pdf_url,
                "year": paper.get("year"),
            },
        )
