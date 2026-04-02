"""News collectors for various sources."""

from .base import BaseCollector, Article
from .rss_collector import RSSCollector
from .arxiv_collector import ArxivCollector
from .reddit_collector import RedditCollector
from .scholar_collector import SemanticScholarCollector

__all__ = [
    "BaseCollector",
    "Article",
    "RSSCollector",
    "ArxivCollector",
    "RedditCollector",
    "SemanticScholarCollector",
]
