# MongoDB設計與實際文件

版本 `8.0.17`，database `history_v2_behavior`，collection `user_actions`，共350,000筆。下面文件由實庫find_one回讀，synthetic=true及dataset=history-v2明示歷史合成。BSON UTC日期匯出為UTC字串，沒有以理想化JSON代替實際文件。

| action | 筆數 | 首次UTC | 最後UTC |
| --- | --- | --- | --- |
| complete_order | 89767 | 2026-09-05 02:06:15.100000+00:00 | 2026-11-29 09:37:06.100000+00:00 |
| place_order | 100000 | 2026-09-05 02:04:15.100000+00:00 | 2026-11-29 09:36:06.100000+00:00 |
| search_market | 12332 | 2026-09-05 01:59:52+00:00 | 2026-11-29 09:19:56+00:00 |
| search_product | 37096 | 2026-09-05 01:37:25+00:00 | 2026-11-29 09:26:56+00:00 |
| view_market | 24581 | 2026-09-05 01:39:32+00:00 | 2026-11-29 09:18:36+00:00 |
| view_product | 73912 | 2026-09-05 01:42:24+00:00 | 2026-11-29 09:23:21+00:00 |
| view_vendor | 12312 | 2026-09-05 01:46:40+00:00 | 2026-11-29 09:12:22+00:00 |


共用event_id、action、session_id、user_id、timestamp，匿名user_id為null。本批匿名公開觀測39,892筆。五種公開行為可依Observation選填market_id、product_id、vendor_id、category_id、keyword、result_count、filters。place_order及complete_order由後端寫order_id、assignment_id及登入user_id。合成標記屬生成器擴充，公開API不接受任意額外欄位。

`POST /api/v1/behavior/events`驗證UUID、BigInt上限、可見參照資源，拒絕額外欄位及偽造交易action，身分由cookie取得。公開搜尋的result_count及keyword來自前端，屬觀測值，不是不可竄改的稽核。搜尋市集、搜尋商品、點入市集、展開商品及品牌會觸發公開觀測，共用Hook排除純資源refresh及短時間相同路徑。成功訂單及取貨由orders/router.py在service commit後記錄，失敗交易不寫成功事件。

去重為event_id unique加updateOne($setOnInsert,upsert=True)。訂單event_id固定place_order:<id>及complete_order:<id>，重送不重複。公開事件為UUID，去重相同UUID，沒有把不同UUID自動歸因為同一人的重複點擊。

正式client connect/socket/wait queue預設300ms，retryWrites=False、retryReads=False，初始化或寫入PyMongoError回False並記log，主要HTTP可繼續。沒有跨庫交易、outbox或durable retry，離線期間可能漏觀測，重連只重試初始化及之後的寫入。實測test_real_observations_and_dedup、test_committed_order_events_are_idempotent、test_unavailable_mongo_does_not_fail_primary_api、test_order_commit_survives_unavailable_mongo均列於pytest.xml。

## 實際索引

```json
[
  {
    "v": 2,
    "key": {
      "_id": 1
    },
    "name": "_id_"
  },
  {
    "v": 2,
    "key": {
      "event_id": 1
    },
    "name": "event_id_1",
    "unique": true
  },
  {
    "v": 2,
    "key": {
      "action": 1,
      "timestamp": 1
    },
    "name": "action_1_timestamp_1"
  },
  {
    "v": 2,
    "key": {
      "product_id": 1,
      "timestamp": 1
    },
    "name": "product_id_1_timestamp_1"
  }
]
```


## 七種行為實際文件
### complete_order

```json
{
  "event_id": "complete_order:1313",
  "action": "complete_order",
  "assignment_id": 19,
  "dataset": "history-v2",
  "order_id": 1313,
  "session_id": "user:2954",
  "synthetic": true,
  "timestamp": "2026-09-05 02:06:15.100000+00:00",
  "user_id": 2954
}
```
### place_order

```json
{
  "event_id": "place_order:1313",
  "action": "place_order",
  "assignment_id": 19,
  "dataset": "history-v2",
  "order_id": 1313,
  "session_id": "user:2954",
  "synthetic": true,
  "timestamp": "2026-09-05 02:04:15.100000+00:00",
  "user_id": 2954
}
```
### search_market

```json
{
  "event_id": "01fa94f0-ef66-5f4a-9aef-7eafde5b8e6a",
  "action": "search_market",
  "dataset": "history-v2",
  "filters": {},
  "keyword": "華山",
  "result_count": 26,
  "session_id": "10fcbe07-acc5-5421-9cbe-c827e60e2e54",
  "synthetic": true,
  "timestamp": "2026-09-05 01:59:52+00:00",
  "user_id": 3938
}
```
### search_product

```json
{
  "event_id": "5226d5fc-7f15-5707-a0ec-f8a33dd5ca52",
  "action": "search_product",
  "dataset": "history-v2",
  "filters": {},
  "keyword": "芭樂",
  "market_id": 7,
  "result_count": 6,
  "session_id": "1c7c1f70-df7a-5696-b053-e6c5133b238b",
  "synthetic": true,
  "timestamp": "2026-09-05 01:37:25+00:00",
  "user_id": 2532
}
```
### view_market

