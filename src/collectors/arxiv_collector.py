"""arXiv academic paper collector."""

import asyncio
from datetime import datetime, timedelta

import arxiv

from .base import Article, BaseCollector
from ..config import ArxivConfig


class ArxivCollector(BaseCollector):
    """Collector for arXiv academic papers."""

    def __init__(self, config: ArxivConfig):
        super().__init__(name="arXiv", source_type="paper")
        self.config = config

    async def collect(self) -> list[Article]:
        """Collect recent AI in education papers from arXiv."""
        # Build search query
        query = self._build_query()

        # arXiv client (synchronous, so we run in executor)
        loop = asyncio.get_event_loop()
        articles = await loop.run_in_executor(None, self._search_arxiv, query)

        return articles

    def _build_query(self) -> str:
        """Build arXiv search query from config."""
        # Category filter
        cat_parts = [f"cat:{cat}" for cat in self.config.categories]
        cat_query = " OR ".join(cat_parts)

        # Keyword filter
        kw_parts = []
        for kw in self.config.keywords:
            kw_parts.append(f'ti:"{kw}"')  # Title
            kw_parts.append(f'abs:"{kw}"')  # Abstract
        kw_query = " OR ".join(kw_parts)

        # Combine: papers in specified categories that mention keywords
        return f"({cat_query}) AND ({kw_query})"

    def _search_arxiv(self, query: str) -> list[Article]:
        """Execute arXiv search and return articles."""
        articles = []

        # Calculate date cutoff
        cutoff_date = datetime.now() - timedelta(days=self.config.days_back)

        client = arxiv.Client()
        search = arxiv.Search(
            query=query,
            max_results=self.config.max_results,
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )

        try:
            results = client.results(search)

            for result in results:
                # Check if paper is recent enough
                if result.published.replace(tzinfo=None) < cutoff_date:
                    continue

                article = self._result_to_article(result)
                articles.append(article)

        except Exception as e:
            print(f"arXiv search error: {e}")

        return articles

    def _result_to_article(self, result: arxiv.Result) -> Article:
        """Convert arXiv result to Article."""
        # Format authors
        authors = ", ".join([author.name for author in result.authors[:3]])
        if len(result.authors) > 3:
            authors += " et al."

        # Get categories
        categories = result.categories

        return Article(
            title=result.title,
            url=result.entry_id,
            source="arXiv",
            source_type="paper",
            author=authors,
            published_date=result.published.replace(tzinfo=None),
            raw_content=result.summary,
            metadata={
                "arxiv_id": result.entry_id.split("/")[-1],
                "categories": categories,
                "pdf_url": result.pdf_url,
                "primary_category": result.primary_category,
                "comment": result.comment,
            },
        )
