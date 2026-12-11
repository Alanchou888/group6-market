# 共用資料庫 Schema

PostgreSQL 初始 revision `0001` 建立 19 張業務表。提案採大寫表名及首字母大寫的欄位名，實作對應全小寫 snake_case，例如 `CUSTOMER_ORDER.Completed_time` 對應 `customer_order.completed_time`。完整中文欄位意義也收錄於 [提案資料字典](../report/market_proposal/schema_catalog.json)。

Revision `0002` 補上時段的唯一鍵與時間值域，並新增認證用的技術表 `auth_session`。認證資料和 Alembic 版本資料獨立於 19 張業務表。技術表只儲存 Cookie 摘要、帳號 FK 與到期時間。

本頁以 PK 表示主鍵、FK 表示外部鍵、UQ 表示唯一限制。除明列可空的欄位外皆為 NOT NULL。單欄識別主鍵是 bigint identity，所有 FK 採 `ON UPDATE RESTRICT` 與 `ON DELETE RESTRICT`。金額使用定點 numeric，排除 NaN 和負數。時間戳為 timestamptz，網站以 Asia/Taipei 顯示，營業時段以該時區的 date 與 time 組合。

## A｜會員、場地、市集與時段

| 表 | 欄位及型別 | 鍵與值域 |
| --- | --- | --- |
| `app_user` | `user_id bigint`、`user_name varchar(50)`、`email varchar(100)`、`password_hash varchar(255)`、`status varchar(15)` | PK `user_id`。`lower(email)` 唯一索引，Email 去首尾空白。姓名非空白。狀態 Active 或 Inactive，預設 Active。 |
| `user_role` | `user_id bigint`、`role varchar(20)` | PK `(user_id,role)`。FK `user_id → app_user`。角色 Customer、Vendor、Staff、Organizer。 |
| `venue` | `venue_id bigint`、`venue_name varchar(100)`、`postal_code varchar(6)`（可空）、`address varchar(200)`、`status varchar(15)` | PK `venue_id`。名稱與地址非空白。Active 或 Inactive，預設 Active。 |
| `market_event` | `market_id bigint`、`venue_id bigint`、`market_name varchar(100)`、`description varchar(1000)`（可空）、`start_date date`、`end_date date`、`application_start timestamptz`、`application_end timestamptz`、`status varchar(20)` | PK `market_id`。FK `venue_id → venue`。集合為 Planning、Applying、Ready、Ongoing、Finished、Cancelled，預設 Planning。名稱非空白。兩組開始與結束時間必須依序。 |
| `event_session` | `session_id bigint`、`market_id bigint`、`session_date date`、`start_time time`、`end_time time` | PK `session_id`。FK `market_id → market_event`。UQ `(market_id,session_date,start_time)`。開始必須早於結束，時間使用當日可輸入的時刻，最晚為 23:59:59.999999。 |

- 同一場地的非取消活動以含起訖日的 `daterange` 排斥重疊。API 先鎖場地再檢查，資料庫的 GiST exclusion constraint 同時保護直接 SQL 寫入。
- 同一市集的營業時段以含開始、排除結束的 `tsrange` 排斥重疊，前一段結束可等於下一段開始。資料庫 Trigger 驗證時段位於活動日期內，以及申請截止嚴格早於第一個時段。API 編輯或移除時段前檢查既有訂單。

## B｜攤商、攤位與商品

| 表 | 欄位及型別 | 鍵與值域 |
| --- | --- | --- |
| `vendor_profile` | `vendor_id bigint`、`user_id bigint`、`brand_name varchar(50)`、`description varchar(500)`（可空）、`phone varchar(20)`、`status varchar(15)` | PK `vendor_id`，FK 及 UQ `user_id → app_user`。品牌名稱及電話非空白。Active 或 Inactive，預設 Active。 |
| `booth` | `booth_id bigint`、`market_id bigint`、`booth_no varchar(20)`、`area varchar(50)`（可空）、`rental_fee numeric(10,2)`、`status varchar(15)` | PK `booth_id`，FK `market_id → market_event`，UQ `(market_id,booth_no)`。編號非空白。Open 或 Closed，預設 Open。 |
| `booth_application` | `application_id bigint`、`vendor_id bigint`、`market_id bigint`、`apply_time timestamptz`、`application_note varchar(500)`（可空）、`status varchar(20)` | PK `application_id`，FK `vendor_id → vendor_profile`、`market_id → market_event`，UQ `(vendor_id,market_id)`。狀態 Pending、Approved、Waitlisted、Rejected、Cancelled，預設 Pending。申請時間預設資料庫現在時間。 |
| `booth_assignment` | `assignment_id bigint`、`application_id bigint`、`booth_id bigint`、`assigned_time timestamptz`、`status varchar(15)` | PK `assignment_id`，FK `application_id → booth_application`、`booth_id → booth`。Active 或 Cancelled，預設 Active。分配時間預設資料庫現在時間。 |
| `product_category` | `category_id bigint`、`category_name varchar(50)` | PK `category_id`，UQ `category_name`。名稱非空白。 |
| `product` | `product_id bigint`、`vendor_id bigint`、`category_id bigint`、`product_name varchar(100)`、`description varchar(500)`（可空）、`base_price numeric(10,2)`、`status varchar(15)` | PK `product_id`，FK `vendor_id → vendor_profile`、`category_id → product_category`。商品名稱非空白。Active 或 Inactive，預設 Active。 |

