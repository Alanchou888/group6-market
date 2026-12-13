# 集日模組交接

A 至 E 已整合至 `main`，Alembic 最新版本為 `0003`。後續維護從最新 `main` 建立分支，依 [README](../README.md) 啟動服務。期末展示請使用 [v2 報告與簡報](../report/final/README.md)、[錄影稿](final/video-script.md) 和 [驗收清單](../FINAL_CHECKLIST.md)。

## 原始分工與開發沿革

下表保留初次分工的分支與提示，現行介面以程式及 [API 契約](api-contract.md) 為準。

| 組員 | 開發分支 | Codex Prompt | 後端模組 |
| --- | --- | --- | --- |
| B | `feature/vendor-booth` | [prompt-B.md](prompt-B.md) | `backend/app/modules/vendor_booth` |
| C | `feature/orders` | [prompt-C.md](prompt-C.md) | `backend/app/modules/orders` |
| D | `feature/operations` | [prompt-D.md](prompt-D.md) | `backend/app/modules/operations` |

## 共用介面

- 在各模組既有 Router 與 Service 中擴充，沿用共用 Session、角色及所有權檢查、錯誤格式與分頁。
- 前端沿用 `frontend/src/shared` 的 API、hooks、表單與工作區版型。後端負責核對權限與資料擁有者。
- [資料字典](database-schema.md) 說明 19 張業務表及技術表。開發用 seed、歷史備份及效能實驗副本分開使用。
- E 模組的 [行為追蹤](final/nosql-design.md) 由 MongoDB 保存。分析與效能證據位於 `analysis/results` 和 `benchmark/results`。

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
4. 驗證正常流程、角色限制與拒絕存取，跨模組異動須涵蓋回滾與競爭測試。
5. 檢查提交內容，憑證、環境檔、測試資料庫及暫存建置產物留在本機。
