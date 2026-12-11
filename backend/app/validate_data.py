"""Check database invariants without changing data."""
import argparse
import json
from pathlib import Path

from sqlalchemy import text
from app.db.session import make_engine
from app.modules.behavior.store import BehaviorStore

CHECKS = {
    "order_amount": "SELECT count(*) FROM customer_order o WHERE o.total_amount <> (SELECT coalesce(sum(qty*unit_price),0) FROM order_item i WHERE i.order_id=o.order_id)",
    "state_clock": "SELECT count(*) FROM customer_order WHERE (status='Completed')<>(completed_time IS NOT NULL) OR (status='Cancelled')<>(cancelled_time IS NOT NULL) OR completed_time<order_time OR cancelled_time<order_time",
    "business_hours": "SELECT count(*) FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) WHERE NOT EXISTS(SELECT 1 FROM event_session s WHERE s.market_id=b.market_id AND (o.order_time AT TIME ZONE 'Asia/Taipei')>=s.session_date+s.start_time AND (o.order_time AT TIME ZONE 'Asia/Taipei')<s.session_date+s.end_time)",
    "inventory": "SELECT count(*) FROM inventory v WHERE stocked_qty-remaining_qty <> (SELECT coalesce(sum(i.qty),0) FROM order_item i JOIN customer_order o USING(order_id) WHERE o.assignment_id=v.assignment_id AND i.product_id=v.product_id AND o.status IN ('Pending','Completed'))",
    "vendor": "SELECT count(*) FROM order_item i JOIN customer_order o USING(order_id) JOIN booth_assignment a USING(assignment_id) JOIN booth_application x USING(application_id) JOIN product p USING(product_id) WHERE p.vendor_id<>x.vendor_id",
    "assignment": "SELECT count(*) FROM booth_assignment a JOIN booth_application x USING(application_id) JOIN booth b USING(booth_id) WHERE b.market_id<>x.market_id",
    "duplicate_booths": "SELECT count(*) FROM (SELECT booth_id FROM booth_assignment WHERE status='Active' GROUP BY booth_id HAVING count(*)>1) s",
    "equipment": "SELECT count(*) FROM (SELECT e.equipment_id,d.day,sum(e.qty) AS qty FROM event_equipment e JOIN market_event m USING(market_id) CROSS JOIN LATERAL generate_series(m.start_date,m.end_date,interval '1 day') d(day) WHERE m.status<>'Cancelled' GROUP BY e.equipment_id,d.day) d JOIN equipment e USING(equipment_id) WHERE d.qty>e.total_qty",
}


def run(output):
    engine = make_engine()
    store = BehaviorStore(timeout_ms=60000)
    with engine.connect() as db:
        counts = {name: db.scalar(text(f'SELECT count(*) FROM "{name}"')) for name in db.scalars(text(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"))}
        failures = {name: db.scalar(text(sql)) for name, sql in CHECKS.items()}
        fks = db.scalar(text("SELECT count(*) FROM pg_constraint WHERE contype='f' AND NOT convalidated"))
        failures["unvalidated_fk"] = fks
        for field, table in (("market_id", "market_event"), ("product_id", "product"), ("vendor_id", "vendor_profile"), ("user_id", "app_user"), ("category_id", "product_category")):
            actual = set(db.scalars(text(f"SELECT {field} FROM {table}")))
            references = store.collection.distinct(field)
            failures[f"mongo_{field}"] = len(set(references) - actual - {None})
    result = dict(postgresql=counts, mongo=store.collection.count_documents({}), failures=failures,
                  indexes=list(store.collection.list_indexes()))
    output.mkdir(parents=True, exist_ok=True)
    (output / "data_statistics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (output / "data_validation_report.md").write_text("# 資料品質檢查\n\n" + "\n".join(f"- {name} 違規 {value} 筆" for name, value in failures.items()), encoding="utf-8")
    store.close()
    engine.dispose()
    if any(failures.values()):
        raise SystemExit("Data validation failed")
    print(json.dumps(result, default=str))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