分配表具有兩個部分唯一索引。`application_id` 與 `booth_id` 各自只允許一筆 Active 資料，取消的紀錄保留。申請、攤位同場與核准流程由 B 交易服務檢查。

## C｜庫存、訂單與明細

| 表 | 欄位及型別 | 鍵與值域 |
| --- | --- | --- |
| `inventory` | `assignment_id bigint`、`product_id bigint`、`stocked_qty integer`、`remaining_qty integer`、`selling_price numeric(10,2)`、`status varchar(15)` | PK `(assignment_id,product_id)`，FK `assignment_id → booth_assignment`、`product_id → product`。備貨量至少 0，可售量介於 0 與備貨量，OnSale 或 OffSale，預設 OnSale。 |
| `customer_order` | `order_id bigint`、`user_id bigint`、`assignment_id bigint`、`order_time timestamptz`、`completed_time timestamptz`（可空）、`cancelled_time timestamptz`（可空）、`status varchar(15)`、`total_amount numeric(12,2)`、`request_token uuid` | PK `order_id`，FK `user_id → app_user`、`assignment_id → booth_assignment`，UQ `(user_id,request_token)`。狀態 Pending、Completed、Cancelled，預設 Pending。建立時間預設資料庫現在時間。 |
| `order_item` | `order_id bigint`、`product_id bigint`、`unit_price numeric(10,2)`、`qty integer` | PK `(order_id,product_id)`，FK `order_id → customer_order`、`product_id → product`。數量大於 0，單價為下單時快照。 |

### 表 13 的時間欄位

| 狀態 | `completed_time` | `cancelled_time` |
| --- | --- | --- |
| Pending | NULL | NULL |
| Completed | 完成當下的時間 | NULL |
| Cancelled | NULL | 取消當下的時間 |

`ck_customer_order_state_timestamps` 檢查狀態與 NULL 的對應，`ck_customer_order_timestamp_order` 檢查時間不得早於 `order_time`。訂單完成、手動取消、逾時取消與市集取消共用此約束。狀態和對應時間應由 C 在同一交易寫入，取消的庫存回補在同一交易完成，重複取消保留原始時間。

每筆訂單包含至少一項明細，商品須存在於同一分配的庫存。實際可售量、價格快照、明細與總額一致性由 C 的寫入交易維持。

## D｜營運資源

| 表 | 欄位及型別 | 鍵與值域 |
| --- | --- | --- |
| `sponsor` | `sponsor_id bigint`、`sponsor_name varchar(100)`、`contact_name varchar(50)`（可空）、`phone varchar(20)`（可空）、`email varchar(100)`（可空）、`status varchar(15)` | PK `sponsor_id`。名稱非空白。Active 或 Inactive，預設 Active。 |
| `event_sponsor` | `market_id bigint`、`sponsor_id bigint`、`sponsor_amount numeric(12,2)`、`sponsor_content varchar(500)`（可空） | PK `(market_id,sponsor_id)`，FK 連 `market_event` 與 `sponsor`。金額預設 0。金額大於 0 或有非空白贊助內容，可同時提供。 |
| `staff_assignment` | `market_id bigint`、`user_id bigint`、`duty varchar(100)` | PK `(market_id,user_id)`，FK 連 `market_event` 與 `app_user`。職務非空白。指派時由 D 驗證 Staff 或 Organizer 角色。 |
| `equipment` | `equipment_id bigint`、`equipment_name varchar(100)`、`total_qty integer`、`status varchar(15)` | PK `equipment_id`。名稱非空白，總量至少 0。Active 或 Inactive，預設 Active。 |
| `event_equipment` | `market_id bigint`、`equipment_id bigint`、`qty integer` | PK `(market_id,equipment_id)`，FK 連 `market_event` 與 `equipment`。配置量大於 0。按活動重疊日期檢查總量由 D 處理。 |

用 `alembic check` 檢查模型與遷移的一致性。新規則以新 revision 追加，並在 PostgreSQL 驗證遷移及實際寫入。

Revision `0003` 新增 `ix_customer_order_user_history(user_id, order_time DESC, order_id DESC)`，對應 Customer 訂單歷史的篩選和排序。五次實測與隔離索引比較位於 `benchmark/results`。技術表數量及 19 張業務表的欄位均沿用既有定義。

MongoDB 的 `user_actions` 與關聯式表獨立，以 BSON UTC timestamp、唯一 event_id 與按 action 彈性欄位保存觀測。[NoSQL 設計](final/nosql-design.md)
