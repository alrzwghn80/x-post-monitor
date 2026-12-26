from datetime import datetime, timedelta, timezone

import pytest
import requests

from x_post_monitor import telegram
from x_post_monitor.config import ConfigError, load_settings, read_accounts
from x_post_monitor.filters import is_recent, matches_keywords
from x_post_monitor.models import Post
from x_post_monitor.monitor import Monitor
from x_post_monitor.storage import DeliveryStore
from x_post_monitor.telegram import TelegramNotifier, format_alert

NOW = datetime.now(timezone.utc)


def make_post(text="hello @Recallnet", minutes=5, number=1):
    return Post(
        "alice", text, f"https://x.com/alice/status/{number}", NOW - timedelta(minutes=minutes)
    )


class FakeReader:
    def __init__(self, posts):
        self.posts = posts

    def recent_posts(self, username, max_age):
        return self.posts


class FakeNotifier:
    def __init__(self, failing=()):
        self.failing = set(failing)
        self.sent = []

    def send(self, chat_id, text):
        if chat_id in self.failing:
            return False
        self.sent.append((chat_id, text))
        return True


@pytest.fixture
def store(tmp_path):
    store = DeliveryStore(tmp_path / "db.sqlite3")
    yield store
    store.close()


def make_monitor(posts, notifier, store, keywords=("@recallnet",)):
    return Monitor(
        FakeReader(posts), notifier, store, ["1", "2"], keywords, timedelta(hours=2)
    )


def test_keywords_ignore_case_and_empty_list_accepts_all():
    assert matches_keywords("gm @RecallNet", ["@recallnet"])
    assert matches_keywords("gm @recallnet", ["@RecallNet"])
    assert not matches_keywords("gm", ["@recallnet"])
    assert matches_keywords("", [])


def test_age_limit():
    assert is_recent(make_post(minutes=119), NOW, timedelta(hours=2))
    assert not is_recent(make_post(minutes=120), NOW, timedelta(hours=2))


def test_only_relevant_posts_are_sent_and_only_once(store):
    posts = [make_post(), make_post("unrelated", number=2), make_post(minutes=500, number=3)]
    notifier = FakeNotifier()
    monitor = make_monitor(posts, notifier, store)
    assert monitor.check("alice") == 2
    assert monitor.check("alice") == 0
    assert [chat for chat, _ in notifier.sent] == ["1", "2"]


def test_failed_chat_is_retried_without_repeating_the_other(store):
    notifier = FakeNotifier(failing=["2"])
    monitor = make_monitor([make_post()], notifier, store)
    assert monitor.check("alice") == 1
    notifier.failing.clear()
    assert monitor.check("alice") == 1
    assert [chat for chat, _ in notifier.sent] == ["1", "2"]


def test_deliveries_survive_a_restart(tmp_path):
    first = DeliveryStore(tmp_path / "db.sqlite3")
    first.mark_sent("link", "1")
    first.close()
    second = DeliveryStore(tmp_path / "db.sqlite3")
    assert second.was_sent("link", "1")
    assert not second.was_sent("link", "2")
    second.close()


def test_alert_escapes_html():
    post = Post("a<b", "", "https://x.com/a/status/1?x=1&y=2", NOW)
    assert "a&lt;b" in format_alert(post)
    assert "&amp;y=2" in format_alert(post)


class FakeSession:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = 0

    def post(self, url, json, timeout):
        self.calls += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        response = requests.Response()
        response.status_code, response._content = answer
        return response


@pytest.fixture
def sleeps(monkeypatch):
    recorded = []
    monkeypatch.setattr(telegram.time, "sleep", recorded.append)
    return recorded


def test_rate_limit_waits_as_long_as_telegram_asks(sleeps):
    session = FakeSession((429, b'{"parameters": {"retry_after": 7}}'), (200, b"{}"))
    assert TelegramNotifier("token", session).send("1", "hi")
    assert sleeps == [7]


def test_bad_request_is_not_retried(sleeps):
    session = FakeSession((400, b"{}"))
    assert not TelegramNotifier("token", session).send("1", "hi")
    assert session.calls == 1


def test_network_error_never_logs_the_token(sleeps, caplog):
    error = requests.ConnectionError("https://api.telegram.org/botSECRET/sendMessage")
    session = FakeSession(error, error, error)
    assert not TelegramNotifier("SECRET", session).send("1", "hi")
    assert session.calls == 3
    assert "SECRET" not in caplog.text


def test_account_list(tmp_path):
    path = tmp_path / "list.txt"
    path.write_text("\ufeff@alice\n\n# note\nbob # friend\nAlice\n", encoding="utf-8")
    assert read_accounts(path) == ["alice", "bob"]
    path.write_text("# nothing\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        read_accounts(path)


def test_settings(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TELEGRAM_CHAT_IDS", "1, 2")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    with pytest.raises(ConfigError, match="TELEGRAM_BOT_TOKEN"):
        load_settings()
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    assert load_settings().chat_ids == ("1", "2")
    monkeypatch.setenv("MAX_AGE_HOURS", "nan")
    with pytest.raises(ConfigError, match="MAX_AGE_HOURS"):
        load_settings()
