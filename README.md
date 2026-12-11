# 集日｜市集營運與攤商管理系統

臺大資料庫管理期末專案，第 6 組。A 模組提供共同的 PostgreSQL 資料庫、會員與角色、市集與營業時段管理。公開網站可搜尋市集和查看場地及時間，主辦人員登入後可管理資料。

## 本機啟動

準備 Docker 與 Docker Compose。從 Repository 根目錄執行以下指令。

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
