"""Create a fresh demo through the real A/B/C APIs. No existing records are removed."""
import argparse
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar
from uuid import uuid4
from zoneinfo import ZoneInfo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    prefix = args.base_url.rstrip("/") + "/api/v1"

    def session(email):
        client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        def api(method, path, payload=None):
            body = json.dumps(payload).encode() if payload is not None else None
            request = urllib.request.Request(prefix+path, data=body, method=method, headers={"Content-Type": "application/json"})
            with client.open(request) as response:
                raw = response.read()
                return json.loads(raw) if raw else None
        api("POST", "/auth/login", {"email": email, "password": "MarketDemo!2026"})
        return api

    admin = session("organizer@example.com")
    vendor = session("vendor@example.com")
    now = datetime.now(timezone.utc)
    day = now.astimezone(ZoneInfo("Asia/Taipei")).date().isoformat()
    label = "現場展示 " + uuid4().hex[:8]
    venue = admin("POST", "/venues", dict(venue_name=label, address="合成展示場地"))
    draft = dict(venue_id=venue["venue_id"], market_name=label, start_date=day, end_date=day,
                 application_start=(now-timedelta(days=1)).isoformat(), application_end=(now+timedelta(hours=1)).isoformat())
    market = admin("POST", "/markets", draft)
    path = f'/markets/{market["market_id"]}'
    admin("PATCH", path+"/status", {"status": "Applying"})
    application = vendor("POST", "/applications", {"market_id": market["market_id"]})
    admin("PATCH", f'/applications/{application["application_id"]}/review', {"status": "Approved"})
    booth = admin("POST", "/booths", dict(market_id=market["market_id"], booth_no="DEMO1", rental_fee="0"))
    assignment = admin("POST", "/assignments", dict(application_id=application["application_id"], booth_id=booth["booth_id"]))
    category = admin("POST", "/products/categories", {"category_name": label})
    product = vendor("POST", "/products", dict(category_id=category["category_id"], product_name="最後一件示範商品 "+label, base_price="33"))
    draft.update(application_start=(now-timedelta(days=3)).isoformat(), application_end=(now-timedelta(days=2)).isoformat())
    admin("PUT", path, draft)
    admin("POST", path+"/sessions", dict(session_date=day, start_time="00:00", end_time="23:59:59"))
    admin("PATCH", path+"/status", {"status": "Ready"})
    admin("PATCH", path+"/status", {"status": "Ongoing"})
    vendor("PUT", f'/inventory/{assignment["assignment_id"]}/{product["product_id"]}', dict(selling_price="33", stocked_qty=1))
    equipment = admin("POST", "/equipment", dict(equipment_name="展示折疊桌 "+label, total_qty=3))
    admin("PUT", f'/equipment/markets/{market["market_id"]}/{equipment["equipment_id"]}', {"qty": 2})
    sponsor = admin("POST", "/sponsors", {"sponsor_name": "合成示範贊助 "+label})
    admin("PUT", f'/sponsors/markets/{market["market_id"]}/{sponsor["sponsor_id"]}', {"sponsor_amount": "1000"})
    staff = next(row for row in admin("GET", "/staff/eligible") if row["user_name"] == "市集工作人員")
    admin("PUT", f'/staff/markets/{market["market_id"]}/{staff["user_id"]}', {"duty": "入口引導及示範操作"})
    print(json.dumps(dict(market_id=market["market_id"], assignment_id=assignment["assignment_id"], product_id=product["product_id"], url=args.base_url+path), ensure_ascii=False))


if __name__ == "__main__":
    main()
