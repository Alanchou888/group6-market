```{=html}
<!--
Codex 整合說明（此區不屬於報告正文，排版時請移除）
1. 本文為完整正文，不是提綱。請以本文取代舊 final_report.tex 的正文敘述，不要沿用舊 PDF 的過期數字。
2. 請先將 report_handoff.zip 解壓縮至專案根目錄，本文圖片路徑均以 report/handoff/ 為相對路徑。
3. 圖片來源：
   - ERD：report/handoff/figures/existing-design-page-03.png 至 existing-design-page-05.png
   - Relational Schema：report/handoff/figures/existing-design-page-06.png、existing-design-page-07.png
   - 系統架構：report/handoff/figures/existing-architecture.png
   - 首頁實際截圖：report/handoff/figures/homepage-current.png
   - 效能圖：report/handoff/figures/performance-v2.png
4. 分析數據以 report/handoff/results/analysis/ 的 CSV、JSON 為準；效能以 report/handoff/results/benchmark/ 為準；Schema 以 02_schema_and_constraints.md、ORM live comparison 及實際資料庫回讀為準。
5. 全文以排版後 18 頁左右為目標，硬性上限 20 面 A4。不得刪除課程要求的系統分析、ERD、Relational Schema、Data Dictionary、正規化、NoSQL、至少十項 SQL/NoSQL 功能、資料來源與筆數、效能與索引、交易及併行控制、分工及心得。
6. 若版面超過 20 頁，優先縮小程式碼字級、縮短重複敘述及壓縮表格留白。不要刪除 ERD／Schema、資料字典、Q01–Q08、效能實測或交易控制證據。
7. 組員心得、未核實的 Git 作者與姓名對應、工時／比例、YouTube 連結保留【待補】。不得依 commit 數推估工時或捏造心得。
8. 交接包 package_context.json 記載 source_revision=eae7f072f9455fd12872ce369d1a9f5278164c87；使用者訊息另稱技術定稿 commit 為 98c166d。請在整合前核對目前 repository branch/head，不要在報告內自行宣稱未核實的 commit。
9. 正文中的「歷史資料」專指 history-v2。Demo 與 benchmark 資料不得併入 Q01–Q08。
-->
```
# 資料庫管理（115-1）期末完整報告

# 集日｜市集營運與攤商管理系統

**第 6 組**

  學號        姓名
  ----------- --------
  b13701136   周世倫
  b13705051   周孟承
  b13705054   陳允直
  b13705057   黃妍僖

GitHub 專案：https://github.com/Alanchou888/group6-market

展示影片 YouTube 連結：【待補：由組員錄製並上傳後填入】

資料與效能實驗日期：2026 年 12 月 11 日

------------------------------------------------------------------------

## 1 系統分析

### 1.1 系統背景與目標

一場市集從接受攤商報名到正式營業，會經過場地與日期設定、攤商申請、審核及攤位分配、商品上架、庫存管理與現場交易等流程。主辦單位也需要安排工作人員、器材及贊助，並依照實際營運結果評估不同場次的表現。如果這些工作分別透過表單與試算表管理，容易出現攤商資料重複、攤位分配衝突、庫存不同步，以及歷史交易難以追蹤等問題。

本組開發「集日」，提供市集主辦單位、攤商、一般民眾及工作人員共用。主辦人員可以建立市集、審核申請及安排資源；攤商可以維護品牌、商品與各場庫存；一般民眾可以搜尋市集、瀏覽商品並建立現場取貨訂單；工作人員則可以查看本人被安排的職務。系統另保存搜尋、瀏覽與成功交易等行為資料，供資料分析者直接查詢資料庫，協助主辦單位了解營運狀況。

本系統以 PostgreSQL 保存需要交易一致性的業務資料，以 MongoDB
保存結構較彈性、以新增為主的使用者行為事件。前端與後端透過 REST API
溝通，所有交易與權限驗證均由後端及資料庫負責。

### 1.2 使用者角色與功能

所有角色使用同一個網站。一個帳號可以具有多種角色，登入後依權限切換工作區。公開註冊的帳號預設具有
Customer
角色，其他角色由主辦端管理。後端每次收到受保護的請求時，仍會重新檢查角色與資料擁有權。

  ----------------------------------------------------------------------------------------------------------------------------------------------------
  角色                  主要功能
  --------------------- ------------------------------------------------------------------------------------------------------------------------------
  一般民眾／Customer    搜尋市集與商品、查看活動日期與攤位資訊、建立單一攤位的現場取貨訂單、查詢及取消自己的待處理訂單。

  攤商／Vendor          維護自己的品牌與商品、申請參加市集、查看審核結果及攤位分配、設定各場售價與庫存、補貨或停止接單、確認付款取貨及查詢銷售結果。

  主辦人員／Organizer   維護場地、市集、營業時段與攤位、審核申請及分配攤位、安排工作人員、配置器材、管理贊助並查詢營運報表。

  工作人員／Staff       查看本人被安排的市集與工作職務。

  資料分析者            直接讀取 PostgreSQL 與 MongoDB，執行營運分析及效能實驗，不需登入一般使用者介面。
  ----------------------------------------------------------------------------------------------------------------------------------------------------

### 1.3 業務規則與主要流程

系統的核心流程如下：

1.  主辦人員建立場地與市集，設定活動日期、申請期間及營業時段。市集狀態依序可能為
    Planning、Applying、Ready、Ongoing、Finished 或 Cancelled。
2.  攤商在申請期間內提出申請。主辦人員審核後，將通過的申請分配至同一場市集中的開放攤位。取消分配時保留原紀錄，後續重新分配會新增一筆紀錄。
3.  攤商只能在自己的有效分配上架商品。商品主檔保存品牌、分類與基本售價，各場實際售價及庫存則獨立記錄。
4.  消費者一次只能向單一攤位建立訂單。系統會重新驗證市集狀態、營業時段、商品狀態、售價及庫存，成功後保留十分鐘供現場付款取貨。
5.  攤商確認取貨後，訂單轉為 Completed。消費者取消或訂單逾時時，訂單轉為
    Cancelled，系統在同一筆 PostgreSQL 交易中回補庫存。
6.  主辦人員管理贊助、人力及器材。器材配置會檢查日期重疊的市集是否超過可調度總量。
7.  分析者使用 PostgreSQL 與 MongoDB
    的歷史資料，產生場次績效、商品排行、攤位使用、顧客
    RFM、搜尋需求與行為時間等分析。

### 1.4 系統模組

  -----------------------------------------------------------------------------------
  模組                       實作範圍
  -------------------------- --------------------------------------------------------
  A：帳號與市集              會員註冊登入、多角色、場地、市集、營業時段及活動狀態。

  B：攤商與攤位              品牌、商品、分類、攤商申請、審核、攤位分配與撤銷。

  C：庫存與訂單              各場庫存、補貨、預訂、取貨完成、取消、逾時及庫存回補。

  D：營運資源                贊助商、工作人員、器材容量及營運報表。

  E：行為資料與分析          MongoDB 行為觀測、Q01--Q08 分析、索引與查詢效能實驗。
  -----------------------------------------------------------------------------------

------------------------------------------------------------------------

## 2 系統設計

### 2.1 ER Diagram

本系統依業務範圍將 ER Diagram
分為三張圖。矩形代表實體、菱形代表關係、橢圓代表屬性，主鍵屬性加底線。雙橢圓表示多值屬性，虛線橢圓表示可由其他資料推導的屬性。分圖中同名實體代表同一個實體。

![圖 1：會員、品牌、場地、市集與營業時段 ER
Diagram](report/handoff/figures/existing-design-page-03.png)

**圖 1：會員與活動。**
一個帳號最多建立一個攤商品牌，帳號可具有多個角色，因此將多值角色拆為
USER_ROLE。每場市集使用一個場地，並可設定多個營業時段。場地與市集的關係為一對多。

![圖 2：攤商申請、攤位分配與商品 ER
Diagram](report/handoff/figures/existing-design-page-04.png)

**圖 2：攤位與商品。**
攤商先建立申請，主辦人員核准後才會建立攤位分配。申請與分配分開保存，取消後重新分配會產生新的
BOOTH_ASSIGNMENT 紀錄。商品主檔由攤商維護，分類與品牌分別以外鍵連接。

![圖 3：訂單、庫存與營運資源 ER
Diagram](report/handoff/figures/existing-design-page-05.png)

