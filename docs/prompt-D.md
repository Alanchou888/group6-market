# D｜營運資源、報表與整合

請在目前的「集日」Repository 直接完成 D 模組並實際跑通。先讀根目錄的 `AGENTS.md`、`docs/module-handoff.md`、`docs/database-schema.md` 與 `docs/api-contract.md`。從交付的 `feature/core-market` 建立或確認目前分支為 `feature/operations`。沿用現有 FastAPI、SQLAlchemy、Alembic、PostgreSQL、React Router、TypeScript 和 Tailwind，只追加本模組功能，不得重建專案。

後端在 `backend/app/modules/operations/` 使用既有 `models.py`，加上 Schema、Service，並替換 `router.py` 中 `/sponsors`、`/staff`、`/equipment`、`/analytics` 的 501 預留路由。Router 已掛入 `app/main.py`。前端新增 `frontend/src/features/operations/`，從 `frontend/src/main.tsx` 接回現有工作區。B、C 尚未接好時，先用獨立 PostgreSQL 中符合 FK 與狀態的資料驗證報表。

## 業務與資料表

| 既有 ORM／資料表 | 本次要完成 |
| --- | --- |
| `Sponsor`／`sponsor` | Organizer 建立、更新及啟停贊助商，管理名稱與聯絡資料。停用後保留歷史贊助紀錄。 |
| `EventSponsor`／`event_sponsor` | 依 `(market_id, sponsor_id)` 登錄贊助金額或贊助內容。金額不可為負，至少有正數金額或非空白內容。不得為已停用的贊助商新增關聯。 |
| `StaffAssignment`／`staff_assignment` | Organizer 依 `(market_id, user_id)` 指派、修改或撤回職務。指派當下對方需為啟用帳號且具 Staff 或 Organizer。可查安排歷史，工作人員只能看自己的指派。 |
| `Equipment`／`equipment` | Organizer 建檔、檢視、調整總量及啟停。維護名稱及非負總量，調低數量須核對現有保留。 |
| `EventEquipment`／`event_equipment` | 依 `(market_id, equipment_id)` 登記正整數用量。以活動起訖日當天皆包含的日期區間保留，Cancelled 的活動釋出需求。Organizer 可調整可編輯活動的分配，已結束或取消的配置供查詢。 |

Organizer 依市集查攤商申請與審核狀態、攤位數與分配率、贊助金額、成交訂單金額、商品銷量和排行。Vendor 查自己品牌的銷售情況，支援市集、商品或日期等適合的篩選。資料經 ORM 與 PostgreSQL 聚合取得，禁止以固定數字、假 API 或前端篩選其他攤商的資料冒充權限。保留歷史關聯，新增配置前檢查活動可編輯狀態，並在 API 文件列出 Finished、Cancelled 的處理。

## API 與權限

以下皆在 `/api/v1` 下，為本次要實作的 API。使用 `DB`、`OrganizerUser`、`CurrentUser`、`require_roles`、`require_owner`、`EntityId`、`ApiError`、`Page` 和 `paging`。管理路由重新驗證 Organizer。Staff 的個人指派及 Vendor 的銷售查詢使用登入者所屬資料。

| API | 操作者與用途 |
| --- | --- |
| `GET、POST /sponsors`、`PUT /sponsors/{sponsor_id}`、`PATCH /sponsors/{sponsor_id}/status` | Organizer 管理贊助商及狀態。 |
| `GET /sponsors/markets/{market_id}`、`PUT、DELETE /sponsors/markets/{market_id}/{sponsor_id}` | Organizer 依市集檢視、登錄及解除贊助關聯。 |
| `GET /staff/eligible`、`GET /staff/markets/{market_id}`、`PUT、DELETE /staff/markets/{market_id}/{user_id}` | Organizer 查合資格會員及操作市集指派。 |
| `GET /staff/me` | Staff 或 Organizer 查本人指派、職務、場地、日期及營業時段。 |
| `GET、POST /equipment`、`PUT /equipment/{equipment_id}`、`PATCH /equipment/{equipment_id}/status` | Organizer 管理器材主檔與總量，輸入減量時在交易中重核。 |
| `GET /equipment/markets/{market_id}`、`PUT、DELETE /equipment/markets/{market_id}/{equipment_id}` | Organizer 管理市集器材分配。可用量不足或日期重疊超額時回可解讀的 409。 |
| `GET /analytics/markets/{market_id}/overview` | Organizer 查指定市集營運統計，依需要提供日期區間。 |
| `GET /analytics/vendors/me/sales` | Vendor 查自己品牌的銷售統計。支援按市集、商品和臺北日期篩選，可分頁檢視明細。 |

