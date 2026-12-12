# 效能實驗與完整重現資料

業務對應：01為主辦／顧客績效的每位顧客完成筆數與營收，02為顧客歷史列表user_id+時間倒序+LIMIT20，03為本人完成訂單歷史且選必要欄位，04為商品分類成交報表三表聚合JOIN，Mongo為單日熱門商品搜尋字詞統計。

標準差使用五次量測的母體pstdev。PostgreSQL各配置1次暖機、5次正式EXPLAIN ANALYZE BUFFERS，Mongo先取聚合結果再5次executionStats。01/02/03比較有序結果hash，04排序聚合列再比，Mongo比較兩次實際聚合結果，等價assertion全部通過。單機Docker VM快取及背景服務共享，數值為查詢內部時間，未含API網路延遲。


```json
{
  "counts": {
    "alembic_version": 1,
    "app_user": 5385,
    "auth_session": 0,
    "booth": 2669,
    "booth_application": 2149,
    "booth_assignment": 2149,
    "customer_order": 100001,
    "equipment": 12,
    "event_equipment": 1248,
    "event_session": 112,
    "event_sponsor": 310,
    "inventory": 21481,
    "market_event": 110,
    "order_item": 199907,
    "product": 3001,
    "product_category": 6,
    "sponsor": 25,
    "staff_assignment": 625,
    "user_role": 5688,
    "vendor_profile": 301,
    "venue": 7
  },
  "benchmark_database": "handoff_benchmark",
  "buyer": 1289,
  "samples": 5
}
```


## 環境


```json
{
  "database": {
    "postgresql": "PostgreSQL 17.12 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit",
    "platform": "Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41",
    "logical_cpus": 16,
    "captured_at": "2026-12-11 13:04:43.598595+00:00",
    "postgres_database": "handoff_history_demo",
    "mongo_database": "history_v2_behavior"
  },
  "host_cpu": {
    "Name": "AMD Ryzen 7 7700 8-Core Processor              ",
    "NumberOfCores": 8,
    "NumberOfLogicalProcessors": 16
  },
  "host_memory": {
    "TotalPhysicalMemory": 33346736128
  },
  "settings": [
    {
      "name": "TimeZone",
      "setting": "UTC",
      "unit": null
    },
    {
      "name": "default_transaction_isolation",
      "setting": "read committed",
      "unit": null
    },
    {
      "name": "effective_cache_size",
      "setting": "524288",
      "unit": "8kB"
    },
    {
      "name": "max_connections",
      "setting": "100",
      "unit": null
    },
    {
      "name": "random_page_cost",
      "setting": "4",
      "unit": null
    },
    {
      "name": "seq_page_cost",
      "setting": "1",
      "unit": null
    },
    {
      "name": "shared_buffers",
      "setting": "16384",
      "unit": "8kB"
    },
    {
      "name": "work_mem",
      "setting": "4096",
      "unit": "kB"
    }
  ]
}
```


# 效能實驗

每種配置先暖機一次，再量測五次。所有結果來自相同資料與參數。

| 實驗 | 中位時間 ms | 平均 ms | 標準差 ms |
| --- | --- | --- | --- |
| 01_correlated | 147.418 | 152.698 | 11.739 |
| 01_grouped | 20.407 | 20.404 | 0.211 |
| 02_existing_keys | 0.070 | 0.072 | 0.004 |
| 02_single | 0.067 | 0.075 | 0.015 |
| 02_composite | 0.038 | 0.040 | 0.005 |
| 03_baseline | 0.071 | 0.079 | 0.017 |
| 03_covering | 0.044 | 0.062 | 0.040 |
| 03_partial_covering | 0.032 | 0.032 | 0.001 |
| 04_optimizer | 59.392 | 60.188 | 2.153 |
| 04_educational_nestloop | 101.492 | 101.802 | 2.079 |
| 04_educational_hashjoin | 57.906 | 58.119 | 1.568 |
| 04_educational_mergejoin | 85.025 | 85.791 | 3.076 |

