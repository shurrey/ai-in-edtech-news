"""Base collector class and Article dataclass."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Article:
    """Represents a collected article from any source."""

    title: str
    url: str
    source: str
    source_type: str  # 'news', 'paper', 'social', 'institutional'

    # Optional fields
    author: str | None = None
    published_date: datetime | None = None
    raw_content: str | None = None
    summary: str | None = None
    relevance_score: float | None = None
    category: str | None = None

    # Flexible metadata for source-specific data
    metadata: dict[str, Any] = field(default_factory=dict)

    # Database ID (set after insertion)
    id: int | None = None

    def __post_init__(self):
        """Validate required fields."""
        if not self.title:
            raise ValueError("Article title cannot be empty")
        if not self.url:
            raise ValueError("Article URL cannot be empty")


class BaseCollector(ABC):
    """Abstract base class for all collectors."""

    def __init__(self, name: str, source_type: str):
        self.name = name
        self.source_type = source_type

    @abstractmethod
    async def collect(self) -> list[Article]:
        """
        Collect articles from the source.

        Returns:
            List of Article objects collected from this source.
        """
        pass

    def _create_article(
        self,
        title: str,
        url: str,
        author: str | None = None,
        published_date: datetime | None = None,
        raw_content: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Article:
        """Helper to create an Article with this collector's info."""
        return Article(
            title=title,
            url=url,
            source=self.name,
            source_type=self.source_type,
            author=author,
            published_date=published_date,
            raw_content=raw_content,
            metadata=metadata or {},
        )

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r})"
