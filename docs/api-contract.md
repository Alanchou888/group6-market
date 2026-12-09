# API 契約

## 共用格式

前端與 API 同來源，由 nginx 或 Vite 轉送。API 前綴為 `/api/v1`，JSON 欄位用 snake_case。年月日用 `YYYY-MM-DD`，帶時區時間戳用 ISO 8601，營業開始及結束時間使用臺北當地的 `HH:MM[:SS]`。成功時回傳物件或清單，新增使用 201，無內容操作使用 204。

分頁用 `page`、`page_size`，起始頁為 1，預設每頁 12，最多 100。回應為 `{"items": [], "page": 1, "page_size": 12, "total": 0}`。

錯誤回應統一為 `{"error": {"code": "venue_date_overlap", "message": "同一場地已有日期重疊的市集。"}}`。輸入驗證可附 `details` 陣列與 `field`、`message`。401 表示需要登入，403 表示角色或來源權限不足，404 表示資源不可見或不存在，409 表示資料衝突，422 表示輸入需修正，429 表示帳號操作頻率超限，501 表示該模組待整合。資源代號必須落在 PostgreSQL 正 bigint 範圍內。

## 認證與角色

密碼用 Argon2id 儲存。登入與註冊設定 `market_session` HttpOnly Cookie，有效期四小時，SameSite=Lax。伺服器以 PostgreSQL 保存登入憑證摘要。登出時撤銷該次登入，停用帳號或變更密碼會撤銷該帳號的既有憑證。每個保護端點透過資料庫重新取得憑證、帳號狀態與角色。前端切換角色只會切換工作區，保護端點回登入過期時會引導重新登入。Compose 的 nginx 入口對登入、註冊、變更密碼與提交個人資料的請求依連線來源限速。

`app.modules.accounts.security` 提供 `CurrentUser`、`OptionalUser`、`OrganizerUser`、`require_roles(...)` 和 `require_owner(user, owner_user_id)`。模組先從資料庫後端查出資源擁有者，再使用所有權驗證。公開註冊一律為 Customer，Organizer 在後台管理授權。

| 方法、路徑 | 權限與用途 |
| --- | --- |
| `POST /auth/register` | 公開，輸入 `user_name,email,password` |
| `POST /auth/login`、`POST /auth/logout` | 登入輸入 `email,password`，登出回 204 |
| `GET /users/me`、`PATCH /users/me` | 目前會員。更新姓名 `user_name`，變更登入信箱時另填 `email,current_password` |
| `POST /users/me/password` | 目前會員。輸入 `current_password,new_password` |
| `GET /users`、`GET /users/{user_id}` | Organizer。列表支援 `q` 和分頁 |
| `PATCH /users/{user_id}/access` | Organizer。輸入 `status,roles`，至少保留一位啟用的 Organizer |

## 場地與市集

| 方法、路徑 | 權限與用途 |
| --- | --- |
| `GET /venues/directory` | 公開，回傳啟用場地的 `venue_id,venue_name` |
| `GET /venues`、`GET /venues/{venue_id}` | Organizer。列表支援 `q,status` 和分頁 |
| `POST /venues`、`PUT /venues/{venue_id}` | Organizer。輸入 `venue_name,postal_code,address` |
| `PATCH /venues/{venue_id}/status` | Organizer。輸入 `status` |
| `GET /venues/{venue_id}/markets` | Organizer。分頁回傳包含歷史的活動 |
| `GET /markets` | 公開。支援 `q,venue_id,status,date_from,date_to` 與分頁 |
| `GET /markets/{market_id}` | 公開，含場地資料與時段 |
| `POST /markets`、`PUT /markets/{market_id}` | Organizer。輸入 `market_name,venue_id,description,start_date,end_date,application_start,application_end` |
| `PATCH /markets/{market_id}/status` | Organizer。輸入 `status` |
| `GET /markets/{market_id}/sessions` | 公開。可用 `on_date` 過濾 |
| `POST /markets/{market_id}/sessions`、`PUT /markets/{market_id}/sessions/{session_id}` | Organizer。輸入 `session_date,start_time,end_time` |
| `DELETE /markets/{market_id}/sessions/{session_id}` | Organizer。影響既有訂單的移除會回 409 |