```json
{
  "event_id": "dabaa65c-570a-5c5e-9f1b-6140e998bc41",
  "action": "view_market",
  "dataset": "history-v2",
  "market_id": 10,
  "session_id": "10fcbe07-acc5-5421-9cbe-c827e60e2e54",
  "synthetic": true,
  "timestamp": "2026-09-05 01:39:32+00:00",
  "user_id": 3938
}
```
### view_product

```json
{
  "event_id": "bb8e8687-3497-5cdb-9c4a-7741ae1ee01b",
  "action": "view_product",
  "dataset": "history-v2",
  "market_id": 7,
  "product_id": 1457,
  "session_id": "e319f30f-5390-55ee-b08f-9d5e17296d76",
  "synthetic": true,
  "timestamp": "2026-09-05 01:42:24+00:00",
  "user_id": 3848,
  "vendor_id": 147
}
```
### view_vendor

```json
{
  "event_id": "a7b60676-877f-5f6b-9e91-c0b70d6fb974",
  "action": "view_vendor",
  "dataset": "history-v2",
  "session_id": "b38a91da-cbaf-5cad-98fd-aa2a87770610",
  "synthetic": true,
  "timestamp": "2026-09-05 01:46:40+00:00",
  "user_id": 848,
  "vendor_id": 170
}
```


## 與PostgreSQL整合

Mongo沒有外鍵，API寫入及資料品質檢查驗證參照。Q08在同一歷史期間以product_id聚合瀏覽，再與PostgreSQL完成明細合併。完成訂單數除瀏覽事件數可以大於1，沒有記錄瀏覽的線下下單亦可成交。views=0回null，沒有稱為使用者層級轉換率。


```json
{
  "blank_searches": 0,
  "outside_analysis_period": 0,
  "duplicate_event_ids": 0,
  "transaction_event_mismatches": 0
}
```

## 實際UI/API觀測補充

最終還原環境的真實瀏覽器操作另記錄於 handoff_clean_behavior.user_actions，這些操作仍使用課程合成帳號，沒有真實使用者資料。歷史350,000筆與這批未標記history-v2的Demo觀測分開。完整實際action數及每類find_one文件在results/mongo_live_observations.json。

```json
{
  "scope": "Actual browser/API observations on final restored synthetic database, separate from history-v2",
  "database": "handoff_clean_behavior",
  "collection": "user_actions",
  "actions": [
    {
      "_id": "complete_order",
      "count": 2
    },
    {
      "_id": "place_order",
      "count": 4
    },
    {
      "_id": "search_market",
      "count": 12
    },
    {
      "_id": "search_product",
      "count": 6
    },
    {
      "_id": "view_market",
      "count": 7
    },
    {
      "_id": "view_vendor",
      "count": 1
    }
  ],
  "samples": [
    {
      "event_id": "complete_order:100002",
      "action": "complete_order",
      "assignment_id": 2153,
      "order_id": 100002,
      "session_id": "user:1",
      "timestamp": "2026-12-11 13:25:45.346000+00:00",
      "user_id": 1
    },
    {
      "event_id": "place_order:100002",
      "action": "place_order",
      "assignment_id": 2153,
      "order_id": 100002,
      "session_id": "user:1",
      "timestamp": "2026-12-11 13:25:42.925000+00:00",
      "user_id": 1
    },
    {
      "event_id": "0b1f9332-b251-4c2a-a499-a35fbe3c128e",
      "action": "search_market",
      "filters": {},
      "keyword": "",
      "result_count": 109,
      "session_id": "1d885836-744d-4d1f-a098-8eed81944d3b",
      "timestamp": "2026-12-11 13:25:25.132000+00:00",
      "user_id": null
    },
    {
      "event_id": "59817ab3-36d8-4eb8-b55c-deddd716a69c",
      "action": "search_product",
      "filters": {},
      "keyword": "",
      "result_count": 1,
      "session_id": "5f9ef7e8-12a6-4c13-8541-8e0d3c20dc3e",
      "timestamp": "2026-12-11 13:25:39.180000+00:00",
      "user_id": 5389,
      "vendor_id": 302
    },
    {
      "event_id": "921d14d1-e181-45e1-88f6-95c1199759d2",
      "action": "view_market",
      "filters": {},
      "market_id": 2,
      "session_id": "fd62066d-9d92-4118-8def-e5b57568afb8",
      "timestamp": "2026-12-11 13:25:29.728000+00:00",
      "user_id": null
    },
    {
      "event_id": "2f2a8560-0e52-4504-94ed-c91508d8c86d",
      "action": "view_vendor",
      "filters": {},
      "session_id": "5f9ef7e8-12a6-4c13-8541-8e0d3c20dc3e",
      "timestamp": "2026-12-11 13:25:39.174000+00:00",
      "user_id": 5389,
      "vendor_id": 302
    }
  ]
}
```
