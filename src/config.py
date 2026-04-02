"""Configuration management for the AI in EdTech News Aggregator."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output" / "digests"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class APIKeys:
    """API keys loaded from environment."""
    anthropic: str = ""
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "AIEdTechNewsBot/1.0"
    semantic_scholar: str = ""

    @classmethod
    def from_env(cls) -> "APIKeys":
        """Load API keys from environment variables."""
        # Load .env file if it exists
        env_file = CONFIG_DIR / ".env"
        if env_file.exists():
            load_dotenv(env_file)

        return cls(
            anthropic=os.getenv("ANTHROPIC_API_KEY", ""),
            reddit_client_id=os.getenv("REDDIT_CLIENT_ID", ""),
            reddit_client_secret=os.getenv("REDDIT_CLIENT_SECRET", ""),
            reddit_user_agent=os.getenv("REDDIT_USER_AGENT", "AIEdTechNewsBot/1.0"),
            semantic_scholar=os.getenv("SEMANTIC_SCHOLAR_API_KEY", ""),
        )

    def validate(self) -> list[str]:
        """Return list of missing required API keys."""
        missing = []
        if not self.anthropic:
            missing.append("ANTHROPIC_API_KEY")
        return missing


@dataclass
class RSSFeed:
    """Configuration for a single RSS feed."""
    name: str
    url: str
    category: str


@dataclass
class RedditConfig:
    """Reddit collector configuration."""
    subreddits: list[str] = field(default_factory=list)
    time_filter: str = "day"
    sort: str = "top"
    limit_per_subreddit: int = 10
    min_score: int = 10


@dataclass
class ArxivConfig:
    """arXiv collector configuration."""
    categories: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    max_results: int = 50
    days_back: int = 1


@dataclass
class SemanticScholarConfig:
    """Semantic Scholar collector configuration."""
    fields_of_study: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    limit: int = 30
    days_back: int = 7


@dataclass
class ScoringConfig:
    """Scoring and selection configuration."""
    min_relevance: float = 0.5
    top_stories_count: int = 5
    total_items: int = 15
    categories: list[str] = field(default_factory=list)


@dataclass
class ProcessingConfig:
    """Processing pipeline configuration."""
    dedup_threshold: float = 0.85
    batch_size: int = 10
    max_concurrent_requests: int = 5


@dataclass
class Config:
    """Main configuration container."""
    api_keys: APIKeys
    rss_feeds: list[RSSFeed]
    reddit: RedditConfig
    arxiv: ArxivConfig
    semantic_scholar: SemanticScholarConfig
    scoring: ScoringConfig
    processing: ProcessingConfig

    @classmethod
    def load(cls, sources_path: Path | None = None) -> "Config":
        """Load configuration from YAML file and environment."""
        if sources_path is None:
            sources_path = CONFIG_DIR / "sources.yaml"

        # Load YAML configuration
        with open(sources_path) as f:
            data = yaml.safe_load(f)

        # Parse RSS feeds from all categories
        rss_feeds = []
        for category_feeds in data.get("rss_feeds", {}).values():
            for feed_data in category_feeds:
                rss_feeds.append(RSSFeed(
                    name=feed_data["name"],
                    url=feed_data["url"],
                    category=feed_data["category"],
                ))

        # Parse Reddit config
        reddit_data = data.get("reddit", {})
        reddit = RedditConfig(
            subreddits=reddit_data.get("subreddits", []),
            time_filter=reddit_data.get("time_filter", "day"),
            sort=reddit_data.get("sort", "top"),
            limit_per_subreddit=reddit_data.get("limit_per_subreddit", 10),
            min_score=reddit_data.get("min_score", 10),
        )

        # Parse arXiv config
        arxiv_data = data.get("arxiv", {})
        arxiv = ArxivConfig(
            categories=arxiv_data.get("categories", []),
            keywords=arxiv_data.get("keywords", []),
            max_results=arxiv_data.get("max_results", 50),
            days_back=arxiv_data.get("days_back", 1),
        )

        # Parse Semantic Scholar config
        scholar_data = data.get("semantic_scholar", {})
        semantic_scholar = SemanticScholarConfig(
            fields_of_study=scholar_data.get("fields_of_study", []),
            keywords=scholar_data.get("keywords", []),
            limit=scholar_data.get("limit", 30),
            days_back=scholar_data.get("days_back", 7),
        )

        # Parse scoring config
        scoring_data = data.get("scoring", {})
        scoring = ScoringConfig(
            min_relevance=scoring_data.get("min_relevance", 0.5),
            top_stories_count=scoring_data.get("top_stories_count", 5),
            total_items=scoring_data.get("total_items", 15),
            categories=scoring_data.get("categories", []),
        )

        # Parse processing config
        proc_data = data.get("processing", {})
        processing = ProcessingConfig(
            dedup_threshold=proc_data.get("dedup_threshold", 0.85),
            batch_size=proc_data.get("batch_size", 10),
            max_concurrent_requests=proc_data.get("max_concurrent_requests", 5),
        )

        return cls(
            api_keys=APIKeys.from_env(),
            rss_feeds=rss_feeds,
            reddit=reddit,
            arxiv=arxiv,
            semantic_scholar=semantic_scholar,
            scoring=scoring,
            processing=processing,
        )


def get_config() -> Config:
    """Get the application configuration."""
    return Config.load()
