"""Optional pytest plugin capturing SQL text only, never bound credentials or personal values."""

import json, os
from pathlib import Path
from sqlalchemy import event
from sqlalchemy.engine import Engine

_current = None
_seen = set()


def pytest_runtest_setup(item):
    global _current
    _current = item.nodeid


def pytest_configure(config):
    path = os.getenv("HANDOFF_SQL_TRACE")
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("", encoding="utf-8")

    def capture(connection, cursor, statement, parameters, context, executemany):
        key = (_current, statement)
        if _current and key not in _seen:
            _seen.add(key)
            with target.open("a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        dict(test=_current, sql=statement, executemany=executemany),
                        ensure_ascii=False,
                    )
                    + "\n"
                )

    event.listen(Engine, "before_cursor_execute", capture)
