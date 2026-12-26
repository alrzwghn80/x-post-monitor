"""Remembers which post was delivered to which chat, so alerts never repeat."""

import sqlite3
from pathlib import Path


class DeliveryStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Several watch lists may share the file, so wait for a busy database.
        self._db = sqlite3.connect(path, timeout=30)
        with self._db:
            self._db.execute(
                """
                CREATE TABLE IF NOT EXISTS deliveries (
                    link    TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (link, chat_id)
                )
                """
            )

    def was_sent(self, link: str, chat_id: str) -> bool:
        row = self._db.execute(
            "SELECT 1 FROM deliveries WHERE link = ? AND chat_id = ?", (link, chat_id)
        ).fetchone()
        return row is not None

    def mark_sent(self, link: str, chat_id: str) -> None:
        with self._db:
            self._db.execute(
                "INSERT OR IGNORE INTO deliveries (link, chat_id) VALUES (?, ?)",
                (link, chat_id),
            )

    def close(self) -> None:
        self._db.close()