公開清單、詳情和營業時段排除 Planning。Organizer 可用 `internal=true` 檢視包含草稿的資料。日期查詢採交集。停用場地的既有活動可查詢。建立市集的狀態為 Planning，由主辦人員依序切換 Planning → Applying → Ready → Ongoing → Finished。這四個可進行狀態皆可轉 Cancelled。Finished、Cancelled 為終態。

## 庫存與訂單（C）

金額欄位以字串傳回，例如 `"80.00"`，輸入可傳字串或數字，最多 10 位數、2 位小數且不得為負。時間戳為 ISO 8601。取貨期限 `pickup_deadline` 為 `order_time` 加 10 分鐘。

| 方法、路徑 | 權限與用途 |
| --- | --- |
| `GET /inventory` | 公開。支援 `market_id,vendor_id,category_id,min_price,max_price,q` 與分頁。只回傳非 Planning 市集中 Active 分配、Open 攤位、Active 攤商與商品、OnSale 的庫存。項目含 `selling_price,remaining_qty,order_window`，不含備貨量 |
| `GET /inventory/facets` | 公開，契約外新增。可帶 `market_id`，回傳可見庫存的 `brands`、`categories` 與該市集的 `order_window` |
| `GET /inventory/manage` | Vendor。本人攤商的庫存，支援 `assignment_id,status` 與分頁，含 `pending_qty,completed_qty` |
| `GET /inventory/manage/options` | Vendor，契約外新增。回傳 `brand_name`、未結束市集中的 Active 分配，以及可上架的 Active 自家商品 |
| `PUT /inventory/{assignment_id}/{product_id}` | Vendor。輸入 `selling_price,status`，首次建立須帶 `stocked_qty` 並回 201，`remaining_qty` 等於備貨量。既有列只改售價與狀態並回 200，不接受 `remaining_qty` |
| `POST /inventory/{assignment_id}/{product_id}/restock` | Vendor。輸入正整數 `qty`，備貨量與可售量同時增加 |
| `POST /orders` | Customer。輸入 `assignment_id,request_token,items[{product_id,qty}]`，至少 1 項、最多 50 項，同一商品不可重複。新訂單回 201。相同使用者、token 與內容的重送回 200 與原訂單 |
| `GET /orders`、`GET /orders/{order_id}` | 必填 `scope=customer` 或 `scope=vendor`。customer 需 Customer 角色且只看本人訂單，vendor 需 Vendor 角色且只看自己分配的訂單。列表支援 `status,assignment_id` 與分頁。回應含明細、`pickup_deadline`、`is_overdue` 與完成或取消時間 |
| `POST /orders/{order_id}/complete` | Vendor，限自己攤位。期限內由 Pending 轉 Completed 並寫入 `completed_time`。已完成的重送回 200 |
| `POST /orders/{order_id}/cancel` | 必填 `scope`。customer 取消本人訂單，vendor 取消自己攤位的訂單。Pending 轉 Cancelled、寫入 `cancelled_time` 並回補庫存。已取消的重送回 200 並保留原取消時間 |

`order_window` 為 `open`、`upcoming` 或 `closed`。`open` 代表市集為 Ongoing，且資料庫時間換算為臺北時間後落在某個營業時段的開始（含）與結束（不含）之間。

