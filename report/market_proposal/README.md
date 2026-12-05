# 第 6 組市集專案計畫書 LaTeX 原始檔

主檔為 `DB115-1_project_proposal_group6.tex`。

`figures` 資料夾包含 6 張 ER 圖與 2 張關聯綱要圖的 TikZ 原始碼。所有圖皆為向量繪圖，可直接編輯。ER 圖位於 PDF 第 3 至 5 頁，關聯綱要圖位於第 6、7 頁。六張 ER 圖屬於同一份模型，透過同名實體銜接，菱形的關係名稱使用英文。

在此資料夾使用 XeLaTeX 編譯兩次。

```powershell
xelatex -interaction=nonstopmode -halt-on-error DB115-1_project_proposal_group6.tex
xelatex -interaction=nonstopmode -halt-on-error DB115-1_project_proposal_group6.tex
```

本檔已在 Windows MiKTeX 26.5、XeLaTeX 環境編譯完成。使用的字型為 Times New Roman、Arial、Consolas、PMingLiU 與 Microsoft JhengHei，均以主檔前段的字型設定為準。在其他作業系統或 Overleaf 上編譯時，可將中文字型改為可用的 Noto Serif CJK TC、Noto Sans CJK TC 等字型，並重新檢查頁數與換行。

繳交檔案為另附的 PDF，依規範最多 12 面 A4。修改原始碼後請再次檢查頁數、圖文一致性與組員資料。

`修改說明.md` 記錄原稿問題、修正內容與本版採用的範圍假設，無須和計畫書一起提交。
