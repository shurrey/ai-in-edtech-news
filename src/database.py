"""SQLite database operations for article storage and deduplication."""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .config import DATA_DIR


DATABASE_PATH = DATA_DIR / "articles.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_type TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT UNIQUE NOT NULL,
    author TEXT,
    published_date TEXT,
    collected_date TEXT DEFAULT CURRENT_TIMESTAMP,
    content_hash TEXT,
    raw_content TEXT,
    summary TEXT,
    relevance_score REAL,
    category TEXT,
    included_in_digest TEXT,
    metadata TEXT
);

CREATE INDEX IF NOT EXISTS idx_url ON articles(url);
CREATE INDEX IF NOT EXISTS idx_content_hash ON articles(content_hash);
CREATE INDEX IF NOT EXISTS idx_collected_date ON articles(collected_date);
CREATE INDEX IF NOT EXISTS idx_relevance ON articles(relevance_score);
CREATE INDEX IF NOT EXISTS idx_source_type ON articles(source_type);
"""


class Database:
    """SQLite database manager for articles."""

    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or DATABASE_PATH
        self._init_db()

    def _init_db(self) -> None:
        """Initialize the database with schema."""
        with self._connection() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def url_exists(self, url: str) -> bool:
        """Check if a URL already exists in the database."""
        with self._connection() as conn:
            cursor = conn.execute(
                "SELECT 1 FROM articles WHERE url = ?",
                (url,)
            )
            return cursor.fetchone() is not None

    def content_hash_exists(self, content_hash: str) -> bool:
        """Check if content hash exists (for near-duplicate detection)."""
        with self._connection() as conn:
            cursor = conn.execute(
                "SELECT 1 FROM articles WHERE content_hash = ?",
                (content_hash,)
            )
            return cursor.fetchone() is not None

    def get_recent_titles(self, days: int = 7) -> list[str]:
        """Get titles from recent articles for fuzzy deduplication."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                SELECT title FROM articles
                WHERE collected_date >= datetime('now', ?)
                """,
                (f"-{days} days",)
            )
            return [row["title"] for row in cursor.fetchall()]

    def insert_article(
        self,
        source: str,
        source_type: str,
        title: str,
        url: str,
        author: str | None = None,
        published_date: datetime | None = None,
        raw_content: str | None = None,
        metadata: dict | None = None,
    ) -> int | None:
        """Insert a new article into the database."""
        content_hash = None
        if raw_content:
            content_hash = hashlib.sha256(raw_content.encode()).hexdigest()[:32]

        pub_date_str = published_date.isoformat() if published_date else None
        metadata_json = json.dumps(metadata) if metadata else None

        try:
            with self._connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO articles
                    (source, source_type, title, url, author, published_date,
                     content_hash, raw_content, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (source, source_type, title, url, author, pub_date_str,
                     content_hash, raw_content, metadata_json)
                )
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            # URL already exists
            return None

    def update_article_scoring(
        self,
        article_id: int,
        relevance_score: float,
        category: str,
        summary: str,
    ) -> None:
        """Update article with AI-generated scoring and summary."""
        with self._connection() as conn:
            conn.execute(
                """
                UPDATE articles
                SET relevance_score = ?, category = ?, summary = ?
                WHERE id = ?
                """,
                (relevance_score, category, summary, article_id)
            )

    def mark_included_in_digest(self, article_id: int, digest_date: str) -> None:
        """Mark article as included in a specific digest."""
        with self._connection() as conn:
            conn.execute(
                "UPDATE articles SET included_in_digest = ? WHERE id = ?",
                (digest_date, article_id)
            )

    def get_unprocessed_articles(self, limit: int = 100) -> list[dict]:
        """Get articles that haven't been scored yet."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, source, source_type, title, url, author,
                       published_date, raw_content, metadata
                FROM articles
                WHERE relevance_score IS NULL
                ORDER BY collected_date DESC
                LIMIT ?
                """,
                (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_last_digest_date(self) -> str | None:
        """Get the date of the most recent digest."""
        with self._connection() as conn:
            cursor = conn.execute(
                "SELECT MAX(included_in_digest) FROM articles WHERE included_in_digest IS NOT NULL"
            )
            row = cursor.fetchone()
            return row[0] if row and row[0] else None

    def get_top_articles(
        self,
        min_score: float = 0.5,
        limit: int = 15,
        since_last_digest: bool = True,
        fallback_days: int = 7,
    ) -> list[dict]:
        """Get top-scored articles for digest generation.

        Args:
            min_score: Minimum relevance score
            limit: Max articles to return
            since_last_digest: Only include articles collected since last digest
            fallback_days: If no previous digest, go back this many days
        """
        # Determine cutoff date
        if since_last_digest:
            last_digest = self.get_last_digest_date()
            if last_digest:
                # Get articles collected after the last digest date
                date_filter = f"collected_date > '{last_digest}'"
            else:
                # No previous digest, use fallback
                date_filter = f"collected_date >= datetime('now', '-{fallback_days} days')"
        else:
            date_filter = f"collected_date >= datetime('now', '-{fallback_days} days')"

        query = f"""
            SELECT id, source, source_type, title, url, author,
                   published_date, summary, relevance_score, category
            FROM articles
            WHERE relevance_score >= ?
            AND {date_filter}
            AND included_in_digest IS NULL
            ORDER BY relevance_score DESC, collected_date DESC
            LIMIT ?
        """

        with self._connection() as conn:
            cursor = conn.execute(query, (min_score, limit))
            return [dict(row) for row in cursor.fetchall()]

    def get_articles_by_category(
        self,
        category: str,
        min_score: float = 0.5,
        limit: int = 5,
    ) -> list[dict]:
        """Get top articles for a specific category."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, source, source_type, title, url, author,
                       published_date, summary, relevance_score, category
                FROM articles
                WHERE category = ? AND relevance_score >= ?
                ORDER BY relevance_score DESC
                LIMIT ?
                """,
                (category, min_score, limit)
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_article_count(self, days: int = 1) -> int:
        """Get count of articles collected in the last N days."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                SELECT COUNT(*) as count FROM articles
                WHERE collected_date >= datetime('now', ?)
                """,
                (f"-{days} days",)
            )
            row = cursor.fetchone()
            return row["count"] if row else 0

    def cleanup_old_articles(self, days: int = 30) -> int:
        """Remove articles older than N days that weren't included in digests."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                DELETE FROM articles
                WHERE collected_date < datetime('now', ?)
                AND included_in_digest IS NULL
                """,
                (f"-{days} days",)
            )
            return cursor.rowcount


def get_database() -> Database:
    """Get the database instance."""
    return Database()
