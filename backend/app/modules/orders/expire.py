"""Cancel Pending orders whose 10-minute pickup deadline has passed and return their stock.

Run once:   python -m app.modules.orders.expire
Keep going: python -m app.modules.orders.expire --loop [--interval SECONDS]
The interval defaults to ORDER_EXPIRY_INTERVAL_SECONDS (60).
"""

import argparse
import logging
import os
import signal
from datetime import datetime
from threading import Event

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import TAIPEI
from app.db import models as _models  # noqa: F401  Register the complete ORM metadata.
from app.db.session import make_engine, make_session_factory
from app.modules.orders.service import expire_overdue_orders

log = logging.getLogger("app.modules.orders.expire")


def interval_setting(value: str | None) -> int:
    seconds = int(value or 60)
    if not 1 <= seconds <= 86_400:
        raise ValueError("ORDER_EXPIRY_INTERVAL_SECONDS must be between 1 and 86400")
    return seconds


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--loop", action="store_true", help="repeat until stopped")
    parser.add_argument("--interval", type=int, default=None, help="seconds between runs in --loop mode")
    args = parser.parse_args()
    interval = interval_setting(str(args.interval) if args.interval else os.getenv("ORDER_EXPIRY_INTERVAL_SECONDS"))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())

    engine = make_engine()
    factory = make_session_factory(engine)
    try:
        while True:
            try:
                count = expire_overdue_orders(factory)
                stamp = datetime.now(TAIPEI).strftime("%Y-%m-%d %H:%M:%S")
                print(f"{stamp} 逾時取消 {count} 筆訂單", flush=True)
            except SQLAlchemyError as error:
                if not args.loop:
                    raise
                log.error("Order expiry run failed (%s); retrying in %s s", type(error).__name__, interval)
            if not args.loop or stop.wait(interval):
                break
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
