# 第3階段變更摘要

## 原文來源

直接讀取REPORT_BODY_CHATGPT_20261211.md的1310行完整正文及整合說明。原始檔65177 bytes及SHA-256與交接提供值一致，包內保存原始檔。移除開頭「不屬於正文」的整合說明，只將封面改為既有LaTeX版型，其姓名、學號、Repository與影片待補欄位保留。

## 必要的技術事實修正

| 位置 | 原文 | 本版及理由 | 原始證據 |
| --- | --- | --- | --- |
| 2.7 NoSQL | 成功交易由後端寫入，並加synthetic及dataset標記 | 區分正式API與合成歷史生成器。正式API在PostgreSQL提交後寫事件，只有合成生成器加入兩個標記 | backend/app/modules/orders/router.py、backend/app/modules/behavior/store.py、backend/app/final_data.py，report/handoff/results/mongo_live_observations.json |
| 3.2.7 器材配置 | 實作使用INSERT ON CONFLICT DO UPDATE | 改成依ORM主鍵查得結果分別INSERT或UPDATE，保留原交易、鎖定及容量規則 | backend/app/modules/operations/router.py::assign_equipment及save，functional_sql_trace.jsonl |
| 3.2 功能SQL | 未明示摘錄與完整ORM輸出的差別 | 增加一句說明：本節為參數化業務摘錄，完整SQL可核對交接trace。沒有改動實際查詢或業務口徑 | report/handoff/results/functional_sql_trace.jsonl |

其餘營運數字及效能數據沿用完整正文，對照既有JSON核對。Q08的中位數2.45為2.4508064516129036取兩位小數，沒有重跑分析或更改分母。

## 排版與圖表

- A4共19頁，正文約10pt、表格9.1pt，程式碼採較小等寬字體。保留完整章節、19表欄位、8項功能SQL、Q01–Q08、效能、交易、分工及四位心得待補欄位。
- 圖1–5直接使用原提案8份TikZ向量原圖，避免整頁截圖帶入舊頁碼或縮印文字。圖號1–8及章節引用已連結，新增的是交叉引用，沒有改變圖意。
- 圖7原774×536架構點陣圖在縮印時文字太小，依同一組節點、文字及連線輸出向量TikZ，原圖留存供比對。
- 圖8改用既有五次量測中位數重繪為向量PDF，值與measurements.json相同，沒有重測或挑選較好結果。
- 修復多值相依的雙箭頭缺字，使用數學向量符號。較長識別名稱允許在底線後斷行，避免右側溢出。
- 程式碼只移除空白行並保持完整區塊，沒有刪除SQL敘述或修改分析參數。小型分類表保持同頁，避免單列跨頁。較大的資料字典與驗證表可跨頁並重複表頭。
- 留白及段距經逐頁調整，沒有以空白頁湊頁數，首頁保留真實Repo與待補影片欄位。

## 版本核對

98c166d的父提交即eae7f072，兩者差異只涉及交接文件、來源快照與證據。package_context.json的source_revision指向技術定稿版，最後交接commit指向完成文件版，兩者並無資料版本衝突。

本輪新分支codex/report-typesetting-review從98c166d建立。舊report/final/final_report.tex與PDF的SHA-256逐位元相同。main沒有合併或改動，沒有代繳。

## 人工待補

影片連結、Git作者與姓名對應、分工確認、四位個別心得與AI揭露確認均維持待補，沒有依commit數推算工時或捏造內容。

## 終審指定小修

基線ec6f30a，沿用同一分支。封面網址URI保持不變，顯示字型改為可正確擷取ASCII hyphen的Arial，備援TeX Gyre Heros，已從PDF擷取完整網址。

第9頁範例後補充UTC匯出字串與實際BSON Date的區別。唯讀查驗handoff_clean_behavior.user_actions的350,032筆文件，timestamp全為BSON date。API與歷史生成器均寫入Python datetime，export_handoff_evidence.py以default=str匯出。

Q03改稱「攤位分配率與營收效率」，明示104場history-v2均已結束，Active是資料庫中的分配狀態，區分Active狀態分配比例及歷史曾分配比例。Q05補充Recency／Frequency門檻分組及Monetary用途。

27個程式碼區塊與基線完全一致，所有圖檔沒有版本差異。資料、查詢、分母、數值不變。根目錄README及備份僅查核，沒有新增上傳資料。詳見REVIEW_VALIDATION.md。
