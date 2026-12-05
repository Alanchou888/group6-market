# B｜攤商、商品、申請與攤位

請在目前的「集日」Repository 直接完成 B 模組並實際跑通。先讀根目錄的 `AGENTS.md`、`docs/module-handoff.md`、`docs/database-schema.md` 與 `docs/api-contract.md`。從交付的 `feature/core-market` 建立或確認目前分支為 `feature/vendor-booth`。沿用現有 FastAPI、SQLAlchemy、Alembic、PostgreSQL、React Router、TypeScript 和 Tailwind，只追加本模組功能，不得重建專案。

後端在 `backend/app/modules/vendor_booth/` 使用既有 `models.py`，在同目錄加上 Schema、Service，並替換 `router.py` 的 501 預留路由。此 Router 已掛入 `app/main.py`。前端新增 `frontend/src/features/vendor-booth/`，接入既有 `frontend/src/main.tsx` 和工作區導覽。

## 業務與資料表

| 既有 ORM／資料表 | 本次要完成 |
| --- | --- |
| `VendorProfile`／`vendor_profile` | Vendor 用自己的帳號建立或修改品牌、介紹、聯絡電話。每個 `user_id` 只對應一個品牌。沿用 A 的 Organizer 授予 Vendor 角色流程。品牌建檔使用登入者代號。 |
| `ProductCategory`／`product_category` | 公開讀取分類，維護非空白且唯一的分類名稱。共享分類由 Organizer 維護，Vendor 建立與編輯商品時選取分類。 |
| `Product`／`product` | Vendor 建立、修改與停用自己品牌的商品。儲存基本售價、分類與介紹。公開列表顯示啟用商品，保留歷史商品供 C、D 查詢。 |
| `Booth`／`booth` | Organizer 按市集建立、調整與開關實體攤位，管理編號、區域、租金。`(market_id,booth_no)` 唯一。存在 Active 分配時先走取消流程。 |
| `BoothApplication`／`booth_application` | Vendor 在開放時間內申請、看自己的結果、修改待審或候補的說明及撤回。Organizer 可審核、通過、候補、拒絕及處理通過後的退出。同品牌同場市集只保留一筆申請。 |
| `BoothAssignment`／`booth_assignment` | Organizer 將同場的 Approved 申請分配給 Open 攤位。申請和攤位各只能有一筆 Active 分配。取消後保留紀錄，重新分配建立新列。 |

申請送出時用資料庫時間檢查為 Applying，且 `application_start <= now < application_end`。只允許 Pending 或 Waitlisted 的申請人修改說明、撤回；Approved 後的退出由 Organizer 處理，涉及既有分配時先依取消交易處理。審核及分配都要驗證 A 的市集狀態。已有分配或交易的資料以取消、停用保留歷史，識別碼和原本指向的市集、攤商、攤位須可追溯。金額以 Decimal 計算，商品基本售價供 C 上架時參考，當場售價由 C 的庫存管理。

## API 與權限

以下皆在 `/api/v1` 下，為本次要實作的 API。列表沿用 `Page`、`paging` 的分頁格式，篩選依資源支援 `q`、`market_id`、`category_id`、`status`。從共用認證取得角色，從 ORM 追溯 owner id，拒絕用網址或 payload 指定別人的資源放行。統一用 `ApiError`。

