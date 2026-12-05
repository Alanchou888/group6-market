# A 模組與共用架構驗收

2026 年 12 月 5 日。從 `feature/core-market` 的 `edd337e` 開始審查。依據為第 6 組原始計畫書 v4 第 8 至 12 頁及四人分工第 1 至 4 頁，另納入已確認的表 13 完成及取消時間。

**A 模組通過本機交付驗收。** 在 PostgreSQL 17.12 執行 44 項後端測試，在獨立 Docker Compose 網站執行 12 項 Chromium Playwright 測試，全部通過。TypeScript 與 Vite 正式建置通過。另以全新 volume 驗證啟動、空資料、seed 與重跑。

## 1. 資料字典

逐表比對 PostgreSQL 的欄名、欄數、實際型別、長度、精度、NULL、identity、主鍵、外部鍵與提案指定的唯一鍵。19 張業務表共 97 欄，原提案 95 欄加上表 13 核定的兩個時間欄位。登入用 `auth_session` 及 Alembic 版本表另作基礎設施用途。詳細定義見 [共用資料字典](database-schema.md)。

| 原提案表次 | 所屬模組 | 驗收的業務表 |
| --- | --- | --- |
| 1、2、4、5、6 | A | APP_USER、USER_ROLE、VENUE、MARKET_EVENT、EVENT_SESSION |
| 3、7、8、9、10、11 | B | VENDOR_PROFILE、BOOTH、BOOTH_APPLICATION、BOOTH_ASSIGNMENT、PRODUCT_CATEGORY、PRODUCT |
| 12、13、14 | C | INVENTORY、CUSTOMER_ORDER、ORDER_ITEM |
| 15、16、17、18、19 | D | SPONSOR、EVENT_SPONSOR、STAFF_ASSIGNMENT、EQUIPMENT、EVENT_EQUIPMENT |

## 2. 鍵與限制

19 個業務主鍵、23 個業務外部鍵及 6 個 UNIQUE 約束與資料字典一致。實際以 SQL 更新或刪除被參照的商品主鍵時，兩種操作均遭 FK 拒絕。已驗證狀態與角色值域、庫存上限、金額與數量限制、贊助內容要求，以及表 13 的狀態與時間關係。Email 的 `lower(email)` 唯一索引與分配表的兩個 Active 部分唯一索引均已驗證，取消分配紀錄仍可保留。