01_correlated 至 01_grouped 的中位時間比為 7.22 倍。

02_existing_keys 至 02_composite 的中位時間比為 1.84 倍。

03_baseline 至 03_partial_covering 的中位時間比為 2.22 倍。

04_educational 為教學用的 planner 限制實驗。正式查詢由 04_optimizer 的正常最佳化器決定計畫。

既有 PK、UNIQUE 與約束索引全程保留。可用索引差異請連同各 JSON 的 Scan、Loops、Rows 和 Buffers 判讀。

## 對應基準比較

| 前 | 後 | 中位數改善倍數 |
| --- | --- | --- |
| 01_correlated | 01_grouped | 7.2239 |
| 02_single | 02_composite | 1.7632 |
| 03_baseline | 03_covering | 1.6136 |
| 03_covering | 03_partial_covering | 1.375 |


03 partial版本同時是covering，不能把所有改善僅歸因partial。Heap Fetches見plan_nodes，資料更新後visibility map可能仍需回heap，不能只憑INCLUDE宣稱完全免heap。

## 01_correlated


```sql
SELECT u.user_id,(SELECT count(*) FROM customer_order o WHERE o.user_id=u.user_id AND o.status='Completed') AS n,
           (SELECT coalesce(sum(total_amount),0) FROM customer_order o WHERE o.user_id=u.user_id AND o.status='Completed') AS revenue
           FROM app_user u ORDER BY u.user_id
```


DDL執行歷程：


```sql
-- 尚未執行實驗DDL，使用原有索引
```


結果列5385，等價檢查SHA-256 `ab00a7c28c91e5d58821b9b4bb7690020a92aaea04e4be86a9f35a1afebd9c93`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Index Only Scan | 5385 | 1 | 230353 | 0 | pk_app_user |
| Aggregate | 1 | 5385 | 115168 | 0 | None |
| Bitmap Heap Scan | 17 | 5385 | 115168 | 0 | None |
| Bitmap Index Scan | 19 | 5385 | 16188 | 0 | ix_customer_order_user_history |
| Aggregate | 1 | 5385 | 115168 | 0 | None |
| Bitmap Heap Scan | 17 | 5385 | 115168 | 0 | None |
| Bitmap Index Scan | 19 | 5385 | 16188 | 0 | ix_customer_order_user_history |


全部5次raw計畫在results/benchmark/01_correlated.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 01_grouped


```sql
WITH s AS (SELECT user_id,count(*) AS n,sum(total_amount) AS revenue FROM customer_order WHERE status='Completed' GROUP BY user_id)
           SELECT u.user_id,coalesce(s.n,0) AS n,coalesce(s.revenue,0) AS revenue FROM app_user u LEFT JOIN s USING(user_id) ORDER BY u.user_id
```


DDL執行歷程：


```sql
-- 尚未執行實驗DDL，使用原有索引
```


結果列5385，等價檢查SHA-256 `ab00a7c28c91e5d58821b9b4bb7690020a92aaea04e4be86a9f35a1afebd9c93`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Merge Join | 5385 | 1 | 1351 | 0 | None |
| Index Only Scan | 5385 | 1 | 17 | 0 | pk_app_user |
| Sort | 4838 | 1 | 1334 | 0 | None |
| Subquery Scan | 4838 | 1 | 1334 | 0 | None |
| Aggregate | 4838 | 1 | 1334 | 0 | None |
| Seq Scan | 89768 | 1 | 1334 | 0 | None |


全部5次raw計畫在results/benchmark/01_grouped.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 02_existing_keys


```sql
SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id=1289 ORDER BY order_time DESC,order_id DESC LIMIT 20
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
```


