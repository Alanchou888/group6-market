# 八項營運分析定稿

完整CSV/JSON在results/analysis，期間及參考日在scope.json，全部由analysis/run_all.py實際查詢。

Q01只比Finished，同venue、同系列（名稱｜前）、同星期及總營業秒數，前場不存在或零營收則null。它是可比場次變動，沒有控制天氣或品牌組合，不能推論因果。

Q02 category_share_pct為分類完成明細營收/全體完成明細營收，同分類各商品重複比例，不能再加總重複值。另計top10商品及top10%商品集中度。

Q03 current_allocated_pct=有Active分配攤位/實體攤位，historical_ever_allocated_pct=曾有任何分配攤位/實體攤位，revenue_per_ever_allocated_booth=歷史全部完成營收/曾分配攤位。zero_sales_booths=曾分配且完成營收為0，含只有取消訂單者，未分配不計。缺少分配取消時間，無法重建逐分鐘佔用，沒有稱時間加權使用率。

Q04依下單的臺北星期及小時，訂單分母含Completed/Cancelled/Pending，收入僅Completed，取消率=Cancelled/全部訂單。

Q05 F為區間內完成訂單，M為其總額，R為固定參考日期減最後完成的臺北日期。回購為F>=2的完成購買者比例。分群使用明確R/F門檻。NTILE以user_id破同分，不當作自然客群。5,000位候選顧客中零完成者另列，不進RFM。

Q06限兩種search action、trim非空字串、數值result_count，依action+keyword分組。零結果率=該組result_count=0事件/有效搜尋事件。不同session只作輔助指標，缺失result_count不算零。

Q07 BSON UTC儲存，$isoDayOfWeek及$hour明確timezone=Asia/Taipei，UTC02時為臺北10時。

Q08同期間商品完成訂單事件/商品瀏覽事件，union兩端product_id，views=0回null，可大於1。沒有使用者層級歸因，名稱固定瀏覽成交比。

## Q01


```sql
WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), sales AS (
 SELECT market_id,count(*) FILTER(WHERE status='Completed') completed_orders,coalesce(sum(total_amount) FILTER(WHERE status='Completed'),0) revenue,count(DISTINCT user_id) FILTER(WHERE status='Completed') buyers FROM orders GROUP BY market_id
), sessions AS (SELECT market_id,sum(extract(epoch FROM end_time-start_time)) duration_seconds FROM event_session GROUP BY market_id), compared AS (
 SELECT m.market_id,m.market_name,m.venue_id,m.start_date,m.status,s.duration_seconds,coalesce(x.completed_orders,0) completed_orders,coalesce(x.revenue,0) revenue,coalesce(x.buyers,0) buyers,
 lag(x.revenue) OVER(PARTITION BY m.venue_id,split_part(m.market_name,'｜',1),extract(isodow FROM m.start_date),s.duration_seconds ORDER BY m.start_date,m.market_id) previous_comparable_revenue
 FROM scope m JOIN sessions s USING(market_id) LEFT JOIN sales x USING(market_id) WHERE m.status='Finished')
SELECT *,round(revenue/nullif(completed_orders,0),2) basket,round(100.0*(revenue/NULLIF(previous_comparable_revenue,0)-1),2) venue_growth_pct FROM compared ORDER BY revenue DESC,market_id;
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "market_id": 110,
    "market_name": "北平東路好物集｜11月29日",
    "venue_id": 7,
    "start_date": "2026-11-29",
    "status": "Finished",
    "duration_seconds": "28800.000000",
    "completed_orders": 1545,
    "revenue": "868800.00",
    "buyers": 1246,
    "previous_comparable_revenue": "320710.00",
    "basket": "562.33",
    "venue_growth_pct": "170.90"
  },
  {
    "market_id": 26,
    "market_name": "北平東路好物集｜09月19日",
    "venue_id": 7,
    "start_date": "2026-09-19",
    "status": "Finished",
    "duration_seconds": "28800.000000",
    "completed_orders": 1104,
    "revenue": "704795.00",
    "buyers": 949,
    "previous_comparable_revenue": "674960.00",
    "basket": "638.40",
    "venue_growth_pct": "4.42"
  },
  {
    "market_id": 18,
    "market_name": "北平東路好物集｜09月12日",
    "venue_id": 7,
    "start_date": "2026-09-12",
    "status": "Finished",
    "duration_seconds": "28800.000000",
    "completed_orders": 1439,
    "revenue": "674960.00",
    "buyers": 1178,
    "previous_comparable_revenue": "447830.00",
    "basket": "469.05",
    "venue_growth_pct": "50.72"
  }
]
```


