# 可重現資料生成

`backend/app/final_data.py` 在既有 ORM、Demo seed 與 D 模組的交易建模方式上擴充。固定亂數種子為 60061211，MongoDB 為 60061212。主鍵、FK、CHECK 與排斥約束均正常啟用。大量歷史與原本近期展示活動共存。

先建立空的 `final_demo`，遷移到 head，再於 API 環境執行以下命令。資料庫名稱必須以 `_demo`、`_test` 或 `_benchmark` 結尾，並和確認值相同。

```powershell
docker compose exec db createdb -U market final_demo
docker compose run --rm --no-deps -e POSTGRES_DB=final_demo api alembic upgrade head
docker compose run --rm --no-deps -e POSTGRES_DB=final_demo api python -m app.final_data --profile full --confirm-database final_demo
```

small 用於快速開發，full 為本次繳交資料，benchmark 擴大活動與每攤訂單量。PostgreSQL 全部生成在同一交易，失敗會回滾。已生成的資料庫拒絕再次加入歷史場次，改用新資料庫或備份還原。MongoDB 以固定 event_id upsert，可在 PostgreSQL 成功且 MongoDB 中斷後用 `--behavior-only` 重跑。

full 生成後包含 100,001 筆訂單、200,011 筆明細、3,001 項商品、301 個品牌、5,305 位會員及 350,000 筆行為。現場 Demo 另以 API 新增場次、商品與資源，最終筆數記於 `analysis/results/data_statistics.json`。活躍顧客使用 Pareto 與均勻混合，營業小時採三角分布，每場人流規模採四種權重。首輪場次的基準日為週六，另有部分週日場次。交易與行為以不同的生成程序建立，Q8 因此採事件量比值，沒有宣稱個人歸因轉換。

行為文件含 `synthetic=true` 及 dataset。登入 token、私人聯絡資料均不在行為文件內。所有合成帳號只使用公開 Demo 密碼。
