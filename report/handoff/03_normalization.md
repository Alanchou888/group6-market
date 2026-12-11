# 候選鍵、FD、MVD與正規化

以下依已明定規則及實際鍵列出全部業務關係。

## app_user

候選鍵 `(user_id)`。

重要FD：`(user_id) → 該表其餘屬性`。

## user_role

候選鍵 `(user_id, role)`。

重要FD：`(user_id, role) → 該表其餘屬性`。

## vendor_profile

候選鍵 `(vendor_id)`，另有 `(user_id)`。

重要FD：`(vendor_id) → 該表其餘屬性`。

## venue

候選鍵 `(venue_id)`。

重要FD：`(venue_id) → 該表其餘屬性`。

## market_event

候選鍵 `(market_id)`。

重要FD：`(market_id) → 該表其餘屬性`。

## event_session

候選鍵 `(session_id)`，另有 `(market_id, session_date, start_time)`。

重要FD：`(session_id) → 該表其餘屬性`。

## booth

候選鍵 `(booth_id)`，另有 `(market_id, booth_no)`。

重要FD：`(booth_id) → 該表其餘屬性`。

## booth_application

候選鍵 `(application_id)`，另有 `(vendor_id, market_id)`。

重要FD：`(application_id) → 該表其餘屬性`。

## booth_assignment

候選鍵 `(assignment_id)`。

重要FD：`(assignment_id) → 該表其餘屬性`。

## product_category

候選鍵 `(category_id)`，另有 `(category_name)`。

重要FD：`(category_id) → 該表其餘屬性`。

## product

候選鍵 `(product_id)`。

重要FD：`(product_id) → 該表其餘屬性`。

## inventory

候選鍵 `(assignment_id, product_id)`。

重要FD：`(assignment_id, product_id) → 該表其餘屬性`。

## customer_order

候選鍵 `(order_id)`，另有 `(user_id, request_token)`。

重要FD：`(order_id) → 該表其餘屬性`。

## order_item

候選鍵 `(order_id, product_id)`。

重要FD：`(order_id, product_id) → 該表其餘屬性`。

## sponsor

候選鍵 `(sponsor_id)`。

重要FD：`(sponsor_id) → 該表其餘屬性`。

## event_sponsor

候選鍵 `(market_id, sponsor_id)`。

重要FD：`(market_id, sponsor_id) → 該表其餘屬性`。

## staff_assignment

候選鍵 `(market_id, user_id)`。

重要FD：`(market_id, user_id) → 該表其餘屬性`。

## equipment

候選鍵 `(equipment_id)`。

重要FD：`(equipment_id) → 該表其餘屬性`。

## event_equipment

候選鍵 `(market_id, equipment_id)`。

重要FD：`(market_id, equipment_id) → 該表其餘屬性`。

## 1NF、2NF、3NF與BCNF

欄位保存原子值，user_role拆出多角色，event_session拆出多個營業時段。inventory整個(assignment_id,product_id)決定當場售價與數量，product_id無法決定當場價格。order_item整個(order_id,product_id)決定單價快照與數量。event_sponsor、event_equipment、staff_assignment的金額、配置量及職務依整個關係決定，沒有部分相依。名稱與品牌歸實體表，交易只保存FK，依明定FD符合3NF，多數表亦符合BCNF。

app_user email的候選鍵需以lower(email)等價類解讀。booth_assignment的application_id、booth_id只在Active子集合唯一，是條件FD，取消後可重複，不能視為全表候選鍵。日期exclusion為區間限制，不是一般等值FD。

## MVD與4NF

若UserRoleOrder(user_id,role,order_id)合併會員角色及訂單，會有獨立的user_id ↠ role與user_id ↠ order_id，形成笛卡兒積。目前拆為user_role和customer_order。同場贊助、人員、器材若合成一表亦有獨立多值集合的交叉乘積，已拆為三個關係。就已明定相依關係，現有關係沒有額外獨立非平凡MVD，4NF結論限於這些規則。

## 刻意保存的歷史與衍生值

order_item.unit_price為成交快照，不由現在product.base_price決定。customer_order.total_amount可由明細加總，是刻意保存的衍生值。inventory.remaining_qty為持鎖交易維護的餘量。跨表一致性由service、rollback及整庫品質檢查維持，未宣稱CHECK可以跨表核算。保留Cancelled分配與訂單支援歷史分析，Q03不能只用Active推估過去績效。
