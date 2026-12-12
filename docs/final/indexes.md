# PostgreSQL 索引盤點

以下為正式索引實驗前的實際 catalog，並非假定所有 FK 自動建索引。

## alembic_version_pkc

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX alembic_version_pkc ON public.alembic_version USING btree (version_num);
```

## pk_app_user

依主鍵認證，或忽略信箱大小寫的唯一登入。

```sql
CREATE UNIQUE INDEX pk_app_user ON public.app_user USING btree (user_id);
```

## uq_app_user_email_lower

依主鍵認證，或忽略信箱大小寫的唯一登入。

```sql
CREATE UNIQUE INDEX uq_app_user_email_lower ON public.app_user USING btree (lower((email)::text));
```

## ix_auth_session_expires_at

按 token 摘要查登入、依會員撤銷、依過期時間清理。

```sql
CREATE INDEX ix_auth_session_expires_at ON public.auth_session USING btree (expires_at);
```

## ix_auth_session_user_id

按 token 摘要查登入、依會員撤銷、依過期時間清理。

```sql
CREATE INDEX ix_auth_session_user_id ON public.auth_session USING btree (user_id);
```

## pk_auth_session

按 token 摘要查登入、依會員撤銷、依過期時間清理。

```sql
CREATE UNIQUE INDEX pk_auth_session ON public.auth_session USING btree (token_digest);
```

## pk_booth

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_booth ON public.booth USING btree (booth_id);
```

## uq_booth_market_id_booth_no

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX uq_booth_market_id_booth_no ON public.booth USING btree (market_id, booth_no);
```

## pk_booth_application

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_booth_application ON public.booth_application USING btree (application_id);
```

## uq_booth_application_vendor_id_market_id

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX uq_booth_application_vendor_id_market_id ON public.booth_application USING btree (vendor_id, market_id);
```

## ix_booth_assignment_booth_id

保護 Active 申請和攤位的條件唯一，取消歷史可以共存。

```sql
CREATE INDEX ix_booth_assignment_booth_id ON public.booth_assignment USING btree (booth_id);
```

## pk_booth_assignment

保護 Active 申請和攤位的條件唯一，取消歷史可以共存。

```sql
CREATE UNIQUE INDEX pk_booth_assignment ON public.booth_assignment USING btree (assignment_id);
```

## uq_booth_assignment_active_application

保護 Active 申請和攤位的條件唯一，取消歷史可以共存。

```sql
CREATE UNIQUE INDEX uq_booth_assignment_active_application ON public.booth_assignment USING btree (application_id) WHERE ((status)::text = 'Active'::text);
```

## uq_booth_assignment_active_booth

保護 Active 申請和攤位的條件唯一，取消歷史可以共存。

```sql
CREATE UNIQUE INDEX uq_booth_assignment_active_booth ON public.booth_assignment USING btree (booth_id) WHERE ((status)::text = 'Active'::text);
```

## ix_customer_order_assignment_time

依分配和時間查訂單，或按會員與 request_token 保證下單冪等。0003 另補會員歷史排序。

```sql
CREATE INDEX ix_customer_order_assignment_time ON public.customer_order USING btree (assignment_id, order_time);
```

## ix_customer_order_user_history

依分配和時間查訂單，或按會員與 request_token 保證下單冪等。0003 另補會員歷史排序。

```sql
CREATE INDEX ix_customer_order_user_history ON public.customer_order USING btree (user_id, order_time DESC, order_id DESC);
```

## pk_customer_order

依分配和時間查訂單，或按會員與 request_token 保證下單冪等。0003 另補會員歷史排序。

```sql
CREATE UNIQUE INDEX pk_customer_order ON public.customer_order USING btree (order_id);
```

## uq_customer_order_user_id_request_token

依分配和時間查訂單，或按會員與 request_token 保證下單冪等。0003 另補會員歷史排序。

```sql
CREATE UNIQUE INDEX uq_customer_order_user_id_request_token ON public.customer_order USING btree (user_id, request_token);
```

## pk_equipment

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_equipment ON public.equipment USING btree (equipment_id);
```