## Q02


```sql
WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), sales AS (
 SELECT p.category_id,p.product_id,p.product_name,sum(i.qty) qty,sum(i.qty*i.unit_price) revenue FROM order_item i JOIN orders o USING(order_id) JOIN product p USING(product_id) WHERE o.status='Completed' GROUP BY p.category_id,p.product_id,p.product_name)
 SELECT c.category_name,s.*,rank() OVER(PARTITION BY s.category_id ORDER BY revenue DESC) category_rank,
 sum(revenue) OVER(PARTITION BY s.category_id) category_revenue,
 round(100.0*sum(revenue) OVER(PARTITION BY s.category_id)/nullif(sum(revenue) OVER(),0),4) category_share_pct,
 round(100.0*revenue/nullif(sum(revenue) OVER(),0),4) total_share_pct FROM sales s JOIN product_category c USING(category_id) ORDER BY revenue DESC,product_id;
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "category_name": "生活陶器",
    "category_id": 5,
    "product_id": 822,
    "product_name": "手捏茶杯",
    "qty": 195,
    "revenue": "133575.00",
    "category_rank": 1,
    "category_revenue": "15070240.00",
    "category_share_pct": "37.9707",
    "total_share_pct": "0.3366"
  },
  {
    "category_name": "生活陶器",
    "category_id": 5,
    "product_id": 829,
    "product_name": "陶土湯匙",
    "qty": 183,
    "revenue": "128100.00",
    "category_rank": 2,
    "category_revenue": "15070240.00",
    "category_share_pct": "37.9707",
    "total_share_pct": "0.3228"
  },
  {
    "category_name": "生活陶器",
    "category_id": 5,
    "product_id": 2512,
    "product_name": "手捏茶杯",
    "qty": 204,
    "revenue": "126480.00",
    "category_rank": 3,
    "category_revenue": "15070240.00",
    "category_share_pct": "37.9707",
    "total_share_pct": "0.3187"
  }
]
```


## Q03


```sql
WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), sales AS (SELECT assignment_id,sum(total_amount) revenue FROM orders WHERE status='Completed' GROUP BY assignment_id),
per_booth AS (SELECT b.market_id,b.booth_id,count(a.assignment_id) FILTER(WHERE a.status='Active') active,count(a.assignment_id) ever_allocations,coalesce(sum(s.revenue),0) revenue
 FROM booth b JOIN scope m USING(market_id) LEFT JOIN booth_assignment a USING(booth_id) LEFT JOIN sales s USING(assignment_id) GROUP BY b.market_id,b.booth_id)
SELECT market_id,count(*) physical_booths,count(*) FILTER(WHERE active>0) active_booths,count(*) FILTER(WHERE ever_allocations>0) ever_allocated_booths,
 round(100.0*count(*) FILTER(WHERE active>0)/nullif(count(*),0),2) current_allocated_pct,
 round(100.0*count(*) FILTER(WHERE ever_allocations>0)/nullif(count(*),0),2) historical_ever_allocated_pct,
 sum(revenue) revenue,round(sum(revenue)/nullif(count(*) FILTER(WHERE ever_allocations>0),0),2) revenue_per_ever_allocated_booth,
 count(*) FILTER(WHERE ever_allocations>0 AND revenue=0) zero_sales_booths FROM per_booth GROUP BY market_id ORDER BY market_id;
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "market_id": 7,
    "physical_booths": 24,
    "active_booths": 18,
    "ever_allocated_booths": 19,
    "current_allocated_pct": "75.00",
    "historical_ever_allocated_pct": "79.17",
    "revenue": "513665.00",
    "revenue_per_ever_allocated_booth": "27035.00",
    "zero_sales_booths": 1
  },
  {
    "market_id": 8,
    "physical_booths": 32,
    "active_booths": 23,
    "ever_allocated_booths": 24,
    "current_allocated_pct": "71.88",
    "historical_ever_allocated_pct": "75.00",
    "revenue": "406200.00",
    "revenue_per_ever_allocated_booth": "16925.00",
    "zero_sales_booths": 1
  },
  {
    "market_id": 9,
    "physical_booths": 24,
    "active_booths": 19,
    "ever_allocated_booths": 20,
    "current_allocated_pct": "79.17",
    "historical_ever_allocated_pct": "83.33",
    "revenue": "229575.00",
    "revenue_per_ever_allocated_booth": "11478.75",
    "zero_sales_booths": 1
  }
]
```


