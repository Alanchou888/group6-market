# 最終驗證、備份與未完成項目

測試於2026-12-11 Asia/Taipei實跑，原始UTC時間保留。只依原始結果列狀態，未執行不列通過。


```json
{
  "pytest": {
    "tests": 88,
    "failed": 0,
    "skipped": 0
  },
  "concurrency_and_data_test_nodes": [
    {
      "classname": "tests.test_behavior",
      "name": "test_real_observations_and_dedup",
      "time": "0.765"
    },
    {
      "classname": "tests.test_behavior",
      "name": "test_unavailable_mongo_does_not_fail_primary_api",
      "time": "1.730"
    },
    {
      "classname": "tests.test_behavior",
      "name": "test_order_commit_survives_unavailable_mongo",
      "time": "2.643"
    },
    {
      "classname": "tests.test_database_and_integrations",
      "name": "test_customer_order_timestamp_checks",
      "time": "0.537"
    },
    {
      "classname": "tests.test_database_and_integrations",
      "name": "test_market_cancellation_waits_for_concurrent_order_transaction",
      "time": "0.824"
    },
    {
      "classname": "tests.test_final_analysis",
      "name": "test_history_scope_recency_and_retired_assignment_revenue",
      "time": "5.039"
    },
    {
      "classname": "tests.test_operations",
      "name": "test_concurrent_capacity_and_reschedule",
      "time": "0.811"
    },
    {
      "classname": "tests.test_operations",
      "name": "test_reschedule_competes_with_allocation_and_total_reduction",
      "time": "1.083"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_order_rejections_roll_back_every_line",
      "time": "1.454"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_two_customers_race_for_the_last_item",
      "time": "0.680"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_concurrent_requests_with_one_token_create_one_order",
      "time": "0.650"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_concurrent_complete_and_cancel_leave_one_terminal_state",
      "time": "0.909"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_expiry_completion_and_manual_cancel_compete_once",
      "time": "0.862"
    },
    {
      "classname": "tests.test_vendor_booth",
      "name": "test_concurrent_assignment_of_same_booth",
      "time": "1.599"
    },
    {
      "classname": "tests.test_vendor_booth",
      "name": "test_concurrent_assignment_of_same_application",
      "time": "1.572"
    }
  ],
  "playwright": {
    "startTime": "2026-12-11T12:43:02.399Z",
    "duration": 24620.711,
    "expected": 22,
    "skipped": 0,
    "unexpected": 0,
    "flaky": 0
  },
  "typescript": {
    "executed": true,
    "output": ""
  },
  "production_build": {
    "passed": true
  },
  "schema_drift": {
    "passed": true
  },
  "quality": {
    "order_amount": 0,
    "state_clock": 0,
    "business_hours": 0,
    "inventory": 0,
    "vendor": 0,
    "assignment": 0,
    "duplicate_booths": 0,
    "equipment": 0,
    "unvalidated_fk": 0,
    "mongo_market_id": 0,
    "mongo_product_id": 0,
    "mongo_vendor_id": 0,
    "mongo_user_id": 0,
    "mongo_category_id": 0
  },
  "mongo_quality": {
    "blank_searches": 0,
    "outside_analysis_period": 0,
    "duplicate_event_ids": 0,
    "transaction_event_mismatches": 0
  },
  "restore_same_services_new_databases": {
    "counts_equal": true,
    "mongo_count_equal": true,
    "failures": {
      "order_amount": 0,
      "state_clock": 0,
      "business_hours": 0,
      "inventory": 0,
      "vendor": 0,
      "assignment": 0,
      "duplicate_booths": 0,
      "equipment": 0,
      "unvalidated_fk": 0,
      "mongo_market_id": 0,
      "mongo_product_id": 0,
      "mongo_vendor_id": 0,
      "mongo_user_id": 0,
      "mongo_category_id": 0
    }
  },
  "restore_analysis_byte_equal": {
    "Q01_market_performance.json": true,
    "Q02_product_ranking.json": true,
    "Q03_booth_utilization.json": true,
    "Q04_hourly_orders.json": true,
    "Q05_customer_rfm.json": true,
    "Q06_search_demand.json": true,
    "Q07_activity_time.json": true,
    "Q08_order_view_ratio.json": true
  },
  "clean_install": {
    "status": "尚未完成，禁止列通過"
  }
}
```


pytest log/JUnit XML、Playwright完整輸出、TypeScript、build及Alembic check均在results。首次SQL回歸發現Q04的hour別名語法，已補AS並重跑完整測試，證據匯出工具的alias及括號亦已修正，沒有將失敗輪次列通過。

正式backups已更新history-v2，含custom PostgreSQL dump、Mongo gzip archive及SHA-256 manifest。auth_session排除於備份。交接ZIP只放manifest與驗證結果，避免重複整批原始資料，完整備份由Repository backups取得。

先還原到新handoff_restored_demo及handoff_restored_behavior，不覆寫原庫，重跑品質及八項分析，逐檔byte比較見上。全新Compose網路與volume的clean installation及restore另記clean_install，未用新database冒充全新環境。

## 書面及人工接手

1. 書面Chat依本包更新正式報告數字與敘述，本輪保留final_report.tex/pdf。效能圖採figures/performance-v2.png。
2. Git帳號與真實姓名、工時、分工比例、個別心得由組員核實。
3. YouTube網址及課程平台上傳繳交由組員完成。
4. Mongo離線可能漏觀測，沒有跨庫exactly-once保證，Q08為事件比值。
5. 未執行公開HTTPS部署或大量負載測試，本輪為本機隔離Docker、真實資料庫、多連線及瀏覽器驗證。

獨立分支未合併main、未代繳，migration仍0003。
