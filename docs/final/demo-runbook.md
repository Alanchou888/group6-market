# 現場 Demo 操作

配合 [逐頁錄影稿](video-script.md) 使用。以 README 完成雙資料庫還原後，登入主辦、攤商、顧客、工作人員四種帳號。Demo 密碼為 `MarketDemo!2026`。不同身分使用獨立瀏覽器 context 或不同瀏覽器設定檔，兩個共用 Cookie 的無痕分頁不適用。

1. 執行 `docker compose ps`，確認 db、mongo、api、web 健康，order-expirer 持續執行。
2. 在 API 執行 `python -m app.validate_data --output /repo/output/demo-validation`，展示所有表筆數及零違規。使用掛載根目錄的 `compose run` 保存輸出。
3. 於根目錄執行 `python scripts/prepare_demo.py --base-url http://127.0.0.1:8080`。腳本經正式 A/B/C/D API 建立獨立場地、當日營業時段、Approved 申請、Active 分配、最後一件商品、贊助、人員及器材。取得的新活動 URL 當天可操作，再次執行會產生新的展示場，適合重複錄製。
4. 主辦查看場次、攤位及器材，攤商查看分配和庫存，Staff 查看當日職務。顧客從腳本 URL 打開商品資訊並搜尋，MongoDB 即增加真實事件。
5. customer 與 multi 分別使用顧客角色，在兩個獨立工作階段各把最後一件加入預訂，同時送出。預期僅一位成功，其餘收到庫存不足。攤商訂單頁查看待取貨，顧客本人也看到同一訂單。
6. 先示範取消並回補，再下單讓攤商確認付款取貨。狀態 Completed 與 completed_time 在同交易保存。取貨完成後回補禁止，歷史保留。
7. 執行 `npm --prefix frontend exec -- playwright test operations-integration.spec.ts` 自動示範同攤位、最後一件商品競爭及報表對帳。測試使用自己的全新場次，環境指定 `E2E_BASE_URL`、`E2E_COMPOSE_PROJECT`。
8. 場地、器材容量與回滾驗證可執行 `pytest tests/test_operations.py tests/test_orders.py tests/test_vendor_booth.py`，其中 barriers 和獨立資料庫連線會等待同一把列鎖。
9. MongoDB 的 `user_actions` 以 action 分組，展示 search_market、view_market、search_product、view_product、view_vendor、place_order、complete_order。成功交易事件以 order_id 對應 PostgreSQL，event_id 唯一。
10. 執行 `analysis/run_all.py`，展示 Q01 營收、Q02 排行、Q06 零結果需求與 Q08 瀏覽成交比。清楚說明合成資料。
11. 打開 `benchmark/results/performance_report.md` 與任一 JSON 計畫，展示五次的時間、Scan 與 Buffers。若現場重跑，只使用確認名稱結尾 `_benchmark` 的副本。
12. 重現逾時測試使用 pytest 固定時鐘，或現場等待十分鐘及 expirer 的最長一個輪詢間隔。不修改時鐘或停用資料庫約束製造展示結果。

錄製前先關閉密碼、Cookie、.env 與 token 的顯示。不要拍攝真實個資。影片由組員真人口述，YouTube 網址補入最終報告首頁與末頁。
