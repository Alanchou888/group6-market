"""Summarize only the currently saved history-v2 analysis results."""

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "analysis/results"


def rows(name):
    return json.loads((root / (name + ".json")).read_text(encoding="utf-8"))


q1 = rows("Q01_market_performance")
q4 = rows("Q04_hourly_orders")
m = rows("summary")[0]["metrics"]
peak = max(q4, key=lambda r: r["orders"])
text = f"""# history-v2分析摘要

期間為2026-09-01至2026-12-01，不含右界，時區Asia/Taipei，僅合成歷史場次，排除Demo。

完成訂單{sum(r["completed_orders"] for r in q1):,}筆，收入{sum(float(r["revenue"]) for r in q1):,.2f}。尖峰星期{peak["weekday"]}、{peak["hour"]}時，{peak["orders"]:,}筆，取消率{peak["cancelled_pct"]}%。

完成購買者{m["buyers"]:,}人，回購者{m["repurchase_buyers"]:,}人，回購率{m["repurchase_rate"]:.4%}，RFM參考日2026-12-01，最大R={m["max_recency_days"]}天。前10商品營收占{m["top10_product_revenue_share_pct"]:.4f}%，前10%商品占{m["top10pct_product_revenue_share_pct"]:.4f}%。

Q01比較同場地、系列、星期及時長的Finished場次。Q03區分Active與歷史曾分配，Q06分開兩類搜尋，Q08是完成訂單事件/瀏覽事件。詳細定義、分類及分群結果見report/handoff/07_business_analytics.md。
"""
(root / "interpretation.md").write_text(text, encoding="utf-8")
