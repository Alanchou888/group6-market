# 最終需求追蹤

2026-12-13 整理 v2 交付文件，技術結果沿用 12 月 11 日 history-v2 驗收。[完整驗證](docs/final/verification.md)

| Requirement | Status | Implementation location | Test or evidence | Remaining issue |
| --- | --- | --- | --- | --- |
| 雙資料庫與 E 行為追蹤 | 通過 | `docker-compose.yml`、`backend/app/modules/behavior` | 真實操作、BSON UTC、匿名/登入、去重、故障下單 | 非關鍵觀測故障時可遺失，已記錄取捨 |
| PostgreSQL schema | 通過 | `backend/alembic/versions` | 19 業務表、0003、alembic check | 無 |
| MongoDB aggregation | 通過 | `analysis/Q06*`、`Q07*` | 真實執行 JSON 與 CSV | 無 |
| 真實來源及合成資料 | 完成 | `docs/final/data_sources.md` | 農業部場地事實，合成交易明示 | 無 |
| 至少一張表上萬筆 | 通過 | `backend/app/final_data.py` | 100,001 訂單、199,907 明細 | 無 |
| 三種生成模式 | 通過 | `backend/app/final_data.py` | small 用於測試，full 用於交付，benchmark 使用隔離副本 | 無 |
| 至少五項使用者 SQL | 完成 | `docs/functional-sql.md` | 八項功能、交易邊界及鎖 | 無 |
| 至少五項營運分析 | 通過 | `analysis/` | 五項 SQL、兩項 NoSQL、一項跨庫 | 無 |
| 至少一項 NoSQL 分析 | 通過 | `analysis/Q06*`、`Q07*` | 實際 aggregation | 無 |
| 實際分析結果 | 通過 | `analysis/results` | JSON、CSV、interpretation.md，還原後逐列相同 | 無 |
| SQL 改寫 | 通過 | `benchmark/run.py` | 相關子查詢與預聚合結果一致、五次測量 | 無 |
| 索引效能 | 通過 | `benchmark/results` | 既有鍵／單欄／複合／covering／partial | 無 |
| Join 演算法 | 通過 | `benchmark/results/04*` | 正常 optimizer 與教學強制模式 | 無 |
| EXPLAIN ANALYZE | 通過 | `benchmark/results/*.json` | 每配置五次 BUFFERS JSON，含 rows、loops、Scan、Join | 無 |
| MongoDB 效能 | 通過 | `benchmark/mongo.py` | 相同結果，67 至 1 ms，掃描 350,000 至 1,683 筆 | 無 |
| Transaction Management | 通過 | A/B/C/D Service | 多步寫入、同 Session 回呼 | 無 |
| Rollback | 通過 | `backend/tests/test_orders*`、`test_database_and_integrations.py` | 中途失敗回滾 | 無 |
| Concurrency Control | 通過 | B/C/D tests | 獨立連線同步競爭庫存、token、攤位與器材 | 無 |
| 多前端同步 | 通過 | `frontend/tests/operations-integration.spec.ts` | 兩 context，201/409，D 銷售對帳 | 無 |
| A、B、C、D、E 整合 | 通過 | `backend/app/main.py` | 正式 C/D 回呼及行為事件 | 無 |
| 完整 pytest | 通過 | `backend/tests` | 89 passed，0 skipped | 無 |
| 完整 Playwright | 通過 | `frontend/tests` | 22 passed，0 flaky | 無 |
| TypeScript、production build | 通過 | 前端 Dockerfile | 乾淨 clone 的 npm ci、tsc、Vite | 無 |
| PostgreSQL backup | 通過 | `backups/postgresql.dump` | SHA-256、新資料庫 pg_restore | 排除登入摘要 |
| MongoDB backup | 通過 | `backups/mongodb.archive.gz` | SHA-256、空 namespace 恢復 350,000 筆 | 無 |
| Clean installation | 通過 | `docs/final/clean-install-report.md` | 新 clone、新 volumes、登入與新增行為 | 無 |
| Backup restore | 通過 | `scripts/database_transfer.py` | 筆數及八項分析逐列相同 | 無 |
| README | 完成 | `README.md` | 安裝、角色、生成、還原、分析、測試與排錯 | 無 |
| ERD、Schema Diagram | 完成 | `report/market_proposal/figures`、報告 | 保留 19 表關係，增量索引未改欄位 | 無 |
| Data Dictionary | 通過 | `schema_catalog.json`、報告第 6 至 7 頁 | 欄位、鍵及值域測試 | 無 |
| Normalization | 完成 | 報告第 7 至 8 頁 | 候選鍵、FD、MVD、條件唯一與冗餘取捨 | 無 |
| 架構與 NoSQL 設計 | 完成 | 報告第 9 頁、`docs/final/nosql-design.md` | 兩庫、連線池、expirer、分析者、多瀏覽器 | 無 |
| 報告原始檔與 PDF | 完成 | `report/final/final_report.tex`、PDF | XeLaTeX，實測數字 | 待確認心得與回填影片網址 |
| 20 頁以內 | 通過 | `report/final/final_report.pdf` | 20 頁 A4，渲染與溢出檢查 | 無 |
| 影片腳本、投影片 | 完成 | `docs/final/video-script.md`、25 頁 slides | 時間表、真人旁白與實測圖表 | 組員錄影上傳 |
| 100 字摘要 | 完成 | `docs/final/summary.txt` | 簡短系統摘要 | 無 |
| 系統截圖 | 完成 | `report/final/figures/system.png` | 真實 Chromium 頁面 | 無 |
| 現場 Demo | 完成 | `docs/final/demo-runbook.md`、`scripts/prepare_demo.py` | 正式 API 建當日新場與 B/C/D 資源 | 錄製當日重建場次 |
| 助教問答 | 完成 | `docs/final/ta-questions.md` | 32 題按實際實作回答 | 無 |
| 分工與心得 | 已收錄 | v2 報告第 19、20 頁 | 四人分工與心得 | 本人確認 |
| YouTube | 待補 | 報告首頁與末頁 | 影片長度以 10 至 15 分鐘為原則 | 錄影、剪輯、上傳及回填 |

測試證據見 [驗收摘要](report/handoff/results/validation_summary.json)，備份版本、大小與 SHA-256 見 [manifest](backups/manifest.json)。舊版測試輸出保留於 docs/final/evidence。
