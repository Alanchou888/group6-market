# 集日市集管理

本專案依資料庫管理課程第 6 組提案及分工開發。接手時先看 [交接步驟](docs/module-handoff.md)、[資料庫 Schema](docs/database-schema.md) 與 [API 契約](docs/api-contract.md)，再讀自己模組的 Prompt。

## 模組與分支

| 模組 | 分支 | 後端 `backend/app/modules/` | 前端 `frontend/src/features/` | Codex Prompt |
| --- | --- | --- | --- | --- |
| A | `feature/core-market` | `accounts`、`venues`、`markets` | `auth`、`venues`、`markets`、`organizer` | [A 驗收報告](docs/acceptance-report.md) |
| B | `feature/vendor-booth` | `vendor_booth` | `vendor-booth` | [B 攤商、攤位、申請與商品](docs/prompt-B.md) |
| C | `feature/orders` | `orders` | `orders` | [C 庫存與訂單](docs/prompt-C.md) |
| D | `feature/operations` | `operations` | `operations` | [D 營運資源與報表](docs/prompt-D.md) |

GitHub main 已整合 A、B、C、D。新增工作從最新 main 建立自己的分支。沿用已建好的 FastAPI、SQLAlchemy、PostgreSQL、Alembic、React、TypeScript、Tailwind 與 Docker Compose，在目前 Repository 增量實作。E 模組位於 `backend/app/modules/behavior`，分析與實驗位於 `analysis`、`benchmark`。

## 開發約定

- 把模型、Schema、Service 和 Router 放在各自模組。A、B、C、D 的 `router.py` 已掛入 `backend/app/main.py`，擴充時沿用已完成的 Service 與 API。用 `app.db.session.DB`、`app.core.http.ApiError`、`EntityId`、`Page`、`paging`。登入、角色與資料所有權驗證沿用 `app.modules.accounts.security`。從資料庫取得 owner id，依 API 端點的實際權限驗證。
- 用 `frontend/src/shared/api.ts` 的 `api` 和 `query`、`shared/hooks.ts` 的 `useResource` 和 `useAction`、以及 `shared/ui.tsx` 的表單、資料表、分頁、對話框與狀態元件。用現有 `WorkspaceLayout`、`RequireRole` 與 React Router。將待整合頁換成接好的 UI，列表和表單透過後端讀寫 PostgreSQL。
- 新增頁面的底色沿用 `frontend/src/style.css` 的 `--color-paper`。首頁刊物版面定義在 `frontend/src/features/markets/home.css`，公開頁面和工作區共用既有版型及表單元件。
- PostgreSQL 與 REST JSON 用 snake_case，狀態用資料字典的原值。時間戳為 timestamptz，營業時段是 Asia/Taipei 的 date 與 time。金額用 PostgreSQL numeric 和 Python Decimal。表 13 的 `completed_time`、`cancelled_time` 跟訂單狀態一起寫入。
- 既有遷移截至 `0003`。Schema 變更以 Alembic 新增 revision，從實際 head 接續。各分支並行產生多個 head 時，在整合分支建立 merge revision。變更跨模組欄位、路由、錯誤代碼或鎖定順序時，先和相關組員同步契約。
- 同一交易先鎖市集，再按業務流程鎖場地、申請與攤位、分配、訂單、庫存或器材。同類資源按主鍵順序取鎖。跨模組回呼用原本的 Session，可 flush，提交或回滾由外層操作處理。[鎖定順序與回呼](docs/module-handoff.md#跨模組整合順序)
- 用真實 PostgreSQL 跑 pytest，並執行 TypeScript 正式 build 和相關 Playwright 操作流程。測試中的示範資料、時間與隔離資料庫選擇須能重現。提交前檢查 diff，Git 僅加入程式碼、必要設定、依賴鎖檔、測試原碼與文件。環境變數、真實憑證和產生的測試或建置產物放在本機。
- 提案原始碼位於 `report/market_proposal`。圖表或目錄維護使用 `scripts/build_market_proposal.py` 與 `scripts/market_erd.py`。


## 期末資料及書面交接

技術定稿從已合併 PR #5 的 6d02084 開始，使用獨立 codex/report-data-handoff。先讀 REPORT_HANDOFF.md 及 report/handoff/10_final_validation.md。歷史分析固定 history-v2、臺北 [2026-09-01,2026-12-01)、參考日 2026-12-01，Demo與benchmark分開。資料修改須重跑品質、分析、效能、備份與隔離還原。正式報告正文由另一個書面 Chat 負責，未獲新指示不全面改寫 final_report.tex/pdf，不自動合併main。