結果列20，等價檢查SHA-256 `8081d7da854129381638d38f87c139418db93ec80f1d56f101121fabad3ef473`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Limit | 20 | 1 | 62 | 0 | None |
| Sort | 20 | 1 | 62 | 0 | None |
| Bitmap Heap Scan | 61 | 1 | 62 | 0 | None |
| Bitmap Index Scan | 61 | 1 | 3 | 0 | uq_customer_order_user_id_request_token |


全部5次raw計畫在results/benchmark/02_existing_keys.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 02_single


```sql
SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id=1289 ORDER BY order_time DESC,order_id DESC LIMIT 20
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
```


結果列20，等價檢查SHA-256 `8081d7da854129381638d38f87c139418db93ec80f1d56f101121fabad3ef473`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Limit | 20 | 1 | 61 | 0 | None |
| Sort | 20 | 1 | 61 | 0 | None |
| Bitmap Heap Scan | 61 | 1 | 61 | 0 | None |
| Bitmap Index Scan | 61 | 1 | 2 | 0 | experiment_user |


全部5次raw計畫在results/benchmark/02_single.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 02_composite


```sql
SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id=1289 ORDER BY order_time DESC,order_id DESC LIMIT 20
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
```


結果列20，等價檢查SHA-256 `8081d7da854129381638d38f87c139418db93ec80f1d56f101121fabad3ef473`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Limit | 20 | 1 | 22 | 0 | None |
| Index Scan | 20 | 1 | 22 | 0 | experiment_history |


全部5次raw計畫在results/benchmark/02_composite.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 03_baseline


```sql
SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id=1289 AND status='Completed' ORDER BY order_time DESC,order_id DESC LIMIT 20
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
DROP INDEX experiment_history
```


結果列20，等價檢查SHA-256 `4709eb284fccad598c048136673cf487e0f1c472059f53f857da77d208bc9fa3`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Limit | 20 | 1 | 62 | 0 | None |
| Sort | 20 | 1 | 62 | 0 | None |
| Bitmap Heap Scan | 56 | 1 | 62 | 0 | None |
| Bitmap Index Scan | 61 | 1 | 3 | 0 | uq_customer_order_user_id_request_token |


全部5次raw計畫在results/benchmark/03_baseline.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 03_covering


```sql
SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id=1289 AND status='Completed' ORDER BY order_time DESC,order_id DESC LIMIT 20
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
DROP INDEX experiment_history
CREATE INDEX experiment_full ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount,status)
```


結果列20，等價檢查SHA-256 `4709eb284fccad598c048136673cf487e0f1c472059f53f857da77d208bc9fa3`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Limit | 20 | 1 | 4 | 0 | None |
| Index Only Scan | 20 | 1 | 4 | 0 | experiment_full |


全部5次raw計畫在results/benchmark/03_covering.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 03_partial_covering


```sql
SELECT order_id,order_time,total_amount FROM customer_order WHERE user_id=1289 AND status='Completed' ORDER BY order_time DESC,order_id DESC LIMIT 20
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
DROP INDEX experiment_history
CREATE INDEX experiment_full ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount,status)
DROP INDEX experiment_full
CREATE INDEX experiment_partial ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount) WHERE status='Completed'
```


結果列20，等價檢查SHA-256 `4709eb284fccad598c048136673cf487e0f1c472059f53f857da77d208bc9fa3`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Limit | 20 | 1 | 4 | 0 | None |
| Index Only Scan | 20 | 1 | 4 | 0 | experiment_partial |


全部5次raw計畫在results/benchmark/03_partial_covering.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 04_optimizer


```sql
SELECT p.category_id,sum(i.qty*i.unit_price) FROM order_item i JOIN customer_order o USING(order_id) JOIN product p USING(product_id) WHERE o.status='Completed' GROUP BY p.category_id
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
DROP INDEX experiment_history
CREATE INDEX experiment_full ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount,status)
DROP INDEX experiment_full
CREATE INDEX experiment_partial ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount) WHERE status='Completed'
```


