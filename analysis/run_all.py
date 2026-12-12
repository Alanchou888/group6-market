"""Execute analysis against explicitly configured databases, with raw JSON and CSV output."""

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from sqlalchemy import text
from app.db.session import make_engine
from app.modules.behavior.store import BehaviorStore


def save(directory, name, rows):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{name}.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    if rows:
        with (directory / f"{name}.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(
                f, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
            )
            writer.writeheader()
            writer.writerows(rows)


PARAMS = dict(
    analysis_start="2026-09-01T00:00:00+08:00",
    analysis_end="2026-12-01T00:00:00+08:00",
    reference_date="2026-12-01",
    history_only=True,
)


def run(directory):
    root = Path(__file__).parent
    engine = make_engine()
    store = BehaviorStore(timeout_ms=60000)
    output = {}
    with engine.connect() as db:
        for path in sorted(root.glob("Q0*.sql")):
            rows = [
                dict(row)
                for row in db.execute(
                    text(path.read_text(encoding="utf-8")), PARAMS
                ).mappings()
            ]
            save(directory, path.stem, rows)
            output[path.stem] = {"rows": len(rows), "top": rows[:3]}
        for path in sorted(root.glob("Q0*.json")):
            pipeline = [
                {
                    "$match": {
                        "dataset": "history-v2",
                        "timestamp": {
                            "$gte": datetime.fromisoformat(PARAMS["analysis_start"]),
                            "$lt": datetime.fromisoformat(PARAMS["analysis_end"]),
                        },
                    }
                }
            ] + json.loads(path.read_text())
            save(directory, path.stem + "_executed_pipeline", pipeline)
            rows = list(store.collection.aggregate(pipeline, allowDiskUse=True))
            save(directory, path.stem, rows)
            output[path.stem] = {"rows": len(rows), "top": rows[:3]}
        # Observation units are events, so this is an order-to-view ratio, not individual conversion.
        views = {
            r["_id"]: r["views"]
            for r in store.collection.aggregate(
                [
                    {
                        "$match": {
                            "action": "view_product",
                            "dataset": "history-v2",
                            "timestamp": {
                                "$gte": datetime.fromisoformat(
                                    PARAMS["analysis_start"]
                                ),
                                "$lt": datetime.fromisoformat(PARAMS["analysis_end"]),
                            },
                        }
                    },
                    {"$group": {"_id": "$product_id", "views": {"$sum": 1}}},
                ]
            )
        }
        sold = {
            r.product_id: r.completed_orders
            for r in db.execute(
                text("""SELECT i.product_id,count(*) AS completed_orders
             FROM order_item i JOIN customer_order o USING(order_id) JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN market_event m USING(market_id)
             WHERE o.status='Completed' AND m.description LIKE '%[history-v2]%' AND o.completed_time>=CAST(:analysis_start AS timestamptz)
             AND o.completed_time<CAST(:analysis_end AS timestamptz) GROUP BY i.product_id ORDER BY i.product_id"""),
                PARAMS,
            ).mappings()
        }
        rows = [
            dict(
                product_id=p,
                completed_orders=sold.get(p, 0),
                views=views.get(p, 0),
                orders_per_view=sold.get(p, 0) / views[p] if views.get(p) else None,
            )
            for p in sorted(set(sold) | set(views))
        ]
        save(directory, "Q08_order_view_ratio", rows)
        output["Q08_order_view_ratio"] = {
            "rows": len(rows),
            "top": rows[:3],
            "window": "2026-09-01 <= Taipei time < 2026-12-01; history-v2; event-level denominator",
        }
    save(directory, "scope", [PARAMS])
    rfm = json.loads((directory / "Q05_customer_rfm.json").read_text(encoding="utf-8"))
    groups = {}
    for r in rfm:
        g = groups.setdefault(r["segment"], dict(buyers=0, revenue=0))
        g["buyers"] += 1
        g["revenue"] += float(r["monetary"])
    revenue = sum(g["revenue"] for g in groups.values())
    for g in groups.values():
        g["revenue_share_pct"] = 100 * g["revenue"] / revenue if revenue else 0
    products = json.loads(
        (directory / "Q02_product_ranking.json").read_text(encoding="utf-8")
    )
    output["metrics"] = dict(
        buyers=len(rfm),
        repurchase_buyers=sum(r["frequency"] >= 2 for r in rfm),
        repurchase_rate=sum(r["frequency"] >= 2 for r in rfm) / len(rfm)
        if rfm
        else None,
        segments=groups,
        max_recency_days=max(
            (r["days_since_last_in_dataset"] for r in rfm), default=None
        ),
        top10_product_revenue_share_pct=100
        * sum(float(r["revenue"]) for r in products[:10])
        / revenue
        if revenue
        else 0,
        top10pct_product_revenue_share_pct=100
        * sum(
            float(r["revenue"]) for r in products[: max(1, (len(products) + 9) // 10)]
        )
        / revenue
        if revenue
        else 0,
    )
    save(directory, "summary", [output])
    store.close()
    engine.dispose()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output)
