"""Relevance scoring using Claude API."""

import json
from typing import Any

import anthropic

from ..collectors.base import Article
from ..config import APIKeys


RELEVANCE_PROMPT = """You are evaluating articles for relevance to "AI in Education" - the intersection of artificial intelligence and educational technology.

Score each article from 0.0 to 1.0 based on:
- 0.9-1.0: Directly about AI tools/research specifically for education (e.g., AI tutors, educational chatbots, AI in classrooms)
- 0.7-0.9: AI advances with clear educational implications (e.g., new LLM capabilities for learning, AI policy in schools)
- 0.5-0.7: General AI news relevant to education community (e.g., major AI releases educators should know about)
- 0.3-0.5: Tangentially related (e.g., general tech news that might affect education)
- 0.0-0.3: Not relevant (e.g., pure entertainment AI, unrelated tech)

Consider significance, impact, and novelty. Breaking news or research breakthroughs score higher.

Respond with a JSON array of objects, one per article:
[
  {"index": 0, "score": 0.85, "reason": "Direct AI tutoring tool announcement"},
  {"index": 1, "score": 0.45, "reason": "General LLM news with minor education relevance"}
]

Articles to evaluate:
"""


class RelevanceScorer:
    """Scores article relevance using Claude API."""

    def __init__(self, api_keys: APIKeys, model: str = "claude-sonnet-4-20250514"):
        """
        Initialize relevance scorer.

        Args:
            api_keys: API keys including Anthropic key
            model: Claude model to use for scoring
        """
        self.client = anthropic.Anthropic(api_key=api_keys.anthropic)
        self.model = model

    async def score_articles(
        self,
        articles: list[Article],
        batch_size: int = 10,
    ) -> list[tuple[Article, float, str]]:
        """
        Score a list of articles for relevance.

        Args:
            articles: Articles to score
            batch_size: Number of articles per API call

        Returns:
            List of (article, score, reason) tuples
        """
        results = []

        # Process in batches
        for i in range(0, len(articles), batch_size):
            batch = articles[i:i + batch_size]
            batch_results = await self._score_batch(batch)
            results.extend(batch_results)

        return results

    async def _score_batch(
        self,
        articles: list[Article],
    ) -> list[tuple[Article, float, str]]:
        """Score a batch of articles."""
        # Build article descriptions
        article_texts = []
        for idx, article in enumerate(articles):
            text = f"""
Article {idx}:
Title: {article.title}
Source: {article.source} ({article.source_type})
"""
            if article.raw_content:
                # Truncate content for API efficiency
                content = article.raw_content[:500]
                text += f"Content: {content}..."

            article_texts.append(text)

        prompt = RELEVANCE_PROMPT + "\n".join(article_texts)

        try:
            # Call Claude API (synchronous client, but we're in async context)
            message = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )

            # Parse response
            response_text = message.content[0].text
            scores = self._parse_scores(response_text)

            # Match scores to articles
            results = []
            for article in articles:
                idx = articles.index(article)
                score_data = scores.get(idx, {"score": 0.5, "reason": "Unable to score"})
                results.append((
                    article,
                    score_data["score"],
                    score_data["reason"],
                ))

            return results

        except Exception as e:
            print(f"Error scoring batch: {e}")
            # Return default scores on error
            return [(article, 0.5, "Scoring error") for article in articles]

    def _parse_scores(self, response: str) -> dict[int, dict[str, Any]]:
        """Parse Claude's JSON response into scores dict."""
        scores = {}

        try:
            # Find JSON array in response
            start = response.find("[")
            end = response.rfind("]") + 1

            if start >= 0 and end > start:
                json_str = response[start:end]
                parsed = json.loads(json_str)

                for item in parsed:
                    idx = item.get("index", -1)
                    if idx >= 0:
                        scores[idx] = {
                            "score": float(item.get("score", 0.5)),
                            "reason": item.get("reason", ""),
                        }
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"Error parsing scores: {e}")

        return scores