## Q04


```sql
WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz))
SELECT extract(isodow FROM order_time AT TIME ZONE 'Asia/Taipei') weekday,extract(hour FROM order_time AT TIME ZONE 'Asia/Taipei') AS hour,count(*) orders,
 coalesce(sum(total_amount) FILTER(WHERE status='Completed'),0) revenue,round(100.0*count(*) FILTER(WHERE status='Completed')/count(*),2) completed_pct,
 round(100.0*count(*) FILTER(WHERE status='Cancelled')/count(*),2) cancelled_pct FROM orders GROUP BY 1,2 ORDER BY 1,2;
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "weekday": "6",
    "hour": "10",
    "orders": 2364,
    "revenue": "956485.00",
    "completed_pct": "92.09",
    "cancelled_pct": "7.91"
  },
  {
    "weekday": "6",
    "hour": "11",
    "orders": 6936,
    "revenue": "2772085.00",
    "completed_pct": "91.59",
    "cancelled_pct": "8.41"
  },
  {
    "weekday": "6",
    "hour": "12",
    "orders": 10751,
    "revenue": "4303945.00",
    "completed_pct": "92.08",
    "cancelled_pct": "7.92"
  }
]
```


## Q05


```sql
WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), activity AS (
 SELECT user_id,count(*) frequency,sum(total_amount) monetary,max(completed_time) latest FROM orders WHERE status='Completed' AND completed_time<CAST(:analysis_end AS timestamptz) GROUP BY user_id),
scored AS (SELECT *,CAST(:reference_date AS date)-(latest AT TIME ZONE 'Asia/Taipei')::date days_since_last_in_dataset,
 ntile(4) OVER(ORDER BY monetary,user_id) monetary_quartile,ntile(4) OVER(ORDER BY frequency,user_id) frequency_quartile,
 round(100.0*monetary/nullif(sum(monetary) OVER(),0),5) revenue_share_pct FROM activity)
SELECT *,CASE WHEN days_since_last_in_dataset<=14 AND frequency>=20 THEN '近期高頻'
 WHEN days_since_last_in_dataset<=14 THEN '近期一般' WHEN days_since_last_in_dataset<=35 THEN '待喚回' ELSE '長期未回購' END segment FROM scored ORDER BY monetary DESC,user_id;
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "user_id": 2244,
    "frequency": 50,
    "monetary": "30220.00",
    "latest": "2026-11-29 09:00:31+00:00",
    "days_since_last_in_dataset": 2,
    "monetary_quartile": 4,
    "frequency_quartile": 4,
    "revenue_share_pct": "0.07614",
    "segment": "近期高頻"
  },
  {
    "user_id": 943,
    "frequency": 46,
    "monetary": "29555.00",
    "latest": "2026-11-29 03:16:12+00:00",
    "days_since_last_in_dataset": 2,
    "monetary_quartile": 4,
    "frequency_quartile": 4,
    "revenue_share_pct": "0.07447",
    "segment": "近期高頻"
  },
  {
    "user_id": 1133,
    "frequency": 48,
    "monetary": "28505.00",
    "latest": "2026-11-29 06:25:20+00:00",
    "days_since_last_in_dataset": 2,
    "monetary_quartile": 4,
    "frequency_quartile": 4,
    "revenue_share_pct": "0.07182",
    "segment": "近期高頻"
  }
]
```


## Q06


```json
[
  {
    "$match": {
      "dataset": "history-v2",
      "timestamp": {
        "$gte": "2026-09-01 00:00:00+08:00",
        "$lt": "2026-12-01 00:00:00+08:00"
      }
    }
  },
  {
    "$match": {
      "action": {
        "$in": [
          "search_product",
          "search_market"
        ]
      },
      "keyword": {
        "$type": "string"
      },
      "result_count": {
        "$type": "number"
      }
    }
  },
  {
    "$set": {
      "keyword": {
        "$trim": {
          "input": "$keyword"
        }
      }
    }
  },
  {
    "$match": {
      "keyword": {
        "$ne": ""
      }
    }
  },
  {
    "$group": {
      "_id": {
        "action": "$action",
        "keyword": "$keyword"
      },
      "searches": {
        "$sum": 1
      },
      "sessions": {
        "$addToSet": "$session_id"
      },
      "zero_results": {
        "$sum": {
          "$cond": [
            {
              "$eq": [
                "$result_count",
                0
              ]
            },
            1,
            0
          ]
        }
      }
    }
  },
  {
    "$project": {
      "searches": 1,
      "unique_sessions": {
        "$size": "$sessions"
      },
      "zero_results": 1,
      "zero_result_ratio": {
        "$divide": [
          "$zero_results",
          "$searches"
        ]
      }
    }
  },
  {
    "$sort": {
      "searches": -1,
      "_id.action": 1,
      "_id.keyword": 1
    }
  }
]
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "_id": {
      "action": "search_product",
      "keyword": "咖啡"
    },
    "searches": 9902,
    "zero_results": 0,
    "unique_sessions": 8936,
    "zero_result_ratio": 0.0
  },
  {
    "_id": {
      "action": "search_product",
      "keyword": "芭樂"
    },
    "searches": 7750,
    "zero_results": 95,
    "unique_sessions": 7151,
    "zero_result_ratio": 0.012258064516129033
  },
  {
    "_id": {
      "action": "search_product",
      "keyword": "司康"
    },
    "searches": 5879,
    "zero_results": 37,
    "unique_sessions": 5544,
    "zero_result_ratio": 0.006293587344786528
  }
]
```