**圖 3：交易與營運。** INVENTORY
連接攤位分配與商品，保存各場售價及庫存；ORDER_ITEM
保存成交單價快照與數量。SPONSOR、STAFF_ASSIGNMENT 及 EVENT_EQUIPMENT
分別記錄贊助、人員與器材配置。CUSTOMER_ORDER
包含完成及取消時間，方便追蹤訂單狀態轉換。

### 2.2 Relational Database Schema Diagram

ER 模型轉換後共有 19
張業務資料表。每張表的主鍵以底線標示，外鍵箭頭指向被參照的主鍵。資料庫實際使用
snake_case 欄位名稱，圖中沿用提案的表名與欄位呈現方式。

![圖
4：帳號、市集及攤位申請的關聯綱要圖](report/handoff/figures/existing-design-page-06.png)

**圖 4：帳號、市集及攤位申請。** APP_USER 與 USER_ROLE
分開保存帳號及多角色；VENDOR_PROFILE 以 user_id
連接帳號；BOOTH_APPLICATION 保存申請；BOOTH_ASSIGNMENT
保存申請與實體攤位之間的分配歷史。

![圖
5：商品交易與營運資源的關聯綱要圖](report/handoff/figures/existing-design-page-07.png)

**圖 5：商品交易與營運資源。** INVENTORY 使用 (assignment_id,
product_id) 作為複合主鍵；ORDER_ITEM 使用 (order_id, product_id)
作為複合主鍵。CUSTOMER_ORDER 的 request_token
用來辨識重送的下單請求。另外，auth_session 與 alembic_version
為技術用途資料表，不計入 19 張業務資料表。

### 2.3 Data Dictionary

以下列出 19
張業務資料表的欄位、型別及主要鍵值。除標示「可空」的欄位外，其餘欄位皆為
NOT NULL。`PK` 表示主鍵，`FK` 表示外鍵，`UQ`
表示唯一限制；複合鍵須以完整欄位組合判斷。

  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  資料表              欄位、型別與主要限制
  ------------------- ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  APP_USER 使用者     `user_id bigint PK`、`user_name varchar(50)`、`email varchar(100) UQ(lower(email))`、`password_hash varchar(255)`、`status varchar(15)`。

  USER_ROLE           `user_id bigint PK/FK`、`role varchar(20) PK`。複合主鍵為 `(user_id, role)`。
  使用者角色          

  VENDOR_PROFILE      `vendor_id bigint PK`、`user_id bigint FK/UQ`、`brand_name varchar(50)`、`description varchar(500) 可空`、`phone varchar(20)`、`status varchar(15)`。
  攤商品牌            

  VENUE 活動場地      `venue_id bigint PK`、`venue_name varchar(100)`、`postal_code varchar(6) 可空`、`address varchar(200)`、`status varchar(15)`。

  MARKET_EVENT        `market_id bigint PK`、`venue_id bigint FK`、`market_name varchar(100)`、`description varchar(1000) 可空`、`start_date date`、`end_date date`、`application_start timestamptz`、`application_end timestamptz`、`status varchar(20)`。
  市集活動            

  EVENT_SESSION       `session_id bigint PK`、`market_id bigint FK`、`session_date date`、`start_time time`、`end_time time`。另有 `(market_id, session_date, start_time) UQ`。
  市集營業時段        

  BOOTH 市集實體攤位  `booth_id bigint PK`、`market_id bigint FK`、`booth_no varchar(20)`、`area varchar(50) 可空`、`rental_fee numeric(10,2)`、`status varchar(15)`。另有 `(market_id, booth_no) UQ`。

  BOOTH_APPLICATION   `application_id bigint PK`、`vendor_id bigint FK`、`market_id bigint FK`、`apply_time timestamptz`、`application_note varchar(500) 可空`、`status varchar(20)`。另有 `(vendor_id, market_id) UQ`。
  攤商申請            

  BOOTH_ASSIGNMENT    `assignment_id bigint PK`、`application_id bigint FK`、`booth_id bigint FK`、`assigned_time timestamptz`、`status varchar(15)`。Active 狀態下的 application_id 與 booth_id 各自唯一。
  攤位分配            

  PRODUCT_CATEGORY    `category_id bigint PK`、`category_name varchar(50) UQ`。
  商品分類            

  PRODUCT 商品主檔    `product_id bigint PK`、`vendor_id bigint FK`、`category_id bigint FK`、`product_name varchar(100)`、`description varchar(500) 可空`、`base_price numeric(10,2)`、`status varchar(15)`。

  INVENTORY 各場庫存  `assignment_id bigint PK/FK`、`product_id bigint PK/FK`、`stocked_qty integer`、`remaining_qty integer`、`selling_price numeric(10,2)`、`status varchar(15)`。複合主鍵為 `(assignment_id, product_id)`。

  CUSTOMER_ORDER      `order_id bigint PK`、`user_id bigint FK`、`assignment_id bigint FK`、`order_time timestamptz`、`completed_time timestamptz 可空`、`cancelled_time timestamptz 可空`、`status varchar(15)`、`total_amount numeric(12,2)`、`request_token uuid`。另有
  單一攤位訂單        `(user_id, request_token) UQ`。

  ORDER_ITEM 訂單明細 `order_id bigint PK/FK`、`product_id bigint PK/FK`、`unit_price numeric(10,2)`、`qty integer`。複合主鍵為 `(order_id, product_id)`。

  SPONSOR 贊助商      `sponsor_id bigint PK`、`sponsor_name varchar(100)`、`contact_name varchar(50) 可空`、`phone varchar(20) 可空`、`email varchar(100) 可空`、`status varchar(15)`。

  EVENT_SPONSOR       `market_id bigint PK/FK`、`sponsor_id bigint PK/FK`、`sponsor_amount numeric(12,2)`、`sponsor_content varchar(500) 可空`。複合主鍵為 `(market_id, sponsor_id)`。
  市集贊助            

  STAFF_ASSIGNMENT    `market_id bigint PK/FK`、`user_id bigint PK/FK`、`duty varchar(100)`。複合主鍵為 `(market_id, user_id)`。
  市集工作人員        

  EQUIPMENT 共用器材  `equipment_id bigint PK`、`equipment_name varchar(100)`、`total_qty integer`、`status varchar(15)`。

  EVENT_EQUIPMENT     `market_id bigint PK/FK`、`equipment_id bigint PK/FK`、`qty integer`。複合主鍵為 `(market_id, equipment_id)`。
  器材配置            
  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

資料庫另有 `auth_session` 與 `alembic_version` 兩張技術表。前者保存登入
token 摘要、帳號代號與到期時間；後者保存目前 Alembic migration
revision。兩者均不屬於業務資料模型。

### 2.4 正規化分析

**第一正規化（1NF）。**
各欄位保存原子值。帳號可有多個角色，因此將原本的多值 Role 拆成
USER_ROLE；市集可有多個營業時段，因此將時段拆成
EVENT_SESSION。各關係均不在單一欄位中保存多筆同類資料。

**第二正規化（2NF）。**
對複合主鍵資料表，非鍵欄位需完整依賴整個候選鍵。例如 INVENTORY 的
`(assignment_id, product_id)`
決定當場備貨量、剩餘量、售價與上架狀態，單一 product_id
無法決定該商品在不同市集的售價。ORDER_ITEM 的 `(order_id, product_id)`
決定成交單價快照及購買數量。EVENT_SPONSOR、STAFF_ASSIGNMENT 與
EVENT_EQUIPMENT 的屬性亦依賴各自的完整複合鍵。

**第三正規化（3NF）與 BCNF。**
各實體表的非鍵屬性依賴其候選鍵，品牌名稱、場地名稱及商品分類等資料保留在各自的實體表，交易與配置表透過外鍵參照，避免在交易明細重複保存可由其他表取得的描述資料。以目前明定的業務規則檢視，非平凡功能相依的決定項皆為超級鍵，多數關係符合
BCNF。

主要候選鍵如下：

  -----------------------------------------------------------------------------------
  關係                        候選鍵
  --------------------------- -------------------------------------------------------
  VENDOR_PROFILE              `vendor_id`、`user_id`

  EVENT_SESSION               `session_id`、`(market_id, session_date, start_time)`

  BOOTH                       `booth_id`、`(market_id, booth_no)`

  BOOTH_APPLICATION           `application_id`、`(vendor_id, market_id)`

  PRODUCT_CATEGORY            `category_id`、`category_name`

  CUSTOMER_ORDER              `order_id`、`(user_id, request_token)`
  -----------------------------------------------------------------------------------

