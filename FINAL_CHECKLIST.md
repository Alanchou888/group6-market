# 最終需求追蹤

| Requirement | Status | Implementation location | Test or evidence | Remaining issue |
| --- | --- | --- | --- | --- |
| A、B、C、D 基準整合 | 執行中 | `backend/app/main.py` | 基準 `561aea2` 已掛接 C、D 回呼 | 重跑完整測試 |
| 雙資料庫與 E 行為追蹤 | 執行中 | `backend/app/modules/behavior` | 待新增 | 實作與真實資料測試 |
| 大量資料與來源、品質 | 待驗證 | `backend/app/modules/operations/load_demo.py` | 已有 10,000 筆生成器 | 擴充三種模式 |
| 八項 SQL、NoSQL 分析 | 待完成 | `analysis/` | 待實測 | 查詢與指標測試 |
| SQL 改寫、複合、部分索引、Join 實驗 | 待完成 | `benchmark/` | 待實測 | 五次測量與計畫 |
| 功能 SQL、交易與併行 | 待驗證 | 既有 B、C、D 測試 | 使用獨立連線 | 整理實際結果 |
| 備份、還原及乾淨安裝 | 待完成 | `backups/` | 待實測 | 雙資料庫還原 |
| Schema、正規化與架構 | 待更新 | `docs/database-schema.md` | 19 業務表與 auth_session | 比對新 head |
| 最多 20 頁期末報告 | 待完成 | `report/final/` | 待編譯與視覺檢查 | 彙入實際數據 |
| 展示材料、摘要、截圖及問答 | 待完成 | `docs/final/` | 待實測畫面 | 影片錄製由組員完成 |
| 個人心得與 YouTube 連結 | 待組員提供 | `report/final/` | 尚未提供 | 個人心得與影片網址 |
| 完整 pytest、Playwright 與 build | 執行中 | `backend/tests`、`frontend/tests` | 隔離 Compose `group6-final` | 記錄本次結果 |
