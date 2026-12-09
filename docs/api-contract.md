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

## 攤商、商品、攤位與分配（B）

| 方法、路徑 | 權限與用途 |
| --- | --- |
| `GET /vendors`、`GET /vendors/{vendor_id}` | 公開，只回啟用品牌 `vendor_id,brand_name,description,status`。列表支援 `q`、`market_id`（該場有生效分配的參展品牌）與分頁 |
| `POST /vendors`、`GET /vendors/me`、`PUT /vendors/me` | Vendor 本人。輸入 `brand_name,phone,description`，每個帳號一個品牌，重複建立回 409 `vendor_profile_exists`。未建檔時 `/me` 回 404 `vendor_profile_required` |
| `GET /products/categories` | 公開，分頁，支援 `q` |
| `POST /products/categories`、`PUT /products/categories/{category_id}` | Organizer。輸入 `category_name`，不分大小寫重複回 409 `category_name_taken` |
| `GET /products`、`GET /products/{product_id}` | 公開只回啟用品牌的啟用商品，支援 `q,vendor_id,category_id`。Vendor 加 `mine=true` 可看自己含停用的商品並用 `status` 過濾 |
| `POST /products`、`PUT /products/{product_id}` | Vendor 管理自己品牌。輸入 `category_id,product_name,base_price,description`，金額為兩位小數字串 |
| `PATCH /products/{product_id}/status` | Vendor 本人。輸入 `status`（Active、Inactive），停用保留歷史 |
| `GET /booths`、`POST /booths` | Organizer。列表支援 `market_id,status,q`，回傳含 `active_assignment_id,assigned_brand_name`。建立輸入 `market_id,booth_no,area,rental_fee`，同場編號重複回 409 `booth_no_taken` |
| `PUT /booths/{booth_id}`、`PATCH /booths/{booth_id}/status` | Organizer。狀態 Open、Closed。有 Active 分配時關閉回 409 `booth_has_assignment` |
| `GET /applications` | Vendor 只看自己的；Organizer 看全部並以 `market_id,status,q` 篩選，多角色可加 `mine=true` |
| `POST /applications` | Vendor。輸入 `market_id,application_note`。以資料庫時間檢查市集為 Applying 且 `application_start <= now() < application_end`，否則 409 `application_closed`。同品牌同場只保留一筆，撤回後重新送出沿用原申請 |
| `PATCH /applications/{application_id}`、`POST /applications/{application_id}/withdraw` | Vendor 本人，僅 Pending、Waitlisted，否則 409 `application_locked` |
| `PATCH /applications/{application_id}/review` | Organizer。輸入 `status`。Pending → Approved、Waitlisted、Rejected；Waitlisted → Approved、Rejected；Approved → Cancelled 為退出，會依取消交易一併釋放分配。審核限市集 Applying、Ready |
| `GET /assignments` | Organizer 全部（`market_id,status,q`）；Vendor 只看自己的分配 |
| `POST /assignments` | Organizer。輸入 `application_id,booth_id`。須同場、Approved、Open，市集為 Applying、Ready 或 Ongoing。衝突回 409 `booth_already_assigned`、`application_already_assigned`、`market_mismatch` 等 |
| `POST /assignments/{assignment_id}/cancel` | Organizer。保留紀錄，重新分配會新增一列 |

分配鎖定順序為市集 `FOR UPDATE` → 申請 → 攤位 → 相關 Active 分配（按主鍵），持鎖後重新驗證；兩個 Active 部分唯一索引違反時回 409 並回滾。取消分配與處理退出共用 `_release_assignment`：該分配有 Pending 訂單時呼叫 C 的 `cancel_pending_assignment_orders(db, assignment_id)`，透過 `create_app(vendor_booth_integrations=VendorBoothIntegrations(...))` 注入。未注入時回 409 `orders_integration_required`。B 會核對原 Pending 訂單皆轉為 Cancelled、庫存回補量相符，否則以 `pending_orders_remain` 或 `inventory_restore_incomplete` 整筆回滾；回呼自行提交時回 `integration_transaction_boundary`。

## 跨模組整合

`app.main.create_app(MarketIntegrations(...))` 接受 C、D 的同步服務。共用同一個 SQLAlchemy `Session`，回呼執行時由 A 持有市集的 `FOR UPDATE` 鎖。回呼可查詢、鎖定、寫入或 flush，提交與回滾由 A 端點處理。回呼自行提交時會以 `integration_transaction_boundary` 中止該操作。

- `cancel_pending_orders(db, market_id)` 由 C 依分配代號排序鎖定資料，在同一交易取消 Pending 訂單、寫入 `cancelled_time` 並回補庫存。A 會驗證原本的待處理訂單均轉成 Cancelled，並按明細對帳回補量。結果不符時整筆回滾。仍有 Pending 且未掛接 C 時，API 回 409 與 `orders_integration_required`。
- `validate_equipment_dates(db, market, new_start, new_end)` 由 D 鎖定器材並依新的整場活動日期檢查容量。回呼執行時 `market` 仍是舊日期。有器材配置且未掛接 D 時，API 回 409 與 `equipment_integration_required`。
- 市集編輯採市集 → 舊／新場地按主鍵 → 器材按主鍵。下單採市集 `FOR SHARE` → 分配 → 庫存按商品代號。補貨、取消與取貨確認採市集 → 分配 → 訂單 → 庫存。發現驗證錯誤時可拋出 `ApiError`，外層交易一起回滾。

B 的 `/vendors`、`/products`、`/booths`、`/applications`、`/assignments` 已由 B 實作（見上節）。C 的 `/inventory`、`/orders`，D 的 `/sponsors`、`/staff`、`/equipment`、`/analytics` 已分別掛入各模組的 `router.py`。整合時由各組員在自己的 Router 替換相同前綴的待整合路由。