結果列6，等價檢查SHA-256 `2d4ad4b4649b11ae3f0214aedf85a0f418fe36f4afc14973e871b9d97687854f`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Aggregate | 6 | 1 | 2892 | 0 | None |
| Gather Merge | 11 | 1 | 2892 | 0 | None |
| Sort | 6 | 2 | 2892 | 0 | None |
| Aggregate | 6 | 2 | 2883 | 0 | None |
| Hash Join | 89734 | 2 | 2883 | 0 | None |
| Hash Join | 89734 | 2 | 2804 | 0 | None |
| Seq Scan | 99954 | 2 | 1470 | 0 | None |
| Hash | 44884 | 2 | 1334 | 0 | None |
| Seq Scan | 89768 | 1 | 1334 | 0 | None |
| Hash | 3001 | 2 | 76 | 0 | None |
| Seq Scan | 3001 | 2 | 76 | 0 | None |


全部5次raw計畫在results/benchmark/04_optimizer.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 04_educational_nestloop


```sql
SELECT p.category_id,sum(i.qty*i.unit_price) FROM order_item i JOIN customer_order o USING(order_id) JOIN product p USING(product_id) WHERE o.status='Completed' GROUP BY p.category_id
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
DROP INDEX experiment_history
CREATE INDEX experiment_full ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount,status)
DROP INDEX experiment_full
CREATE INDEX experiment_partial ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount) WHERE status='Completed'
```


結果列6，等價檢查SHA-256 `2d4ad4b4649b11ae3f0214aedf85a0f418fe36f4afc14973e871b9d97687854f`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Aggregate | 6 | 1 | 379011 | 0 | None |
| Gather Merge | 11 | 1 | 379011 | 0 | None |
| Sort | 6 | 2 | 379011 | 0 | None |
| Aggregate | 6 | 2 | 379002 | 0 | None |
| Nested Loop | 89734 | 2 | 379002 | 0 | None |
| Nested Loop | 89734 | 2 | 361142 | 0 | None |
| Seq Scan | 44884 | 2 | 1334 | 0 | None |
| Index Scan | 2 | 89768 | 359808 | 0 | pk_order_item |
| Memoize | 1 | 179468 | 17860 | 0 | None |
| Index Scan | 1 | 5953 | 17860 | 0 | pk_product |


全部5次raw計畫在results/benchmark/04_educational_nestloop.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 04_educational_hashjoin


```sql
SELECT p.category_id,sum(i.qty*i.unit_price) FROM order_item i JOIN customer_order o USING(order_id) JOIN product p USING(product_id) WHERE o.status='Completed' GROUP BY p.category_id
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
DROP INDEX experiment_history
CREATE INDEX experiment_full ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount,status)
DROP INDEX experiment_full
CREATE INDEX experiment_partial ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount) WHERE status='Completed'
```


結果列6，等價檢查SHA-256 `2d4ad4b4649b11ae3f0214aedf85a0f418fe36f4afc14973e871b9d97687854f`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Aggregate | 6 | 1 | 2892 | 0 | None |
| Gather Merge | 11 | 1 | 2892 | 0 | None |
| Sort | 6 | 2 | 2892 | 0 | None |
| Aggregate | 6 | 2 | 2883 | 0 | None |
| Hash Join | 89734 | 2 | 2883 | 0 | None |
| Hash Join | 89734 | 2 | 2804 | 0 | None |
| Seq Scan | 99954 | 2 | 1470 | 0 | None |
| Hash | 44884 | 2 | 1334 | 0 | None |
| Seq Scan | 44884 | 2 | 1334 | 0 | None |
| Hash | 3001 | 2 | 76 | 0 | None |
| Seq Scan | 3001 | 2 | 76 | 0 | None |


全部5次raw計畫在results/benchmark/04_educational_hashjoin.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## 04_educational_mergejoin


```sql
SELECT p.category_id,sum(i.qty*i.unit_price) FROM order_item i JOIN customer_order o USING(order_id) JOIN product p USING(product_id) WHERE o.status='Completed' GROUP BY p.category_id
```


