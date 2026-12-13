# 集日｜市集營運與攤商管理系統

臺大資料庫管理期末專案，第 6 組。集日整合會員、場地、市集、攤商報名、攤位、商品庫存、現場取貨與營運資源。PostgreSQL 保存交易，MongoDB 保存搜尋、瀏覽與已提交交易的觀測。React 以 REST API 連接 FastAPI，主辦、攤商、顧客與工作人員使用相同網站的授權工作區。

[v2 書面報告](report/final/final_report.pdf) · [23 頁簡報](report/final/demo_slides.pdf) · [13 分 20 秒錄影稿](docs/final/video-script.md) · [展示手冊](docs/final/demo-runbook.md)

## 本機啟動

準備 Docker Desktop、Docker Compose v2，以及備份還原腳本所需的 Python 3.12。啟動 Docker Desktop 後，從 Repository 根目錄執行以下指令。

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose -p group6-market up -d --build --wait
docker compose -p group6-market exec api python -m app.seed
```

- [公開網站](http://127.0.0.1:8080)
- [主辦後台](http://127.0.0.1:8080/organizer)
- [Swagger UI](http://127.0.0.1:8080/api/docs) 與 [OpenAPI JSON](http://127.0.0.1:8080/api/openapi.json)
- [API 健康檢查](http://127.0.0.1:8080/api/v1/health)

首次啟動時，API 等待 PostgreSQL 對 TCP 連線就緒並執行 `alembic upgrade head`。PostgreSQL 由 Compose 的具名 volume 保存。已完成的示範資料可重複執行 seed 指令。要自動植入，可在開發環境設定 `DEMO_SEED=true`。

MongoDB 使用固定的 8.0.17 版本與獨立 volume，透過 Compose 私有網路連線。環境需含 `.env.example` 的 `MONGO_USER`、`MONGO_PASSWORD`、`MONGO_DATABASE`。既有 `.env` 請補入這三個設定。兩種資料庫的真實環境密碼均留在本機。

從 `0001` 升級到 `0002` 時，既有業務資料會保留，會員需重新登入一次。

開發帳號共用密碼 `MarketDemo!2026`。

| 電子郵件 | 角色 |
| --- | --- |
| `customer@example.com` | 消費者 |
| `vendor@example.com` | 攤商 |
| `staff@example.com` | 工作人員 |
| `organizer@example.com` | 主辦人員 |
| `multi@example.com` | 四種角色 |

正式環境使用獨立的資料庫、密碼與至少 32 bytes 的 `APP_SECRET`，維持 `DEMO_SEED=false`。經由 HTTPS 提供網站時設定 `APP_COOKIE_SECURE=true`，並將 `APP_ORIGINS` 設為部署後的來源。首次建立主辦帳號可用 `docker compose -p group6-market exec api python -m app.seed --organizer`。

`WEB_PORT` 預設 8080，`WEB_BIND` 預設 127.0.0.1。改埠號時同步更新 `APP_ORIGINS`。API 與 PostgreSQL 透過 Compose 私有網路連線。停止服務用 `docker compose -p group6-market down`。

### 訂單逾時取消

消費者預訂後須在 10 分鐘內到攤位付款取貨。Compose 的 `order-expirer` 服務會依 `ORDER_EXPIRY_INTERVAL_SECONDS`（預設 60 秒）定期取消逾時的待取貨訂單並回補庫存，不需要有人開著頁面。修改間隔後執行 `docker compose -p group6-market up -d order-expirer` 套用。查看執行紀錄與手動執行一次的指令如下。

```powershell
docker compose -p group6-market logs -f order-expirer
docker compose -p group6-market exec api python -m app.modules.orders.expire
```

不使用 Compose 時，可在設定 `DATABASE_URL` 後從 `backend/` 執行 `python -m app.modules.orders.expire --loop --interval 60`，或交由 cron、Windows 工作排程器定時執行不加 `--loop` 的單次指令。

已啟動的環境若只需要套用前端更新，可以在取得新版程式碼後單獨重建 `web`。以下使用預設專案名稱，自訂名稱時請換成原有名稱。

```powershell
docker compose -p group6-market up -d --build --no-deps --wait web
```

## 開發與驗證

| 位置 | 內容 |
| --- | --- |
| `backend/` | Python 3.12、FastAPI、SQLAlchemy、Alembic、pytest |
| `frontend/` | Node.js 24、React、TypeScript、Vite、Tailwind、Playwright |
| `report/market_proposal/` | 表 13 已修訂的 LaTeX 原稿與 TikZ 圖 |
| `docs/` | Schema、API、開發與交接文件 |

```powershell
npm --prefix frontend ci
npm --prefix frontend run build
npm --prefix frontend exec -- playwright install chromium
npm --prefix frontend run test:e2e
```

Playwright 預設測試 `http://127.0.0.1:8080`，會建立自己的驗收資料。可用 `E2E_BASE_URL` 指向另一套已植入開發資料的本機服務。pytest 使用獨立 PostgreSQL schema，設定及指令見 [開發指南](docs/development-guide.md)。

