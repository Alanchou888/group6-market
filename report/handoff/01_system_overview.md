# 系統與交接範圍

集日為臺大資訊管理學系資料庫管理課程第六組的市集營運與預訂系統。公開頁面連接主辦、攤商、消費者及工作人員四種角色。前端React、TypeScript、Vite、Tailwind，後端FastAPI、SQLAlchemy，交易儲存PostgreSQL，行為文件MongoDB，Alembic遷移，Docker Compose部署。

本輪由已合併PR #5的 `6d0208462c6bdf678f8b9cdfa4f034aa58397c8a` 開始，使用分支 `codex/report-data-handoff` 及隔離工作樹。沿用A/B/C/D/E架構，正式報告正文保留，僅補B市集選單分頁，沒有改版UI。書面Chat應以本包的新結果取代舊報告中2025期間、663天RFM、單人2407筆、舊總筆數及效能倍數。

| 模組 | 已實作能力 | 權限 |
| --- | --- | --- |
| A | 會員登入註冊、角色、場地、市集、時段 | Organizer管理，公開內容排除Planning |
| B | 品牌、商品、分類、攤位、申請審核、分配及撤銷 | Vendor限自己品牌，Organizer審核分配 |
| C | 庫存、補貨、預訂、取貨、取消、逾時回補 | Customer限自己訂單，Vendor限自己分配 |
| D | 贊助、人力、器材容量、成交報表 | Organizer管理，Staff查本人職務 |
| E | 行為觀測、Q01–Q08、索引及查詢實驗 | 公開觀測限制欄位，成功交易由後端寫入 |

API前綴/api/v1，OpenAPI /api/openapi.json。各模組router/schema/service/model分離，共用DB、ApiError、Page、EntityId。前端沿用api/query、useResource/useAction、WorkspaceLayout、RequireRole及共用UI。架構與實際截圖見figures。

同帳號可有多角色，UI切換後，後端仍依端點角色及實庫owner檢查。Argon2密碼、隨機session token、資料庫HMAC-SHA256摘要及到期日，HttpOnly、SameSite=Lax、寫入Origin檢查，HTTPS部署可啟用Secure。登出、停用與密碼變更沿用既有撤銷機制。測試涵蓋跨帳號及跨角色操作。

日期鐘點依Asia/Taipei，交易timestamp為timestamptz，金額用Decimal/numeric。場地整日排斥重疊，時段左閉右開，申請截止早於營業。下單須Ongoing且在時段內，持鎖後重驗庫存和單價，明細、快照、總額及扣庫存同交易。十分鐘內取貨完成，逾時及取消回補。

Mongo為輔助觀測，與PostgreSQL沒有分散式原子提交。離線時主要業務繼續，失敗觀測可能遺失，沒有outbox或durable retry。正式報告檔保留原樣，hash在results/report_baseline.json，屬前一版文字草稿，技術數據以本包為準。