| 狀態 | 錯誤代碼 | 情形 |
| --- | --- | --- |
| 403 | `role_required`、`not_resource_owner`、`product_not_owned` | 缺少角色、資料屬於其他帳號或攤商、上架別家商品 |
| 404 | `assignment_not_found`、`product_not_found`、`inventory_not_found`、`order_not_found`、`market_not_found` | 資源不存在或不公開 |
| 409 | `market_not_open`、`outside_session` | 市集不是 Ongoing，或不在營業時段 |
| 409 | `assignment_inactive`、`booth_closed`、`vendor_inactive`、`product_unavailable`、`product_inactive`、`market_closed` | 分配、攤位、攤商、商品或庫存不可販售，或市集已結束而不能調整庫存 |
| 409 | `insufficient_stock` | 可售量不足，整筆訂單不寫入 |
| 409 | `request_token_reused` | 同一 token 已用於內容不同的訂單 |
| 409 | `use_restock`、`restock_overflow` | 既有庫存改寫備貨量，或補貨超過上限 |
| 409 | `order_completed`、`order_cancelled` | 對已完成的訂單取消，或對已取消的訂單確認取貨 |
| 409 | `order_expired` | 超過 10 分鐘才確認取貨。訂單會在同一請求取消並回補庫存且已提交，再回傳此錯誤 |
| 409 | `order_inventory_inconsistent` | 回補後會超過備貨量，取消整筆回滾 |
| 422 | `invalid_input`、`invalid_price_range`、`stocked_qty_required`、`order_total_too_large` | 欄位格式錯誤或重複商品、價格區間顛倒、首次上架缺少備貨量、總額超過上限 |

逾時處理可獨立執行 `python -m app.modules.orders.expire`，加 `--loop` 則依 `ORDER_EXPIRY_INTERVAL_SECONDS` 重複執行。Compose 的 `order-expirer` 服務即以此方式運作。逾時處理按分配分批交易，取消 `order_time` 加 10 分鐘已早於資料庫目前時間的 Pending 訂單。

## 跨模組整合

`app.main.create_app(MarketIntegrations(...))` 接受 C、D 的同步服務。共用同一個 SQLAlchemy `Session`，回呼執行時由 A 持有市集的 `FOR UPDATE` 鎖。回呼可查詢、鎖定、寫入或 flush，提交與回滾由 A 端點處理。回呼自行提交時會以 `integration_transaction_boundary` 中止該操作。

- `cancel_pending_orders(db, market_id)` 由 C 依分配代號排序鎖定資料，在同一交易取消 Pending 訂單、寫入 `cancelled_time` 並回補庫存。A 會驗證原本的待處理訂單均轉成 Cancelled，並按明細對帳回補量。結果不符時整筆回滾。仍有 Pending 且未掛接 C 時，API 回 409 與 `orders_integration_required`。C 的實作為 `app.modules.orders.service.cancel_pending_market_orders`，在整合分支以 `MarketIntegrations(cancel_pending_orders=cancel_pending_market_orders)` 掛入正式 app。
- B 取消分配時呼叫 `app.modules.orders.service.cancel_pending_assignment_orders(db, assignment_id)`，回傳取消的訂單數。B 須先鎖市集與分配，C 接著鎖該分配的 Pending 訂單與庫存，填入 `cancelled_time` 並回補一次。兩個 C 入口共用同一段取消邏輯，只 `flush` 不 `commit`，提交或回滾由 A、B 的外層交易決定。回補失敗時拋出 `ApiError(409, "order_inventory_inconsistent")`，讓外層整筆回滾。
- `validate_equipment_dates(db, market, new_start, new_end)` 由 D 鎖定器材並依新的整場活動日期檢查容量。回呼執行時 `market` 仍是舊日期。有器材配置且未掛接 D 時，API 回 409 與 `equipment_integration_required`。
- 市集編輯採市集 → 舊／新場地按主鍵 → 器材按主鍵。下單採市集 `FOR SHARE` → 分配 → 庫存按商品代號。補貨、取消與取貨確認採市集 → 分配 → 訂單 → 庫存。發現驗證錯誤時可拋出 `ApiError`，外層交易一起回滾。

B 的 `/vendors`、`/products`、`/booths`、`/applications`、`/assignments`，C 的 `/inventory`、`/orders`，D 的 `/sponsors`、`/staff`、`/equipment`、`/analytics` 已分別掛入各模組的 `router.py`。整合時由各組員在自己的 Router 替換相同前綴的待整合路由。C 已在 `feature/orders` 完成替換，端點見上方「庫存與訂單（C）」。
