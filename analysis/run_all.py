"""Execute analysis against explicitly configured databases, with raw JSON and CSV output."""
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from sqlalchemy import text
from app.db.session import make_engine
from app.modules.behavior.store import BehaviorStore


def save(directory, name, rows):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    if rows:
        with (directory / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


def run(directory):
    root = Path(__file__).parent
    engine = make_engine()
    store = BehaviorStore(timeout_ms=60000)
    output = {}
    with engine.connect() as db:
        for path in sorted(root.glob("Q0*.sql")):
            rows = [dict(row) for row in db.execute(text(path.read_text(encoding="utf-8"))).mappings()]
            save(directory, path.stem, rows)
            output[path.stem] = {"rows": len(rows), "top": rows[:3]}
        for path in sorted(root.glob("Q0*.json")):
            rows = list(store.collection.aggregate(json.loads(path.read_text()), allowDiskUse=True))
            save(directory, path.stem, rows)
            output[path.stem] = {"rows": len(rows), "top": rows[:3]}
        # Observation units are events, so this is an order-to-view ratio, not individual conversion.
        views = {r["_id"]: r["views"] for r in store.collection.aggregate([
            {"$match": {"action": "view_product", "timestamp": {"$gte": datetime(2025, 1, 1, tzinfo=timezone.utc), "$lt": datetime(2026, 1, 1, tzinfo=timezone.utc)}}},
            {"$group": {"_id": "$product_id", "views": {"$sum": 1}}}])}
        sold = list(db.execute(text("""SELECT i.product_id,count(*) AS completed_orders
             FROM order_item i JOIN customer_order o USING(order_id)
             WHERE o.status='Completed' AND o.completed_time >= '2025-01-01T00:00:00Z'
             AND o.completed_time < '2026-01-01T00:00:00Z' GROUP BY i.product_id ORDER BY i.product_id""")).mappings())
        rows = [dict(product_id=r.product_id, completed_orders=r.completed_orders, views=views.get(r.product_id, 0),
                     orders_per_view=r.completed_orders/views[r.product_id] if views.get(r.product_id) else None) for r in sold]
        save(directory, "Q08_order_view_ratio", rows)
        output["Q08_order_view_ratio"] = {"rows": len(rows), "top": rows[:3], "window": "2025 UTC calendar year; event-level denominator"}
    save(directory, "summary", [output])
    store.close()
    engine.dispose()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output)
