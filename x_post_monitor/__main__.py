"""Command line entry point: python -m x_post_monitor lists/example.txt"""

import argparse
import logging
import time
from pathlib import Path

from selenium.common.exceptions import (
    InvalidSessionIdException,
    NoSuchWindowException,
    WebDriverException,
)

from .browser import ProfileReader, create_driver
from .config import ConfigError, load_settings, read_accounts
from .monitor import Monitor
from .storage import DeliveryStore
from .telegram import TelegramNotifier

log = logging.getLogger("x_post_monitor")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="x_post_monitor", description=__doc__)
    parser.add_argument("watch_list", type=Path, help="text file, one username per line")
    parser.add_argument("--login", action="store_true", help="log in to X first, by hand")
    parser.add_argument("--once", action="store_true", help="check every account once")
    return parser.parse_args()


def run(args: argparse.Namespace) -> None:
    settings = load_settings()
    accounts = read_accounts(args.watch_list)
    store = DeliveryStore(settings.data_dir / "deliveries.sqlite3")
    driver = create_driver(settings.data_dir / "profiles" / args.watch_list.stem)
    try:
        if args.login:
            driver.get("https://x.com/login")
            input("Log in inside the browser window, then press Enter here... ")
        monitor = Monitor(
            reader=ProfileReader(driver),
            notifier=TelegramNotifier(settings.bot_token),
            store=store,
            chat_ids=settings.chat_ids,
            keywords=settings.keywords,
            max_age=settings.max_age,
        )
        log.info("Watching %d accounts, press Ctrl+C to stop", len(accounts))
        while True:
            for username in accounts:
                try:
                    monitor.check(username)
                except (InvalidSessionIdException, NoSuchWindowException):
                    raise  # the browser is gone; continuing would loop forever
                except WebDriverException as error:
                    log.warning("@%s skipped: %s", username, error.msg)
                time.sleep(settings.pause_seconds)
            if args.once:
                break
    finally:
        driver.quit()
        store.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    try:
        run(args)
    except (ConfigError, OSError) as error:
        raise SystemExit(f"Error: {error}") from None
    except (InvalidSessionIdException, NoSuchWindowException):
        raise SystemExit("Error: the browser window was closed") from None
    except KeyboardInterrupt:
        log.info("Stopped")


if __name__ == "__main__":
    main()
