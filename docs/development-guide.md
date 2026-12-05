# 開發指南

## 啟動方式

完整服務以 [README](../README.md) 的 Compose 指令啟動。開發前端時亦可在終端啟動 FastAPI 與 Vite。先準備測試或開發用的 PostgreSQL 17 資料庫。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
$env:DATABASE_URL = "postgresql+psycopg://market:market_dev@127.0.0.1:15432/market"
$env:APP_SECRET = "development-secret-at-least-32-bytes"
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
Set-Location backend
..\.venv\Scripts\python.exe -m app.seed
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

另一個終端從 Repository 根目錄啟動前端。

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

Vite 預設 `http://localhost:5173`，將 `/api` 代理至 `http://127.0.0.1:8000`。可用 `API_PROXY_TARGET` 調整。開發中若用其他連接埠或主機名，按需將前端來源加入 API 的 `APP_ORIGINS`。

## 新增模組功能

1. 依 [模組交接說明](module-handoff.md) 建立分支。使用既有 `backend/app/modules/<module>/models.py` 中的 ORM 模型。
2. 把 Schema、Service、Router 放在該模組下。寫入使用共用 DB、具名權限及錯誤依賴。B、C、D 的 Router 已在 `app/main.py` 掛載，各組員直接替換自己模組的預留 API。
3. UI 放在 `frontend/src/features/<module>`，沿用 `shared/api.ts`、`shared/ui.tsx`、`shared/layout.tsx`。入口在 `main.tsx`，工作區連結在 `shared/layout.tsx`。
4. 資料庫有變更時，從最新 head 追加 Alembic revision。先閱讀產生的遷移，再以 PostgreSQL 執行 upgrade 與驗證。已有組員使用的 revision 保留。

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini current
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini revision --autogenerate -m "describe the change"
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini check
```

## 測試

pytest 用實際的 PostgreSQL。指定專用資料庫連線後，測試會在隨機命名的 schema 執行 Alembic、載入測試資料並在結束後清除該 schema。帳號須可建 schema。第一次遷移所需的 `btree_gist` 由遷移自動安裝，也可事先由資料庫管理者安裝。

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://market:market_dev@127.0.0.1:15432/market_test"
.\.venv\Scripts\python.exe -m pytest backend -q
npm --prefix frontend run build
```

瀏覽器測試使用具示範帳號的站點。若要保留日常開發環境的資料，從 Repository 根目錄啟動第二套 Compose 專案。不同專案有獨立 PostgreSQL volume。

```powershell
$env:WEB_PORT = "18080"
$env:APP_ORIGINS = "http://127.0.0.1:18080,http://localhost:18080"
$env:DEMO_SEED = "true"
docker compose -p group6-market-e2e up -d --build --wait
$env:E2E_BASE_URL = "http://127.0.0.1:18080"
npm --prefix frontend run test:e2e
docker compose -p group6-market-e2e down
```
