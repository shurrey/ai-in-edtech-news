# AI in EdTech News Aggregator

A Python-based agentic system that runs daily to aggregate, filter, and summarize AI in education news from multiple sources. It generates a curated Markdown digest with top stories and categorized sections.

## Features

- **Multi-source collection**: RSS feeds, arXiv papers, Semantic Scholar, Reddit discussions
- **AI-powered processing**: Claude API for relevance scoring, categorization, and summarization
- **Smart deduplication**: URL matching, content hashing, and fuzzy title matching
- **Daily digests**: Top 5 stories by importance + categorized sections
- **Local scheduling**: macOS launchd or cron for daily automation

## Setup

### 1. Create virtual environment

```bash
cd ai-in-edtech-news
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
cp config/.env.example config/.env
```

Edit `config/.env` and add your API keys:

```
ANTHROPIC_API_KEY=your_key_here
REDDIT_CLIENT_ID=your_reddit_client_id
REDDIT_CLIENT_SECRET=your_reddit_secret
```

**Required**: `ANTHROPIC_API_KEY`

**Optional**: Reddit credentials (for social discussions), Semantic Scholar API key (for higher rate limits)

### 3. Test the pipeline

```bash
# Preview without saving
python -m src.main --dry-run

# Run full pipeline
python -m src.main
```

## Usage

### Manual run

```bash
# Full pipeline: collect, process, generate digest
python -m src.main

# Only collect articles (skip processing)
python -m src.main --collect-only

# Only generate digest from existing data
python -m src.main --digest-only

# Preview digest without saving
python -m src.main --dry-run
```

### Scheduled daily run (macOS)

```bash
# Install launchd agent (runs daily at 6 AM)
./scripts/install_launchd.sh

# Run manually
launchctl start com.aiedtech.newsaggregator

# View logs
tail -f logs/launchd-out.log

# Disable
launchctl unload ~/Library/LaunchAgents/com.aiedtech.newsaggregator.plist
```

### Cron alternative

```bash
# Edit crontab
crontab -e

# Add line (runs at 6 AM daily):
0 6 * * * /path/to/ai-in-edtech-news/scripts/run_daily.sh
```

## Output

Digests are saved to `output/digests/` with filenames like `digest-2026-01-09.md`.

Example output structure:

```markdown
# AI in Education Daily Digest
**January 9, 2026**

---

## Top Stories

### 1. [Major AI Tutoring Breakthrough Announced](https://...)
**Source**: EdSurge | **Published**: Jan 9, 2026

Summary of the story and why it matters for educators...

---

## Research & Papers

### [Adaptive Learning Systems: A Meta-Analysis](https://...)
**Authors**: Smith et al. | **Source**: arXiv

Summary of research findings...

---

## Industry & Products
...

## Social Discussion
...
```

## Configuration

Edit `config/sources.yaml` to customize:

- RSS feeds to monitor
- Reddit subreddits
- arXiv categories and keywords
- Semantic Scholar search terms
- Scoring thresholds
- Number of items per digest

## Data Sources

| Source | Type | Notes |
|--------|------|-------|
| EdSurge, THE Journal, eSchool News | RSS | EdTech news |
| Inside Higher Ed, Chronicle | RSS | Higher education |
| MIT Tech Review, Wired, Verge | RSS | Tech news |
| arXiv | API | Academic papers |
| Semantic Scholar | API | Research papers |
| Reddit | API | Community discussions |
| EDUCAUSE, Brookings | RSS | Institutional research |

## Estimated Costs

- **Claude API**: ~$0.50-1.00/day (40K tokens)
- **Other APIs**: Free tier sufficient

## Project Structure

```
ai-in-edtech-news/
├── src/
│   ├── main.py           # Entry point
│   ├── config.py         # Configuration
│   ├── database.py       # SQLite operations
│   ├── collectors/       # Source collectors
│   ├── processors/       # AI processing
│   └── generators/       # Output generation
├── config/
│   ├── sources.yaml      # Source configuration
│   └── .env              # API keys
├── data/                 # SQLite database
├── output/digests/       # Generated digests
├── scripts/              # Scheduling scripts
└── logs/                 # Run logs
```

## License

MIT
