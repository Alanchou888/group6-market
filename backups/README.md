# 展示資料庫備份

本目錄包含合成與公開地點示例，PostgreSQL 的認證 session 資料未納入備份。Demo 帳號密碼和 README 一致。`manifest.json` 記錄版本、筆數、檔案大小與 SHA-256。

在 Repository 根目錄執行，將 project 換成自己的 Compose 專案名。腳本用 Python subprocess 的 binary pipe，適用 Windows PowerShell。

```powershell
python scripts/database_transfer.py backup --project group6-market --postgres-db final_demo --mongo-db history_v2_behavior
python scripts/database_transfer.py restore --project group6-market --postgres-db final_restore_demo --mongo-db final_restore_behavior
```

還原的 PostgreSQL 目標必須尚未存在，MongoDB 目標必須為空。腳本先驗證 SHA-256，資料庫已存在就中止。還原後於 `.env` 設 `POSTGRES_DB=final_restore_demo` 與 `MONGO_DATABASE=final_restore_behavior` 再重建 API 和 expirer。Compose 啟動前以範例環境建一個空 `market` 資料庫供服務健康檢查，恢復完成後再切換資料庫。

```powershell
docker compose up -d --build --wait
python scripts/database_transfer.py restore --project 你的專案名稱 --postgres-db final_restore_demo --mongo-db final_restore_behavior
docker compose up -d --force-recreate api order-expirer
```

最後一行在更新環境設定後執行。分析與驗證程式使用相同環境連線，可直接重現備份中的分析結果。

本輪manifest為history-v2，歷史104場、100,000訂單，另外Demo6場及1筆訂單。Mongo350,000筆。詳細來源及品質見report/handoff，第10份記錄獨立環境還原驗證。
