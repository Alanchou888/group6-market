import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    AppUser,
    Booth,
    BoothApplication,
    BoothAssignment,
    EventSponsor,
    Inventory,
    MarketEvent,
    OrderItem,
    Product,
    VendorProfile,
)

CATALOG = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "report/market_proposal/schema_catalog.json"
    ).read_text(encoding="utf-8")
)
INFRASTRUCTURE = {"auth_session", "alembic_version"}


def sql_type(field_type: str) -> str:
    if field_type.startswith("varchar"):
        return field_type.replace("varchar", "character varying", 1)
    return {
        "time": "time without time zone",
        "timestamptz": "timestamp with time zone",
    }.get(field_type, field_type)


def test_postgres_has_exactly_the_proposal_business_tables(test_database):
    engine, schema = test_database
    relations = set(inspect(engine).get_table_names(schema))
    assert relations == INFRASTRUCTURE | {entry[0].lower() for entry in CATALOG}
    assert sum(len(entry[2]) for entry in CATALOG) == 97


@pytest.mark.parametrize("definition", CATALOG, ids=[entry[0] for entry in CATALOG])
def test_database_dictionary_columns_and_keys(test_database, definition):
    engine, schema = test_database
    table, _, fields = definition
    table = table.lower()
    with engine.connect() as connection:
        columns = connection.execute(
            text("""
            SELECT a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, a.attidentity
            FROM pg_attribute a
            JOIN pg_class c ON c.oid = a.attrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = :schema AND c.relname = :relation
              AND a.attnum > 0 AND NOT a.attisdropped
            ORDER BY a.attnum
        """),
            {"schema": schema, "relation": table},
        ).all()
    assert columns == [
        (
            field.lower(),
            sql_type(data_type),
            "NULL" not in domain,
            "d" if "自動產生" in domain else "",
        )
        for field, _, data_type, _, domain in fields
    ]

    schema_inspector = inspect(engine)
    assert schema_inspector.get_pk_constraint(table, schema)["constrained_columns"] == [
        field.lower() for field, _, _, keys, _ in fields if keys.startswith("PK")
    ]
    foreign_keys = schema_inspector.get_foreign_keys(table, schema)
    refs = {
        (field.lower(), match.group(1).lower())
        for field, _, _, keys, _ in fields
        if (match := re.search(r"FK ([A-Z_]+)", keys))
    }
    assert {
        (key["constrained_columns"][0], key["referred_table"]) for key in foreign_keys
    } == refs
    assert all(
        key["referred_columns"] == key["constrained_columns"]
        and key["options"] == {"onupdate": "RESTRICT", "ondelete": "RESTRICT"}
        for key in foreign_keys
    )
    unique = {
        (field.lower(),)
        for field, _, _, keys, _ in fields
        if "UQ" in keys and (table, field.lower()) != ("app_user", "email")
    }
    for _, _, _, _, domain in fields:
        if match := re.search(r"UQ\((.+)\)", domain):
            unique.add(
                tuple(field.strip().lower() for field in match.group(1).split(","))
            )
    if table == "event_session":
        # This is in the paragraph following Table 10 on page 9 of the proposal.
        unique.add(("market_id", "session_date", "start_time"))
    assert {
        tuple(item["column_names"])
        for item in schema_inspector.get_unique_constraints(table, schema)
    } == unique

    checks = schema_inspector.get_check_constraints(table, schema)
    checks_by_name = {check["name"]: check["sqltext"] for check in checks}
    for field, _, _, _, domain in fields:
        if field in {"Status", "Role"}:
            expected = {word.strip() for word in domain.split(",")}
            condition = checks_by_name[f"ck_{table}_{field.lower()}"]
            assert set(re.findall(r"'([A-Za-z]+)'", condition)) == expected
        if "非空白" in domain:
            assert (
                "[^[:space:]]" in checks_by_name[f"ck_{table}_{field.lower()}_nonblank"]
            )
    if table == "event_sponsor":
        amount = next(
            col
            for col in schema_inspector.get_columns(table, schema)
            if col["name"] == "sponsor_amount"
        )
        assert amount["default"].split("::")[0].strip("'") == "0"