DDL執行歷程：


```sql
DROP INDEX "ix_customer_order_assignment_time"
DROP INDEX "ix_customer_order_user_history"
CREATE INDEX experiment_user ON customer_order(user_id)
DROP INDEX experiment_user
CREATE INDEX experiment_history ON customer_order(user_id,order_time DESC,order_id DESC)
DROP INDEX experiment_history
CREATE INDEX experiment_full ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount,status)
DROP INDEX experiment_full
CREATE INDEX experiment_partial ON customer_order(user_id,order_time DESC,order_id DESC) INCLUDE(total_amount) WHERE status='Completed'
```


結果列6，等價檢查SHA-256 `2d4ad4b4649b11ae3f0214aedf85a0f418fe36f4afc14973e871b9d97687854f`。

| Node | Rows | Loops | Hit | Read | Index |
| --- | --- | --- | --- | --- | --- |
| Aggregate | 6 | 1 | 6739 | 0 | None |
| Gather Merge | 11 | 1 | 6739 | 0 | None |
| Sort | 6 | 2 | 6739 | 0 | None |
| Aggregate | 6 | 2 | 6733 | 0 | None |
| Merge Join | 89734 | 2 | 6733 | 0 | None |
| Sort | 89734 | 2 | 6637 | 0 | None |
| Merge Join | 89734 | 2 | 6637 | 0 | None |
| Index Scan | 99954 | 2 | 3422 | 0 | pk_order_item |
| Index Scan | 89662 | 2 | 3215 | 0 | pk_customer_order |
| Sort | 3001 | 2 | 96 | 0 | None |
| Seq Scan | 3001 | 2 | 96 | 0 | None |


全部5次raw計畫在results/benchmark/04_educational_mergejoin.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。

## MongoDB


```json
[
  {
    "$match": {
      "dataset": "history-v2",
      "action": "search_product",
      "timestamp": {
        "$gte": "2026-10-10 00:00:00+08:00",
        "$lt": "2026-10-11 00:00:00+08:00"
      }
    }
  },
  {
    "$group": {
      "_id": "$keyword",
      "count": {
        "$sum": 1
      }
    }
  },
  {
    "$sort": {
      "_id": 1
    }
  }
]
```



```json
[
  {
    "configuration": "natural",
    "samples_ms": [
      68,
      65,
      66,
      67,
      72
    ],
    "mean_ms": 67.6,
    "stddev_ms": 2.4166091947189146,
    "median_ms": 67,
    "documents_examined": 350000,
    "keys_examined": 0
  },
  {
    "configuration": "index",
    "samples_ms": [
      2,
      2,
      1,
      1,
      1
    ],
    "mean_ms": 1.4,
    "stddev_ms": 0.4898979485566356,
    "median_ms": 1,
    "documents_examined": 1683,
    "keys_examined": 1683
  }
]
```


索引DDL為db.user_actions.createIndex({action:1,timestamp:1})。COLLSCAN使用hint {$natural:1}，索引使用action_1_timestamp_1，條件、期間及dataset完全相同，結果等價。完整executionStats在mongo_natural.json和mongo_index.json。

MongoDB自然掃描與索引掃描的中位時間比為 67.00 倍。MongoexecutionTimeMillis為整數ms，需連同各次樣本與掃描文件數解讀。

## 正式Schema決策

0003的ix_customer_order_user_history(user_id,order_time DESC,order_id DESC)與顧客歷史API過濾排序相符，繼續保留。顧客分布修正後單次查詢為微秒等級，報告同時列絕對ms，避免只報倍數。single、covering及partial covering僅用於隔離實驗，不繼續疊加正式索引，降低重複索引及寫入成本。04強制演算法是教學比較，正式查詢由optimizer選擇。Mongo沿用store.initialize的3個業務索引，測試不修改collection索引。