## pk_event_equipment

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_event_equipment ON public.event_equipment USING btree (market_id, equipment_id);
```

## ex_event_session_market_time

依活動與日期查時段，並保護同起點唯一與 tsrange 不重疊。

```sql
CREATE INDEX ex_event_session_market_time ON public.event_session USING gist (market_id, tsrange((session_date + start_time), (session_date + end_time), '[)'::text));
```

## pk_event_session

依活動與日期查時段，並保護同起點唯一與 tsrange 不重疊。

```sql
CREATE UNIQUE INDEX pk_event_session ON public.event_session USING btree (session_id);
```

## uq_event_session_market_id_session_date_start_time

依活動與日期查時段，並保護同起點唯一與 tsrange 不重疊。

```sql
CREATE UNIQUE INDEX uq_event_session_market_id_session_date_start_time ON public.event_session USING btree (market_id, session_date, start_time);
```

## pk_event_sponsor

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_event_sponsor ON public.event_sponsor USING btree (market_id, sponsor_id);
```

## pk_inventory

依分配及商品直接定位庫存列與取鎖。

```sql
CREATE UNIQUE INDEX pk_inventory ON public.inventory USING btree (assignment_id, product_id);
```

## ex_market_event_venue_dates

市集主鍵定位，及用 GiST 保護同場地的日期範圍。

```sql
CREATE INDEX ex_market_event_venue_dates ON public.market_event USING gist (venue_id, daterange(start_date, end_date, '[]'::text)) WHERE ((status)::text <> 'Cancelled'::text);
```

## ix_market_event_venue_id

市集主鍵定位，及用 GiST 保護同場地的日期範圍。

```sql
CREATE INDEX ix_market_event_venue_id ON public.market_event USING btree (venue_id);
```

## pk_market_event

市集主鍵定位，及用 GiST 保護同場地的日期範圍。

```sql
CREATE UNIQUE INDEX pk_market_event ON public.market_event USING btree (market_id);
```

## pk_order_item

依訂單及商品取得成交明細。

```sql
CREATE UNIQUE INDEX pk_order_item ON public.order_item USING btree (order_id, product_id);
```

## pk_product

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_product ON public.product USING btree (product_id);
```

## pk_product_category

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_product_category ON public.product_category USING btree (category_id);
```

## uq_product_category_category_name

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX uq_product_category_category_name ON public.product_category USING btree (category_name);
```

## pk_sponsor

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_sponsor ON public.sponsor USING btree (sponsor_id);
```

## pk_staff_assignment

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_staff_assignment ON public.staff_assignment USING btree (market_id, user_id);
```

## pk_user_role

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_user_role ON public.user_role USING btree (user_id, role);
```

## pk_vendor_profile

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_vendor_profile ON public.vendor_profile USING btree (vendor_id);
```

## uq_vendor_profile_user_id

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX uq_vendor_profile_user_id ON public.vendor_profile USING btree (user_id);
```

## pk_venue

主鍵定位、業務唯一或關係複合鍵查找，實際定義如下。

```sql
CREATE UNIQUE INDEX pk_venue ON public.venue USING btree (venue_id);
```

## 0003 與重複檢查

0003 增加 customer_order(user_id, order_time DESC, order_id DESC)，對應本人歷史的 WHERE 與排序。既有 (user_id,request_token) 前綴雖同為 user_id，排序用途不同。Completed covering 索引只留在隔離實驗，正式系統避免再加一套類似索引。

event_session 的同起點 UQ 在合法非空時段下也會被時間排斥約束涵蓋，仍保留資料字典明列的唯一鍵。PK 與 UQ 的索引支援資料完整性，沒有以效能實驗為由刪除。GiST 用於區間衝突，B-tree 用於等值、順序與條件唯一，沒有為每個 FK 額外無條件建索引。