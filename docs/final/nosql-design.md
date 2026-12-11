# 行為資料與雙資料庫

FastAPI 每個程序共用一個 PyMongo MongoClient。MongoDB 使用 `user_actions`，儲存搜尋、瀏覽與已提交交易的觀測。不同 action 保留不同欄位，時間為 BSON UTC Date。分析按 Asia/Taipei 分組。[PyMongo 連線池文件](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/connect/mongoclient/)

索引為唯一 event_id、action 與 timestamp，以及 product_id 與 timestamp。搜尋和瀏覽從共用 API client 的成功讀取或商品資訊展開送出到 `/api/v1/behavior/events`，重新整理視為新的查看，兩秒內同內容的重複讀取忽略。初始首頁抓近期市集與管理、facets 查詢不計為搜尋。工作階段 UUID 存 sessionStorage，登入者代號由伺服器認證取得。頁面瀏覽事件是可受客戶端影響的觀測值，分析不得視為財務依據。

成功下單與完成取貨的記錄由 C 的 Router 在 Service 成功 commit 之後寫入，事件代號分別為 `place_order:<order_id>` 及 `complete_order:<order_id>`。同一請求重送以 MongoDB 唯一索引與 upsert 去重。失敗訂單不記成功。交易事件由後端持有的訂單決定，前端行為端點拒絕這兩種 action。

MongoDB 的網路、連線池等待均有短 timeout，失敗記到伺服器日誌並讓主要業務繼續。此簡單設計允許故障期間遺失觀測，未設置跨資料庫交易或可靠佇列。分析程式使用獨立較長的 timeout 支援全表 aggregation。

MongoDB 在 Compose 私有網路且啟用帳號認證，由 persistent volume 保存。備份使用 mongodump archive，還原時指定新的 namespace。參考 `scripts/database_transfer.py`。
