# B、C、D 模組交接

2026-12-11 更新。GitHub `main` 已整合 B、C、D，下文保留最初模組交接契約與開發提示作為歷史參考。最終整合分支 `feature/final-integration` 補上 E 模組與正式交付，最新實作和證據以根目錄 `FINAL_CHECKLIST.md` 為準。

A 已提供 FastAPI、PostgreSQL 19 張業務表、會員角色、場地、市集與營業時段，以及 React 工作區。共用基礎來自 `feature/core-market`，Alembic 基準 head 是 `0002`。[A 模組驗收](acceptance-report.md)

## 每位組員的起點

| 組員 | 開發分支 | Codex Prompt | 後端模組 |
| --- | --- | --- | --- |
| B | `feature/vendor-booth` | [prompt-B.md](prompt-B.md) | `backend/app/modules/vendor_booth` |
| C | `feature/orders` | [prompt-C.md](prompt-C.md) | `backend/app/modules/orders` |
| D | `feature/operations` | [prompt-D.md](prompt-D.md) | `backend/app/modules/operations` |

1. 從公開的 GitHub Repository 取得 A 模組基準。沒有團隊 Repository 寫入權限的組員可先在 GitHub 建立 fork，並使用自己的 fork 網址。

   ```powershell
   git clone --branch feature/core-market https://github.com/Alanchou888/group6-market.git group6-market
   Set-Location group6-market
   ```

2. 依表格建立自己的分支。以下以 B 為例。

   ```powershell
   git switch -c feature/vendor-booth
   ```

3. 從根目錄依 [README](../README.md) 建立本機 `.env`、啟動 Compose、執行 seed。先用 README 的 Organizer 帳號打開後台，確認活動可查。同一台電腦並行啟動時，採各自的 Compose 專案名稱與 volume。若本機 8080 已有服務，調整自己的 `WEB_PORT` 並同步設定 `APP_ORIGINS`。
4. 在 Codex 開啟此 Repository 根目錄。讓 Codex 讀取 `AGENTS.md`，把上表對應 Prompt 整份交給它。先跑底層健康檢查和既有測試，再開始本模組。
5. 提交前在實際 PostgreSQL 和瀏覽器驗證新增功能。把分支推到有寫入權限的遠端，再對團隊 Repository 的 `main` 開 PR。在 PR 描述列出測試、遷移、已接好的共用回呼與待其他分支的項目。

   ```powershell
   git push -u origin feature/vendor-booth
   ```

已在 GitHub 基準開好分支的組員，可以在自己的模組分支合併新版 `main`。以團隊 Repository 為 `origin` 的情況如下。若 `origin` 指向 fork，將命令中的 `origin` 換成團隊 Repository 的遠端名稱。

```powershell
git fetch origin
git merge origin/main
```

如果先前使用本機 Git bundle，請另從 GitHub clone 公開版本。有模組成果時，將自己的模組提交移到新的開發分支。

## 共用介面

- 後端在各自的 `router.py` 接手現有回應 501 的前綴。使用 `app.db.session.DB`、`CurrentUser`、`OrganizerUser`、`require_roles`、`require_owner`、`EntityId`、`ApiError` 與共用分頁。
- 前端使用 `frontend/src/shared/api.ts`、`shared/hooks.ts`、`shared/ui.tsx` 及 `shared/layout.tsx`。目前待整合頁為 `features/extensions/pages.tsx`，從 `frontend/src/main.tsx` 為相關路由接入功能頁。以角色與後端所有權資料決定可用操作。
- [資料字典](database-schema.md) 是資料表與欄位定義。本機 seed 含 5 個帳號、6 場活動及 1 筆已完成訂單。開發需要尚未整合的表時，可在自己的隔離 PostgreSQL 建立符合 FK 與狀態規則的測試資料。
- [API 契約](api-contract.md) 定義目前的 JSON、錯誤格式、路由與 A 整合回呼。各 Prompt 中的端點表為本次要實作的契約。跨模組變更也要更新相關交接資訊。

