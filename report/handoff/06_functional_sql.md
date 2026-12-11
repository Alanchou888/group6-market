# 使用者功能的 SQL 與交易

本文件依 `markets/service.py`、`vendor_booth/service.py`、`orders/service.py` 與 `operations/service.py` 整理。`:name` 為傳給 SQLAlchemy text 的綁定參數。執行前需由 Router 完成登入角色與資料所有權驗證，具體範例的 id 從正常 API 回應取得。所有明細、價格與狀態都重新由 PostgreSQL 查驗。

## 1. 市集搜尋

訪客取得非 Planning 場次，日期區間採交集。這是單一讀取交易，分頁另有 count。

```sql
SELECT m.*,v.venue_name FROM market_event m JOIN venue v USING(venue_id)
WHERE m.status <> 'Planning'
  AND m.end_date >= :date_from AND m.start_date <= :date_to
  AND (m.market_name ILIKE :keyword OR v.venue_name ILIKE :keyword)
ORDER BY m.start_date,m.market_id LIMIT :page_size OFFSET :offset;
```

## 2. 申請市集

Vendor 以自己的品牌申請。鎖住市集後驗證 Applying 與 `application_start <= clock_timestamp() < application_end`，再新增申請，成功才 commit。同品牌同場的 UNIQUE 衝突回 409。

```sql
SELECT * FROM market_event WHERE market_id=:market_id FOR UPDATE;
SELECT vendor_id FROM vendor_profile WHERE user_id=:user_id AND status='Active';
INSERT INTO booth_application(vendor_id,market_id,application_note)
VALUES(:vendor_id,:market_id,:note) RETURNING application_id;
```

## 3. 核准及分配

Organizer 先按市集、申請、攤位順序鎖定，再驗證申請 Approved、攤位 Open、同場及沒有 Active 分配。審核和分配為各自的 API 交易。分配受到兩個 Partial UNIQUE 保護。

```sql
SELECT * FROM market_event WHERE market_id=:market_id FOR UPDATE;
SELECT * FROM booth_application WHERE application_id=:application_id FOR UPDATE;
SELECT * FROM booth WHERE booth_id=:booth_id FOR UPDATE;
SELECT * FROM booth_assignment
WHERE status='Active' AND (application_id=:application_id OR booth_id=:booth_id);
INSERT INTO booth_assignment(application_id,booth_id)
VALUES(:application_id,:booth_id) RETURNING assignment_id;
```

## 4. 下單扣庫存

Customer 先用 `(user_id,request_token)` 查重，按市集 FOR SHARE、分配、庫存商品代號排序取鎖，重驗營業時段及餘量。新增訂單、成交單價快照明細與扣庫存同交易。程式先 flush 訂單來取得主鍵，總額加總後再 commit。Token 衝突時 rollback，再查既有訂單。

```sql
SELECT * FROM customer_order WHERE user_id=:user_id AND request_token=:token;
SELECT * FROM market_event WHERE market_id=:market_id FOR SHARE;
SELECT * FROM booth_assignment WHERE assignment_id=:assignment_id FOR UPDATE;
SELECT * FROM inventory WHERE assignment_id=:assignment_id
AND product_id=ANY(:product_ids) ORDER BY product_id FOR UPDATE;
INSERT INTO customer_order(user_id,assignment_id,request_token,order_time,total_amount)
VALUES(:user_id,:assignment_id,:token,:now,0) RETURNING order_id;
INSERT INTO order_item(order_id,product_id,unit_price,qty)
VALUES(:order_id,:product_id,:selling_price,:qty);
UPDATE inventory SET remaining_qty=remaining_qty-:qty
WHERE assignment_id=:assignment_id AND product_id=:product_id;
UPDATE customer_order SET total_amount=:calculated_total WHERE order_id=:order_id;
```

## 5. 取消與回補

Customer 或攤位擁有者對 Pending 訂單取消。先按市集、分配、訂單、庫存取鎖，只處理原本 Pending 明細，同交易寫 Cancelled 與 cancelled_time 並回補。重送保留原時間。A 取消整場、B 取消分配接用同一 Session，外層 commit。

```sql
SELECT * FROM customer_order WHERE order_id=:order_id FOR UPDATE;
SELECT product_id,qty FROM order_item WHERE order_id=:order_id ORDER BY product_id;
SELECT * FROM inventory WHERE assignment_id=:assignment_id
AND product_id=ANY(:product_ids) ORDER BY product_id FOR UPDATE;
UPDATE customer_order SET status='Cancelled',cancelled_time=:now
WHERE order_id=:order_id AND status='Pending';
UPDATE inventory SET remaining_qty=remaining_qty+:qty
WHERE assignment_id=:assignment_id AND product_id=:product_id;
```

## 6. 確認付款取貨

Vendor 在持鎖後用資料庫時間判斷距下單未超過十分鐘。逾期先取消回補，再回 409。完成或取消都是終態。

```sql
SELECT * FROM customer_order WHERE order_id=:order_id FOR UPDATE;
SELECT clock_timestamp();
UPDATE customer_order SET status='Completed',completed_time=:now
WHERE order_id=:order_id AND status='Pending';
```

## 7. 器材配置

Organizer 先鎖目標市集，再按器材 id 取鎖，重讀非取消市集的整場日期需求，以相交區間最大同日需求核算容量。失敗回 409。調低總量及 A 改期同樣會核對既有配置。

```sql
SELECT * FROM market_event WHERE market_id=:market_id FOR UPDATE;
SELECT * FROM equipment WHERE equipment_id=:equipment_id FOR UPDATE;
SELECT m.start_date,m.end_date,e.qty FROM event_equipment e
JOIN market_event m USING(market_id)
WHERE equipment_id=:equipment_id AND m.status<>'Cancelled';
INSERT INTO event_equipment(market_id,equipment_id,qty)
VALUES(:market_id,:equipment_id,:qty)
ON CONFLICT(market_id,equipment_id) DO UPDATE SET qty=excluded.qty;
```

## 8. 逾時取消與 MongoDB

背景 expirer 先選候選 Pending，再按市集、分配與訂單重鎖，沿用第 5 項回補。MongoDB 成功事件在 PostgreSQL commit 後寫，event_id 固定，updateOne 使用 `$setOnInsert` 與 upsert，重送只保留一次。

```sql
SELECT order_id,assignment_id FROM customer_order
WHERE status='Pending' AND order_time < clock_timestamp()-interval '10 minutes'
ORDER BY assignment_id,order_id;
```

```javascript
db.user_actions.updateOne(
  {event_id: "place_order:123"},
  {$setOnInsert: {event_id: "place_order:123", action: "place_order",
    order_id: 123, timestamp: new Date(), session_id: "user:7", user_id: 7}},
  {upsert: true})
```


## 實際ORM發出的SQL

results/functional_sql_trace.jsonl由本輪pytest的SQLAlchemy before_cursor_execute擷取，每列附test nodeid及真正送至PostgreSQL的SQL，未保存parameters，避免密碼摘要、cookie及個人值。可依測試名稱定位市集搜尋、申請、分配、庫存、下單、取貨、取消、器材及報表。

上文:name為參數化業務語意，trace是psycopg的%(name)s形式。第9節記載精確lock order及mode，包含C的market/assignment FOR SHARE，完整service原碼隨包附上。共8項功能，非假API或未執行的理想流程。
