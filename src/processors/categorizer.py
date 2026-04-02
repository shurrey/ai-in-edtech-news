"""Article categorization using Claude API."""

import json
from typing import Any

import anthropic

from ..collectors.base import Article
from ..config import APIKeys


CATEGORIZATION_PROMPT = """Categorize each article into ONE of these categories:

1. "Breaking News" - Major announcements, product launches, significant developments happening now
2. "Research & Papers" - Academic research, studies, white papers, scientific findings
3. "Industry & Products" - Company news, product updates, business developments, tools
4. "Policy & Institutional" - Government policy, institutional decisions, regulations, guidelines
5. "Opinion & Analysis" - Op-eds, analysis pieces, expert commentary, predictions
6. "Social Discussion" - Community discussions, social media trends, user experiences

For each article, respond with a JSON array:
[
  {"index": 0, "category": "Research & Papers"},
  {"index": 1, "category": "Industry & Products"}
]

Articles to categorize:
"""


class Categorizer:
    """Categorizes articles using Claude API."""

    VALID_CATEGORIES = {
        "Breaking News",
        "Research & Papers",
        "Industry & Products",
        "Policy & Institutional",
        "Opinion & Analysis",
        "Social Discussion",
    }

    def __init__(self, api_keys: APIKeys, model: str = "claude-sonnet-4-20250514"):
        """
        Initialize categorizer.

        Args:
            api_keys: API keys including Anthropic key
            model: Claude model to use
        """
        self.client = anthropic.Anthropic(api_key=api_keys.anthropic)
        self.model = model

    async def categorize_articles(
        self,
        articles: list[Article],
        batch_size: int = 10,
    ) -> list[tuple[Article, str]]:
        """
        Categorize a list of articles.

        Args:
            articles: Articles to categorize
            batch_size: Number of articles per API call

        Returns:
            List of (article, category) tuples
        """
        results = []

        for i in range(0, len(articles), batch_size):
            batch = articles[i:i + batch_size]
            batch_results = await self._categorize_batch(batch)
            results.extend(batch_results)

        return results

    async def _categorize_batch(
        self,
        articles: list[Article],
    ) -> list[tuple[Article, str]]:
        """Categorize a batch of articles."""
        # Build article descriptions
        article_texts = []
        for idx, article in enumerate(articles):
            text = f"""
Article {idx}:
Title: {article.title}
Source: {article.source} (type: {article.source_type})
"""
            if article.raw_content:
                content = article.raw_content[:300]
                text += f"Preview: {content}..."
            article_texts.append(text)

        prompt = CATEGORIZATION_PROMPT + "\n".join(article_texts)

        try:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=512,
                messages=[{"role": "user", "content": prompt}],
            )

            response_text = message.content[0].text
            categories = self._parse_categories(response_text)

            results = []
            for article in articles:
                idx = articles.index(article)
                category = categories.get(idx, self._default_category(article))
                results.append((article, category))

            return results

        except Exception as e:
            print(f"Error categorizing batch: {e}")
            return [(article, self._default_category(article)) for article in articles]

    def _parse_categories(self, response: str) -> dict[int, str]:
        """Parse Claude's JSON response into categories dict."""
        categories = {}

        try:
            start = response.find("[")
            end = response.rfind("]") + 1

            if start >= 0 and end > start:
                json_str = response[start:end]
                parsed = json.loads(json_str)

                for item in parsed:
                    idx = item.get("index", -1)
                    category = item.get("category", "")

                    if idx >= 0 and category in self.VALID_CATEGORIES:
                        categories[idx] = category

        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"Error parsing categories: {e}")

        return categories

    def _default_category(self, article: Article) -> str:
        """Determine default category based on source type."""
        type_mapping = {
            "paper": "Research & Papers",
            "social": "Social Discussion",
            "institutional": "Policy & Institutional",
            "news": "Industry & Products",
        }
        return type_mapping.get(article.source_type, "Industry & Products")
