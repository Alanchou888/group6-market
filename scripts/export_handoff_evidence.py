"""Export actual database metadata and bounded aggregate evidence. No credentials or hashes."""

import json, sys, platform, os
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from sqlalchemy import text, inspect
from app.db.models import Base
from app.db.session import make_engine
from app.modules.behavior.store import BehaviorStore

OUT = Path("report/handoff/results")
OUT.mkdir(parents=True, exist_ok=True)


def save(name, data):
    (OUT / (name + ".json")).write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )


engine = make_engine()
queries = {
    "columns": """SELECT c.table_name,c.ordinal_position,c.column_name,c.data_type,c.udt_name,c.character_maximum_length,c.numeric_precision,c.numeric_scale,c.is_nullable,c.column_default,c.is_identity,c.identity_generation FROM information_schema.columns c WHERE table_schema='public' ORDER BY table_name,ordinal_position""",
    "constraints": """SELECT c.conrelid::regclass::text AS table_name,c.conname,c.contype,c.condeferrable,c.condeferred,c.convalidated,pg_get_constraintdef(c.oid,true) definition FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='public' ORDER BY 1,2""",
    "indexes": "SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY 1,2",
    "user_triggers": """SELECT c.relname table_name,t.tgname,t.tgisinternal,pg_get_triggerdef(t.oid,true) definition,pg_get_functiondef(t.tgfoid) function FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal ORDER BY 1,2""",
    "referential_triggers": """SELECT c.relname table_name,t.tgname,t.tgisinternal,pg_get_triggerdef(t.oid,true) definition FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND t.tgisinternal ORDER BY 1,2""",
    "pg_settings": "SELECT name,setting,unit FROM pg_settings WHERE name IN ('shared_buffers','work_mem','effective_cache_size','max_connections','random_page_cost','seq_page_cost','TimeZone','default_transaction_isolation') ORDER BY name",
    "customer_distribution": """SELECT min(n) min_orders,max(n) max_orders,avg(n) mean_orders,percentile_disc(ARRAY[.5,.9,.95,.99]) WITHIN GROUP(ORDER BY n) percentiles, count(*) customers FROM (SELECT user_id,count(*) n FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN market_event m USING(market_id) WHERE m.description LIKE '%[history-v2]%' GROUP BY user_id) x""",
    "order_distribution": """SELECT o.status,count(*) orders,min(total_amount) min_amount,max(total_amount) max_amount,avg(total_amount) mean_amount,percentile_disc(ARRAY[.5,.9,.99]) WITHIN GROUP(ORDER BY total_amount) percentiles,min(order_time) first_order,max(order_time) last_order FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN market_event m USING(market_id) WHERE m.description LIKE '%[history-v2]%' GROUP BY o.status""",
    "price_distribution": "SELECT c.category_name,count(*) products,min(base_price) min_price,max(base_price) max_price,avg(base_price) mean_price FROM product p JOIN product_category c USING(category_id) GROUP BY c.category_name ORDER BY c.category_name",
    "completed_customer_max": "SELECT max(n) max_completed FROM (SELECT user_id,count(*) n FROM customer_order WHERE status='Completed' GROUP BY user_id) x",
    "daily_customer_max": "SELECT max(n) max_daily FROM (SELECT user_id,(order_time AT TIME ZONE 'Asia/Taipei')::date AS day,count(*) n FROM customer_order GROUP BY 1,2) x",
    "dataset_counts": "SELECT CASE WHEN description LIKE '%[history-v2]%' THEN 'history-v2' ELSE 'demo' END dataset,status,count(*) markets FROM market_event GROUP BY 1,2 ORDER BY 1,2",
    "engineering_names": "SELECT (SELECT count(*) FROM market_event WHERE market_name LIKE '資料實驗集%') market_count,(SELECT count(*) FROM product WHERE product_name LIKE '合成商品%') product_count",
    "state_timestamps": "SELECT status,count(*) orders,count(completed_time) completed_nonnull,count(cancelled_time) cancelled_nonnull FROM customer_order GROUP BY status",
    "schema_revision": "SELECT * FROM alembic_version",
}
with engine.connect() as db:
    for name, sql in queries.items():
        save(name, [dict(r) for r in db.execute(text(sql)).mappings()])
    save(
        "environment",
        dict(
            postgresql=db.scalar(text("SELECT version()")),
            platform=platform.platform(),
            logical_cpus=os.cpu_count(),
            captured_at=datetime.now(timezone.utc),
            postgres_database=engine.url.database,
            mongo_database=os.environ["MONGO_DATABASE"],
        ),
    )
    actual = inspect(db)
    comparisons = []
    for name, model in Base.metadata.tables.items():
        cols = actual.get_columns(name)
        comparisons.append(
            dict(
                table=name,
                orm_columns=list(model.columns.keys()),
                database_columns=[c["name"] for c in cols],
                column_names_match=set(model.columns.keys())
                == {c["name"] for c in cols},
            )
        )
    assert all(r["column_names_match"] for r in comparisons)
    save("orm_live_comparison", comparisons)
store = BehaviorStore(timeout_ms=60000)
c = store.collection
save(
    "mongo_metadata",
    dict(
        version=store.client.server_info()["version"],
        database=c.database.name,
        collection=c.name,
        count=c.count_documents({}),
        indexes=list(c.list_indexes()),
        actions=list(
            c.aggregate(
                [
                    {
                        "$group": {
                            "_id": "$action",
                            "count": {"$sum": 1},
                            "first": {"$min": "$timestamp"},
                            "last": {"$max": "$timestamp"},
                        }
                    },
                    {"$sort": {"_id": 1}},
                ]
            )
        ),
        anonymous=c.count_documents({"user_id": None}),
        samples=[c.find_one({"action": a}, {"_id": 0}) for a in c.distinct("action")],
    ),
)
checks = {
    "blank_searches": c.count_documents(
        {
            "action": {"$in": ["search_market", "search_product"]},
            "keyword": {"$in": ["", None]},
        }
    ),
    "outside_analysis_period": c.count_documents(
        {
            "$or": [
                {
                    "timestamp": {
                        "$lt": datetime.fromisoformat("2026-09-01T00:00:00+08:00")
                    }
                },
                {
                    "timestamp": {
                        "$gte": datetime.fromisoformat("2026-12-01T00:00:00+08:00")
                    }
                },
            ]
        }
    ),
    "duplicate_event_ids": len(
        list(
            c.aggregate(
                [
                    {"$group": {"_id": "$event_id", "n": {"$sum": 1}}},
                    {"$match": {"n": {"$gt": 1}}},
                    {"$limit": 1},
                ]
            )
        )
    ),
}
with engine.connect() as db:
    actual = {
        r.order_id: dict(r)
        for r in db.execute(
            text(
                "SELECT order_id,user_id,assignment_id,order_time,completed_time,status FROM customer_order"
            )
        ).mappings()
    }
    mismatches = 0
    for r in c.find({"action": {"$in": ["place_order", "complete_order"]}}, {"_id": 0}):
        o = actual.get(r["order_id"])
        clock = (
            o["completed_time"]
            if r["action"] == "complete_order" and o
            else o["order_time"]
            if o
            else None
        )
        mismatches += int(
            o is None
            or o["user_id"] != r["user_id"]
            or o["assignment_id"] != r["assignment_id"]
            or clock is None
            or abs((r["timestamp"] - clock).total_seconds()) > 1
        )
    checks["transaction_event_mismatches"] = mismatches
save("mongo_quality", checks)
assert not any(checks.values()), checks
store.close()
engine.dispose()
print(json.dumps(checks))
