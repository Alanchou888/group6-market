# 終審小修驗證

## 本輪實際結果

從ec6f30a修訂，19頁直式A4。XeLaTeX兩次編譯成功，缺字、Overfull box、未解析引用、字型及hyperref警告均為0。封面完整網址可擷取為https://github.com/Alanchou888/group6-market，hyphen為U+002D，URI保持相同。PDF字型均嵌入。

第1、9、10、14、16頁重新渲染目視檢查，無裁切、重疊或溢出。其餘14頁渲染像素與ec6f30a一致。頁碼1至19、A4尺寸、內容未出界均逐頁程式查核。

27個程式碼區塊逐一與基線比較完全一致，圖檔在Git中沒有差異，未改資料、查詢口徑、分母及實測數字。原始Markdown的65177 bytes及SHA-256保持不變。VALIDATION.md的第3階段檢查仍保留，本文件及validation.json補記終審小修結果。

## MongoDB型別及匯出

唯讀檢查現有隔離還原環境group6-handoff-final-api-1。實際配置為handoff_clean_behavior.user_actions，350032筆文件的timestamp型別全為BSON date。此總量包含350000筆歷史及後續Demo觀測，沒有變更正文歷史資料量。原分析名稱history_v2_behavior維持不變。

BehaviorStore.record寫入datetime.now(timezone.utc)，final_data.py亦傳入UTC datetime。scripts/export_handoff_evidence.py的save使用json.dumps(default=str)，因此交接JSON顯示UTC字串。報告已在實際文件範例後說明。

## GitHub獨立核實

直接以GitHub已提交的固定commit下載內容進行唯讀查核，沒有新增上傳備份或資料。兩個分支根目錄README均有系統簡介、Docker安裝、帳號與操作示例，並含prepare_demo.py的展示流程。

交接分支codex/report-typesetting-review的兩份備份已在遠端，與本機逐位元相同。main也包含兩份備份，版本較舊，不可混為同一資料集。每份雜湊均與該分支遠端manifest相符。交接ZIP不必再包原始資料備份。

| 分支 | 路徑 | bytes | SHA-256 |
| --- | --- | ---: | --- |
| main | backups/postgresql.dump | 4466053 | `7367da12d0910663c84c6189e435ba9ebab793461495aeb1ba77bf94259a3599` |
| main | backups/mongodb.archive.gz | 7225706 | `b033ce7c37a889e919c644671f1978c4cd13d5bcc423097d390cc42ffae2c351` |
| codex/report-typesetting-review | backups/postgresql.dump | 5015536 | `20d88305aa543a64ae135a50c9dfe9bf5abd4e2d4678e1a829368d2b2c866b84` |
| codex/report-typesetting-review | backups/mongodb.archive.gz | 14339274 | `60a7d1de73d451ed69c2ef16c4d98806c514c4889af541d0c0d460dfbfc51c4c` |

完整固定commit、README雜湊、備份遠端及本機比對結果見remote_verification.json。本機路徑為本工作樹根目錄backups/postgresql.dump及backups/mongodb.archive.gz。

## 交付狀態

影片網址、分工與Git帳號對應、本人心得、AI揭露保留待人工確認。未合併main，未代繳，未重跑資料生成、分析或效能量測。

新版源檔ZIP已解壓至獨立目錄，連續兩次XeLaTeX編譯成功，19頁文字與交付PDF逐頁相同。
