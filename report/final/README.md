# 集日｜v2 正式報告與錄影素材

[20 頁報告](final_report.pdf) · [25 頁簡報](demo_slides.pdf) · [逐頁旁白](../../docs/final/video-script.md) · [當日操作](../../docs/final/demo-runbook.md) · [摘要](../../docs/final/summary.txt) · [系統截圖](figures/system.png)

報告採用組員提供的 v2 PDF。分工在第 19 頁，四人心得在第 20 頁。實際影片上傳後，在 final_report.tex 找到兩處 YouTube 待補文字並換成網址，重新編譯後檢查首頁和末頁。錄影稿按 14 分 25 秒規劃，操作時請切到真實系統。

## 編譯

直接編輯此目錄的 final_report.tex 或 demo_slides.tex。使用 XeLaTeX 與 Windows 的 PMingLiU、Arial、Consolas、Microsoft JhengHei。從專案根目錄執行以下命令，各自會在暫存目錄編譯兩次再更新 PDF。

```powershell
python scripts/build_final_report.py
python scripts/build_demo_materials.py
```

也可以在兩份 tex 所在的目錄分別執行兩次 xelatex final_report.tex 和 xelatex demo_slides.tex。保留 figures 子目錄。封面圖、原始 ERD、Schema、架構圖和效能圖都在此處。

## 頁面與證據

| 投影片 | 展示內容 | 對照位置 |
| --- | --- | --- |
| 1 至 4 | 系統動機與雙前端操作 | 報告第 1 節、scripts/prepare_demo.py |
| 5 至 14 | 系統架構、MongoDB 文件與索引、六張 ER 分圖、兩張關聯綱要 | 圖 7、報告 2.7、圖 1 至 5 |
| 15 至 16 | 正規化與限制 | 報告 2.4、2.5 |
| 17 至 19 | 來源與 Q01 至 Q08 | backups/manifest.json、analysis/results |
| 20 至 21 | 五次量測中位數 | 報告圖 8、benchmark/results |
| 22 至 23 | 交易與驗收 | 報告 3.5、3.6、report/handoff/results |
| 24 至 25 | 分工心得與未來規劃 | 報告第 4、5 節。第 25 頁為提案，尚未實作。 |
