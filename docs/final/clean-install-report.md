# 全新安裝與還原紀錄

依 [12 月 11 日原始紀錄](../../report/handoff/results/validation_summary.json) 整理，重現指令見[根目錄 README](../../README.md)。

1. clean_install_initial_uncached 使用 712382f 的 Git 封存檔、全新磁碟區，無快取建置通過。
2. 修正分頁後，clean_install 使用 eae7f072 的 Git 封存檔與全新 group6-handoff-final 專案，沿用已驗證的依賴快取。空磁碟區啟動、遷移與重複 seed 均通過。
3. 還原 PostgreSQL 及 MongoDB 備份至新資料庫。備份包含 110 場市集、7 個場地、5,385 位會員、301 個品牌、3,001 項商品、100,001 筆訂單、199,907 筆明細、2,149 筆分配及 21,481 筆庫存。auth_session 為 0。
4. MongoDB 備份含 350,000 筆歷史事件。後續展示操作會增加觀測紀錄，分析以 history-v2 篩選。Q01 至 Q08 在還原前後的 JSON 內容一致。
5. 完整還原環境 Playwright 最終輪通過 22 項。早期失敗與修正經過見[完整紀錄](../../report/handoff/10_final_validation.md)。