## 跨模組整合順序

| 交接 | 共同契約 | 整合驗收 |
| --- | --- | --- |
| B 提供給 C | C 由 `booth_assignment → booth → market_event` 查活動，由 `booth_application → vendor_profile` 查攤商與帳號。商品和分配必須屬於同一攤商。 | C 用真實 Active 分配上架及下單，B 關閉有 Active 分配的攤位時回 409。 |
| C 提供給 B | 以同步 `cancel_pending_assignment_orders(db, assignment_id)` 作為分配取消介面。B 先取市集與分配鎖，C 接用同交易取消待處理訂單、填 `cancelled_time` 並回補。沒有掛接 C 且仍有 Pending 訂單時，B 回 409。 | 取消分配後庫存回補一次；取消失敗時分配、訂單、庫存均回滾。 |
| C 提供給 A | 掛入 `MarketIntegrations.cancel_pending_orders(db, market_id)`。A 已持有市集 `FOR UPDATE`，C 依分配代號處理。 | A 核對原 Pending 訂單皆變為 Cancelled，並照明細核對回補量。 |
| D 提供給 A | 掛入 `MarketIntegrations.validate_equipment_dates(db, market, new_start, new_end)`。A 已持有市集與場地鎖，傳入的 `market` 仍是舊日期。 | 有配置的活動改期與器材新增或減量並行時，逐日總量均不超限。 |
| B、C 提供給 D | 使用既有 FK 查詢申請、分配與交易。銷量及營收基於 Completed 訂單及成交單價，日期報表用臺北時間。 | 用可手算的資料驗證各項指標，並用至少 10,000 筆訂單明細跑整合查詢。 |

跨模組回呼可查詢、鎖定、寫入與 flush，外層交易才負責 commit 或 rollback。先用 `create_app(MarketIntegrations(...))` 測試自己的回呼，整合分支的正式組裝再同時接上 C、D 已完成的回呼。

鎖定順序以市集為先。A 改期走市集 → 舊、新場地按主鍵 → 器材按主鍵。B 進行分配走市集 → 申請 → 攤位 → 必要的分配，再接續可能影響的訂單與庫存。C 走市集 `FOR SHARE` → 分配 → 必要的訂單列 → 庫存按商品代號，多分配先按分配代號。D 的活動器材配置走市集 → 器材按主鍵。取得鎖後以同一交易重新查驗狀態和數量。錯誤沿用共用回應格式，讓外層一起回滾。

## 合併前核對

1. 新增的 UI、API 和資料列可從正常操作入口重現，並驗證不同角色與擁有者。
2. 在真實 PostgreSQL 執行 pytest，執行前端 build 與實際瀏覽器驗收。涉及鎖時，用兩條獨立連線並確認最後的資料值。
3. 有資料庫變更時，驗證從空資料庫和現有基準到新 head 的遷移。平行開發導致多個 head 時，在整合分支建立 merge revision。
4. A 的預留路由測試原先以 501 為預期。接手某功能時，將該處斷言更新為已實作的正向流程與權限驗證，尚未整合的項目繼續驗其待整合結果。瀏覽器的角色、導覽與拒絕存取測試亦應繼續覆蓋。
5. 檢查提交內容包含原始碼與可重跑測試，憑證、`.env`、測試資料庫及產生的測試和建置產物留在本機。


## 期末技術定稿與報告接手

A、B、C、D及E已在PR #5整合。本輪以6d02084為基線，修正資料分布與分析，最新素材請讀根目錄REPORT_HANDOFF.md。historical history-v2與Demo分開，benchmark用副本，Migration仍0003。原B/C/D Prompt保留作開發沿革，後續Agent應在目前架構增量維護。正式報告正文交由書面Chat更新，本輪沒有改寫或合併main。