## 前端頁面與共用元件

- `/organizer/operations` 換上營運工作區，包含贊助商、活動贊助、人員、器材及營運報表入口。表單有角色與活動範圍，器材顯示容量衝突，報表標示指標口徑及空資料狀態。
- `/staff` 和 `/staff/assignments` 接上個人工作台及本人指派清單。日期以臺北時間顯示，分辨取消活動。與 B、C 協調增加 `/vendor/analytics` 的 Vendor 銷售入口，保留他們的工作區路由。
- 沿用 `RequireRole`、`WorkspaceLayout`、`api`、`useResource`、`useAction`、`PageHeading`、`Field`、`Table`、`Pager`、`FilterPanel`、`ConfirmDialog` 與既有錯誤提示。以共用版面呈現載入、空白、成功、未授權與衝突，不因報表引入另一套 UI framework。

## 交易、統計與資料產生

1. 變更活動配置時先鎖市集，再按 `equipment_id` 鎖器材列。鎖定後重讀配置，逐日比較重疊區間的總使用量與 `total_qty`。同一器材的不同活動若各占不同日，不可把它們的量同日累加。暫定與進行中的配置均保留整場日期，Cancelled 釋出容量。單獨改器材總量先鎖該器材，重讀活動配置並檢查容量；不要在持有器材鎖後反向取得市集鎖。
2. 實作 `MarketIntegrations.validate_equipment_dates(db, market, new_start, new_end)`。A 已持市集與場地鎖，傳入的市集仍是舊日期。使用同一 Session 逐一按器材代號取鎖，排除本市集原本日期的配置，再把目標日期計入。容量不足拋 `ApiError`，資料由 A 一次回滾。先以 `create_app(MarketIntegrations(...))` 驗證，與 C 協調只在整合分支組裝兩個正式回呼。
3. 銷售只統計 Completed，財務以 `order_item.unit_price × qty` 的成交價聚合，日期依 `completed_time` 轉 Asia/Taipei。先分別聚合銷售、贊助、申請與攤位資料，再組合回應，避免多表 JOIN 放大筆數和金額。說明攤位分配率的分子分母與歷史口徑，訂單數和成交攤商數按各自代號去重。
4. 整理公開市集基本資料及來源，記錄採用欄位、來源、授權和轉換方式。另提供可重現的資料產生指令與使用文件，在明確指定的隔離 PostgreSQL 測試資料庫產生至少 10,000 筆 `order_item`。固定亂數種子，確保 FK、金額、庫存及各狀態時間一致，可用同一參數重跑或使用獨立資料集。沿用既有模型和 migration，保持共用 Demo seed 可用，清楚標示合成交易資料。

## 測試與驗收

- 用實際 PostgreSQL 驗證贊助金額／內容、Staff 指派資格、不同帳號的指派和銷售範圍、器材可用量與取消釋出。用可手算的多活動資料查數字，包括多筆贊助與明細同時存在、排除 Pending/Cancelled 訂單、臺北午夜前後、以及零資料情境。
- 兩條獨立連線爭用最後可配的器材量時只能有一筆成功。測試活動同日邊界重疊、不同日各有分配、減少總量、取消釋出容量，以及 A 改期和配置新增或減量並行。用 SQL 核對衝突交易已回滾且每日總量合法。
- 用 Playwright 以 Organizer 操作贊助、人員、器材和報表，以 Staff 及 Vendor 驗證可查範圍；測試 409 的 UI 回饋。更新 D 已實作路由原本的 501 斷言，保留 A 與尚未整合入口的覆蓋。
- 從 Compose 啟動分支，通過 PostgreSQL pytest、前端 build 及相關 Playwright。對 10,000 筆以上資料集檢查報表正確性和查詢表現。若需增量遷移，驗證從 `0002` 與空資料庫升到 head。交付跨模組整合測試與 Demo 步驟。合併後實測 A 開場、B 報名與分配、C 上架下單取貨、D 資源配置及報表，另以兩個瀏覽器工作階段展示同一攤位、最後一件商品的競爭結果。提交程式與測試，回報資料產生指令、測試結果及仍須與全組核對的部署事項。
