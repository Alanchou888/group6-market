"""Measured experiments in an explicitly named disposable benchmark database only."""
import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from sqlalchemy import text
from app.db.session import make_engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-database", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    engine = make_engine()
    if args.confirm_database != engine.url.database or not args.confirm_database.endswith("_benchmark"):
        parser.error("Use an explicitly confirmed *_benchmark database cloned from demo")
    args.output.mkdir(parents=True, exist_ok=True)
    report = []
    with engine.connect() as db:
        db.execute(text("ANALYZE"))
        version = db.scalar(text("SELECT version()"))
        indexes = [dict(r) for r in db.execute(text("SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY tablename,indexname")).mappings()]
        (args.output / "indexes.json").write_text(json.dumps(indexes, indent=2), encoding="utf-8")
        buyer = db.scalar(text("SELECT user_id FROM customer_order GROUP BY user_id ORDER BY count(*) DESC,user_id LIMIT 1"))

        def measure(name, sql):
            db.execute(text(sql)).all()
            plans = [db.scalar(text("EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) " + sql))[0] for _ in range(5)]
            (args.output / f"{name}.json").write_text(json.dumps(plans, indent=2), encoding="utf-8")
            times = [p["Execution Time"] for p in plans]
            report.append(dict(experiment=name, median_ms=statistics.median(times), mean_ms=statistics.mean(times),
                               stddev_ms=statistics.pstdev(times), planning_ms=statistics.median(p["Planning Time"] for p in plans)))

        naive = """SELECT u.user_id,(SELECT count(*) FROM customer_order o WHERE o.user_id=u.user_id AND o.status='Completed') AS n,
           (SELECT coalesce(sum(total_amount),0) FROM customer_order o WHERE o.user_id=u.user_id AND o.status='Completed') AS revenue
           FROM app_user u ORDER BY u.user_id"""
        grouped = """WITH s AS (SELECT user_id,count(*) AS n,sum(total_amount) AS revenue FROM customer_order WHERE status='Completed' GROUP BY user_id)
           SELECT u.user_id,coalesce(s.n,0) AS n,coalesce(s.revenue,0) AS revenue FROM app_user u LEFT JOIN s USING(user_id) ORDER BY u.user_id"""
        # Keep a semantically valid existing unique key. It also makes the unoptimized query feasible.
        assert db.execute(text(naive)).all() == db.execute(text(grouped)).all()
        measure("01_correlated", naive)
        measure("01_grouped", grouped)
        # Constraint-backed indexes stay in place. Remove only optional order indexes, in this transaction.
        for name in db.scalars(text("""SELECT i.indexname FROM pg_indexes i WHERE i.schemaname='public'
          AND i.tablename='customer_order' AND NOT EXISTS(SELECT 1 FROM pg_constraint c WHERE c.conindid=(quote_ident(i.schemaname)||'.'||quote_ident(i.indexname))::regclass)""")):
            db.execute(text('DROP INDEX "'+name.replace('"','""')+'"'))
        sql = f"SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id={int(buyer)} ORDER BY order_time DESC,order_id DESC LIMIT 20"
        measure("02_existing_keys", sql)
        db.execute(text("CREATE INDEX experiment_user ON customer_order(user_id)"))
        measure("02_single", sql)
        db.execute(text("DROP INDEX experiment_user"))
        db.execute(text("CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)"))
        measure("02_composite", sql)
        db.execute(text("DROP INDEX experiment_history"))
        completed = f"SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id={int(buyer)} AND status='Completed' ORDER BY order_time DESC,order_id DESC LIMIT 20"
        measure("03_baseline", completed)
        db.execute(text("CREATE INDEX experiment_full ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount,status)"))
        measure("03_covering", completed)
        db.execute(text("DROP INDEX experiment_full"))
        db.execute(text("CREATE INDEX experiment_partial ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount) WHERE status='Completed'"))
        measure("03_partial_covering", completed)
        join = "SELECT p.category_id,sum(i.qty*i.unit_price) FROM order_item i JOIN customer_order o USING(order_id) JOIN product p USING(product_id) WHERE o.status='Completed' GROUP BY p.category_id"
        measure("04_optimizer", join)
        for mode in ["nestloop", "hashjoin", "mergejoin"]:
            for option in ["nestloop", "hashjoin", "mergejoin"]:
                db.execute(text(f"SET LOCAL enable_{option}={'on' if option == mode else 'off'}"))
            measure(f"04_educational_{mode}", join)
        db.rollback()  # Reverts every temporary DROP/CREATE and planner setting.
    results = dict(environment=version, buyer=buyer, samples=5, results=report)
    (args.output / "measurements.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    by_name = {r["experiment"]: r for r in report}
    pairs = [("01_correlated","01_grouped"),("02_existing_keys","02_composite"),("03_baseline","03_partial_covering")]
    lines = ["# 效能實驗", "", "每種配置先暖機一次，再量測五次。所有結果來自相同資料與參數。", "",
             "| 實驗 | 中位時間 ms | 平均 ms | 標準差 ms |", "| --- | --- | --- | --- |"]
    lines += [f"| {r['experiment']} | {r['median_ms']:.3f} | {r['mean_ms']:.3f} | {r['stddev_ms']:.3f} |" for r in report]
    for before, after in pairs:
        lines += ["", f"{before} 至 {after} 的中位時間比為 {by_name[before]['median_ms']/by_name[after]['median_ms']:.2f} 倍。"]
    lines += ["", "04_educational 為教學用的 planner 限制實驗。正式查詢由 04_optimizer 的正常最佳化器決定計畫。", "", "既有 PK、UNIQUE 與約束索引全程保留。可用索引差異請連同各 JSON 的 Scan、Loops、Rows 和 Buffers 判讀。"]
    (args.output / "performance_report.md").write_text("\n".join(lines), encoding="utf-8")
    engine.dispose()


if __name__ == "__main__":
    main()
