"""Ties the parts together: read, filter, notify, remember."""

import logging
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from typing import Protocol

from .filters import is_relevant
from .models import Post
from .telegram import format_alert

log = logging.getLogger(__name__)


class Reader(Protocol):
    def recent_posts(self, username: str, max_age: timedelta) -> list[Post]: ...


class Notifier(Protocol):
    def send(self, chat_id: str, text: str) -> bool: ...


class Store(Protocol):
    def was_sent(self, link: str, chat_id: str) -> bool: ...
    def mark_sent(self, link: str, chat_id: str) -> None: ...


class Monitor:
    def __init__(
        self,
        reader: Reader,
        notifier: Notifier,
        store: Store,
        chat_ids: Sequence[str],
        keywords: Sequence[str],
        max_age: timedelta,
    ) -> None:
        self._reader = reader
        self._notifier = notifier
        self._store = store
        self._chat_ids = chat_ids
        self._keywords = keywords
        self._max_age = max_age

    def check(self, username: str) -> int:
        """Check one account and return the number of messages delivered."""
        now = datetime.now(timezone.utc)
        posts = self._reader.recent_posts(username, self._max_age)
        relevant = [
            post for post in posts if is_relevant(post, now, self._max_age, self._keywords)
        ]
        delivered = sum(
            self._deliver(post, chat_id)
            for post in sorted(relevant, key=lambda post: post.published_at)
            for chat_id in self._chat_ids
        )
        log.info("@%s: %d matching, %d delivered", username, len(relevant), delivered)
        return delivered

    def _deliver(self, post: Post, chat_id: str) -> bool:
        if self._store.was_sent(post.link, chat_id):
            return False
        if not self._notifier.send(chat_id, format_alert(post)):
            return False  # not remembered, so the next round tries again
        self._store.mark_sent(post.link, chat_id)
        return True
