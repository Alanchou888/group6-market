# SQL 效能重現

只在由正式展示資料複製的隔離資料庫實驗，建立新的資料庫名稱，例如 `final_benchmark`。執行以下指令前確認此名稱尚未存在。

```powershell
docker compose exec db createdb -U market -T final_demo final_benchmark
docker compose run --rm --no-deps -e POSTGRES_DB=final_benchmark -v "${PWD}:/repo" -w /repo api python benchmark/run.py --confirm-database final_benchmark --output /repo/benchmark/results
```

每種配置執行一次暖機，再保存五次 EXPLAIN ANALYZE BUFFERS JSON。選擇成交量最高的顧客模擬高頻歷史查詢，結果不代表低頻顧客的延遲。`measurements.json` 記錄 PostgreSQL 版本、參數、平均、中位及標準差，原始計畫含 actual rows、loops、scan、join 與 buffers。執行環境為 Windows Docker Desktop Linux 容器，PostgreSQL 17，資料在共享 Docker VM 快取中。

可選索引在交易中暫時移除與重建，PK、UNIQUE、CHECK 等資料完整性要求保留。最後 rollback 還原索引。JOIN 強制演算法僅作教學對照，正常 optimizer 的結果為正式比較依據。

複合索引對既有 `/orders?scope=customer` 的 user_id 及 order_time、order_id 排序有直接用途，因此透過 revision 0003 納入正式系統。部分 covering 索引仍留實驗環境，避免重複索引占用寫入與儲存成本。