def test_partial_unique_indexes_preserve_historical_assignments(db_engine):
    with Session(db_engine) as db:
        original = db.scalar(select(BoothAssignment))
        venue_booth = db.get(Booth, original.booth_id)
        extra_booth = Booth(
            market_id=venue_booth.market_id, booth_no="A02", rental_fee=Decimal("15")
        )
        other_user = db.scalar(
            select(AppUser).where(AppUser.email == "multi@example.com")
        )
        other_vendor = VendorProfile(
            user_id=other_user.user_id, brand_name="測試攤商", phone="0900111222"
        )
        db.add_all([extra_booth, other_vendor])
        db.flush()
        other_application = BoothApplication(
            vendor_id=other_vendor.vendor_id,
            market_id=venue_booth.market_id,
            status="Approved",
        )
        db.add(other_application)
        db.flush()
        for app_id, booth_id, constraint in (
            (
                original.application_id,
                extra_booth.booth_id,
                "uq_booth_assignment_active_application",
            ),
            (
                other_application.application_id,
                original.booth_id,
                "uq_booth_assignment_active_booth",
            ),
        ):
            with pytest.raises(IntegrityError) as duplicate, db.begin_nested():
                db.add(
                    BoothAssignment(
                        application_id=app_id, booth_id=booth_id, status="Active"
                    )
                )
                db.flush()
            assert duplicate.value.orig.diag.constraint_name == constraint
        db.add(
            BoothAssignment(
                application_id=original.application_id,
                booth_id=original.booth_id,
                status="Cancelled",
            )
        )
        db.flush()
        assert len(db.scalars(select(BoothAssignment)).all()) == 2


def test_checks_and_restrict_still_hold_for_direct_sql(db_engine):
    with Session(db_engine) as db:
        inventory = db.scalar(select(Inventory))
        product = db.scalar(select(Product))
        item = db.scalar(select(OrderItem))
        sponsor = db.scalar(select(EventSponsor))
        for obj, field, value, constraint in (
            (
                inventory,
                "remaining_qty",
                inventory.stocked_qty + 1,
                "ck_inventory_remaining_range",
            ),
            (product, "base_price", Decimal("-1"), "ck_product_base_price_nonnegative"),
            (
                product,
                "base_price",
                Decimal("NaN"),
                "ck_product_base_price_nonnegative",
            ),
            (item, "qty", 0, "ck_order_item_qty_positive"),
            (sponsor, "sponsor_content", None, "ck_event_sponsor_has_contribution"),
        ):
            with pytest.raises(IntegrityError) as invalid, db.begin_nested():
                setattr(obj, field, value)
                db.flush()
            assert invalid.value.orig.diag.constraint_name == constraint
        for sql in (
            "DELETE FROM product WHERE product_id = :id",
            "UPDATE product SET product_id = -1 WHERE product_id = :id",
        ):
            with pytest.raises(IntegrityError) as restricted, db.begin_nested():
                db.execute(text(sql), {"id": product.product_id})
            assert restricted.value.orig.sqlstate == "23503"

        market = db.scalar(select(MarketEvent).where(MarketEvent.status == "Ready"))
        insert = text("""
            INSERT INTO event_session (market_id,session_date,start_time,end_time)
            VALUES (:market,:day,CAST(:starts AS time),CAST(:ends AS time))
        """)
        parameters = {"market": market.market_id, "day": market.start_date}
        for starts, ends, constraint in (
            ("16:30", "18:00", "ex_event_session_market_time"),
            ("23:00", "24:00", "ck_event_session_civil_time"),
        ):
            with pytest.raises(IntegrityError) as invalid, db.begin_nested():
                db.execute(insert, {**parameters, "starts": starts, "ends": ends})
            assert invalid.value.orig.diag.constraint_name == constraint
        db.execute(insert, {**parameters, "starts": "17:00", "ends": "18:00"})
        with pytest.raises(IntegrityError) as moved, db.begin_nested():
            db.execute(
                text(
                    "UPDATE market_event SET start_date = :start WHERE market_id = :id"
                ),
                {
                    "start": date.fromordinal(market.start_date.toordinal() + 1),
                    "id": market.market_id,
                },
            )
        assert moved.value.orig.diag.constraint_name == "ck_event_session_market_dates"


def test_erd_and_relational_diagrams_match_current_dictionary():
    root = Path(__file__).resolve().parents[2] / "report/market_proposal/figures"
    manifest = json.loads(
        (root / "erd_attribute_manifest.json").read_text(encoding="utf-8")
    )
    actual = {
        (a["owner"], a["field"].lower())
        for diagram in manifest
        for a in diagram["attributes"]
    }
    expected = {
        (
            ("APP_USER" if name == "USER_ROLE" and field == "Role" else name),
            field.lower(),
        )
        for name, _, fields in CATALOG
        for field, _, _, keys, _ in fields
        if "FK " not in keys
    }
    assert actual == expected
    schema = "\n".join(p.read_text(encoding="utf-8") for p in root.glob("schema_*.tex"))
    for name, _, fields in CATALOG:
        assert name.replace("_", r"\_") in schema
        for field, *_ in fields:
            assert field.replace("_", r"\_") in schema