- [資料庫 Schema 與表 13](docs/database-schema.md)
- [API 與交易整合契約](docs/api-contract.md)
- [接手步驟及 B、C、D 的 Codex Prompt](docs/module-handoff.md)
- [A 模組逐項驗收與測試證據](docs/acceptance-report.md)

首頁市集和陶器照片是 AI 生成的情境影像。網站共用米白底色，定義於 `frontend/src/style.css`。首頁標題字型 Noto Serif TC 採 SIL Open Font License。[字型授權](frontend/public/noto-serif-tc-OFL.txt)

## 還原展示與歷史資料

GitHub 的 `backups/` 包含兩種資料庫的實際備份與 SHA-256。先依本機啟動步驟建立空服務，再從根目錄還原到新資料庫名稱。以下假設 Compose 專案為 `group6-market`。

```powershell
python scripts/database_transfer.py restore --project group6-market --postgres-db final_restore_demo --mongo-db final_restore_behavior
```

將本機 `.env` 設為 `POSTGRES_DB=final_restore_demo`、`MONGO_DATABASE=final_restore_behavior`，執行以下命令。PostgreSQL 的 volume 會保留初始資料庫與還原的新資料庫。

```powershell
docker compose -p group6-market up -d --force-recreate --wait api order-expirer web
docker compose -p group6-market exec api alembic current
```

登入後主辦可在市集、攤位與營運頁維護資源，Vendor 維護商品、申請、庫存與取貨，Customer 從公開活動預訂，Staff 查本人的職務。歷史場次供分析。使用下面的腳本建立當日的新展示場與最後一件商品，每次建立獨立場地與場次。

```powershell
python scripts/prepare_demo.py --base-url http://127.0.0.1:8080
```

首次使用 Python 時安裝 3.12。單純啟動網站不需本機 Python，生成、分析與驗證指令都可由 API 容器執行。

## 報告交接資料包

本輪技術定稿位於 [REPORT_HANDOFF.md](REPORT_HANDOFF.md) 與 [11 份報告素材](report/handoff/01_system_overview.md)，包含完整 Schema、Q01–Q08 結果、五次效能計畫、交易與測試證據。正式 `report/final/final_report.tex`、PDF 保留前一版文字，書面 Chat 應依交接包更新期間、數據與敘述。ZIP 是本機產物，不重複納入 Git，執行 `python scripts/package_report_handoff.py` 可重建。

完整還原資料的驗收另修正B後台市集選單超過100筆時無法選取後續場次的問題，分頁沿用共用元件並保留URL頁碼。最新測試結果見report/handoff/10_final_validation.md。

歷史資料改為 `history-v2`，臺北分析期間 `[2026-09-01,2026-12-01)`，固定參考日 2026-12-01。104 場歷史、100,000 筆歷史訂單，Demo 6 場及 1 筆訂單另列，分析自動排除。MongoDB 使用獨立資料庫，避免把當日 UI 測試行為混入歷史。

## 資料生成、品質及分析

要自行生成，先用 `createdb` 建立新的 `_demo`、`_test` 或 `_benchmark` 資料庫，執行 Alembic 後才生成。`small` 支援快速驗證、`full` 供正式展示、`benchmark` 沿用 full 量級作隔離比較。明確傳入資料庫名稱確認，對既有歷史資料會拒絕重複生成。

