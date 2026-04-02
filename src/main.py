"""Main entry point for the AI in EdTech News Aggregator."""

import argparse
import asyncio
import sys
from datetime import datetime

from .config import get_config, Config
from .database import get_database, Database
from .collectors import (
    RSSCollector,
    ArxivCollector,
    RedditCollector,
    SemanticScholarCollector,
)
from .collectors.base import Article
from .collectors.linkedin_collector import LinkedInCollector
from .processors import Deduplicator, RelevanceScorer, Categorizer, Summarizer
from .generators import MarkdownGenerator


async def collect_all(config: Config) -> list[Article]:
    """Collect articles from all sources."""
    print("Starting collection...")

    collectors = [
        RSSCollector(config.rss_feeds),
        ArxivCollector(config.arxiv),
        RedditCollector(config.reddit, config.api_keys),
        SemanticScholarCollector(config.semantic_scholar, config.api_keys),
        LinkedInCollector(enabled=False),  # Disabled by default
    ]

    all_articles = []

    # Run collectors concurrently
    tasks = [collector.collect() for collector in collectors]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    for collector, result in zip(collectors, results):
        if isinstance(result, Exception):
            print(f"  Error in {collector.name}: {result}")
        else:
            print(f"  {collector.name}: collected {len(result)} articles")
            all_articles.extend(result)

    print(f"Total collected: {len(all_articles)} articles")
    return all_articles


def deduplicate_and_store(
    articles: list[Article],
    db: Database,
    config: Config,
) -> list[int]:
    """Deduplicate articles and store in database."""
    print("Deduplicating and storing articles...")

    deduplicator = Deduplicator(db, config.processing.dedup_threshold)
    unique_articles = deduplicator.deduplicate_batch(articles)

    print(f"  Unique articles after dedup: {len(unique_articles)}")

    # Store in database
    article_ids = []
    for article in unique_articles:
        article_id = db.insert_article(
            source=article.source,
            source_type=article.source_type,
            title=article.title,
            url=article.url,
            author=article.author,
            published_date=article.published_date,
            raw_content=article.raw_content,
            metadata=article.metadata,
        )
        if article_id:
            article_ids.append(article_id)

    print(f"  New articles stored: {len(article_ids)}")
    return article_ids


async def process_articles(db: Database, config: Config) -> None:
    """Score, categorize, and summarize unprocessed articles."""
    print("Processing articles with Claude API...")

    # Get unprocessed articles
    unprocessed = db.get_unprocessed_articles(limit=100)

    if not unprocessed:
        print("  No new articles to process")
        return

    print(f"  Processing {len(unprocessed)} articles...")

    # Convert to Article objects for processing
    articles = []
    for row in unprocessed:
        articles.append(Article(
            title=row["title"],
            url=row["url"],
            source=row["source"],
            source_type=row["source_type"],
            author=row.get("author"),
            raw_content=row.get("raw_content"),
            id=row["id"],
        ))

    # Score relevance
    print("  Scoring relevance...")
    scorer = RelevanceScorer(config.api_keys)
    scored = await scorer.score_articles(articles, config.processing.batch_size)

    # Filter by minimum relevance
    relevant = [(a, s, r) for a, s, r in scored if s >= config.scoring.min_relevance]
    print(f"  Relevant articles (>={config.scoring.min_relevance}): {len(relevant)}")

    if not relevant:
        return

    relevant_articles = [a for a, s, r in relevant]

    # Categorize
    print("  Categorizing...")
    categorizer = Categorizer(config.api_keys)
    categorized = await categorizer.categorize_articles(
        relevant_articles, config.processing.batch_size
    )

    # Summarize (only top articles to save tokens)
    print("  Summarizing top articles...")
    top_articles = sorted(
        [(a, s) for a, s, r in relevant],
        key=lambda x: x[1],
        reverse=True,
    )[:config.scoring.total_items]

    summarizer = Summarizer(config.api_keys)
    summarized = await summarizer.batch_summarize(
        [a for a, s in top_articles], config.processing.batch_size
    )

    # Build lookup dicts
    score_lookup = {a.id: (s, r) for a, s, r in relevant}
    category_lookup = {a.id: c for a, c in categorized}
    summary_lookup = {a.id: s for a, s in summarized}

    # Update database
    print("  Updating database...")
    for article in relevant_articles:
        score, reason = score_lookup.get(article.id, (0.5, ""))
        category = category_lookup.get(article.id, "Industry & Products")
        summary = summary_lookup.get(article.id, "")

        db.update_article_scoring(
            article_id=article.id,
            relevance_score=score,
            category=category,
            summary=summary,
        )

    print("  Processing complete")


def generate_digest(db: Database, config: Config, dry_run: bool = False) -> str | None:
    """Generate the daily digest."""
    print("Generating digest...")

    today = datetime.now().strftime("%Y-%m-%d")

    # Get articles collected since last digest (or last 7 days if first run)
    last_digest = db.get_last_digest_date()
    if last_digest:
        print(f"  Last digest: {last_digest}")
    else:
        print("  No previous digest found, using last 7 days")

    top_articles = db.get_top_articles(
        min_score=config.scoring.min_relevance,
        limit=config.scoring.total_items,
        since_last_digest=True,
        fallback_days=7,
    )

    if not top_articles:
        print("  No articles available for digest")
        return None

    print(f"  Selected {len(top_articles)} articles for digest")

    # Generate markdown
    generator = MarkdownGenerator(config.scoring)
    content = generator.generate(top_articles)

    if dry_run:
        print("\n" + "=" * 60)
        print("DRY RUN - Preview:")
        print("=" * 60)
        print(content)
        print("=" * 60)
        return content

    # Save to file
    output_path = generator.save(content)
    print(f"  Saved to: {output_path}")

    # Mark articles as included
    for article in top_articles:
        db.mark_included_in_digest(article["id"], today)

    return content


async def run_pipeline(dry_run: bool = False) -> None:
    """Run the full collection and processing pipeline."""
    print("\n" + "=" * 60)
    print("AI in EdTech News Aggregator")
    print(f"Run started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60 + "\n")

    # Load configuration
    config = get_config()

    # Validate API keys
    missing = config.api_keys.validate()
    if missing:
        print(f"ERROR: Missing required API keys: {', '.join(missing)}")
        print("Please set them in config/.env")
        sys.exit(1)

    # Initialize database
    db = get_database()

    # Step 1: Collect from all sources
    articles = await collect_all(config)

    # Step 2: Deduplicate and store
    if articles:
        deduplicate_and_store(articles, db, config)

    # Step 3: Process with Claude API
    await process_articles(db, config)

    # Step 4: Generate digest
    generate_digest(db, config, dry_run=dry_run)

    # Step 5: Cleanup old articles
    deleted = db.cleanup_old_articles(days=30)
    if deleted:
        print(f"Cleaned up {deleted} old articles")

    print("\n" + "=" * 60)
    print("Run completed successfully")
    print("=" * 60)


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="AI in EdTech News Aggregator"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview digest without saving",
    )
    parser.add_argument(
        "--collect-only",
        action="store_true",
        help="Only collect articles, skip processing and digest",
    )
    parser.add_argument(
        "--digest-only",
        action="store_true",
        help="Only generate digest from existing articles",
    )

    args = parser.parse_args()

    if args.digest_only:
        config = get_config()
        db = get_database()
        generate_digest(db, config, dry_run=args.dry_run)
    elif args.collect_only:
        config = get_config()
        db = get_database()
        articles = asyncio.run(collect_all(config))
        if articles:
            deduplicate_and_store(articles, db, config)
    else:
        asyncio.run(run_pipeline(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
