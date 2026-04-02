"""Markdown digest generator."""

from datetime import datetime
from pathlib import Path
from typing import Any

from ..config import OUTPUT_DIR, ScoringConfig


class MarkdownGenerator:
    """Generates Markdown digest from scored and categorized articles."""

    def __init__(self, config: ScoringConfig, output_dir: Path | None = None):
        """
        Initialize generator.

        Args:
            config: Scoring configuration with category list
            output_dir: Directory for output files
        """
        self.config = config
        self.output_dir = output_dir or OUTPUT_DIR

    def generate(
        self,
        articles: list[dict[str, Any]],
        date: datetime | None = None,
    ) -> str:
        """
        Generate Markdown digest from articles.

        Args:
            articles: List of article dicts with scoring info
            date: Date for the digest (defaults to today)

        Returns:
            Markdown string
        """
        if date is None:
            date = datetime.now()

        date_str = date.strftime("%B %d, %Y")

        sections = []

        # Header
        sections.append(f"# AI in Education Daily Digest")
        sections.append(f"**{date_str}**")
        sections.append("")

        # Sort by relevance score
        sorted_articles = sorted(
            articles,
            key=lambda a: a.get("relevance_score", 0) or 0,
            reverse=True,
        )

        # Top Stories section
        top_stories = sorted_articles[:self.config.top_stories_count]
        if top_stories:
            sections.append("---")
            sections.append("")
            sections.append("## Top Stories")
            sections.append("")

            for idx, article in enumerate(top_stories, 1):
                sections.append(self._format_top_story(article, idx))
                sections.append("")

        # Remaining articles by category
        remaining = sorted_articles[self.config.top_stories_count:]

        # Group by category
        by_category: dict[str, list[dict]] = {}
        for article in remaining:
            category = article.get("category", "Industry & Products")
            if category not in by_category:
                by_category[category] = []
            by_category[category].append(article)

        # Output each category section
        for category in self.config.categories:
            if category in by_category and by_category[category]:
                sections.append("---")
                sections.append("")
                sections.append(f"## {category}")
                sections.append("")

                for article in by_category[category][:3]:  # Max 3 per category
                    sections.append(self._format_category_article(article))
                    sections.append("")

        # Footer
        sections.append("---")
        sections.append("")
        sections.append("*Generated automatically by AI in EdTech News Aggregator*")
        sections.append("*Powered by Claude API*")
        sections.append("")

        return "\n".join(sections)

    def _format_top_story(self, article: dict[str, Any], rank: int) -> str:
        """Format a top story article."""
        title = article.get("title", "Untitled")
        url = article.get("url", "#")
        source = article.get("source", "Unknown")
        summary = article.get("summary", "")

        # Format date
        pub_date = article.get("published_date")
        date_str = ""
        if pub_date:
            if isinstance(pub_date, str):
                try:
                    pub_date = datetime.fromisoformat(pub_date)
                except ValueError:
                    pass
            if isinstance(pub_date, datetime):
                date_str = f" | **Published**: {pub_date.strftime('%b %d, %Y')}"

        lines = [
            f"### {rank}. [{title}]({url})",
            f"**Source**: {source}{date_str}",
            "",
        ]

        if summary:
            lines.append(summary)
            lines.append("")

        return "\n".join(lines)

    def _format_category_article(self, article: dict[str, Any]) -> str:
        """Format an article for category sections."""
        title = article.get("title", "Untitled")
        url = article.get("url", "#")
        source = article.get("source", "Unknown")
        summary = article.get("summary", "")
        source_type = article.get("source_type", "news")

        lines = [f"### [{title}]({url})"]

        # Add metadata based on source type
        if source_type == "paper":
            author = article.get("author", "")
            if author:
                lines.append(f"**Authors**: {author} | **Source**: {source}")
            else:
                lines.append(f"**Source**: {source}")
        else:
            lines.append(f"**Source**: {source}")

        lines.append("")

        if summary:
            lines.append(summary)

        return "\n".join(lines)

    def save(
        self,
        content: str,
        date: datetime | None = None,
        filename: str | None = None,
    ) -> Path:
        """
        Save Markdown content to file.

        Args:
            content: Markdown content to save
            date: Date for filename (defaults to today)
            filename: Custom filename (overrides date-based name)

        Returns:
            Path to saved file
        """
        if date is None:
            date = datetime.now()

        if filename is None:
            filename = f"digest-{date.strftime('%Y-%m-%d')}.md"

        output_path = self.output_dir / filename
        output_path.write_text(content)

        return output_path

    def generate_and_save(
        self,
        articles: list[dict[str, Any]],
        date: datetime | None = None,
    ) -> Path:
        """
        Generate and save digest in one step.

        Args:
            articles: List of article dicts
            date: Date for the digest

        Returns:
            Path to saved file
        """
        content = self.generate(articles, date)
        return self.save(content, date)
