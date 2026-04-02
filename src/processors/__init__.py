"""Article processors for filtering, scoring, and summarization."""

from .deduplicator import Deduplicator
from .relevance import RelevanceScorer
from .categorizer import Categorizer
from .summarizer import Summarizer

__all__ = [
    "Deduplicator",
    "RelevanceScorer",
    "Categorizer",
    "Summarizer",
]
