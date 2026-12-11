# 期末報告與展示材料

`final_report.pdf` 為 20 頁 A4 的實際編譯結果，`final_report.tex` 是原稿。圖表沿用 `report/market_proposal/figures`，資料字典取自同目錄 schema_catalog.json，數字取自 analysis/results 與 benchmark/results。

```powershell
python scripts/build_final_report.py
xelatex -interaction=nonstopmode -halt-on-error -output-directory=report/final report/final/final_report.tex
xelatex -interaction=nonstopmode -halt-on-error -output-directory=report/final report/final/final_report.tex
```

需要 XeLaTeX、PMingLiU、Arial、Consolas 與 Microsoft JhengHei。其他作業系統可將字型改為已安裝的 CJK 字型，改後重驗頁數。額外分析保留在 GitHub，核心 19 表資料字典、五項 SQL 分析及 NoSQL pipeline 已在報告本文。

`demo_slides.tex`、`demo_slides.pdf` 是可編輯的 12 頁橫式展示投影片。`figures/system.png` 可供 COOL 的正式系統截圖，另有首頁與實測效能圖。重新產生圖和投影片需 `scripts/requirements-report.txt`。

```powershell
python scripts/build_demo_materials.py
xelatex -interaction=nonstopmode -halt-on-error -output-directory=report/final report/final/demo_slides.tex
```

心得與 YouTube 網址保留待本人補充，B/C/D 的 Git 帳號與姓名對應仍需全組確認。封面姓名學號依原正式提案取得，本文職責根據 Git 提交及已指定模組，不代寫個人經驗。