| API | 操作者與用途 |
| --- | --- |
| `GET /vendors`、`GET /vendors/{vendor_id}` | 訪客可讀啟用的品牌資料。 |
| `POST /vendors`、`GET /vendors/me`、`PUT /vendors/me` | Vendor 建立、查看及修改自己的品牌。靜態的 `/me` 先於動態 id 路徑登記。 |
| `GET /products`、`GET /products/{product_id}` | 查啟用商品與分類，支援品牌與分類篩選。Vendor 管理自己的產品時可看歷史狀態。 |
| `GET、POST /products/categories`、`PUT /products/categories/{category_id}` | 讀取分類公開，建立與編輯由 Organizer。分類路徑先於商品 id 路徑登記。 |
| `POST /products`、`PUT /products/{product_id}`、`PATCH /products/{product_id}/status` | Vendor 管理自己品牌的商品。 |
| `GET、POST /booths`、`PUT /booths/{booth_id}`、`PATCH /booths/{booth_id}/status` | Organizer 按市集查詢、建立、編輯及關閉攤位。 |
| `GET、POST /applications`、`PATCH /applications/{application_id}`、`POST /applications/{application_id}/withdraw` | Vendor 查詢、建立、修訂與撤回自己的申請。Organizer 可按場查詢供審核。 |
| `PATCH /applications/{application_id}/review` | Organizer 審核與處理退出，依原狀態驗證轉換。 |
| `GET、POST /assignments`、`POST /assignments/{assignment_id}/cancel` | Organizer 查詢、分配與取消。Vendor 的讀取限自己的分配。 |

## 前端頁面與共用元件

- `/vendor` 換上攤商工作區。新增品牌資料、商品清單與表單、申請市集、申請狀態、分配結果等可操作頁面，工作區導航入口一致。
- `/organizer/vendors` 換上主辦攤商與攤位入口。依市集分頁查攤位與申請，提供審核、分配、取消、重分配及關閉攤位。將 B 的公開品牌或商品資訊接到現有公開市集頁的適當入口，共用頁與 C 協調介面。
- 沿用 `RequireRole`、`WorkspaceLayout`、`api`、`useResource`、`useAction`、`PageHeading`、`Field`、`Table`、`Pager`、`FilterPanel`、`ConfirmDialog` 與 Toast。既有 `StatusBadge` 接受 A 的市集或啟停狀態，B 的審核和分配狀態用同款樣式與清楚文字。前端掛接真正的 API 並呈現未授權、驗證失敗與衝突訊息。

## 交易與跨模組

1. 先查出候選市集，再鎖市集、申請、攤位與必要的分配。持鎖後重新確認同一活動、Approved、Open 與無 Active 分配。多筆同類資源依 id 取鎖。用資料庫的兩個 Active 部分唯一索引作為最後防線，索引違反回 409，整筆交易回滾。
2. 取消分配、處理退出及關閉攤位須共用前置檢查。取消分配以明確的可注入依賴呼叫 C 的 `cancel_pending_assignment_orders(db, assignment_id)`。外層維持市集與分配鎖，C 用同一 Session 更新訂單和庫存。若有 Pending 且 C 尚未掛接，回 409，保留原狀態。分配與訂單的改動一起提交或回滾。
3. 讓 C 從既有分配、申請、品牌、商品 FK 判斷所有權、場地與是否可販售。庫存由 C 管理。可先用合規的 PostgreSQL 測試資料和測試回呼驗證 B。整合 C 後從正常 API 重測取消與回補。

## 測試與驗收

- 用實際 PostgreSQL 驗證品牌一帳號一筆、同場申請唯一、同場攤位編號唯一及兩個部分唯一索引。涵蓋申請前、截止後、待審或候補修訂、通過後退出限制與跨帳號拒絕。
- 用兩條獨立連線同時分配同一攤位，以及同一申請競爭不同攤位。各情境只能有一筆 Active 成功，失敗回 409，並用 SQL 查到最後結果。測試取消成功後重分配、已有 Active 時不能關閉、Pending 尚未接 C 的阻擋與回滾。
- 用 Playwright 以 Vendor 提出申請及管理產品，再以 Organizer 建攤、審核、分配、取消與重新分配。另從不同 Vendor 驗證資料所有權。更新接手路由原本的 501 測試斷言，繼續驗證 A 的角色與未整合入口。
- 從 Compose 啟動分支，執行 PostgreSQL pytest、`npm --prefix frontend run build` 與相關 Playwright。確認相同入口的操作實際落到資料庫。若需增量遷移，驗證從 `0002` 和空資料庫升到 head。提交模組程式與測試，回報啟動方式、測試結果及尚待 C 正式接上的交易。