原程式只有時段重疊排斥約束，少了計畫書第 9 頁指定的 `UNIQUE(market_id, session_date, start_time)`。已由 `0002` 加上，並移除可由新索引前綴支援的普通索引。[PostgreSQL 約束說明](https://www.postgresql.org/docs/17/ddl-constraints.html)

## 3. 認證、授權與多角色

原版登出只清除瀏覽器 Cookie，停用後重新啟用帳號也可能恢復既有登入。已改為伺服器端保存憑證摘要。登出撤銷該次登入，停用帳號及改密碼撤銷原登入。舊版使用者升級後需重新登入一次。

實測匿名、Customer、Vendor、Staff 對主辦 API 的拒絕結果、多角色操作、帳號停用、最後一位主辦保護、兩個獨立登入的撤銷範圍、到期判斷、Argon2id 與跨來源寫入限制。Compose 的代理也實測頻率超限回 429。

## 4. 場地、市集與時段限制

同一場地的非取消活動含起訖日，重疊會被拒絕。同一市集的時段可首尾相接。市集日期異動須容納既有時段，申請截止須嚴格早於首個時段。時段已有訂單時，系統會拒絕造成訂單落在時段外的異動與移除。修正了 PostgreSQL 可接受 `24:00`、應用程式無法讀取的值域落差。超出 PostgreSQL bigint 的資源代號也會在進資料庫前回 422。

## 5. 交易與併行控制

兩條不同 PostgreSQL 連線同時建立場地衝突時，僅一筆成功。另直接查 `pg_blocking_pids`，確認活動取消等待持有市集共享鎖的交易，並在該交易提交待處理訂單後拒絕無法完整執行的取消。

原有取消檢查只判斷是否還有 Pending 訂單。已改成核對每筆原待處理訂單確實轉為 Cancelled，並依明細核對回補量。實測錯誤完成狀態、回補不足與回呼自行提交時，訂單、庫存、活動狀態均保留原值。D 的改期回呼也使用同一個交易邊界。[PostgreSQL 鎖定說明](https://www.postgresql.org/docs/17/explicit-locking.html)

## 6. 前端頁面、操作與表單

實際操作首頁、搜尋、分頁、活動與營業資訊、註冊登入、個人資料、改密碼與登出、多角色工作區、主辦看板、帳號權限、場地狀態、活動新增編輯與各狀態按鈕、時段新增編輯移除、確認視窗、權限拒絕及未找到頁面。原版清除搜尋時會保留尚未送出的表單值，已修正並重測。會話遭撤銷後執行受保護操作，會返回登入頁。

## 7. 示範資料與預留功能

A 的清單、搜尋、工作區統計與寫入均使用真實 REST API。新資料庫在 seed 前回傳零場公開活動。共用的示範帳號、活動與交易由 seed 寫入 PostgreSQL。B、C、D 的 11 個預留 API 回 501，對應工作區明確標示待整合。

## 8. PostgreSQL 寫入證據

瀏覽器更新的場地地址「臺北市中正區測試路 10 號」和市集的 Cancelled 狀態，已由獨立的 `psql` 連線讀回。另一筆驗收市集的 Finished 狀態與臺北時間的申請截止值也已讀回。檔案 `output/qa/postgresql.txt` 包含查詢結果及實際索引定義。

## 9. B、C、D 平行開發

各模組的 ORM 與 Router 分開，已掛進共用應用程式。組員可在各自的 `router.py` 接手預留 API，沿用會員依賴、錯誤格式、分頁與 UI 元件。C、D 的交易回呼由同一個 Session 進入。詳見 [API 契約](api-contract.md) 與 [交接文件](module-handoff.md)。

## 10. Docker、遷移、seed 與 README

- 以範例環境設定和全新 PostgreSQL volume 啟動，三個 Compose 服務通過健康檢查。資料庫健康檢查改用 TCP，避免初始化期間暫用的資料庫程序讓 API 提早啟動。
- 從 `0001` 升到 `0002`，再降回 `0001` 並升到 head，原來的場地資料仍在。`alembic check` 回報沒有待補遷移。
- 全新站點 seed 前有 0 場公開市集。連續執行 seed 兩次，均為 5 個帳號、6 場活動與 1 筆訂單。
- [README](../README.md) 已更新啟動、依賴、測試和升級後重新登入的說明。

## 11. 維護性

移除 JWT 函式庫與重複的時段索引。保留原始遷移，用 `0002` 增量修正。B、C、D 的路由歸回各自模組，A 的資料庫與瀏覽器回歸測試可獨立執行。

## 12. 介面一致性與操作體驗

實際檢查 1440、768、390 像素的 Chromium 頁面。公開首頁、篩選、行動詳情、主辦後台與新增表單使用現有共用樣式，平板搜尋與手機詳情未出現頁面水平溢位。測試涵蓋行動選單、錯誤與空狀態提示、確認視窗、Escape 關閉及成功回饋。

## 測試證據與範圍

| 檔案 | 內容 |
| --- | --- |
| `output/qa/pytest.txt` | 44 項 PostgreSQL 測試，含 19 張表逐表驗收 |
| `output/qa/playwright.txt` | 12 項 Chromium 操作流程 |
| `output/qa/postgresql.txt` | PostgreSQL 版本、資料字典計數、索引及瀏覽器寫入的資料 |
| `output/qa/frontend-build.txt` | TypeScript 與 Vite 正式建置 |
| `output/qa/fresh-compose.txt`、`seed-and-health.txt` | 全新 Compose 啟動、健康檢查與 seed 重跑 |
| `output/qa/proxy-rate-limit.txt` | 來源拒絕和代理回 429 的測試 |
| `output/qa/*.png` | 桌面首頁、平板搜尋、手機詳情、主辦後台與新增市集表單 |

驗收環境為本機 Docker 與 Chromium。Git 工作區可作為交接基礎，Repository 目前無遠端設定。公開部署與其正式 HTTPS 環境由期末整合階段驗收。

## 組員仍需完成的整合

- **B** 完成攤商與商品管理、報名審核及分配，串接取消分配入口，並用兩個連線驗證同時分配。
- **C** 完成下單、庫存扣減、取貨、逾時取消與冪等請求，掛接市集及分配取消回呼。已用測試回呼驗證 A 的交易契約，實際訂單流程需在 C 完成後整合驗收。
- **D** 完成贊助、人員、器材與統計，掛接市集改期的器材容量檢查，匯入至少 10,000 筆訂單明細，與四位組員共同驗收與展示。
