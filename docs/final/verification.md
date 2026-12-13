# history-v2 期末驗收

以下沿用 2026 年 12 月 11 日技術版 eae7f072 的實測。[原始摘要](../../report/handoff/results/validation_summary.json)保留各輪結果。[完整驗收](../../report/handoff/10_final_validation.md)記錄修正與重測。舊 evidence 目錄保留早期版本紀錄。

| 項目 | 結果 |
| --- | --- |
| pytest | 89 項通過，失敗及略過皆為 0 |
| Playwright | 小型展示及完整還原環境各 22 項通過，最終輪 unexpected、flaky、skipped 皆為 0 |
| 建置 | TypeScript、正式前端建置與 Alembic check 通過 |
| 交易 | 重複請求、最後一件商品、訂單終態、攤位與器材競爭、失敗回滾及 MongoDB 離線均有測試 |
| 資料品質 | 訂單金額、時間、庫存與分配等違規均為 0，歷史事件去重與交易對應通過 |
| 還原 | 新資料庫核對筆數，重跑 Q01 至 Q08 的 JSON 逐檔相同 |

備份含 100,001 筆訂單、199,907 筆明細與 350,000 筆歷史行為。[效能紀錄](../../benchmark/results/performance_report.md)採五次中位數，會員查詢 147.418 降至 20.407 ms。MongoDB 由 67 降至 1 ms，檢查文件從 350,000 降至 1,683。

12 月 13 日交付修訂只更新文件與編譯流程，沒有重跑上述服務測試。請用[當日展示手冊](demo-runbook.md)另建展示場。
