"""Write concise operational interpretations using only saved measured results."""
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "analysis/results"


def rows(prefix):
    return json.loads(next(root.glob(prefix+"*.json")).read_text(encoding="utf-8"))


q1,q2,q3,q4,q5,q6,q7,q8=[rows(f"Q0{i}") for i in range(1,9)]
top=q1[0]
categories=defaultdict(Decimal)
for row in q2:
    categories[row["category_name"]]+=Decimal(row["revenue"])
best_category=max(categories,key=categories.get)
peak=max(q4,key=lambda r:r["orders"])
revenue=sum(Decimal(r["monetary"]) for r in q5)
returning=sum(r["frequency"]>1 for r in q5)/len(q5)
top_tenth=sum(Decimal(r["monetary"]) for r in q5[:max(1,len(q5)//10)])/revenue
zero=sum(r["zero_results"] for r in q6)/sum(r["searches"] for r in q6)
documents=["# 八項分析結果與解讀", "", "以下數字取自固定種子的合成歷史與明示的 Demo 操作，不作真實市場推估。", "",
 f"1. Q01 最高營收場為 {top['market_name']}，Completed 營收 {top['revenue']}，訂單 {top['completed_orders']}，客單 {top['basket']}。同場地成長率依前一場計算，應連同生成的四種規模權重解讀。",
 f"2. Q02 最高成交額分類為 {best_category}，共 {categories[best_category]:.2f}。商品排行可協助招商與品項供給，分類的價格帶是本次營收差異的來源之一。",
 f"3. Q03 有效分配 {sum(r['active_booths'] for r in q3)} 攤，實體 {sum(r['physical_booths'] for r in q3)} 攤，其中零成交 {sum(r['zero_sales_booths'] for r in q3)} 攤。生成器對歷史每攤都建立 Active 分配，新增的現場展示尚無成交，可用此指標定位。",
 f"4. Q04 最高筆數分組為臺北星期 {peak['weekday']}、{peak['hour']} 時，{peak['orders']} 筆，完成率 {peak['completed_pct']}%，取消率 {peak['cancelled_pct']}%。人力調度可依此排序，尖峰由生成器的時段分布造成。",
 f"5. Q05 有成交顧客 {len(q5)} 人，至少兩次成交比例 {returning:.2%}，金額前 10% 顧客占營收 {top_tenth:.2%}。固定資料集的高活躍分布可驗證分群與集中度查詢。",
 f"6. Q06 搜尋首位為 {q6[0]['_id']}，{q6[0]['searches']} 次，零結果率 {q6[0]['zero_result_ratio']:.2%}。全部記錄搜尋的零結果率 {zero:.2%}，可優先調查高搜尋而零結果的字詞。",
 f"7. Q07 最大行為分組為 {q7[0]['_id']}，{q7[0]['events']} 筆。時間換算使用 Asia/Taipei，營運可選較少觀測的時段安排維護。",
 f"8. Q08 整合 {len(q8)} 個商品，使用 2025 UTC 年度的完成訂單數與瀏覽事件數。零瀏覽比值為 null，其餘依 orders_per_view 排序，可定位高瀏覽低成交的品項。生成的行為與訂單沒有個人歸因，保留事件層級的比值定義。",
]
(root / "interpretation.md").write_text("\n\n".join(documents),encoding="utf-8")
