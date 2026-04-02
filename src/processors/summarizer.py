"""Article summarization using Claude API."""

import anthropic

from ..collectors.base import Article
from ..config import APIKeys


SUMMARY_PROMPT = """Write a concise 2-3 sentence summary of this article for an AI in Education newsletter.

Focus on:
- What happened or was discovered
- Why it matters for educators, students, or the education sector
- Any immediate implications or actions

Keep it informative but accessible. Avoid jargon.

Article:
Title: {title}
Source: {source}
Content: {content}

Summary:"""


class Summarizer:
    """Generates article summaries using Claude API."""

    def __init__(self, api_keys: APIKeys, model: str = "claude-sonnet-4-20250514"):
        """
        Initialize summarizer.

        Args:
            api_keys: API keys including Anthropic key
            model: Claude model to use
        """
        self.client = anthropic.Anthropic(api_key=api_keys.anthropic)
        self.model = model

    async def summarize_article(self, article: Article) -> str:
        """
        Generate a summary for a single article.

        Args:
            article: Article to summarize

        Returns:
            Summary string
        """
        content = article.raw_content or article.title

        prompt = SUMMARY_PROMPT.format(
            title=article.title,
            source=article.source,
            content=content[:2000],  # Limit content length
        )

        try:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=256,
                messages=[{"role": "user", "content": prompt}],
            )

            return message.content[0].text.strip()

        except Exception as e:
            print(f"Error summarizing article: {e}")
            # Return truncated content as fallback
            return content[:200] + "..." if len(content) > 200 else content

    async def summarize_articles(
        self,
        articles: list[Article],
    ) -> list[tuple[Article, str]]:
        """
        Generate summaries for multiple articles.

        Args:
            articles: Articles to summarize

        Returns:
            List of (article, summary) tuples
        """
        results = []

        for article in articles:
            summary = await self.summarize_article(article)
            results.append((article, summary))

        return results

    async def batch_summarize(
        self,
        articles: list[Article],
        batch_size: int = 5,
    ) -> list[tuple[Article, str]]:
        """
        Batch summarize articles for efficiency.

        Uses a single API call to summarize multiple articles.

        Args:
            articles: Articles to summarize
            batch_size: Articles per API call

        Returns:
            List of (article, summary) tuples
        """
        results = []

        for i in range(0, len(articles), batch_size):
            batch = articles[i:i + batch_size]
            batch_results = await self._summarize_batch(batch)
            results.extend(batch_results)

        return results

    async def _summarize_batch(
        self,
        articles: list[Article],
    ) -> list[tuple[Article, str]]:
        """Summarize a batch of articles in one API call."""
        # Build batch prompt
        article_sections = []
        for idx, article in enumerate(articles):
            content = article.raw_content or article.title
            section = f"""
---
Article {idx + 1}:
Title: {article.title}
Source: {article.source}
Content: {content[:1000]}
---"""
            article_sections.append(section)

        prompt = f"""Write concise 2-3 sentence summaries for each of these articles about AI in Education.

For each article, explain what happened and why it matters for educators or students.

{"".join(article_sections)}

Respond with numbered summaries matching the article numbers:

1. [Summary for Article 1]
2. [Summary for Article 2]
..."""

        try:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )

            response = message.content[0].text
            summaries = self._parse_summaries(response, len(articles))

            return list(zip(articles, summaries))

        except Exception as e:
            print(f"Error batch summarizing: {e}")
            # Fall back to individual summaries
            return await self.summarize_articles(articles)

    def _parse_summaries(self, response: str, count: int) -> list[str]:
        """Parse numbered summaries from response."""
        summaries = []
        lines = response.strip().split("\n")

        current_summary = []
        current_num = 0

        for line in lines:
            # Check if line starts with a number
            stripped = line.strip()
            if stripped and stripped[0].isdigit() and "." in stripped[:3]:
                # Save previous summary if exists
                if current_summary:
                    summaries.append(" ".join(current_summary).strip())
                    current_summary = []

                # Start new summary (remove number prefix)
                parts = stripped.split(".", 1)
                if len(parts) > 1:
                    current_summary.append(parts[1].strip())
                current_num += 1
            elif current_summary or stripped:
                current_summary.append(stripped)

        # Add last summary
        if current_summary:
            summaries.append(" ".join(current_summary).strip())

        # Pad with empty strings if needed
        while len(summaries) < count:
            summaries.append("")

        return summaries[:count]
