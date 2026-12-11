# 乾淨安裝與還原驗收

2026-12-11，從只包含 Git 追蹤內容的 `feature/final-integration` clone 建立新的 `group6-final-clean` 專案。使用新的 PostgreSQL 和 MongoDB volumes，`18087` 僅為這次本機驗收埠。原有開發和展示環境繼續保留。

1. 複製 `.env.example`，以 Compose 建置 API、前端及 expirer，啟動 MongoDB 8.0.17 與 PostgreSQL 17.12。全部服務健康，前端容器自行 npm ci 與 TypeScript/Vite build。
2. 使用 clone 內的 `backups/manifest.json` 驗 SHA-256，將 PostgreSQL 還原到新 `final_clean_demo`，MongoDB 還原到空 `final_clean_behavior`。備份傳輸只使用 Python 標準函式庫與 Docker CLI。
3. 將服務的 POSTGRES_DB、MONGO_DATABASE 指到新目標，重建服務。API 啟動遷移至 0003，`alembic check` 回報沒有模型差異。
4. 實際查到 108 場活動、35 場地、5,305 會員、301 品牌、3,003 商品、100,001 訂單、200,011 明細、1,003 分配、5,003 庫存及 350,004 行為。auth_session 為 0，符合備份排除登入摘要的設定。
5. 重跑 14 項品質檢查，金額、狀態時間、營業時段、庫存、分配、器材及所有跨資料庫代號均零違規。
6. 執行八項分析，逐列比對還原結果與已保存的 JSON，Q01 108 列、Q02 1,501 列、Q03 103 列、Q04 17 列、Q05 4,998 列、Q06 6 列、Q07 525 列、Q08 1,500 列，內容一致。
7. 使用 Chromium 登入恢復的 Customer 帳號，開啟當日展示場次 108，可展開商品資訊並加入預訂。這些新瀏覽使行為量由 350,004 增為 350,008，驗證還原後依然真實寫入。

完整 pytest 使用專用 PostgreSQL 測試資料庫與隨機 MongoDB 測試資料庫，86 項通過。22 項瀏覽器測試另在全新 `group6-final-regression` 專案完成，包含不同 context 爭用同攤位和最後一件，以及營收對帳。沒有以舊驗收結果代替新版回歸。
