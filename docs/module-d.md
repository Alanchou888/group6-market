# D 營運資源、銷售與驗收

## 操作與統計口徑

主辦人登入後選「報表與營運」，先選市集，再進入贊助商、工作人員、器材或營運報表。選「新增主檔」建立器材或贊助商，再選該筆主檔輸入本場配置。Finished 和 Cancelled 場次供查詢。器材配置日期包含起訖日，Cancelled 釋出容量。停用資源保留既有配置。撤回職務會刪除當場指派，已結束市集保留最後指派；現有五張表沒有異動歷程表。

Staff 從「市集工作安排」查看本人的場地、日期、時段、職務。Vendor 從「品牌銷售統計」選市集編號、商品編號或臺北起迄日。成交以取貨完成時間計算；同一筆訂單有多個品項時只計一張訂單，收入以各筆成交單價乘數量加總。指定日期只篩成交指標。現金贊助為整場總額；攤位分配率為查詢時有效分配的相異攤位數除以該市集全部實體攤位，分母含已關閉攤位，無攤位時顯示 0%。舊的取消分配不納入分子。

器材配置交易先鎖市集、再鎖器材。A 改期時在同一交易持有市集與場地鎖，D 按器材代號順序取得列鎖，取代舊期間後計算每日最高用量。以起日加量、迄日次日扣量的日期事件計算峰值，因此可處理部分重疊與互不重疊的預留。減少器材總量時只取器材鎖，重新讀取已提交預留。超額回 409 並列出日期、需求與可用總量。

## 合成資料與效能

採用臺北花博農民市集的名稱、長廊廣場及地址。場址統一為「臺北市中山區玉門街1號」。公開頁面未在本專案中確認整頁再散布授權，此資料集僅採名稱與地址事實，其他欄位自行產生。20 場日期、100 筆攤位分配、農戶、顧客、商品、價格與交易全為合成資料。[農業部農糧署市集資料](https://www.afa.gov.tw/cht/index.php?article_id=64&code=list&flag=detail&ids=1191)

以下從 repo 根目錄執行。第一次建立獨立資料庫，套用既有 Alembic，然後產生資料。範例使用 Compose 開發帳密。產生器只接受明確指定的 PostgreSQL `*_test` 目標，同一交易加 advisory lock，固定種子 6006。完成的場次依固定名稱識別，可重跑。此資料庫與一般 demo 及 pytest 分開。

```powershell
docker compose -p group6d up -d --build
docker compose -p group6d exec -T db createdb -U market operations_load_test
docker compose -p group6d exec -T -e POSTGRES_DB=operations_load_test api alembic upgrade head
docker compose -p group6d exec -T api python -m app.modules.operations.load_demo --database-url postgresql+psycopg://market:market_dev@db/operations_load_test
```

每場五攤、每攤 100 筆單品訂單，每十筆中九筆完成、一筆取消。重跑後有 10,000 筆明細、9,000 筆成交，20 場報表成交額合計 NT$1,173,460。逐筆訂單與明細金額差異 0 筆，100 筆庫存的帳面可售量與銷量差異 0 筆。下列 SQL 可在測試庫用 psql 重現查詢計畫。在本機 PostgreSQL 17 的單次暖快取測量，第一場五項商品、450 筆成交明細的聚合執行 1.109 ms，規劃 2.968 ms，使用既有 ix_customer_order_assignment_time 與 pk_order_item。此數字僅涵蓋 SQL 執行，不含 HTTP 與前端。

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.product_id, sum(i.qty * i.unit_price)
FROM order_item i JOIN customer_order o USING (order_id)
JOIN booth_assignment a USING (assignment_id) JOIN booth b USING (booth_id)
WHERE o.status = 'Completed' AND b.market_id = 1 GROUP BY i.product_id;
```

## 展示與回歸

1. 依 README 啟動服務、執行 `python -m app.seed`。主辦人選「圓山週末農夫市集」，新增可調度量為 2 的器材。配置 3 件會看到日期與容量衝突；改為 2 件成功。登錄現金贊助，指派工作人員「報到」，到報表核對贊助額。
2. 以 Staff 登入查看任務，再以 Vendor 登入查本人品牌。示範 seed 的「小農秋收交換會」有紅心芭樂 2 件，成交 NT$150。使用獨立或無痕視窗避免帳號互相覆寫。
3. 從 frontend 執行下方測試。跨模組案例建立專用場次、核准攤商申請，讓兩個主辦工作階段爭同一分配，只有一個 201。接著兩位買家在各自頁面同時搶最後一件，一方成功、另一方收到 409。攤商確認取貨後，D 核對該場營收為 NT$33。
4. 後端測試依 [開發指南](development-guide.md) 使用專用 PostgreSQL。D 的案例涵蓋不同帳號的資料範圍、臺北午夜、複數贊助與明細、器材競爭、取消釋出，以及改期與新增配置或減量並行。無新增 schema migration。

```powershell
$env:E2E_COMPOSE_PROJECT='group6d'
npx playwright test tests/module-d.spec.ts tests/operations-integration.spec.ts --headed
```

## 團隊繳交

本分支以 A、B 與 C PR #2 的提交驗證。合併時先確認 C 的最終提交，再核對正式 app 同時保有兩個訂單取消回呼與 D 改期回呼。課程還要求 NoSQL 行為資料及分析、資料庫備份、書面報告、影片和現場展示；目前共用 Compose 部署 PostgreSQL，NoSQL 的服務與資料來源需由團隊確認。
