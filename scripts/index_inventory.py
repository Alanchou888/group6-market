"""Describe the measured PostgreSQL index inventory without adding speculative indexes."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
rows = json.loads((root / "benchmark/results/indexes.json").read_text())
purposes = {
    "customer_order": "依分配和時間查訂單，或按會員與 request_token 保證下單冪等。0003 另補會員歷史排序。",
    "market_event": "市集主鍵定位，及用 GiST 保護同場地的日期範圍。",
    "event_session": "依活動與日期查時段，並保護同起點唯一與 tsrange 不重疊。",
    "booth_assignment": "保護 Active 申請和攤位的條件唯一，取消歷史可以共存。",
    "inventory": "依分配及商品直接定位庫存列與取鎖。",
    "order_item": "依訂單及商品取得成交明細。",
    "app_user": "依主鍵認證，或忽略信箱大小寫的唯一登入。",
    "auth_session": "按 token 摘要查登入、依會員撤銷、依過期時間清理。",
}
lines = ["# PostgreSQL 索引盤點", "", "以下為正式索引實驗前的實際 catalog，並非假定所有 FK 自動建索引。", ""]
for row in rows:
    purpose = purposes.get(row["tablename"], "主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。")
    lines += [f"## {row['indexname']}", "", purpose, "", "```sql", row["indexdef"]+";", "```", ""]
lines += ["## 0003 與重複檢查", "", "0003 增加 customer_order(user_id, order_time DESC, order_id DESC)，對應本人歷史的 WHERE 與排序。既有 (user_id,request_token) 前綴雖同為 user_id，排序用途不同。Completed covering 索引只留在隔離實驗，正式系統避免再加一套類似索引。", "", "event_session 的同起點 UQ 在合法非空時段下也會被時間排斥約束涵蓋，仍保留資料字典明列的唯一鍵。PK 與 UQ 的索引支援資料完整性，沒有以效能實驗為由刪除。GiST 用於區間衝突，B-tree 用於等值、順序與條件唯一，沒有為每個 FK 額外無條件建索引。"]
(root / "docs/final/indexes.md").write_text("\n".join(lines), encoding="utf-8")
