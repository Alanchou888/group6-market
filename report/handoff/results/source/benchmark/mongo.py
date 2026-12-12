import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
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
    pipeline = [
        {
            "$match": {
                "dataset": "history-v2",
                "action": "search_product",
                "timestamp": {
                    "$gte": datetime(2026, 10, 10, tzinfo=ZoneInfo("Asia/Taipei")),
                    "$lt": datetime(2026, 10, 11, tzinfo=ZoneInfo("Asia/Taipei")),
                },
            }
        },
        {"$group": {"_id": "$keyword", "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ]
    (args.output / "mongo_pipeline.json").write_text(
        json.dumps(pipeline, indent=2, default=str), encoding="utf-8"
    )
    outputs = []
    rows = []
    for label, hint in [
        ("natural", {"$natural": 1}),
        ("index", "action_1_timestamp_1"),
    ]:
        outputs.append(list(collection.aggregate(pipeline, hint=hint)))
        plans = [
            collection.database.command(
                "explain",
                dict(aggregate="user_actions", pipeline=pipeline, cursor={}, hint=hint),
                verbosity="executionStats",
            )
            for _ in range(5)
        ]
        (args.output / f"mongo_{label}.json").write_text(
            json.dumps(plans, indent=2, default=str), encoding="utf-8"
        )
        stats = [
            plan["stages"][0]["$cursor"]["executionStats"]
            if "stages" in plan
            else plan["executionStats"]
            for plan in plans
        ]
        times = [r["executionTimeMillis"] for r in stats]
        rows.append(
            dict(
                configuration=label,
                samples_ms=times,
                mean_ms=statistics.mean(times),
                stddev_ms=statistics.pstdev(times),
                median_ms=statistics.median(r["executionTimeMillis"] for r in stats),
                documents_examined=statistics.median(
                    r["totalDocsExamined"] for r in stats
                ),
                keys_examined=statistics.median(r["totalKeysExamined"] for r in stats),
            )
        )
    assert outputs[0] == outputs[1]
    (args.output / "mongo_result_equivalence.json").write_text(
        json.dumps(dict(equal=True, results=outputs[0]), indent=2), encoding="utf-8"
    )
    (args.output / "mongo_measurements.json").write_text(
        json.dumps(rows, indent=2), encoding="utf-8"
    )
    print(json.dumps(rows))
    store.close()