APP_USER 的 email 以 `lower(email)`
表達不分大小寫的唯一性。BOOTH_ASSIGNMENT 的 application_id 與 booth_id
僅在 Active
子集合內唯一，取消後允許新增歷史分配，因此這兩項條件唯一限制不視為整張表的全域候選鍵。

**第四正規化（4NF）。**
使用者角色與訂單是彼此獨立的多值集合。若將角色與訂單合併在同一關係，可能產生
`user_id ↠ role` 與 `user_id ↠ order_id`
的獨立多值相依，形成不必要的笛卡兒積，因此拆成 USER_ROLE 與
CUSTOMER_ORDER。同樣地，同場市集的贊助商、人員及器材配置也各自獨立保存。依目前已明定的業務規則，現有關係未發現決定項非超級鍵的非平凡 MVD，故在此相依假設下符合 4NF。

**刻意保存的衍生資料。** `customer_order.total_amount`
可由訂單明細加總，`inventory.remaining_qty`
可由備貨與交易狀態推導。系統保留這兩個值以支援即時下單及列表查詢，並由同一筆交易與資料品質檢查維持一致。`order_item.unit_price`
則是成交當下的價格快照，商品日後調整基本售價時，歷史交易金額仍維持原值。

### 2.5 完整性限制與 Schema 修正

資料庫將重要業務規則落實於 CHECK、UNIQUE、外鍵、索引及
trigger，降低只依賴前端檢查所造成的資料錯誤。

1.  **狀態與數值限制。** 各表的 status 以 CHECK
    限制可用值；金額欄位限制為非負且排除 NaN；庫存限制
    `0 <= remaining_qty <= stocked_qty`；訂單明細及器材配置數量須大於零。
2.  **外鍵刪除策略。** 所有外鍵採 `ON DELETE RESTRICT` 與
    `ON UPDATE RESTRICT`。會員、商品、申請、分配及訂單等歷史資料透過停用或狀態轉換保留，避免刪除上游資料時連帶破壞交易紀錄。
3.  **Active 分配唯一性。** `booth_assignment` 建立兩個 partial unique
    indexes，分別限制 Active 狀態下的 application_id 與 booth_id
    唯一。取消後可保留舊分配並重新指派。
4.  **日期與時段排斥。** `market_event` 以 GiST exclusion constraint
    限制同一場地的非取消活動日期不可重疊；`event_session` 以 GiST
    exclusion constraint 限制同一市集內的營業時段不可重疊。
5.  **跨欄位及跨表規則。** `check_event_session_schedule` 與
    `check_market_session_schedule` 兩個 trigger
    檢查營業時段是否落在市集日期內，以及申請截止時間是否早於首個營業時段。攤商擁有權、訂單金額、庫存與器材容量則由持鎖
    service 在交易內重新驗證。

助教先前針對原提案表 13 提醒，CUSTOMER_ORDER
應保存訂單完成與取消時間。最終 Schema 因此新增 `completed_time` 與
`cancelled_time`，兩者型別均為 `timestamp with time zone`，允許 NULL
且沒有預設值。搭配以下 CHECK，Pending 訂單兩欄皆為 NULL，Completed
訂單必須有 completed_time，Cancelled 訂單必須有
cancelled_time；時間也不得早於 order_time。

``` sql
CHECK (
  (status = 'Completed') = (completed_time IS NOT NULL)
  AND
  (status = 'Cancelled') = (cancelled_time IS NOT NULL)
);

CHECK (
  (completed_time IS NULL OR completed_time >= order_time)
  AND
  (cancelled_time IS NULL OR cancelled_time >= order_time)
);
```

實際完成取貨時，service 會在同一筆交易更新 Completed 與
completed_time；取消或逾時則更新 Cancelled、cancelled_time
並回補庫存。相關欄位已同步反映於 ERD、Relational Schema、ORM model 與
Alembic migration。資料庫回讀及 19
項參數化測試均核對欄位、型別、NULL、鍵與限制。

### 2.6 前端設計與前後端整合

前端使用 React、TypeScript、Vite 與 Tailwind
CSS，採單一網站搭配不同角色工作區。公開首頁提供市集搜尋及攤商品牌入口；登入後依帳號角色顯示會員、攤商、工作人員或主辦端功能。前端負責呈現資料及收集操作，所有資料存取均透過
HTTP API，不直接連接資料庫。

![圖 6：集日首頁實際畫面](report/handoff/figures/homepage-current.png)

**圖 6：集日首頁。**
使用者可由首頁進入市集搜尋與攤商品牌頁面，並查看近期市集資訊。

![圖
7：前後端與雙資料庫系統架構](report/handoff/figures/existing-architecture.png)

**圖 7：系統架構。** 瀏覽器以 HTTP REST JSON 呼叫 nginx 與
FastAPI。後端依模組 A、B、C、D、E 分流，透過 SQLAlchemy connection pool
存取 PostgreSQL 17，並使用共用 PyMongo client 存取 MongoDB 8.0.17。Order
Expirer 負責十分鐘逾時取消；分析者則直接讀取資料庫執行分析及 benchmark。

後端 API 前綴為 `/api/v1`，OpenAPI 文件位於
`/api/openapi.json`。各模組將 router、schema、service 與 model
分開，共用資料庫連線、錯誤處理及分頁元件。前端透過共用
API、query、resource 與 action hooks 管理資料請求。

登入採 Argon2 密碼雜湊。伺服器產生隨機 session token，資料庫只保存
HMAC-SHA256 摘要與到期時間；瀏覽器以 HttpOnly、SameSite=Lax cookie
保存登入狀態，寫入請求另檢查 Origin。若部署於 HTTPS，可啟用 Secure
cookie。每個受保護 API
都會重新驗證帳號狀態、角色及資源擁有權，避免僅依賴前端隱藏功能控制權限。

### 2.7 NoSQL 資料庫設計

本系統使用 MongoDB 保存使用者行為事件，資料庫為
`history_v2_behavior`，collection 為
`user_actions`。行為資料以新增為主，各事件需要的欄位會隨 action
改變，適合以文件形式保存。若全部放入
PostgreSQL，需為不同事件增加大量稀疏欄位或拆出多張行為表，後續擴充成本較高。

歷史資料共有 350,000 筆文件，包含七種 action：

  action               筆數
  ---------------- -------------
  place_order         100,000
  complete_order      89,767
  view_product        73,912
  search_product      37,096
  view_market         24,581
  search_market       12,332
  view_vendor         12,312
  **合計**          **350,000**

文件共用 event_id、action、session_id、user_id 與
timestamp。搜尋與瀏覽事件依需要保存
market_id、product_id、vendor_id、category_id、keyword、result_count 及
filters。匿名使用者的 user_id 為 null。本批匿名公開行為共 39,892
筆。成功下單及完成取貨事件由後端寫入 order_id 與 assignment_id，並以
`synthetic: true`、`dataset: "history-v2"` 標記合成歷史資料。

以下為實際 MongoDB 文件的搜尋事件範例：

``` json
{
  "event_id": "5226d5fc-7f15-5707-a0ec-f8a33dd5ca52",
  "action": "search_product",
  "dataset": "history-v2",
  "filters": {},
  "keyword": "芭樂",
  "market_id": 7,
  "result_count": 6,
  "session_id": "1c7c1f70-df7a-5696-b053-e6c5133b238b",
  "synthetic": true,
  "timestamp": "2026-09-05 01:37:25+00:00",
  "user_id": 2532
}
```

collection 使用下列索引：

``` javascript
db.user_actions.createIndex({ event_id: 1 }, { unique: true });
db.user_actions.createIndex({ action: 1, timestamp: 1 });
db.user_actions.createIndex({ product_id: 1, timestamp: 1 });
```

公開行為由 `POST /api/v1/behavior/events` 寫入，API 會驗證
UUID、參照資源及允許欄位，並拒絕由前端偽造 place_order 或
complete_order。成功交易事件在 PostgreSQL commit 後寫入
MongoDB，使用固定 event_id 搭配 `$setOnInsert` 與 upsert 去重。MongoDB
寫入失敗時，主要業務交易仍可成功；目前沒有跨資料庫交易、outbox 或
durable retry，因此 MongoDB
離線期間可能遺失部分行為觀測。此設計讓行為分析維持輔助性質，不阻斷核心交易流程。

