import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.modules.behavior.store import BehaviorStore


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    store = BehaviorStore(timeout_ms=60000)
    collection = store.collection
    pipeline = [{"$match": {"action": "search_product", "timestamp": {
        "$gte": datetime(2025, 1, 10, tzinfo=timezone.utc), "$lt": datetime(2025, 1, 11, tzinfo=timezone.utc)}}},
        {"$group": {"_id": "$keyword", "count": {"$sum": 1}}}, {"$sort": {"_id": 1}}]
    outputs = []
    rows = []
    for label, hint in [("natural", {"$natural": 1}), ("index", "action_1_timestamp_1")]:
        outputs.append(list(collection.aggregate(pipeline, hint=hint)))
        plans = [collection.database.command("explain", dict(aggregate="user_actions", pipeline=pipeline, cursor={}, hint=hint), verbosity="executionStats") for _ in range(5)]
        (args.output / f"mongo_{label}.json").write_text(json.dumps(plans, indent=2, default=str), encoding="utf-8")
        stats = [plan["stages"][0]["$cursor"]["executionStats"] if "stages" in plan else plan["executionStats"] for plan in plans]
        rows.append(dict(configuration=label, median_ms=statistics.median(r["executionTimeMillis"] for r in stats),
                         documents_examined=statistics.median(r["totalDocsExamined"] for r in stats),
                         keys_examined=statistics.median(r["totalKeysExamined"] for r in stats)))
    assert outputs[0] == outputs[1]
    (args.output / "mongo_measurements.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(json.dumps(rows))
    store.close()
