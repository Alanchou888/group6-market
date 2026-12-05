# C｜庫存、訂單、取貨與取消

請在目前的「集日」Repository 直接完成 C 模組並實際跑通。先讀根目錄的 `AGENTS.md`、`docs/module-handoff.md`、`docs/database-schema.md` 與 `docs/api-contract.md`。從交付的 `feature/core-market` 建立或確認目前分支為 `feature/orders`。沿用現有 FastAPI、SQLAlchemy、Alembic、PostgreSQL、React Router、TypeScript 和 Tailwind，只追加本模組功能，不得重建專案。

後端在 `backend/app/modules/orders/` 使用既有 `models.py`，加上 Schema、Service，並替換 `router.py` 中 `/inventory`、`/orders` 的 501 預留路由。Router 已掛入 `app/main.py`。前端新增 `frontend/src/features/orders/`，從 `frontend/src/main.tsx` 接回現有工作區。B 分支尚未接好時，用獨立 PostgreSQL 中符合 FK 與狀態的資料驗證 C。

## 業務與資料表

| 既有 ORM／資料表 | 本次要完成 |
| --- | --- |
| `Inventory`／`inventory` | 每個 `(assignment_id, product_id)` 管理實際售價、備貨量、剩餘量及 OnSale/OffSale。Vendor 僅能管理自己 Active 分配中的自有商品。初始備貨、補貨、停售與調整售價都由 API 寫入，既有明細價格保留。 |
| `CustomerOrder`／`customer_order` | Customer 建立同一分配的多商品訂單，以 `(user_id,request_token)` 避免重複寫入。訂單預設 Pending，只可轉 Completed 或 Cancelled。完成填 `completed_time`，取消填 `cancelled_time`，兩者不得同時存在或早於 `order_time`。 |
| `OrderItem`／`order_item` | 每個 `(order_id, product_id)` 儲存正整數數量及成交單價快照。一張訂單至少一件商品。以當下庫存售價及 Decimal 計算總金額和每項小計。 |

庫存所屬攤商從 `BoothAssignment → BoothApplication → VendorProfile` 追溯，市集從 `BoothAssignment → Booth → MarketEvent` 查詢。下單時市集須為 Ongoing，資料庫時間換算至 Asia/Taipei 後須位於實際營業時段，開始可用而結束即截止。分配、攤位、品牌、商品及庫存必須仍可販售，商品須屬同一攤商。Customer 持訂單到現場付款取貨，攤商在下單後 10 分鐘內確認付款與取貨完成。逾期取消與手動取消共用狀態轉換，補回庫存且僅更新一次。提供可獨立執行的逾時處理入口，交付可設定的自動排程及 README 重現指令，讓逾時處理可在無人操作頁面時執行。攤商或消費者只可執行其角色及所有權允許的操作。

## API 與權限

以下皆在 `/api/v1` 下，為本次要實作的 API。沿用 `DB`、`CurrentUser`、`require_roles`、`require_owner`、`EntityId`、`ApiError` 與 `Page`、`paging`。所有權由資料庫追溯。公開資料排除未公開活動和未可見的商品、庫存或攤商，僅回傳公開催售資訊。

| API | 操作者與用途 |
| --- | --- |
| `GET /inventory` | 訪客按已公開市集瀏覽可見商品、售價與可售量，支援市集、品牌、分類、售價上下限、關鍵字和分頁。顯示未開賣或已結束時阻止下單。 |
| `GET /inventory/manage` | Vendor 查自己的分配和庫存，可依分配與狀態篩選。 |
| `PUT /inventory/{assignment_id}/{product_id}`、`POST /inventory/{assignment_id}/{product_id}/restock` | Vendor 建立庫存、調整售價與狀態、補貨。對既有列禁止直接覆寫 `remaining_qty`。 |
| `POST /orders` | Customer 傳入 `assignment_id`、UUID `request_token` 及商品代號與數量。交易決定權威售價、總額、狀態與時間。相同內容重送返回同一訂單，既有 token 搭配不同內容回 409。 |
| `GET /orders`、`GET /orders/{order_id}` | Customer 只能查本人訂單。Vendor 僅能查自己分配的訂單，使用明確的查詢範圍區分多角色帳號的工作區。支援狀態及分頁，詳情含明細和取貨期限。 |
| `POST /orders/{order_id}/complete`、`POST /orders/{order_id}/cancel` | Vendor 確認自己攤位的取貨。Customer 可取消自己的 Pending 訂單，Vendor 可取消自己攤位的 Pending 訂單。依狀態與到期時間處理重送及衝突。 |

