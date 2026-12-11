# 營運分析

統一範圍為history-v2，Asia/Taipei的[2026-09-01,2026-12-01)，RFM參考日2026-12-01。PostgreSQL依市場description標記，Mongo依dataset，Demo不納入。完整指標、SQL、Mongo pipeline及實測解讀見[報告素材](../report/handoff/07_business_analytics.md)。

從根目錄執行，請先依README啟動Docker、還原備份或生成新歷史庫。

```powershell
docker compose -p group6-market run --rm --no-deps -e POSTGRES_DB=final_demo -e MONGO_DATABASE=history_v2_behavior -v "${PWD}:/repo" -w /repo api python analysis/run_all.py --output /repo/analysis/results
python scripts/summarize_analysis.py
```

Q01同場地、系列、星期及時長比較Finished場次，沒有前期回null。Q02含分類營收占比及商品集中度。Q03分開當前Active及歷史曾分配，保留已取消分配的成交。Q04為臺北下單小時、營收及取消率。Q05固定參考日與完成購買者分母。Q06依action+trim非空keyword，結果數值缺失排除。Q07明定Asia/Taipei。Q08為商品完成訂單事件除瀏覽事件，兩端商品union，無瀏覽回null。

results保存全部CSV/JSON，scope.json及執行pipeline可追溯時間範圍。summary.json保存回購、分群與營收集中。修改分析後需跑test_final_analysis.py及對新資料重跑完整分析。
