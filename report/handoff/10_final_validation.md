# 最終驗證、備份與未完成項目

測試於2026-12-11 Asia/Taipei實跑，原始UTC時間保留。只依原始結果列狀態，未執行不列通過。


```json
{
  "pytest": {
    "tests": 89,
    "failed": 0,
    "skipped": 0
  },
  "concurrency_and_data_test_nodes": [
    {
      "classname": "tests.test_behavior",
      "name": "test_real_observations_and_dedup",
      "time": "0.773"
    },
    {
      "classname": "tests.test_behavior",
      "name": "test_unavailable_mongo_does_not_fail_primary_api",
      "time": "1.734"
    },
    {
      "classname": "tests.test_behavior",
      "name": "test_order_commit_survives_unavailable_mongo",
      "time": "2.561"
    },
    {
      "classname": "tests.test_database_and_integrations",
      "name": "test_customer_order_timestamp_checks",
      "time": "0.538"
    },
    {
      "classname": "tests.test_database_and_integrations",
      "name": "test_market_cancellation_waits_for_concurrent_order_transaction",
      "time": "0.860"
    },
    {
      "classname": "tests.test_final_analysis",
      "name": "test_history_scope_recency_and_retired_assignment_revenue",
      "time": "4.986"
    },
    {
      "classname": "tests.test_operations",
      "name": "test_concurrent_capacity_and_reschedule",
      "time": "0.827"
    },
    {
      "classname": "tests.test_operations",
      "name": "test_reschedule_competes_with_allocation_and_total_reduction",
      "time": "1.129"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_order_rejections_roll_back_every_line",
      "time": "1.436"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_two_customers_race_for_the_last_item",
      "time": "0.668"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_concurrent_requests_with_one_token_create_one_order",
      "time": "0.675"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_concurrent_complete_and_cancel_leave_one_terminal_state",
      "time": "0.884"
    },
    {
      "classname": "tests.test_orders",
      "name": "test_expiry_completion_and_manual_cancel_compete_once",
      "time": "0.889"
    },
    {
      "classname": "tests.test_vendor_booth",
      "name": "test_concurrent_assignment_of_same_booth",
      "time": "1.622"
    },
    {
      "classname": "tests.test_vendor_booth",
      "name": "test_concurrent_assignment_of_same_application",
      "time": "1.559"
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
  "playwright_restored_runs": [
    {
      "file": "playwright-restored.log",
      "stats": {
        "startTime": "2026-12-11T13:13:59.643Z",
        "duration": 39801.993,
        "expected": 19,
        "skipped": 0,
        "unexpected": 3,
        "flaky": 0
      }
    },
    {
      "file": "playwright-restored-retest.log",
      "stats": {
        "startTime": "2026-12-11T13:16:29.427Z",
        "duration": 34924.156,
        "expected": 20,
        "skipped": 0,
        "unexpected": 2,
        "flaky": 0
      }
    },
    {
      "file": "playwright-restored-final.log",
      "stats": {
        "startTime": "2026-12-11T13:18:28.752Z",
        "duration": 29886.895,
        "expected": 20,
        "skipped": 0,
        "unexpected": 2,
        "flaky": 0
      }
    },
    {
      "file": "playwright-restored-verified.log",
      "stats": {
        "startTime": "2026-12-11T13:20:09.136Z",
        "duration": 29182.436999999998,
        "expected": 21,
        "skipped": 0,
        "unexpected": 1,
        "flaky": 0
      }
    },
    {
      "file": "playwright-restored-accepted.log",
      "stats": {
        "startTime": "2026-12-11T13:21:05.449Z",
        "duration": 26826.918,
        "expected": 21,
        "skipped": 0,
        "unexpected": 1,
        "flaky": 0
      }
    },
    {
      "file": "playwright-restored-pass.log",
      "stats": {
        "startTime": "2026-12-11T13:22:14.107Z",
        "duration": 26019.237,
        "expected": 22,
        "skipped": 0,
        "unexpected": 0,
        "flaky": 0
      }
    },
    {
      "file": "playwright-restored-delivery.log",
      "stats": {
        "startTime": "2026-12-11T13:25:24.438Z",
        "duration": 26457.61,
        "expected": 22,
        "skipped": 0,
        "unexpected": 0,
        "flaky": 0
      }
    }
  ],
  "playwright_fresh_restored": {
    "startTime": "2026-12-11T13:25:24.438Z",
    "duration": 26457.61,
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
  "clean_install_initial_uncached": {
    "status": "passed",
    "source_commit": "712382f43a4b83ee42824303a18f9d5c47170fbb",
    "project": "group6-handoff-clean",
    "fresh_git_archive": true,
    "fresh_volumes": true,
    "steps": [
      {
        "step": "Build from locked dependencies without Docker cache",
        "exit_code": 0,
        "seconds": 280.804
      },
      {
        "step": "Start fresh blank volumes and migrate/seed",
        "exit_code": 0,
        "seconds": 15.797
      },
      {
        "step": "Seed idempotent rerun",
        "exit_code": 0,
        "seconds": 0.983
      },
      {
        "step": "Migrations match ORM",
        "exit_code": 0,
        "seconds": 1.087
      },
      {
        "step": "Restore two databases in fresh infrastructure",
        "exit_code": 0,
        "seconds": 5.488
      },
      {
        "step": "Start application using restored databases",
        "exit_code": 0,
        "seconds": 17.613
      },
      {
        "step": "Quality checks and Q01-Q08 on isolated restore",
        "exit_code": 0,
        "seconds": 5.993
      },
      {
        "step": "Fresh frontend npm ci",
        "exit_code": 0,
        "seconds": 6.161
      },
      {
        "step": "Fresh frontend production build",
        "exit_code": 0,
        "seconds": 5.163
      }
    ],
    "restored_counts_equal": true,
    "quality_failures": {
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
    "analysis_byte_equal": {
      "Q01_market_performance.json": true,
      "Q02_product_ranking.json": true,
      "Q03_booth_utilization.json": true,
      "Q04_hourly_orders.json": true,
      "Q05_customer_rfm.json": true,
      "Q06_search_demand.json": true,
      "Q07_activity_time.json": true,
      "Q08_order_view_ratio.json": true
    },
    "health": {
      "status": "ok"
    }
  },
  "clean_install": {
    "status": "passed",
    "source_commit": "eae7f072f9455fd12872ce369d1a9f5278164c87",
    "project": "group6-handoff-final",
    "fresh_git_archive": true,
    "fresh_volumes": true,
    "steps": [
      {
        "step": "Build final Git archive using verified dependency layers",
        "exit_code": 0,
        "seconds": 6.781
      },
      {
        "step": "Start fresh blank volumes and migrate/seed",
        "exit_code": 0,
        "seconds": 15.152
      },
      {
        "step": "Seed idempotent rerun",
        "exit_code": 0,
        "seconds": 0.935
      },
      {
        "step": "Migrations match ORM",
        "exit_code": 0,
        "seconds": 1.246
      },
      {
        "step": "Restore two databases in fresh infrastructure",
        "exit_code": 0,
        "seconds": 5.675
      },
      {
        "step": "Start application using restored databases",
        "exit_code": 0,
        "seconds": 17.111
      },
      {
        "step": "Quality checks and Q01-Q08 on isolated restore",
        "exit_code": 0,
        "seconds": 5.956
      },
      {
        "step": "Fresh frontend npm ci",
        "exit_code": 0,
        "seconds": 6.141
      },
      {
        "step": "Fresh frontend production build",
        "exit_code": 0,
        "seconds": 5.353
      }
    ],
    "restored_counts_equal": true,
    "quality_failures": {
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
    "analysis_byte_equal": {
      "Q01_market_performance.json": true,
      "Q02_product_ranking.json": true,
      "Q03_booth_utilization.json": true,
      "Q04_hourly_orders.json": true,
      "Q05_customer_rfm.json": true,
      "Q06_search_demand.json": true,
      "Q07_activity_time.json": true,
      "Q08_order_view_ratio.json": true
    },
    "health": {
      "status": "ok"
    }
  },
  "post_browser_scope_isolation": {
    "analysis_unchanged_after_full_browser_suite": {
      "Q01_market_performance.json": true,
      "Q02_product_ranking.json": true,
      "Q03_booth_utilization.json": true,
      "Q04_hourly_orders.json": true,
      "Q05_customer_rfm.json": true,
      "Q06_search_demand.json": true,
      "Q07_activity_time.json": true,
      "Q08_order_view_ratio.json": true
    },
    "quality": {
      "postgresql": {
        "alembic_version": 1,
        "app_user": 5391,
        "auth_session": 38,
        "booth": 2673,
        "booth_application": 2153,
        "booth_assignment": 2154,
        "customer_order": 100005,
        "equipment": 13,
        "event_equipment": 1249,
        "event_session": 114,
        "event_sponsor": 311,
        "inventory": 21484,
        "market_event": 128,
        "order_item": 199912,
        "product": 3006,
        "product_category": 8,
        "sponsor": 25,
        "staff_assignment": 626,
        "user_role": 5698,
        "vendor_profile": 304,
        "venue": 12
      },
      "mongo": 350032,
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
      },
      "indexes": [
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
        },
        {
          "v": 2,
          "key": {
            "event_id": 1
          },
          "name": "event_id_1",
          "unique": true
        }
      ]
    }
  }
}
```


