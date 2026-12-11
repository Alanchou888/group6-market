# 助教問答

1. 為什麼 PostgreSQL？19 張業務表有多重 FK、金額和原子交易，也使用 GiST 排斥約束保護日期重疊。
2. 為什麼 MongoDB？搜尋、查看和交易觀測具有不同欄位，以 user_actions 文件保存，再用 aggregation 彙總。
3. 兩個資料庫的責任？PostgreSQL 是訂單、庫存與權限依據，MongoDB 是非關鍵分析觀測。
4. MongoDB 實際怎麼寫？共用 client 成功讀取後送 behavior/events，C Router 在 Service commit 後寫交易事件。
5. MongoDB 故障怎麼辦？短 timeout 後記 warning 並繼續主要業務，故障期間觀測可能遺失。
6. 如何防重複事件？event_id 唯一，訂單採 place_order:id 和 complete_order:id，使用 upsert 的 setOnInsert。
7. 如何做跨資料庫分析？Q08 分別取得相同時間窗的商品瀏覽與 Completed 明細，再按 product_id 合併。
8. 瀏覽成交比的分母？商品瀏覽事件數，非不重複個人數。無瀏覽商品回 null。
9. 為什麼需要交易？扣庫存、建立訂單與明細及總額要一起提交，中途失敗要一起回滾。
10. 如何避免 lost update？C 取庫存列鎖後重新讀取和扣量，其他連線須等待持鎖者完成。
11. 如何防重複攤位？application_id 與 booth_id 的 Active Partial UNIQUE，加上市集、申請、攤位列鎖。
12. 如何防重複下單？同一 user_id 與 UUID request_token 有唯一鍵，重送內容相同回原訂單。
13. 鎖定順序？市集先鎖，再依業務取得分配、訂單、庫存，或場地與器材，同類依 id 排序。
14. Deadlock 如何處理？服務以固定取鎖順序降低發生率，若 PostgreSQL 中止交易則 rollback。沒有自動吞錯後假裝成功。
15. 為什麼 FOR SHARE？下單共用市集鎖讓不同攤位可並行，A 改期或取消需排他的 FOR UPDATE，必須等待下單完成。
16. 如何補庫存一次？持鎖檢查 Pending，再改終態及回補；其他取消看到終態就不再加量。
17. 完成時間如何一致？Completed 必填 completed_time，Cancelled 必填 cancelled_time，CHECK 限定不得同時有值且不早於下單。
18. 為什麼複合索引？顧客歷史同時使用 user_id 條件和時間排序，0003 的欄位順序對應這個 query。
19. 為什麼 user_id 放第一？等值縮小候選列後，按 order_time、order_id 排序，適合 LIMIT 分頁。
20. 部分索引有何效益？實驗僅索引 Completed 並 INCLUDE 金額，減少索引大小和取 heap 成本，正式系統只新增已選的歷史複合索引。
21. 為什麼仍有 Seq Scan？大量掃描與聚合時讀多數列，循序掃描可比索引逐列隨機讀更便宜。
22. SQL 改寫如何加速？先 GROUP BY 每個顧客的訂單，再和會員 JOIN，取代對每位會員重複做兩個 correlated subquery。
23. Join 實驗如何公平？相同資料與參數，先暖機，至少五次；正常 optimizer 與強制演算法分開命名，逐列驗證結果。
24. 資料是否符合 4NF？先說明明定 FD、候選鍵和拆分的多值角色。只在已知業務相依關係內判讀，不把未知 MVD 當不存在。
25. 為什麼存 total_amount 和 remaining_qty？支援常用查詢與即時庫存檢查，同一交易更新並用品質腳本重算比對。
26. 成交單價為何不直接 JOIN 商品價？歷史價格是下單時快照，商品之後改價不應改寫已成交金額。
27. 如何避免 SQL injection？ORM 及 SQLAlchemy text 使用綁定參數，分析中的欄位名稱與 DDL 來自固定程式或系統 catalog。
28. 密碼和登入憑證怎麼存？Argon2id 密碼雜湊，Cookie HttpOnly，auth_session 存 token 摘要和到期時間，備份排除此資料。
29. 為什麼保留 status？撤回、取消、停用後保留 FK 和交易歷史，避免刪除商品時連帶刪掉訂單。
30. 如何還原？核對 manifest SHA-256，createdb 新資料庫並 pg_restore，MongoDB 還原到空 namespace，再啟動 migration、查筆數、品質及分析。
31. 示範資料有多真實？場地參考公開事實，顧客、交易、品牌與行為均合成，完整標示來源與固定種子。
32. 擴充後可能遇到什麼？熱門市集鎖競爭、分析掃描量和非關鍵行為遺失。應先量測，才評估分區、分析副本或可靠事件交付。
