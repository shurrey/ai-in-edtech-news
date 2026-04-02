"""Reddit collector for social discussion."""

import asyncio
from datetime import datetime

import praw
from praw.models import Submission

from .base import Article, BaseCollector
from ..config import RedditConfig, APIKeys


class RedditCollector(BaseCollector):
    """Collector for Reddit posts about AI in education."""

    def __init__(self, config: RedditConfig, api_keys: APIKeys):
        super().__init__(name="Reddit", source_type="social")
        self.config = config
        self.api_keys = api_keys
        self._reddit = None

    def _get_reddit(self) -> praw.Reddit | None:
        """Get or create Reddit client."""
        if self._reddit is not None:
            return self._reddit

        if not self.api_keys.reddit_client_id or not self.api_keys.reddit_client_secret:
            print("Reddit API credentials not configured")
            return None

        try:
            self._reddit = praw.Reddit(
                client_id=self.api_keys.reddit_client_id,
                client_secret=self.api_keys.reddit_client_secret,
                user_agent=self.api_keys.reddit_user_agent,
            )
            return self._reddit
        except Exception as e:
            print(f"Failed to create Reddit client: {e}")
            return None

    async def collect(self) -> list[Article]:
        """Collect top posts from configured subreddits."""
        reddit = self._get_reddit()
        if reddit is None:
            return []

        # Run synchronous Reddit API calls in executor
        loop = asyncio.get_event_loop()
        articles = await loop.run_in_executor(None, self._collect_sync, reddit)

        return articles

    def _collect_sync(self, reddit: praw.Reddit) -> list[Article]:
        """Synchronous collection logic."""
        articles = []
        seen_urls = set()

        for subreddit_name in self.config.subreddits:
            try:
                subreddit = reddit.subreddit(subreddit_name)

                # Get top posts from the configured time period
                if self.config.sort == "top":
                    posts = subreddit.top(
                        time_filter=self.config.time_filter,
                        limit=self.config.limit_per_subreddit,
                    )
                elif self.config.sort == "hot":
                    posts = subreddit.hot(limit=self.config.limit_per_subreddit)
                else:
                    posts = subreddit.new(limit=self.config.limit_per_subreddit)

                for post in posts:
                    # Filter by score
                    if post.score < self.config.min_score:
                        continue

                    # Skip duplicates (cross-posts)
                    if post.url in seen_urls:
                        continue
                    seen_urls.add(post.url)

                    # Filter for AI/education relevance
                    if not self._is_relevant(post):
                        continue

                    article = self._post_to_article(post, subreddit_name)
                    articles.append(article)

            except Exception as e:
                print(f"Error collecting from r/{subreddit_name}: {e}")

        return articles

    def _is_relevant(self, post: Submission) -> bool:
        """Check if post is relevant to AI in education."""
        # Keywords that indicate relevance
        ai_keywords = {
            "ai", "artificial intelligence", "machine learning", "ml",
            "chatgpt", "gpt", "claude", "llm", "large language model",
            "neural", "deep learning", "openai", "anthropic", "gemini",
        }
        edu_keywords = {
            "education", "school", "university", "college", "student",
            "teacher", "professor", "classroom", "learning", "teaching",
            "course", "curriculum", "academic", "tutor", "homework",
            "exam", "grade", "lecture", "degree",
        }

        text = f"{post.title} {post.selftext}".lower()

        has_ai = any(kw in text for kw in ai_keywords)
        has_edu = any(kw in text for kw in edu_keywords)

        # For education-focused subreddits, only need AI keywords
        edu_subreddits = {"edtech", "highereducation", "professors", "teachers"}
        if post.subreddit.display_name.lower() in edu_subreddits:
            return has_ai

        # For AI subreddits, need education keywords
        return has_ai and has_edu

    def _post_to_article(self, post: Submission, subreddit: str) -> Article:
        """Convert Reddit post to Article."""
        # Get post content
        content = post.selftext if post.is_self else ""

        # Handle link posts
        external_url = None
        if not post.is_self and post.url:
            external_url = post.url

        return Article(
            title=post.title,
            url=f"https://reddit.com{post.permalink}",
            source=f"r/{subreddit}",
            source_type="social",
            author=f"u/{post.author.name}" if post.author else None,
            published_date=datetime.fromtimestamp(post.created_utc),
            raw_content=content[:5000] if content else None,
            metadata={
                "subreddit": subreddit,
                "score": post.score,
                "num_comments": post.num_comments,
                "upvote_ratio": post.upvote_ratio,
                "is_self": post.is_self,
                "external_url": external_url,
                "flair": post.link_flair_text,
            },
        )