```powershell
docker compose -p group6-market exec db createdb -U market final_demo
docker compose -p group6-market run --rm --no-deps -e POSTGRES_DB=final_demo api alembic upgrade head
docker compose -p group6-market run --rm --no-deps -e POSTGRES_DB=final_demo -e MONGO_DATABASE=history_v2_behavior api python -m app.final_data --profile full --confirm-database final_demo
docker compose -p group6-market run --rm --no-deps -e POSTGRES_DB=final_demo -e MONGO_DATABASE=history_v2_behavior -v "${PWD}:/repo" -w /repo/backend api python -m app.validate_data --output /repo/output/validation
docker compose -p group6-market run --rm --no-deps -e POSTGRES_DB=final_demo -e MONGO_DATABASE=history_v2_behavior -v "${PWD}:/repo" -w /repo api python analysis/run_all.py --output /repo/output/analysis
```

使用還原資料庫時，將上面的 `POSTGRES_DB` 改為還原名稱，MongoDB 來源沿用 `.env`。Q01–Q05 為 PostgreSQL、Q06–Q07 為 MongoDB，Q08 組合兩個資料庫的商品瀏覽成交比。[分析與指標](analysis/README.md)、[資料來源](docs/final/data_sources.md)、[資料生成方式](docs/final/data_generation.md)

MongoDB 實際觀測可在網頁搜尋、點入活動或展開商品與攤商資訊後，執行以下命令核對，重送同一訂單只保留一個成功事件。

```powershell
docker compose -p group6-market exec api python -c 'from app.modules.behavior.store import BehaviorStore; s=BehaviorStore(timeout_ms=10000); print(list(s.collection.aggregate([{"$group": {"_id":"$action","count":{"$sum":1}}}]))); s.close()'
```

## 效能與併行控制重現

依 [benchmark/README.md](benchmark/README.md) 建立獨立 `_benchmark` 副本，再執行五次實驗。索引與 planner 改動會 rollback，正式資料庫僅由 `0003` 加入已確認用途的顧客歷史索引。原始執行計畫與量測在 `benchmark/results`。

後端測試需真實 PostgreSQL，依 [開發指南](docs/development-guide.md) 建立測試 image。E 模組的 MongoDB 測試需另外設定 `TEST_MONGO_HOST`、`MONGO_USER`、`MONGO_PASSWORD`，每個測試建立隨機獨立資料庫後清除。

```powershell
npm --prefix frontend exec -- playwright test operations-integration.spec.ts
```

此瀏覽器流程使用多個獨立 context 連同一個後端，競爭同一攤位及最後一件商品，並核對 D 的成交報表。完整套件使用 `npm --prefix frontend run test:e2e`，建議獨立 Compose 專案。`E2E_COMPOSE_PROJECT` 指向相同專案。

## 交付與常見問題

- Docker pipe 無法連線時先啟動 Docker Desktop，再用 `docker info` 確認。
- 缺少 `MONGO_PASSWORD` 時，把 `.env.example` 的新增設定填入自己的 `.env`。
- 8080 已被占用時，同時修改 `WEB_PORT` 與 `APP_ORIGINS`。
- 還原名稱已存在時使用新的目標名稱，還原腳本會拒絕覆蓋。
- 過去的歷史市集可查但無法下單，執行 `prepare_demo.py` 取得當日新場次。
- Pytest 缺少 `TEST_DATABASE_URL` 時，依開發指南指定獨立測試資料庫。

正式版本放在 [report/final](report/final/README.md)，含兩份可重新編譯的 LaTeX 原稿。[系統截圖](report/final/figures/system.png)、[百字內摘要](docs/final/summary.txt)、[助教問答](docs/final/ta-questions.md)、[需求追蹤](FINAL_CHECKLIST.md) 可搭配錄製及繳交。分工與心得已收錄於報告第 19、20 頁。錄影上傳後，請填入首頁和末頁的 YouTube 連結，再核對 PDF。

備份版本為 history-v2-60061211。100,001 筆訂單含一筆展示訂單，199,907 筆明細，5,385 位會員，3,001 項商品。Q01 至 Q08 只分析 104 場歷史市集。詳見[新版驗收](docs/final/verification.md)。report/review_20261211 和 report/handoff 為先前審閱版及技術證據。
