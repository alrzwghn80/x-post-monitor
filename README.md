# X Post Monitor

Watches a list of public X (Twitter) accounts and sends a Telegram alert when one of them
publishes a new post that contains one of your keywords.

It started as a helper script for following a Web3 project's community and was later
rewritten into this small, tested package.

## Features

- Several watch lists, each with its own Chrome profile, so you log in once
- Case-insensitive keyword filter and a maximum post age
- Alerts to one or more Telegram chats, with retries and rate-limit handling
- Delivery history in SQLite: no repeated alerts, and only the chat that failed is retried
- All secrets come from `.env`; nothing sensitive is stored in the code

## How it works

| Module | Job |
|---|---|
| `browser.py` | reads recent posts from a profile page with Selenium |
| `filters.py` | keyword and age rules |
| `telegram.py` | formats and sends alerts |
| `storage.py` | remembers which chat received which post |
| `monitor.py` | connects the parts above |
| `config.py` | settings and watch lists |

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
