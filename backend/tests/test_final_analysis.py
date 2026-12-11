from decimal import Decimal
from pathlib import Path

from sqlalchemy import text


def test_analyses_match_fixed_demo_fixture(db_engine):
    root = Path(__file__).resolve().parents[2] / "analysis"
    with db_engine.connect() as db:
        outputs = {path.stem[:3]: list(db.execute(text(path.read_text(encoding="utf-8"))).mappings())
                   for path in root.glob("Q0*.sql")}
    assert sum(row["revenue"] for row in outputs["Q01"]) == Decimal("150")
    assert sum(row["qty"] for row in outputs["Q02"]) == 2
    assert sum(row["active_booths"] for row in outputs["Q03"]) == 1
    assert sum(row["orders"] for row in outputs["Q04"]) == 1
    assert outputs["Q05"][0]["frequency"] == 1
    assert outputs["Q05"][0]["monetary"] == Decimal("150")
