# 最終整合驗證

基準 GitHub main 為 `561aea2`。初始 81 項後端測試、22 項瀏覽器測試通過。新增 MongoDB、分析與故障交易測試後，完整 pytest 86 passed in 75.33s，最新版前端 22 passed in 27.7s。原始輸出保存在本目錄 evidence。

| 項目 | 實際結果 |
| --- | --- |
| PyMongo 真實資料庫 | 匿名、登入、BSON UTC、唯一 event_id、aggregation、拒絕偽造交易事件皆通過 |
| 成功與失敗交易 | 正確下單才記成功，重送與重複取貨各只保留一次，失敗不增成功事件 |
| MongoDB 故障 | 實際連到無服務的 port，主辦新增場地及 Customer 正常下單、重送成功 |
| MongoDB 重啟 | 真實 E2E 34 筆觀測在容器 restart 後仍存在 |
| 併行及回滾 | PostgreSQL 獨立連線競爭最後庫存、token、完成與取消，B 攤位部分唯一、D 容量競爭皆通過 |
| 多個前端 | operations-integration.spec.ts 用獨立 context 同時送出，收到 201 和 409，D 成交對帳一致 |
| SQL 指標測試 | 固定 Demo fixture 的 150 元成交、2 件商品與 1 位成交者，五項查詢核算通過 |
| full 資料 | 100,001 訂單、200,011 明細、350,000 合成行為及 4 筆實際瀏覽，品質零違規 |
| small 模式 | 1,181 訂單、2,395 明細、3,000 行為，品質零違規 |
| benchmark 模式 | 499,501 訂單、998,566 明細、500,000 行為，品質零違規 |
| SQL 實驗 | 改寫 8.38 倍、顧客複合索引 23.23 倍、Completed partial covering 41.03 倍；每組五次中位比 |
| MongoDB 實驗 | natural 84 ms、350,004 docs，索引 2 ms、1,471 docs；兩者結果相同 |
| 備份還原 | 兩個實際 archive、SHA-256 驗證，新資料庫恢復、筆數及八項分析逐列一致 |
| PDF 與素材 | Final Report 20 頁 A4，展示投影片 12 頁，32 題問答、影片旁白、操作手冊及真實截圖 |

只將 0003 顧客歷史索引納入正式系統。部分 covering 與強制 JOIN planner 設定均限隔離 benchmark，量測紀錄完整保存，不使用估計 cost 代替時間。

尚需組員確認 B/C/D Git 帳號與姓名對應、撰寫個別心得、錄製真人影片並補 YouTube 連結。這些欄位在報告明確標示待補。GitHub feature branch 供審閱，main 的合併由團隊確認。
