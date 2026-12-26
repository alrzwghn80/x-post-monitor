"""Runs the real reader in headless Chrome against a local imitation of a profile page."""

from datetime import datetime, timedelta, timezone

import pytest
from selenium import webdriver
from selenium.common.exceptions import WebDriverException

from x_post_monitor.browser import ProfileReader

CARD = """
<article data-testid="tweet" style="height:600px">
  <a role="link" href="https://x.com/{author}/status/{number}">
    <time datetime="{time}"></time>
  </a>
  {body}
</article>
"""


def card(number, hours, body="", author="alice"):
    moment = datetime.now(timezone.utc) - timedelta(hours=hours)
    stamp = moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return CARD.format(number=number, time=stamp, body=body, author=author)


@pytest.fixture(scope="module")
def driver():
    options = webdriver.ChromeOptions()
    for argument in ("--headless=new", "--no-sandbox", "--window-size=1000,800"):
        options.add_argument(argument)
    try:
        driver = webdriver.Chrome(options=options)
    except WebDriverException as error:
        pytest.skip(f"Chrome is not available: {error.msg}")
    yield driver
    driver.quit()


def read(driver, tmp_path, *cards, **options):
    (tmp_path / "alice").write_text("", encoding="utf-8")
    page = tmp_path / "alice.html"
    page.write_text(f"<!doctype html><meta charset=utf-8>{''.join(cards)}", encoding="utf-8")
    reader = ProfileReader(
        driver, base_url=tmp_path.as_uri(), scroll_pause=0.05, load_timeout=2, **options
    )
    return reader.recent_posts("alice.html", timedelta(hours=2))


def text(value):
    return f'<div data-testid="tweetText">{value}</div>'


def test_reads_recent_posts_despite_an_old_pinned_one(driver, tmp_path):
    posts = read(
        driver,
        tmp_path,
        card(1, 900, text("pinned")),
        card(2, 0.5, text("سلام @Recallnet")),
        card(3, 1),
        card(4, 30, text("old")),
    )
    assert [post.link[-1] for post in posts] == ["2", "3"]
    assert posts[0].text == "سلام @Recallnet"
    assert posts[1].text == ""  # picture-only post


def test_quoted_post_does_not_replace_the_outer_one(driver, tmp_path):
    inner_time = '<time datetime="2020-01-01T00:00:00Z"></time>'
    quoted = text("outer") + f'<a href="https://x.com/bob/status/9">{inner_time}</a>'
    (post,) = read(driver, tmp_path, card(5, 0.1, quoted))
    assert (post.author, post.text, post.link[-1]) == ("alice", "outer", "5")


def test_long_post_is_expanded(driver, tmp_path):
    body = (
        '<div data-testid="tweetText" id="t">short</div>'
        '<button data-testid="tweet-text-show-more-link" '
        "onclick=\"document.getElementById('t').textContent='the full text'\">more</button>"
    )
    (post,) = read(driver, tmp_path, card(6, 0.1, body))
    assert post.text == "the full text"


def test_posts_removed_while_scrolling_are_kept(driver, tmp_path):
    script = """<script>addEventListener('scroll', () => {
        const first = document.querySelector('article');
        if (first && first.getBoundingClientRect().bottom < 0)
            first.replaceChildren();
    })</script>"""
    cards = [card(number, number / 10, text(number)) for number in range(1, 8)]
    posts = read(driver, tmp_path, *cards, script)
    assert len(posts) == 7


def test_page_without_posts(driver, tmp_path):
    assert read(driver, tmp_path, "<p>Log in</p>") == []