------------------------------------------------------------------------

## 3 系統實作

### 3.1 資料來源與建置方式

場地名稱與地址參考公開資料，僅使用可核實的場地事實。實際活動日期、品牌、商品、會員、工作人員、贊助、器材配置、價格、庫存、訂單及行為事件皆為課程合成資料，不代表這些場地確實舉辦過本報告所列活動。帳號
email 使用 example.test，電話採示例資料，未使用真實消費者個資。

場地參考來源如下：

  -----------------------------------------------------------------------------------------------------------------------------------
  場地               地址                     公開來源
  ------------------ ------------------------ ---------------------------------------------------------------------------------------
  花博公園長廊廣場   臺北市中山區玉門街 1 號  [農業部農民市集資料](https://m.moa.gov.tw/FarmerMarket/Detail/11)

  松山文創園區       臺北市信義區光復南路 133 [松山文創園區官方網站](https://www.songshanculturalpark.org/index.php)
                     號                       

  華山 1914          臺北市中正區八德路一段 1 [華山 1914 官方網站](https://media.huashan1914.com/w/huashan1914/Park)
  文化創意產業園區   號                       

  希望廣場           臺北市中正區北平東路 31  [希望廣場活動規範](https://www.ehope.org.tw/assets/exhibition_hint_2023.162a53e1.pdf)
                     號                       
  -----------------------------------------------------------------------------------------------------------------------------------

資料分為三種範圍，分析時明確區隔：

1.  **history-v2 歷史合成資料。** 共 104 場市集，期間為 2026 年 9 月 5
    日至 11 月 29 日，涵蓋 13 個週末及四個主要場地。營業時間為
    10:00--18:00。Q01--Q08 統一採臺北時間
    `[2026-09-01, 2026-12-01)`，RFM 參考日固定為 2026 年 12 月 1 日。
2.  **Demo 資料。**
    另有六場不同狀態的市集及一筆完成訂單，用於展示與功能測試。這些資料不納入
    history-v2 分析。
3.  **benchmark 資料。** 由歷史資料複製至獨立資料庫
    `handoff_benchmark`，量測期間不接受 API 寫入。實驗索引與 planner
    設定在交易結束後回復，不影響正式 Schema。

PostgreSQL 使用固定亂數種子 60061211，MongoDB 使用
60061212。資料生成時保留長尾分布，市場需求與攤位需求採偏態分布，並依週末、場地及商品類型調整權重。顧客共建立
5,000 個候選帳號，其中約 20% 為低頻購買者，其餘依 bounded lognormal
分布產生購買機會；同一顧客同日最多六筆訂單。實際下單顧客最多建立 61
筆訂單，最多完成 56 筆，避免少數帳號產生不合理的極端交易量。

PostgreSQL 共 19 張業務表、97
個業務欄位；主要資料量如下。`customer_order` 的 100,001 筆包含 100,000
筆 history-v2 訂單及一筆 Demo 訂單。

  資料表／Collection       筆數
  ---------------------- ---------
  app_user                 5,385
  user_role                5,688
  vendor_profile            301
  venue                      7
  market_event              110
  event_session             112
  booth                    2,669
  booth_application        2,149
  booth_assignment         2,149
  product_category           6
  product                  3,001
  inventory               21,481
  customer_order          100,001
  order_item              199,907
  sponsor                   25
  event_sponsor             310
  staff_assignment          625
  equipment                 12
  event_equipment          1,248
  MongoDB user_actions    350,000

`auth_session` 為技術表，統計時為 0 筆有效登入
session；`alembic_version` 為 1 筆。歷史資料中共有 89,767 筆 Completed
訂單及 10,233 筆 Cancelled 訂單，完成交易營收合計 NT\$39,689,130.00。

### 3.2 重要使用者功能及 SQL 指令

以下列出八項已實作的使用者與營運功能。SQL
使用綁定參數，登入角色與資料擁有權由 Router 驗證，狀態及資料內容則由
service 在資料庫交易中重新確認。

#### 3.2.1 搜尋市集

訪客可依日期及關鍵字搜尋非 Planning
狀態的市集，日期條件採區間交集，結果以分頁呈現。

``` sql
SELECT m.*, v.venue_name
FROM market_event m JOIN venue v USING (venue_id)
WHERE m.status <> 'Planning'
  AND m.end_date >= :date_from AND m.start_date <= :date_to
  AND (m.market_name ILIKE :keyword OR v.venue_name ILIKE :keyword)
ORDER BY m.start_date, m.market_id
LIMIT :page_size OFFSET :offset;
```

#### 3.2.2 攤商申請市集

系統先鎖定市集，再確認市集處於 Applying
且目前時間落在申請期間。攤商代號由登入帳號取得，不接受前端自行指定其他品牌。

``` sql
SELECT * FROM market_event
WHERE market_id = :market_id FOR UPDATE;

SELECT vendor_id FROM vendor_profile
WHERE user_id = :user_id AND status = 'Active';

INSERT INTO booth_application (vendor_id, market_id, application_note)
VALUES (:vendor_id, :market_id, :note)
RETURNING application_id;
```

#### 3.2.3 主辦人員核准及分配攤位

主辦人員依市集、申請及攤位順序取鎖，確認申請已核准、攤位仍開放且沒有其他
Active 分配後新增紀錄。Partial unique indexes 提供資料庫層級的最後防線。

``` sql
SELECT * FROM market_event WHERE market_id = :market_id FOR UPDATE;
SELECT * FROM booth_application
WHERE application_id = :application_id FOR UPDATE;
SELECT * FROM booth WHERE booth_id = :booth_id FOR UPDATE;

INSERT INTO booth_assignment (application_id, booth_id)
VALUES (:application_id, :booth_id)
RETURNING assignment_id;
```

#### 3.2.4 消費者下單及扣庫存

下單先檢查 `(user_id, request_token)`
是否已存在，再依市集、分配及商品代號排序鎖定庫存。市集與分配採 FOR
SHARE，庫存採 FOR
UPDATE。持鎖後重新驗證營業時段、商品狀態、售價及餘量，訂單、明細快照與扣庫存同一筆交易完成。

``` sql
SELECT * FROM customer_order
WHERE user_id = :user_id AND request_token = :token;

SELECT * FROM market_event
WHERE market_id = :market_id FOR SHARE;

SELECT * FROM booth_assignment
WHERE assignment_id = :assignment_id FOR SHARE;

SELECT * FROM inventory
WHERE assignment_id = :assignment_id
  AND product_id = ANY(:product_ids)
ORDER BY product_id FOR UPDATE;

INSERT INTO customer_order
  (user_id, assignment_id, request_token, order_time, total_amount)
VALUES (:user_id, :assignment_id, :token, :now, 0)
RETURNING order_id;

INSERT INTO order_item (order_id, product_id, unit_price, qty)
VALUES (:order_id, :product_id, :selling_price, :qty);

UPDATE inventory
SET remaining_qty = remaining_qty - :qty
WHERE assignment_id = :assignment_id
  AND product_id = :product_id;
```

完成明細寫入後，程式計算明細總額，以 `UPDATE customer_order SET total_amount=:calculated_total WHERE order_id=:order_id` 更新金額，最後才 commit。

#### 3.2.5 取消訂單及回補庫存

消費者或該攤位擁有者可以取消 Pending
訂單。系統先鎖定市集、分配、訂單與庫存，只對原本 Pending
的訂單執行取消及回補，重複請求不會重複加回庫存。

``` sql
UPDATE customer_order
SET status = 'Cancelled', cancelled_time = :now
WHERE order_id = :order_id AND status = 'Pending';

UPDATE inventory
SET remaining_qty = remaining_qty + :qty
WHERE assignment_id = :assignment_id
  AND product_id = :product_id;
```

兩項更新與明細查詢在同一筆交易內執行。若任一明細回補失敗，整筆交易
rollback。

#### 3.2.6 攤商確認付款取貨

攤商確認取貨時，系統鎖定訂單並使用資料庫當下時間判斷是否仍在十分鐘期限內。成功後同時寫入
Completed 與 completed_time；逾期則先取消並回補庫存，再回傳錯誤。

``` sql
SELECT * FROM customer_order
WHERE order_id = :order_id FOR UPDATE;

SELECT clock_timestamp();

UPDATE customer_order
SET status = 'Completed', completed_time = :now
WHERE order_id = :order_id AND status = 'Pending';
```

#### 3.2.7 主辦人員配置器材

配置器材時先鎖定市集，再依 equipment_id
鎖定器材。系統重新計算未取消且日期重疊的市集需求，避免同一批器材被重複配置。

``` sql
SELECT * FROM market_event
WHERE market_id = :market_id FOR UPDATE;

SELECT * FROM equipment
WHERE equipment_id = :equipment_id FOR UPDATE;

SELECT m.start_date, m.end_date, e.qty
FROM event_equipment e JOIN market_event m USING (market_id)
WHERE equipment_id = :equipment_id
  AND m.status <> 'Cancelled';
```

確認容量足夠後，執行下列指令新增或更新 EVENT_EQUIPMENT；若超出可調度總量則 rollback
並回傳 409。

```sql
INSERT INTO event_equipment(market_id,equipment_id,qty)
VALUES(:market_id,:equipment_id,:qty)
ON CONFLICT(market_id,equipment_id) DO UPDATE SET qty=excluded.qty;
```

#### 3.2.8 逾時取消與 MongoDB 成功事件

背景 Order Expirer 每分鐘檢查超過十分鐘的 Pending
訂單。查詢結果僅作候選清單，實際取消前仍需重新取鎖及核對資料庫時間。成功交易事件在
PostgreSQL commit 後寫入 MongoDB，並以固定 event_id 去重。

``` sql
SELECT order_id, assignment_id
FROM customer_order
WHERE status = 'Pending'
  AND order_time < clock_timestamp() - interval '10 minutes'
ORDER BY assignment_id, order_id;
```

``` javascript
db.user_actions.updateOne(
  { event_id: "place_order:123" },
  {
    $setOnInsert: {
      event_id: "place_order:123",
      action: "place_order",
      order_id: 123,
      timestamp: new Date()
    }
  },
  { upsert: true }
);
```

以上八項功能涵蓋一般使用者與業務經營者的主要操作，並包含 PostgreSQL
交易與 MongoDB 行為寫入。

### 3.3 資料分析功能及實測結果

Q01--Q08 全部由 `analysis/run_all.py` 實際執行，完整 SQL、MongoDB
pipeline、CSV 及 JSON 結果存放於
`report/handoff/results/analysis/`。所有分析只使用
history-v2，統一期間為臺北時間 `[2026-09-01, 2026-12-01)`，排除 Demo 與
benchmark 資料。

以下 Q01–Q05 共用同一組 CTE 及綁定參數；執行各題時，將本段接在各題查詢片段之前（若片段以逗號開始，表示繼續定義 CTE）。參數為 `analysis_start=2026-09-01T00:00:00+08:00`、`analysis_end=2026-12-01T00:00:00+08:00`、`history_only=true`、`reference_date=2026-12-01`。完整獨立 SQL 隨交接包保存。

```sql
WITH scope AS (
 SELECT * FROM market_event
 WHERE start_date >= CAST(:analysis_start AS date)
 AND end_date < CAST(:analysis_end AS date)
 AND (NOT :history_only OR description LIKE '%[history-v2]%')
), orders AS (
 SELECT o.*, b.market_id FROM customer_order o
 JOIN booth_assignment a USING(assignment_id)
 JOIN booth b USING(booth_id) JOIN scope m USING(market_id)
 WHERE o.order_time >= CAST(:analysis_start AS timestamptz)
 AND o.order_time < CAST(:analysis_end AS timestamptz)
)
```

#### Q01：各市集營運績效

此分析計算各場次完成訂單數、營收、購買人數與客單價，並比較同場地、同系列名稱、同星期及相同營業總時數的前一場次。只有符合比較條件且存在前期營收的場次才計算成長率。

``` sql
, sales AS (
 SELECT market_id,count(*) FILTER(WHERE status='Completed')
  completed_orders,coalesce(sum(total_amount) FILTER(WHERE status='Completed'),0)
  revenue,count(DISTINCT user_id) FILTER(WHERE status='Completed') buyers
 FROM orders
 GROUP BY market_id
), sessions AS (SELECT market_id,sum(extract(epoch
 FROM end_time-start_time)) duration_seconds
 FROM event_session
 GROUP BY market_id), compared AS (
 SELECT
  m.market_id,m.market_name,m.venue_id,m.start_date,m.status,s.duration_seconds,coalesce(x.completed_orders,0)
  completed_orders,coalesce(x.revenue,0) revenue,coalesce(x.buyers,0) buyers,
 lag(x.revenue) OVER(PARTITION BY m.venue_id,split_part(m.market_name,'｜',1),extract(isodow
 FROM m.start_date),s.duration_seconds
 ORDER BY m.start_date,m.market_id) previous_comparable_revenue
 FROM scope m
 JOIN sessions s USING(market_id)
 LEFT JOIN sales x USING(market_id)
 WHERE m.status='Finished')
SELECT *,round(revenue/nullif(completed_orders,0),2)
  basket,round(100.0*(revenue/NULLIF(previous_comparable_revenue,0)-1),2) venue_growth_pct
 FROM compared
 ORDER BY revenue DESC,market_id;
```

實際分析共產生 104 場結果，其中 96 場具有可比較的前期場次。營收最高的是
11 月 29 日的「北平東路好物集」，完成訂單 1,545 筆、營收
NT\$868,800、購買人數 1,246 人、客單價
NT\$562.33；相較前一可比較場次，營收成長
170.90%。此成長率僅為場次間的描述性比較，未控制天氣、品牌組合或其他外部因素。

#### Q02：商品與分類排行

此分析依商品彙總完成訂單的銷售數量與營收，並計算分類營收占比、商品排名及營收集中程度。

``` sql
, sales AS (
 SELECT p.category_id,p.product_id,p.product_name,sum(i.qty) qty,sum(i.qty*i.unit_price) revenue
 FROM order_item i
 JOIN orders o USING(order_id)
 JOIN product p USING(product_id)
 WHERE o.status='Completed'
 GROUP BY p.category_id,p.product_id,p.product_name)
 SELECT c.category_name,s.*,rank() OVER(PARTITION BY s.category_id
 ORDER BY revenue DESC) category_rank,
 sum(revenue) OVER(PARTITION BY s.category_id) category_revenue,
 round(100.0*sum(revenue) OVER(PARTITION BY s.category_id)/nullif(sum(revenue) OVER(),0),4)
  category_share_pct,
 round(100.0*revenue/nullif(sum(revenue) OVER(),0),4) total_share_pct
 FROM sales s
 JOIN product_category c USING(category_id)
 ORDER BY revenue DESC,product_id;
```

分析涵蓋 3,000 項商品，完成營收合計 NT\$39,689,130。各分類營收如下：

  分類        營收（NT\$）     占比
  ---------- -------------- ----------
  生活陶器     15,070,240    37.9707%
  織物小物     9,481,350     23.8890%
  當季蔬果     6,106,470     15.3857%
  手作飲品     4,971,240     12.5254%
  日常烘焙     4,059,830     10.2291%

前 10 項商品合計占總營收 2.7612%，前 10% 商品占
37.0884%。商品銷售呈現長尾分布，營收並未集中於少數單品。分類占比是分類層級指標，在同一分類的商品列會重複顯示，不能直接將重複值再次加總。

#### Q03：攤位使用率與營收效率

此分析分開計算目前仍為 Active
的攤位、歷史上曾經分配的攤位，以及曾分配但沒有完成營收的攤位。這樣可以保留取消分配後的歷史績效。

``` sql
, sales AS (SELECT assignment_id,sum(total_amount) revenue
 FROM orders
 WHERE status='Completed'
 GROUP BY assignment_id),
per_booth AS (SELECT b.market_id,b.booth_id,count(a.assignment_id) FILTER(WHERE
  a.status='Active') active,count(a.assignment_id) ever_allocations,coalesce(sum(s.revenue),0)
  revenue
 FROM booth b
 JOIN scope m USING(market_id)
 LEFT JOIN booth_assignment a USING(booth_id)
 LEFT JOIN sales s USING(assignment_id)
 GROUP BY b.market_id,b.booth_id)
SELECT market_id,count(*) physical_booths,count(*) FILTER(WHERE active>0) active_booths,count(*)
  FILTER(WHERE ever_allocations>0) ever_allocated_booths,
 round(100.0*count(*) FILTER(WHERE active>0)/nullif(count(*),0),2) current_allocated_pct,
 round(100.0*count(*) FILTER(WHERE ever_allocations>0)/nullif(count(*),0),2)
  historical_ever_allocated_pct,
 sum(revenue) revenue,round(sum(revenue)/nullif(count(*) FILTER(WHERE ever_allocations>0),0),2)
  revenue_per_ever_allocated_booth,
 count(*) FILTER(WHERE ever_allocations>0 AND revenue=0) zero_sales_booths
 FROM per_booth
 GROUP BY market_id
 ORDER BY market_id;
```

104 場歷史市集共有 2,668 個實體攤位，其中目前有效分配 2,044
個，歷史上曾分配 2,148 個；曾分配但沒有完成銷售的攤位共 104
個。以全體實體攤位為分母，當前有效及歷史曾分配比例分別為 76.61% 與 80.51%，零銷售占曾分配攤位約 4.84%。可據此檢視招商缺口及攤商經營狀況。由於資料模型沒有保存攤位分配的取消時間，本分析不推算逐分鐘的時間加權佔用率。

#### Q04：交易時段分析

此分析依臺北星期與小時彙總訂單量、完成營收及取消率。訂單量分母包含
Completed、Cancelled 與 Pending，營收只計 Completed。

``` sql
SELECT extract(isodow
 FROM order_time AT TIME ZONE 'Asia/Taipei') weekday,extract(hour
 FROM order_time AT TIME ZONE 'Asia/Taipei') AS hour,count(*) orders,
 coalesce(sum(total_amount) FILTER(WHERE status='Completed'),0) revenue,round(100.0*count(*)
  FILTER(WHERE status='Completed')/count(*),2) completed_pct,
 round(100.0*count(*) FILTER(WHERE status='Cancelled')/count(*),2) cancelled_pct
 FROM orders
 GROUP BY 1,2
 ORDER BY 1,2;
```

結果共 16 個星期與時段組合。交易量最高為星期六 12 時，共 10,751
筆訂單、營收 NT\$4,303,945，取消率 7.92%；星期日 12 時則有 10,016
筆。午間是模擬交易的主要尖峰；取消率則以週六 16 時的 17.20% 最高，週六 14 時的 7.81% 最低。主辦單位可在午間優先配置人力與補貨，下午檢視取貨流程。此分布亦反映生成器對下午取消機率的設定。

#### Q05：顧客 RFM 分析

RFM 以完成訂單為基礎。Frequency 為分析期間內完成訂單數，Monetary
為完成訂單總額，Recency 為固定參考日 2026 年 12 月 1
日減去最後一次完成交易的臺北日期。分群門檻為：最近 14 天內且完成訂單至少
20 筆為「近期高頻」；最近 14
天內其他顧客為「近期一般」；距最後一次完成交易 15 至 35
天為「待喚回」；超過 35 天為「長期未回購」。

``` sql
, activity AS (
 SELECT user_id,count(*) frequency,sum(total_amount) monetary,max(completed_time) latest
 FROM orders
 WHERE status='Completed' AND completed_time<CAST(:analysis_end AS timestamptz)
 GROUP BY user_id),
scored AS (SELECT *,CAST(:reference_date AS date)-(latest AT TIME ZONE 'Asia/Taipei')::date
  days_since_last_in_dataset,
 ntile(4) OVER(ORDER BY monetary,user_id) monetary_quartile,ntile(4) OVER(ORDER BY
  frequency,user_id) frequency_quartile,
 round(100.0*monetary/nullif(sum(monetary) OVER(),0),5) revenue_share_pct
 FROM activity)
SELECT *,CASE WHEN days_since_last_in_dataset<=14 AND frequency>=20 THEN '近期高頻'
 WHEN days_since_last_in_dataset<=14 THEN '近期一般' WHEN days_since_last_in_dataset<=35 THEN '待喚回'
  ELSE '長期未回購' END segment
 FROM scored
 ORDER BY monetary DESC,user_id;
```

5,000 位候選顧客中有 4,837 位完成至少一筆訂單，另有 163
位沒有完成訂單，不納入 RFM 分群。4,837 位購買者中，4,389
位完成至少兩筆訂單，回購率為 90.7381%；最大 Recency 為 87 天。

  顧客分群      人數    營收（NT\$）   營收占比
  ------------ ------- -------------- ----------
  近期高頻      2,090    27,708,110    69.8128%
  近期一般      1,870    10,354,250    26.0884%
  待喚回         474     1,360,395     3.4276%
  長期未回購     403      266,375      0.6712%

近期高頻顧客貢獻約七成營收，適合用於會員維繫與新品優先通知；待喚回與長期未回購顧客則可作為後續行銷活動的分眾對象。RFM
結果來自合成資料，反映分析流程，不代表真實消費者行為。

#### Q06：MongoDB 搜尋需求與零結果分析

此分析只納入 search_product 與 search_market，並排除空白關鍵字及缺少數值
result_count 的事件。依 action 與 keyword 分組，計算搜尋次數、不同
session 數及零結果率。

``` javascript
db.user_actions.aggregate([
  { $match: {
      dataset: "history-v2",
      timestamp: {
        $gte: ISODate("2026-09-01T00:00:00+08:00"),
        $lt: ISODate("2026-12-01T00:00:00+08:00")
      },
      action: { $in: ["search_product", "search_market"] },
      keyword: { $type: "string" },
      result_count: { $type: "number" }
  }},
  { $set: { keyword: { $trim: { input: "$keyword" } } } },
  { $match: { keyword: { $ne: "" } } },
  { $group: {
      _id: { action: "$action", keyword: "$keyword" },
      searches: { $sum: 1 },
      sessions: { $addToSet: "$session_id" },
      zero_results: {
        $sum: { $cond: [{ $eq: ["$result_count", 0] }, 1, 0] }
      }
  }},
  { $project: {
      searches: 1,
      unique_sessions: { $size: "$sessions" },
      zero_results: 1,
      zero_result_ratio: { $divide: ["$zero_results", "$searches"] }
  }},
  { $sort: { searches: -1, "_id.action": 1, "_id.keyword": 1 } }
]);
```

有效搜尋共 49,428 次，其中 7,135 次沒有結果，加權零結果率為
14.4351%。搜尋次數最高的商品關鍵字為「咖啡」，共 9,902
次且沒有零結果；「芭樂」有 7,750 次搜尋，其中 95
次沒有結果。另一方面，「無麩質」有 3,908
次搜尋且全部沒有結果，「無糖果醬」有 1,915
次且全部沒有結果。這些字詞可示範如何從搜尋缺口提出招商或商品供給調整方向；由於資料為合成資料，不能將其解讀為真實市場需求調查。

#### Q07：MongoDB 行為時間分析

MongoDB 的 BSON Date 以 UTC 保存，分析時透過 timezone 明確轉換為
Asia/Taipei，再依 action、星期及小時分組。

``` javascript
db.user_actions.aggregate([
  { $match: {
      dataset: "history-v2",
      timestamp: {
        $gte: ISODate("2026-09-01T00:00:00+08:00"),
        $lt: ISODate("2026-12-01T00:00:00+08:00")
      }
  }},
  { $group: {
      _id: {
        action: "$action",
        weekday: { $isoDayOfWeek: { date: "$timestamp", timezone: "Asia/Taipei" } },
        hour: { $hour: { date: "$timestamp", timezone: "Asia/Taipei" } }
      },
      events: { $sum: 1 }
  }},
  { $sort: { events: -1, "_id.action": 1, "_id.weekday": 1, "_id.hour": 1 } }
]);
```

結果共 122 個 action、星期及小時組合。筆數最高的是星期六 12 時的
place_order，共 10,751 筆，與 PostgreSQL Q04
的交易尖峰相互對照。明確指定時區可避免直接使用 UTC
小時造成營運時段判讀偏移。

#### Q08：跨資料庫商品瀏覽成交比

此分析先由 MongoDB 依 product_id 計算 view_product 事件數，再由
PostgreSQL 計算相同期間內含該商品的完成訂單數，最後依 product_id
合併。此指標定義為「商品完成訂單數 ÷ 商品瀏覽事件數」。

``` javascript
db.user_actions.aggregate([
  { $match: {
      dataset: "history-v2",
      action: "view_product",
      timestamp: {
        $gte: ISODate("2026-09-01T00:00:00+08:00"),
        $lt: ISODate("2026-12-01T00:00:00+08:00")
      }
  }},
  { $group: { _id: "$product_id", views: { $sum: 1 } } }
]);
```

``` sql
SELECT i.product_id, count(*) AS completed_orders
FROM order_item i
JOIN customer_order o USING (order_id)
JOIN booth_assignment a USING (assignment_id)
JOIN booth b USING (booth_id)
JOIN market_event m USING (market_id)
WHERE o.status = 'Completed'
  AND m.description LIKE '%[history-v2]%'
  AND o.completed_time >= :analysis_start
  AND o.completed_time < :analysis_end
GROUP BY i.product_id
ORDER BY i.product_id;
```

兩端結果以 product_id 合併，views 為 0 時回傳 NULL。分析共涵蓋 3,000
項商品，其中 2,994 項有瀏覽事件，6 項沒有瀏覽事件；有效比值的中位數為
2.45，最高為 14.0。此比值可能大於
1，因為完成訂單與瀏覽是不同事件計數，且可能存在未經網站瀏覽的現場購買，因此不能解讀為使用者層級轉換率。

#### Q01--Q08 分析摘要

  --------------------------------------------------------------------------------
  分析               筆數／範圍         主要發現
  ------------------ ------------------ ------------------------------------------
  Q01 市集績效       104 場，96         最高營收場次 NT\$868,800，客單價
                     場可比較           NT\$562.33。

  Q02 商品排行       3,000 項商品       生活陶器營收占 37.9707%；前 10% 商品占
                                        37.0884%。

  Q03 攤位效率       2,668 個實體攤位   2,044 個目前有效分配，2,148
                                        個歷史曾分配，104 個曾分配但零銷售。

  Q04 交易時段       16                 星期六 12 時為尖峰，10,751 筆訂單，營收
                     個星期／小時組合   NT\$4,303,945。

  Q05 顧客 RFM       4,837 位購買者     回購率 90.7381%，近期高頻顧客占營收
                                        69.8128%。

  Q06 搜尋需求       49,428 次有效搜尋  加權零結果率
                                        14.4351%；無麩質等字詞呈現合成供需缺口。

  Q07 行為時間       122 個分組         星期六 12 時的 place_order 事件最多，共
                                        10,751 筆。

  Q08 瀏覽成交比     3,000 項商品       2,994 項有瀏覽，事件比值中位數 2.45。
  --------------------------------------------------------------------------------

### 3.4 SQL 效能優化與索引建立

效能實驗在 PostgreSQL 17.12、MongoDB 8.0.17 的本機 Docker／WSL2
環境執行，主機 CPU 為 AMD Ryzen 7 7700、實體記憶體約 32 GB。PostgreSQL
實驗使用獨立 benchmark database；每種配置先暖機一次，再以
`EXPLAIN ANALYZE BUFFERS`
正式量測五次。報告以五次中位數、平均數及母體標準差比較，並確認優化前後查詢結果相同。量測為資料庫查詢時間，不含
API 網路延遲。

![圖 8：SQL 查詢改寫、複合索引及 covering index
效能比較](report/handoff/figures/performance-v2.png)

**圖 8：SQL 效能實測。**
三組圖分別呈現查詢改寫、顧客歷史複合索引與完成訂單 covering index
的中位執行時間。

  實驗   配置                      中位數（ms）   平均（ms）   標準差（ms）
  ------ ------------------------ -------------- ------------ --------------
  01     Correlated subquery         147.418       152.698        11.739
  01     Grouped aggregation          20.407        20.404        0.211
  02     Existing keys                    0.070        0.072          0.004
  02     Single-column index          0.067         0.075         0.015
  02     Composite index              0.038         0.040         0.005
  03     Baseline                     0.071         0.079         0.017
  03     Covering index               0.044         0.062         0.040
  03     Partial covering index       0.032         0.032         0.001
  04     Optimizer                    59.392        60.188        2.153
  04     Forced Nested Loop          101.492       101.802        2.079
  04     Forced Hash Join             57.906        58.119        1.568
  04     Forced Merge Join            85.025        85.791        3.076

**實驗 01：相關子查詢改寫為預先聚合。**
原查詢對每位使用者分別執行完成訂單數與營收的 correlated
subquery；改寫後先依 user_id 對 customer_order 聚合，再與 app_user 做
LEFT JOIN。兩種查詢均回傳 5,385 列，結果雜湊相同。中位執行時間由 147.418
ms 降至 20.407 ms，改善約 7.22 倍。原計畫中 Aggregate 與 Bitmap Heap
Scan 重複執行 5,385
次；改寫後只需掃描完成訂單並聚合一次，再與使用者資料合併。

原始及改寫後的 SQL 如下（兩者皆包含全部帳號，沒有完成訂單時回傳零）：

```sql
SELECT u.user_id,
 (SELECT count(*) FROM customer_order o
  WHERE o.user_id=u.user_id AND o.status='Completed') AS n,
 (SELECT coalesce(sum(total_amount),0) FROM customer_order o
  WHERE o.user_id=u.user_id AND o.status='Completed') AS revenue
FROM app_user u ORDER BY u.user_id;

WITH s AS (
 SELECT user_id,count(*) AS n,sum(total_amount) AS revenue
 FROM customer_order WHERE status='Completed' GROUP BY user_id
)
SELECT u.user_id,coalesce(s.n,0) AS n,coalesce(s.revenue,0) AS revenue
FROM app_user u LEFT JOIN s USING(user_id) ORDER BY u.user_id;
```

**實驗 02：顧客歷史複合索引。** 查詢依 user_id 篩選，並依
order_time、order_id 降冪排序後取前 20
筆。單欄索引只能協助篩選，仍需額外排序；複合索引可同時支援篩選與排序。

``` sql
CREATE INDEX experiment_history
ON customer_order (user_id, order_time DESC, order_id DESC);
```

中位時間由單欄索引的 0.067 ms 降至 0.038 ms，約改善 1.76
倍；相對保留 PK、UNIQUE 的基準 0.070 ms 則為 1.84 倍。複合索引計畫以 Index Scan 直接取得 20 筆資料，避免額外 Sort。正式
Schema 保留對應的
`ix_customer_order_user_history(user_id, order_time DESC, order_id DESC)`。

**實驗 03：Covering 與 Partial Covering Index。**
查詢本人已完成訂單歷史，只需要 order_id、order_time 與
total_amount。Covering index 將查詢欄位放入索引，降低回表需求；Partial
covering index 進一步只保存 Completed 訂單。

``` sql
CREATE INDEX experiment_full
ON customer_order (user_id, order_time DESC, order_id DESC)
INCLUDE (total_amount, status);

CREATE INDEX experiment_partial
ON customer_order (user_id, order_time DESC, order_id DESC)
INCLUDE (total_amount)
WHERE status = 'Completed';
```

中位時間由 baseline 的 0.071 ms 降至 covering index 的 0.044 ms，再降至
partial covering index 的 0.032 ms，整體約改善 2.22 倍。Partial
版本同時具有 covering 特性，因此改善效果不能完全歸因於 partial
條件。這兩種實驗索引只在 benchmark
中建立並於實驗後回復，沒有全部加入正式
Schema，以免增加重複索引及寫入成本。

**實驗 04：Join Algorithm 比較。** 以 order_item、customer_order 與
product 三表連接，計算各商品分類的完成營收。正常 optimizer 的中位時間為
59.392 ms，執行計畫使用 Hash Join。強制 Nested Loop、Hash Join 與 Merge
Join 的中位時間分別為 101.492、57.906 與 85.025 ms。此實驗用來比較不同
Join Algorithm 在目前資料量下的成本，正式查詢仍交由 PostgreSQL optimizer
選擇計畫。

**MongoDB：索引與 Collection Scan。** 使用相同日期區間及 search_product
條件，依 keyword 分組計數。未使用索引時以 `$natural` 執行 Collection
Scan，使用 `{action: 1, timestamp: 1}` 索引後，文件檢查數大幅下降。

``` javascript
db.user_actions.createIndex({ action: 1, timestamp: 1 });
```

  配置           五次樣本（ms）        中位數（ms）    Documents examined
  -------------- -------------------- -------------- --------------------
  Natural scan   68、65、66、67、72         67                    350,000
  Index scan     2、2、1、1、1              1                       1,683

兩種配置的聚合結果逐列相同，中位執行時間改善約 67 倍，documents examined
由 350,000 降至 1,683，keys examined 為 1,683。MongoDB 的
executionTimeMillis 以整數毫秒呈現，需與樣本及掃描文件數一併判讀。

正式 Schema 只保留與實際 API 查詢相符的必要索引，包括 migration 0003
新增的顧客歷史複合索引。實驗用 single、covering 與 partial covering
indexes 均未保留於正式資料庫。

### 3.5 交易管理與併行控制

PostgreSQL 使用 READ COMMITTED
隔離層級，對可能發生競爭的資源明確加鎖，並在取得鎖後重新驗證狀態、庫存與資料庫時間。系統依固定資源順序取得鎖，降低不同交易以相反順序取得資源所造成的
deadlock。

主要鎖定順序如下：

1.  **A：市集異動。** 改期或取消先鎖
    market，再依識別碼鎖定場地及器材等相關資源。D
    的器材容量檢查會在相同交易中執行。
2.  **B：申請審核與攤位分配。** 先鎖 market，再鎖 application、booth 及
    assignment。Active 分配另由 partial unique indexes 保護。
3.  **C：下單與訂單終態。** 下單先對 market 與 booth_assignment 取得 FOR
    SHARE，再依 `(assignment_id, product_id)` 排序對 inventory 取得 FOR
    UPDATE。完成或取消訂單時，先鎖 market、assignment，再對
    customer_order 取得 FOR UPDATE；取消時最後鎖定庫存並回補。
4.  **D：器材配置。** 先鎖 market，再依 equipment_id 取得 FOR
    UPDATE，重新計算日期重疊市集的器材需求。改期及調降器材總量也會重新檢查容量。

下單使用 `(user_id, request_token)`
唯一鍵避免網路重送產生重複訂單。若同一 token
的請求已成功，系統回傳原訂單；若相同 token 搭配不同內容，則回傳
409。多商品訂單依商品代號排序鎖定庫存，避免兩筆交易以相反商品順序造成循環等待。

取消、完成及逾時都是訂單終態操作。系統在鎖定後重新讀取
`clock_timestamp()`，避免使用 transaction start time
判斷十分鐘期限。逾時 job
依攤位分配分組，每個分配使用一筆交易；持鎖後再次核對期限及訂單狀態。A 與 B 呼叫
C 的取消邏輯時共用原本 SQLAlchemy Session，由外層交易統一 commit 或
rollback。

以庫存僅剩一件為例，兩個獨立連線的交易順序可表示如下（示意取鎖與驗證順序，非逐秒實測紀錄）：

| 步驟 | 交易 A | 交易 B |
|---|---|---|
| 1 | 取得市集及分配共享鎖，再鎖庫存列 | 取得共享鎖，等待相同庫存列 |
| 2 | 確認餘量為 1，建立訂單與明細，扣至 0 | 等待 |
| 3 | COMMIT，釋放列鎖 | 取得庫存鎖，重讀餘量 0 |
| 4 | 訂單建立成功 | 拒絕下單並回滾，HTTP 409 |

實際測試涵蓋：

  -----------------------------------------------------------------------------------------
  併行情境                 測試內容
  ------------------------ ----------------------------------------------------------------
  最後一件商品             兩位顧客同時下單，確認庫存不會變成負數。

  重送下單 token           多個請求使用同一 token，確認只建立一筆訂單。

  重複攤位分配             兩筆申請競爭同一攤位，確認只允許一筆 Active 分配。

  器材容量競爭             器材配置與市集改期同時執行，確認總需求不超過可用量。

  訂單完成與取消競爭       完成、取消及逾時同時發生，確認只會留下合法終態並且只回補一次。

  明細失敗 rollback        多商品訂單其中一項失敗時，整筆訂單及庫存更新回滾。

  MongoDB 離線             MongoDB 無法寫入時，已 commit 的 PostgreSQL 訂單仍維持成功。
  -----------------------------------------------------------------------------------------

競爭測試使用獨立 Session 與 PostgreSQL backend PID，透過
`pg_blocking_pids`
確認交易確實進入鎖等待，再釋放鎖並檢查最終資料。瀏覽器端另使用四個獨立
browser contexts
測試攤位及最後商品競爭。這些測試驗證多連線一致性，並未宣稱完成千人等級壓力測試。

### 3.6 最終驗證、備份與還原

2026 年 12 月 11 日的最終驗證結果如下：

  -------------------------------------------------------------------------------------------
  驗證項目                 結果
  ------------------------ ------------------------------------------------------------------
  pytest                   89 項通過，0 failed，0 skipped

  Playwright               22 項通過，0 unexpected，0 flaky

  TypeScript type checking 通過

  Frontend production      通過
  build                    

  Alembic schema drift     通過，無待新增 migration
  check                    

  PostgreSQL 資料品質      金額、狀態時間、營業時段、庫存、攤商、分配、器材及外鍵等檢查均為 0
                           違規

  MongoDB 資料品質         空白搜尋、分析期間外事件、重複 event_id、交易事件不一致均為 0

  全新環境安裝             新 Compose project 與 volumes
                           安裝、migration、seed、資料還原及分析重跑通過

  還原後分析               Q01--Q08 的 JSON 結果與原始分析逐檔 byte 比對相同
  -------------------------------------------------------------------------------------------

備份分別保存 PostgreSQL dump 與 MongoDB archive，並以 SHA-256 manifest
驗證檔案完整性。還原測試使用新的資料庫與
namespace，不覆寫原始資料；還原後重新執行品質檢查及
Q01--Q08，資料筆數相同且分析結果逐檔一致。登入 session 的 auth_session
不納入正式備份，以避免保存仍可使用的登入憑證摘要。

本次驗證在本機隔離 Docker 環境完成，未進行公開 HTTPS
部署或大規模負載測試。相關 pytest XML、Playwright log、clean
installation log、備份 manifest 及分析輸出均保存在交接包
`report/handoff/results/`。

------------------------------------------------------------------------

## 4 分工資訊

以下依 Git commit author 與模組提交紀錄整理。Git
作者紀錄可核對程式與文件的變更範圍，但無法直接推算實際工時、貢獻比例或個人心得。Git
帳號與真實姓名／學號的對應，以及各組員最後確認的分工內容，仍由組員確認後補入。

  --------------------------------------------------------------------------------------------
  模組／工作範圍   Git 作者帳號    可核實的提交內容
  ---------------- --------------- -----------------------------------------------------------
  A 與共用架構     Alanchou888     Schema、帳號與市集模組、共用架構、驗證及首頁。

  B 攤商與攤位     Lynn903221      品牌、商品、攤商申請、攤位及分配功能。

  C 庫存與訂單     wan             庫存與訂單 API、前端頁面、逾時 job、跨模組 callbacks
                                   及整合測試。

  D 營運資源       LeoChou2005     贊助、人員、器材容量、營運報表及跨模組驗收。

  E 與期末整合     Alanchou888     MongoDB
                                   行為紀錄、資料生成、分析、benchmark、備份還原及報告素材。
  --------------------------------------------------------------------------------------------

組員姓名、學號與 Git 帳號的最終對應：【待組員確認】。

------------------------------------------------------------------------

## 5 個別心得

以下各段保留給組員本人撰寫，請依實際參與經驗補入，不以 Git commit
數量推估個人經歷。

### 周世倫（b13701136）

【待本人撰寫：在資料庫設計、共用架構、模組整合或效能驗證中學到的內容，以及實際遇到的困難。】

### 周孟承（b13705051）

【待本人撰寫：實際負責的功能、技術收穫、團隊合作經驗及遇到的困難。】

### 陳允直（b13705054）

【待本人撰寫：實際負責的功能、技術收穫、團隊合作經驗及遇到的困難。】

### 黃妍僖（b13705057）

【待本人撰寫：實際負責的功能、技術收穫、團隊合作經驗及遇到的困難。】

------------------------------------------------------------------------

**AI 協作說明（提交前確認）：** 本專案使用 Codex 與 ChatGPT 輔助程式開發、測試、分析與報告整理。實際使用範圍及各組員核對情形由組員確認，依課程規範揭露。

**展示影片連結：**【待組員錄製 10--15 分鐘展示影片、上傳 YouTube
並補入網址】

**報告資料來源與重現位置：** 完整 Schema、資料字典、SQL／MongoDB
指令、分析
CSV／JSON、效能執行計畫、測試紀錄及備份驗證資料，均隨專案交接包
`report/handoff/` 保存。
