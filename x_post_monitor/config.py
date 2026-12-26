"""Settings from environment variables (or a local .env file) and watch lists."""

import os
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(ValueError):
    """A setting is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    bot_token: str
    chat_ids: tuple[str, ...]
    keywords: tuple[str, ...]
    max_age: timedelta
    pause_seconds: float
    data_dir: Path


def _split(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(",") if part.strip())


def _positive(name: str, default: str) -> float:
    raw = os.getenv(name, default)
    try:
        number = float(raw)
    except ValueError:
        number = 0
    if not 0 < number < float("inf"):
        raise ConfigError(f"{name} must be a positive number, got {raw!r}")
    return number


def load_settings() -> Settings:
    load_dotenv(Path.cwd() / ".env")
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_ids = _split(os.getenv("TELEGRAM_CHAT_IDS", ""))
    if not bot_token:
        raise ConfigError("TELEGRAM_BOT_TOKEN is not set")
    if not chat_ids:
        raise ConfigError("TELEGRAM_CHAT_IDS is not set")
    return Settings(
        bot_token=bot_token,
        chat_ids=chat_ids,
        keywords=_split(os.getenv("KEYWORDS", "")),
        max_age=timedelta(hours=_positive("MAX_AGE_HOURS", "2")),
        pause_seconds=_positive("PAUSE_SECONDS", "10"),
        data_dir=Path(os.getenv("DATA_DIR", "data")),
    )


def read_accounts(path: Path) -> list[str]:
    """One username per line. Blank lines, # comments and repeats are skipped."""
    accounts: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name = line.split("#", 1)[0].strip().lstrip("@")
        if name:
            accounts.setdefault(name.casefold(), name)
    if not accounts:
        raise ConfigError(f"{path} contains no usernames")
    return list(accounts.values())
