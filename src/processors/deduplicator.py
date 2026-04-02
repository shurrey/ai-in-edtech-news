"""Deduplication logic for articles."""

import hashlib
from rapidfuzz import fuzz

from ..collectors.base import Article
from ..database import Database


class Deduplicator:
    """Handles article deduplication using multiple strategies."""

    def __init__(self, db: Database, threshold: float = 0.85):
        """
        Initialize deduplicator.

        Args:
            db: Database instance for checking existing articles
            threshold: Fuzzy match threshold (0-1) for title similarity
        """
        self.db = db
        self.threshold = threshold * 100  # rapidfuzz uses 0-100 scale

    def is_duplicate(self, article: Article, recent_titles: list[str]) -> bool:
        """
        Check if an article is a duplicate.

        Args:
            article: Article to check
            recent_titles: List of recent article titles from DB

        Returns:
            True if article is a duplicate
        """
        # Check 1: Exact URL match
        if self.db.url_exists(article.url):
            return True

        # Check 2: Content hash match (if content available)
        if article.raw_content:
            content_hash = self._compute_hash(article.raw_content)
            if self.db.content_hash_exists(content_hash):
                return True

        # Check 3: Fuzzy title match
        if self._title_matches_any(article.title, recent_titles):
            return True

        return False

    def _compute_hash(self, content: str) -> str:
        """Compute hash of content for deduplication."""
        # Normalize content before hashing
        normalized = content.lower().strip()
        return hashlib.sha256(normalized.encode()).hexdigest()[:32]

    def _title_matches_any(self, title: str, existing_titles: list[str]) -> bool:
        """Check if title fuzzy-matches any existing title."""
        normalized_title = self._normalize_title(title)

        for existing in existing_titles:
            normalized_existing = self._normalize_title(existing)

            # Use token sort ratio for better matching across word reorderings
            score = fuzz.token_sort_ratio(normalized_title, normalized_existing)

            if score >= self.threshold:
                return True

        return False

    def _normalize_title(self, title: str) -> str:
        """Normalize title for comparison."""
        # Lowercase and strip
        normalized = title.lower().strip()

        # Remove common prefixes/suffixes
        prefixes = ["breaking:", "exclusive:", "update:", "[video]", "[podcast]"]
        for prefix in prefixes:
            if normalized.startswith(prefix):
                normalized = normalized[len(prefix):].strip()

        return normalized

    def deduplicate_batch(self, articles: list[Article]) -> list[Article]:
        """
        Remove duplicates from a batch of articles.

        Args:
            articles: List of articles to deduplicate

        Returns:
            List of unique articles
        """
        # Get recent titles from database
        recent_titles = self.db.get_recent_titles(days=7)

        unique_articles = []
        seen_titles = set(recent_titles)
        seen_urls = set()

        for article in articles:
            # Skip if URL already seen in this batch
            if article.url in seen_urls:
                continue

            # Skip if duplicate of existing article
            if self.is_duplicate(article, list(seen_titles)):
                continue

            # Add to unique articles
            unique_articles.append(article)
            seen_urls.add(article.url)
            seen_titles.add(article.title)

        return unique_articles