## Q07


```json
[
  {
    "$match": {
      "dataset": "history-v2",
      "timestamp": {
        "$gte": "2026-09-01 00:00:00+08:00",
        "$lt": "2026-12-01 00:00:00+08:00"
      }
    }
  },
  {
    "$group": {
      "_id": {
        "action": "$action",
        "weekday": {
          "$isoDayOfWeek": {
            "date": "$timestamp",
            "timezone": "Asia/Taipei"
          }
        },
        "hour": {
          "$hour": {
            "date": "$timestamp",
            "timezone": "Asia/Taipei"
          }
        }
      },
      "events": {
        "$sum": 1
      }
    }
  },
  {
    "$sort": {
      "events": -1,
      "_id.action": 1,
      "_id.weekday": 1,
      "_id.hour": 1
    }
  }
]
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "_id": {
      "action": "place_order",
      "weekday": 6,
      "hour": 12
    },
    "events": 10751
  },
  {
    "_id": {
      "action": "place_order",
      "weekday": 7,
      "hour": 12
    },
    "events": 10016
  },
  {
    "_id": {
      "action": "place_order",
      "weekday": 6,
      "hour": 13
    },
    "events": 10004
  }
]
```


## Q08


```python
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
```


代表性前3列，完整結果保存在附件。


```json
[
  {
    "product_id": 2,
    "completed_orders": 20,
    "views": 8,
    "orders_per_view": 2.5
  },
  {
    "product_id": 3,
    "completed_orders": 26,
    "views": 5,
    "orders_per_view": 5.2
  },
  {
    "product_id": 4,
    "completed_orders": 21,
    "views": 8,
    "orders_per_view": 2.625
  }
]
```


## 可引用摘要

全期完成89,767筆，收入NT$39,689,130.00。最高收入場為北平東路好物集｜11月29日，NT$868800.00，1545筆，客單562.33。可比較成長率96列，其餘無前期。

| 分類 | 營收 | 營收占比% |
| --- | --- | --- |
| 生活陶器 | 15070240.00 | 37.9707 |
| 織物小物 | 9481350.00 | 23.8890 |
| 日常烘焙 | 4059830.00 | 10.2291 |
| 手作飲品 | 4971240.00 | 12.5254 |
| 當季蔬果 | 6106470.00 | 15.3857 |


前10商品占2.7612%，前10%商品占37.0884%。

Q03實體2,668攤，當前有效2,044，曾分配2,148，零銷售104。

Q04尖峰星期6、12時，10,751筆，收入4303945.00，取消7.92%。取消率最低7/17時15.61%，最高7/11時8.44%。

Q05回購4,389/4,837=90.7381%，最大R=87天，5,000候選顧客中163人無完成訂單。

| 分群 | 人數 | 營收 | 營收占比% |
| --- | --- | --- | --- |
| 近期高頻 | 2090 | 27708110.0 | 69.81284 |
| 待喚回 | 474 | 1360395.0 | 3.42763 |
| 近期一般 | 1870 | 10354250.0 | 26.08838 |
| 長期未回購 | 403 | 266375.0 | 0.67115 |


Q06有效搜尋49,428，零結果7,135，加權零結果率14.4351%。首位{'action': 'search_product', 'keyword': '咖啡'}，9902次。無麩質等零結果字詞是合成供需缺口，可示範招商分析。

Q07最大分組{'action': 'place_order', 'weekday': 6, 'hour': 12}，10,751筆。Q08共3,000商品，比率須按事件觀測強度解讀。
