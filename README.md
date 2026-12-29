# X Post Monitor

![X Post Monitor: a feed of posts, one keyword match, one Telegram alert](docs/banner.png)

[![Tests](https://github.com/alrzwghn80/x-post-monitor/actions/workflows/tests.yml/badge.svg)](https://github.com/alrzwghn80/x-post-monitor/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)

Watches a list of public X (Twitter) accounts and sends a Telegram alert when one of them
publishes a new post that contains one of your keywords.

An alert looks like this:

```text
🔔 @github | 14:32
https://x.com/github/status/...
```

It started as a helper script for following a Web3 project's community and was later
rewritten into this small, tested package.

## Features

- Several watch lists, each with its own Chrome profile, so you log in once
- Case-insensitive keyword filter and a maximum post age
- Alerts to one or more Telegram chats, with retries and rate-limit handling
- Delivery history in SQLite: no repeated alerts, and only the chat that failed is retried
- All secrets come from `.env`; nothing sensitive is stored in the code

## How it works

```mermaid
flowchart LR
    A[Watch list] --> B[Read profile<br/>Selenium]
    B --> C{Recent and<br/>keyword match?}
    C -- no --> D[Skip]
    C -- yes --> E{Already sent<br/>to this chat?}
    E -- yes --> D
    E -- no --> F[Telegram alert]
    F -- accepted --> G[(SQLite history)]
    F -- failed --> H[Retry next round]
```

| Module | Job |
|---|---|
| `browser.py` | reads recent posts from a profile page with Selenium |
| `filters.py` | keyword and age rules |
| `telegram.py` | formats and sends alerts |
| `storage.py` | remembers which chat received which post |
| `monitor.py` | connects the parts above |
| `config.py` | settings and watch lists |

## Design decisions

- **Replaceable parts.** `monitor.py` depends on three small interfaces (reader, notifier,
  store), so the logic is tested without a browser or network.
- **A post counts as sent only after Telegram accepts it.** If a message fails, the next
  round tries again for that chat only.
- **Pinned posts don't stop the scan.** A pinned post can be old, so the last visible post
  decides when to stop scrolling.
- **The bot token stays out of the logs.** Request errors contain the URL, and with it the
  token, so only the error type is logged.

## Setup

Needs Python 3.12 or newer and Google Chrome.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Fill in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_IDS` in `.env`, then put one username per
line in a text file inside `lists/`.

| Setting | Meaning | Default |
|---|---|---|
| `KEYWORDS` | comma separated; empty means every new post | empty |
| `MAX_AGE_HOURS` | ignore posts older than this | `2` |
| `PAUSE_SECONDS` | pause between two accounts | `10` |
| `DATA_DIR` | Chrome profiles and delivery history | `data` |

## Usage

```bash
python -m x_post_monitor lists/example.txt --login   # first run: log in by hand
python -m x_post_monitor lists/example.txt           # keep watching, Ctrl+C to stop
python -m x_post_monitor lists/example.txt --once    # one round only
```

To watch several lists at the same time, start one process per list.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

The browser tests run headless Chrome against a local page, so they need no X account.

## Limits

- The reader depends on X's page structure and needs an update when that changes.
- X's terms restrict automated access. Check them before use, and prefer the official API
  for anything beyond small personal use.