pytest log/JUnit XML、Playwright完整輸出、TypeScript、build及Alembic check均在results。首次SQL回歸發現Q04的hour別名語法，已補AS並重跑完整測試，證據匯出工具的alias及括號亦已修正，沒有將失敗輪次列通過。完整還原資料首輪另發現B市集選單100筆截斷，已補分頁並保留URL頁碼。瀏覽器測試改為精確文字匹配、分開市集及資源分頁、等待新選項完成換頁。playwright_restored_runs保留每輪實際結果，最後一輪才是完成驗收狀態。原始小Demo環境22項通過及完整還原環境最終22項通過均分開記錄。

正式backups已更新history-v2，含custom PostgreSQL dump、Mongo gzip archive及SHA-256 manifest。auth_session排除於備份。交接ZIP只放manifest與驗證結果，避免重複整批原始資料，完整備份由Repository backups取得。

先還原到新handoff_restored_demo及handoff_restored_behavior，不覆寫原庫，重跑品質及八項分析，逐檔byte比較見上。全新Compose網路與volume的clean installation及restore另記clean_install，未用新database冒充全新環境。

## 書面及人工接手

1. 書面Chat依本包更新正式報告數字與敘述，本輪保留final_report.tex/pdf。效能圖採figures/performance-v2.png。
2. Git帳號與真實姓名、工時、分工比例、個別心得由組員核實。
3. YouTube網址及課程平台上傳繳交由組員完成。
4. Mongo離線可能漏觀測，沒有跨庫exactly-once保證，Q08為事件比值。
5. 未執行公開HTTPS部署或大量負載測試，本輪為本機隔離Docker、真實資料庫、多連線及瀏覽器驗證。

獨立分支未合併main、未代繳，migration仍0003。clean_install_initial_uncached記錄依賴從零下載的首輪安裝，clean_install記錄修正分頁後的最終Git版本在另一個全新Compose專案及volume的安裝、兩庫還原與八項分析核對。後者使用已驗證的Docker依賴快取，不混稱再次無快取下載。
