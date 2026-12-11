from decimal import Decimal
from pathlib import Path

from sqlalchemy import text
from test_behavior import mongo_store


def test_analyses_match_fixed_demo_fixture(db_engine):
    root = Path(__file__).resolve().parents[2] / "analysis"
    with db_engine.connect() as db:
        outputs = {
            path.stem[:3]: list(
                db.execute(
                    text(path.read_text(encoding="utf-8")),
                    dict(
                        analysis_start="2000-01-01T00:00:00+08:00",
                        analysis_end="2100-01-01T00:00:00+08:00",
                        reference_date="2100-01-01",
                        history_only=False,
                    ),
                ).mappings()
            )
            for path in root.glob("Q0*.sql")
        }
    assert sum(row["revenue"] for row in outputs["Q01"]) == Decimal("150")
    assert sum(row["qty"] for row in outputs["Q02"]) == 2
    assert sum(row["active_booths"] for row in outputs["Q03"]) == 1
    assert sum(row["orders"] for row in outputs["Q04"]) == 1
    assert outputs["Q05"][0]["frequency"] == 1
    assert outputs["Q05"][0]["monetary"] == Decimal("150")


def test_history_scope_recency_and_retired_assignment_revenue(db_engine, mongo_store):
    from sqlalchemy.orm import Session
    from app.final_data import generate

    with Session(db_engine) as db, db.begin():
        generate(db, "small")
    root = Path(__file__).resolve().parents[2] / "analysis"
    params = dict(
        analysis_start="2026-09-01T00:00:00+08:00",
        analysis_end="2026-12-01T00:00:00+08:00",
        reference_date="2026-12-01",
        history_only=True,
    )
    with db_engine.connect() as db:
        outputs = {
            p.stem[:3]: list(
                db.execute(text(p.read_text(encoding="utf-8")), params).mappings()
            )
            for p in root.glob("Q0*.sql")
        }
        assert sum(r["orders"] for r in outputs["Q04"]) == 3000
        assert len(outputs["Q01"]) == 8
        assert all(0 <= r["days_since_last_in_dataset"] <= 91 for r in outputs["Q05"])
        assert max(r["frequency"] for r in outputs["Q05"]) <= 72
        revenue = sum(r["revenue"] for r in outputs["Q01"])
        assert revenue == sum(r["revenue"] for r in outputs["Q03"])
        assert revenue == sum(r["monetary"] for r in outputs["Q05"])
        assert sum(r["ever_allocated_booths"] for r in outputs["Q03"]) > sum(
            r["active_booths"] for r in outputs["Q03"]
        )
        assert sum(r["zero_sales_booths"] for r in outputs["Q03"]) >= 8
        assert all(
            r["venue_growth_pct"] is None for r in outputs["Q01"]
        )  # first weekend only, no comparable previous event
        assert (
            db.scalar(
                text(
                    "SELECT max(n) FROM (SELECT user_id,count(*) n FROM customer_order GROUP BY user_id) x"
                )
            )
            <= 72
        )
    from app.final_data import generate_behavior

    generate_behavior(db_engine, "small")
    collection = mongo_store.collection
    assert collection.count_documents({}) == 11000
    assert collection.count_documents({"action": "place_order"}) == 3000
    assert collection.count_documents({"action": "view_product"}) > 0
    assert collection.count_documents({"action": "view_product", "user_id": None}) > 0
    assert (
        collection.count_documents(
            {
                "action": {"$in": ["search_product", "search_market"]},
                "keyword": {"$in": ["", None]},
            }
        )
        == 0
    )
    generate_behavior(db_engine, "small")
    assert collection.count_documents({}) == 11000
