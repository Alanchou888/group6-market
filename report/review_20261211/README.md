# 第3階段書面審稿版本

這份報告從使用者提供的完整Markdown正文轉成LaTeX，沒有依聊天摘要重建正文。請先審閱final_report.pdf，修正時編輯final_report.tex。原文及整合後Markdown一併保留，可核對內容。

本版是19頁A4，含原始ERD、關聯綱要、完整19表資料字典、正規化、NoSQL、8項業務功能與Q01–Q08、效能與交易實測、分工及待補心得。原來report/final/final_report.tex及PDF沒有覆寫。

## 編譯

使用XeLaTeX，需fontspec、xeCJK、TikZ、longtable、listings、titlesec、caption、needspace等套件。Windows已用MiKTeX實際編譯，解壓源檔包後在同目錄執行：

```powershell
xelatex -interaction=nonstopmode -halt-on-error final_report.tex
xelatex -interaction=nonstopmode -halt-on-error final_report.tex
```

也可執行compile.ps1，Linux/macOS可執行`sh compile.sh`。不依賴Repository外部圖檔，不需Pandoc、Python、資料庫或shell escape。Windows優先用PMingLiU、Microsoft JhengHei、Times New Roman及Consolas。缺少這些字型時，改用TeX環境的Fandol、TeX Gyre Termes及Latin Modern Mono。跨平台替代字型的頁數需重新核對，本輪的解壓編譯驗證在同台Windows完成。

圖1–5直接包含原始TikZ原圖，圖7以相同架構重繪成向量TikZ，圖8從既有實測JSON輸出向量PDF。原始點陣圖保留在figures供比對。圖1–8有自動圖號及交叉引用，正文主要章節沿用1至5、子章節及Q01–Q08標示。

## 版本與資料

正文原檔65177 bytes，SHA-256為AA32F826846CE3FE8F0605DF49D1E02DAC2587696BFA1B85530EE442AC0D36AC。

eae7f072f9455fd12872ce369d1a9f5278164c87為已驗證技術版。98c166d1b7ea73fadc55881288d43d4101a91273是其直接子提交，補齊交接文件與證據，沒有更改backend、frontend、analysis、benchmark或backups。本輪沿用這一版資料與指標，沒有重新生成資料、執行分析查詢或變更Schema。

歷史營運結果及89項pytest、22項Playwright為第2階段既有實測，本輪只核對原始結果檔與正文，不宣稱重新執行這些功能測試。第3階段實際新執行的是排版、PDF檢查、字型與版面檢查、原文及舊報告hash核對、源包解壓編譯。

## 尚待補入

- 真實YouTube影片網址，首頁與文末已有待補欄位。
- Git帳號與組員姓名、學號的最後對應及分工確認。
- 四位組員本人撰寫的心得。
- AI協作揭露的最後確認。

CHANGES.md列出內容與排版改動理由，VALIDATION.md及validation.json記錄本輪驗證。這版未合併main、未代繳。

終審小修及遠端README／備份查核見REVIEW_VALIDATION.md。