## 前端頁面與共用元件

- 市集詳情 `/markets/:marketId` 增加 C 的商品及庫存區塊。使用真實庫存選商品、數量與送出預訂，明示目前能否下單及 10 分鐘取貨期限。每次預訂意圖產生一個 UUID，網路或送出重試沿用該 UUID。
- `/account/orders` 顯示消費者自有訂單、明細、取貨期限、狀態與取消操作。限制 Customer 權限在訂單路由內，保留共用帳戶工作區的多角色導航。
- `/vendor/inventory` 管理已分配攤位的商品庫存。`/vendor/orders` 查自己攤位的預訂，提供待取貨、已完成、已取消篩選與確認、取消操作。
- 沿用 `RequireRole`、`WorkspaceLayout`、`api`、`useResource`、`useAction`、`PageHeading`、`Field`、`Table`、`Pager` 與 `ConfirmDialog`。使用共用錯誤樣式呈現缺貨、已逾期和資料衝突。C 的狀態沿用共用視覺樣式與明確文字。

## 交易與跨模組

1. 在同一交易按市集 `FOR SHARE` → 分配 → 必要的訂單列 → 庫存按 `product_id` 的順序鎖定。多分配先按 `assignment_id`，避免和 A 編輯市集及 B 取消分配產生反向鎖定。取得鎖後重新檢查狀態、餘量、權限與時間。下單、補貨、完成、取消及逾時工作使用一致的順序，逾時批次可按市集及分配拆交易。
2. 原子地新增訂單、明細與扣庫存，使用資料庫唯一鍵處理同一 token 的併發。唯一衝突時回滾再讀原訂單，避免重複扣量。拒絕或明確合併重複商品代號。下單及確認取貨時在取得鎖後以資料庫當下時間記錄或核對期限，避免使用交易開始時的舊時間。一次取消只回補一次，`remaining_qty` 始終等於 `stocked_qty` 減去同庫存的 Pending 和 Completed 數量。
3. 提供給 B 的 `cancel_pending_assignment_orders(db, assignment_id)` 必須接用呼叫端的 Session。B 已持有市集與分配的鎖。提供給 A 的市集層級服務接到 `MarketIntegrations.cancel_pending_orders(db, market_id)`。A 已持市集 `FOR UPDATE`，C 按分配代號處理。兩個入口共用取消邏輯，可以 flush，提交和回滾由外層管理。先以 `create_app(MarketIntegrations(...))` 測試，和 D 協調在整合分支接入正式 app，保留兩個回呼。取消和補貨須通過 A 對取消時間與庫存回補的核對。

## 測試與驗收

- 用實際 PostgreSQL 驗證同場同分配、跨攤商拒絕、時間端點、售價快照、訂單總額、表 13 時間約束與未授權的查寫。涵蓋 10 分鐘內取貨、逾時、取消重送、取消後不能完成、完成後不能取消、以及至少含兩項明細的中途失敗整筆回滾。
- 用兩條獨立連線測試多位 Customer 搶最後一件，僅有一筆成功，及兩個請求使用同一 token 僅扣一次庫存。並行完成與取消後只保留一個終態，檢查資料庫餘量和終態時間。
- 提供 A 取消整場和 B 取消單一分配的交易測試。涵蓋回補失敗時整筆回滾，以及完成訂單不受批次取消影響。若 B 尚未接上，在本分支用其契約準備測試資料並列出合併後的驗收項目。
- 用 Playwright 從公開市集、Customer 預訂與訂單頁、Vendor 庫存與取貨頁走完預訂、確認取貨、取消及失敗流程，查 PostgreSQL 核對結果。將 C 已完成入口的 501 斷言替換為正向和權限測試，保留其他模組的待整合驗證。
- 從 Compose 啟動分支，通過 PostgreSQL pytest、前端 build 與相關 Playwright。若需新 migration，驗證從 `0002` 及空資料庫升到 head。提交程式及測試，回報 API、資料一致性、測試指令、排程入口及待 A、B、D 合併核對項目。
