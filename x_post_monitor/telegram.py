"""Small Telegram Bot API client."""

import html
import logging
import time

import requests

from .models import Post

log = logging.getLogger(__name__)


def format_alert(post: Post) -> str:
    local_time = post.published_at.astimezone().strftime("%H:%M")
    return f"🔔 <b>@{html.escape(post.author)}</b> | {local_time}\n{html.escape(post.link)}"


class TelegramNotifier:
    MAX_ATTEMPTS = 3

    def __init__(self, bot_token: str, session: requests.Session | None = None) -> None:
        self._url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        self._session = session or requests.Session()

    def send(self, chat_id: str, text: str) -> bool:
        """Return True once Telegram accepts the message."""
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            delay = 2**attempt
            try:
                response = self._session.post(self._url, json=payload, timeout=15)
            except requests.RequestException as error:
                # The exception text contains the URL, and with it the bot token.
                log.warning("Telegram request failed: %s", type(error).__name__)
            else:
                if response.ok:
                    return True
                log.warning("Telegram answered HTTP %s", response.status_code)
                if response.status_code == 429:
                    delay = _retry_after(response, delay)
                elif response.status_code < 500:
                    return False  # wrong chat id or token: a retry cannot help
            if attempt < self.MAX_ATTEMPTS:
                time.sleep(delay)
        return False


def _retry_after(response: requests.Response, default: int) -> int:
    try:
        return int(response.json()["parameters"]["retry_after"])
    except (ValueError, KeyError, TypeError):
        return default
