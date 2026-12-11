# 營運分析

從 Repository 根目錄，在明確的展示環境執行以下指令。目錄掛載用於保存結果，執行帳號須能寫入此路徑。

```powershell
docker compose run --rm --no-deps -e POSTGRES_DB=final_demo -v "${PWD}:/repo" -w /repo api python analysis/run_all.py --output /repo/analysis/results
```

Q01 至 Q05 的完整 SQL 與 Q06、Q07 的 MongoDB pipeline 位於本目錄。Q08 為 run_all.py 中的兩資料庫整合。所有實際結果在 results 下以 JSON 和 CSV 保存。

| 分析 | 商業問題與指標 | 決策及解讀 |
| --- | --- | --- |
| Q01 | Completed 訂單、營收、客單、不重複顧客、同場地營收成長 | 比較相同場地前後場次，決定投入規模，場次長度仍須一起考慮 |
| Q02 | 成交單價乘數量、分類內 rank、全體營收占比 | 觀察高集中品項，調整招商組合 |
| Q03 | Active 分配除全部實體攤位、每分配攤位營收、零成交攤位 | 判斷空置與低產出，保留取消分配歷史 |
| Q04 | 臺北週次與下單小時、完成及取消率 | 安排尖峰人力，金額只計 Completed |
| Q05 | 顧客成交頻率、總額、最近消費與 NTILE | 觀察活躍群組和營收集中，最近日以資料集中最後成交日為基準 |
| Q06 | 關鍵字搜尋、distinct session、零結果比 | 找到缺貨或搜尋供需缺口，結果數屬觀測欄位 |
| Q07 | 臺北星期、小時、action 數量 | 安排維護與通知時間 |
| Q08 | 2025 年 UTC 視窗中的商品完成訂單數除商品瀏覽事件數 | 找出高瀏覽低成交比，沒有瀏覽的商品標記 null，不作個人轉換率 |

資料來自固定種子合成歷史，提供指標和 SQL 的可重現案例。每個 JSON 均可對照原始查詢核算。Q01/03 先各自聚合後 JOIN，避免贊助或明細把營收乘倍。索引及執行計畫參閱 `benchmark/results`。
