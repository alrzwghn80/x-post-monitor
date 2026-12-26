"""Pure rules that decide whether a post is worth an alert."""

from collections.abc import Sequence
from datetime import datetime, timedelta

from .models import Post


def matches_keywords(text: str, keywords: Sequence[str]) -> bool:
    """Case-insensitive search. An empty keyword list accepts every post."""
    folded = text.casefold()
    return not keywords or any(word.casefold() in folded for word in keywords)


def is_recent(post: Post, now: datetime, max_age: timedelta) -> bool:
    return now - post.published_at < max_age


def is_relevant(
    post: Post, now: datetime, max_age: timedelta, keywords: Sequence[str]
) -> bool:
    return is_recent(post, now, max_age) and matches_keywords(post.text, keywords)
