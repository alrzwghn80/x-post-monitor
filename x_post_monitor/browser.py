"""Reads the newest posts of a profile page with Selenium."""

import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait

from .models import Post

log = logging.getLogger(__name__)

POST = (By.CSS_SELECTOR, 'article[data-testid="tweet"]')
POST_TEXT = (By.CSS_SELECTOR, '[data-testid="tweetText"]')
POST_TIME = (By.CSS_SELECTOR, 'a[href*="/status/"] time')
SHOW_MORE = (By.CSS_SELECTOR, '[data-testid="tweet-text-show-more-link"]')


def create_driver(profile_dir: Path) -> webdriver.Chrome:
    """Open Chrome with its own profile, so a manual login survives restarts."""
    profile_dir.mkdir(parents=True, exist_ok=True)
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument(f"--user-data-dir={profile_dir.resolve()}")
    return webdriver.Chrome(options=options)


class ProfileReader:
    def __init__(
        self,
        driver: webdriver.Chrome,
        base_url: str = "https://x.com",
        max_scrolls: int = 7,
        load_timeout: float = 20,
        scroll_pause: float = 1.5,
    ) -> None:
        self._driver = driver
        self._base_url = base_url
        self._max_scrolls = max_scrolls
        self._load_timeout = load_timeout
        self._scroll_pause = scroll_pause

    def recent_posts(self, username: str, max_age: timedelta) -> list[Post]:
        """Collect posts while scrolling; stop as soon as the page gets too old."""
        self._driver.get(f"{self._base_url}/{username}")
        try:
            WebDriverWait(self._driver, self._load_timeout).until(
                lambda driver: driver.find_elements(*POST)
            )
        except TimeoutException:
            log.warning("@%s: no posts loaded (logged out, private or empty)", username)
            return []

        oldest_wanted = datetime.now(timezone.utc) - max_age
        found: dict[str, Post] = {}
        for step in range(self._max_scrolls + 1):
            # X drops off-screen posts from the page, so read at every step.
            visible = self._read_visible()
            found.update((post.link, post) for post in visible)
            # The first post may be pinned and old, so judge by the last one.
            if visible and visible[-1].published_at < oldest_wanted:
                break
            if step < self._max_scrolls:
                self._driver.execute_script("window.scrollBy(0, window.innerHeight);")
                time.sleep(self._scroll_pause)
        return [post for post in found.values() if post.published_at >= oldest_wanted]

    def _read_visible(self) -> list[Post]:
        posts = (_optional(_parse, card) for card in self._driver.find_elements(*POST))
        return [post for post in posts if post]


def _optional[T](read: Callable[[WebElement], T], element: WebElement) -> T | None:
    """X re-renders cards at any moment; a vanished element is simply skipped."""
    try:
        return read(element)
    except (NoSuchElementException, StaleElementReferenceException):
        return None


def _parse(card: WebElement) -> Post:
    # The first timestamp belongs to the post itself, later ones to quoted posts.
    stamp = card.find_element(*POST_TIME)
    link = stamp.find_element(By.XPATH, "./ancestor::a[1]").get_attribute("href") or ""
    published_at = datetime.fromisoformat(stamp.get_attribute("datetime") or "")
    for button in card.find_elements(*SHOW_MORE):
        card.parent.execute_script("arguments[0].click();", button)
    text = _optional(lambda c: c.find_element(*POST_TEXT).text, card) or ""
    author = link.split("/status/")[0].rsplit("/", 1)[-1]
    return Post(author=author, text=text, link=link, published_at=published_at)
