"""Build measured charts and editable LaTeX demonstration slides."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report/final"
figures = OUT / "figures"
figures.mkdir(parents=True, exist_ok=True)
data = json.loads((ROOT / "benchmark/results/measurements.json").read_text())
measure = {r["experiment"]: r["median_ms"] for r in data["results"]}
pairs = [("Query rewrite", "01_correlated", "01_grouped"), ("Customer history", "02_existing_keys", "02_composite"),
         ("Completed history", "03_baseline", "03_partial_covering")]
fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), layout="constrained")
for ax, (title, before, after) in zip(axes, pairs):
    values = [measure[before], measure[after]]
    ax.bar(["Baseline", "Optimized"], values, color=["#87958c", "#174743"], width=.55)
    ax.set_title(title)
    ax.set_ylabel("Median execution time (ms)")
    ax.set_yscale("log")
    for i, value in enumerate(values):
        ax.annotate(f"{value:.3f}", (i, value), xytext=(0, 5), textcoords="offset points", ha="center")
    ax.set_ylim(min(values)*.5, max(values)*3)
    ax.spines[["top", "right"]].set_visible(False)
fig.savefig(figures / "performance.png", dpi=190)
plt.close(fig)
with pymupdf.open(OUT / "final_report.pdf") as report:
    architecture_page = report[1]
    bounds = pymupdf.Rect()
    for drawing in architecture_page.get_drawings():
        bounds |= drawing["rect"]
    architecture_page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=bounds+(-12, -12, 12, 12)).save(figures / "architecture.png")

slides = [
    ("集日｜市集營運與攤商管理", "第 6 組\\\\ PostgreSQL 與 MongoDB 的交易、行為與營運分析。\\\\真實程式與可還原的合成資料集。"),
    ("從報名到取貨", "主辦開場、攤商申請、核准與分配、上架、預訂、現場付款取貨。\\\\同一帳號可有多角色，後端重新驗證權限和所有權。"),
    ("資料庫如何分工", "PostgreSQL 保存 19 張業務表與登入技術表。\\\\MongoDB 保存搜尋、查看及已提交的交易觀測。\\\\FastAPI 透過 SQLAlchemy 與共用 PyMongo client 連接。"),
    ("資料模型與歷史", "複合主鍵表示當場庫存、訂單明細及資源關係。\\\\FK RESTRICT 和狀態保留歷史。\\\\成交價快照、完成與取消時間由約束及交易維持。"),
    ("兩位顧客同時下單", "展示兩個獨立瀏覽器 context。\\\\鎖定市集、分配與庫存後重讀可售量。\\\\最後一件只有一筆成功，其餘 409。\\\\取消補回一次，付款取貨完成保留成交紀錄。"),
    ("器材與跨模組交易", "以整場活動日期保留器材。\\\\活動改期沿用同一 Session 驗證容量。\\\\取消活動或攤位時，C 的待處理訂單和回補一起提交。"),
    ("行為紀錄的實際用途", r"搜尋零結果、開商品資訊、成功下單及完成。\\BSON UTC 時間，分析轉臺北時間。\\event\_id 唯一去重，交易成功後才寫。\\MongoDB 離線時主要業務繼續。"),
    ("資料規模與真實性", "100,001 筆訂單、200,011 筆明細。\\\\3,003 商品、301 攤商、5,305 會員。\\\\350,000 筆合成行為及實際瀏覽事件。\\\\公開場地事實與合成交易明確標示。"),
    ("八項營運分析", "市集績效、商品排行、攤位效率、尖峰與取消。\\\\顧客活躍分群、搜尋缺口、行為時段。\\\\跨資料庫商品瀏覽成交比。\\\\所有查詢與 JSON、CSV 結果可重現。"),
    ("五次實測與查詢優化", r"\begin{center}\includegraphics[width=.93\linewidth,height=.65\textheight,keepaspectratio]{figures/performance.png}\end{center}"),
    ("驗收與還原", r"最終 86 項 PostgreSQL／MongoDB pytest 與 22 項瀏覽器測試通過。\\資料品質、八項分析與備份還原核對一致。\\pg\_dump、mongodump、SHA-256 與乾淨安裝。"),
    ("分工、心得與重現", "A 共用系統與市集，B 攤商與攤位，C 庫存與交易，D 營運與報表。\\\\請各組員補自己的學習與困難。\\\\github.com/Alanchou888/group6-market\\\\先讀 README，依 runbook 重現交易與效能。"),
]
header = r"""% !TEX program = xelatex
\documentclass[20pt]{extarticle}
\usepackage[a4paper,landscape,margin=1.6cm]{geometry}
\usepackage{fontspec,xeCJK,xcolor,graphicx,hyperref}
\setmainfont{Arial}\setCJKmainfont{Microsoft JhengHei}
\definecolor{ink}{HTML}{174743}
\pagecolor[HTML]{F5F0E6}\color{ink}
\setlength{\parindent}{0pt}\setlength{\parskip}{12pt}
\pagestyle{plain}
\begin{document}
"""
body = []
for i, (title, content) in enumerate(slides):
    image = {0: "home", 2: "architecture", 4: "system"}.get(i)
    if image:
        content += r"\begin{center}\includegraphics[width=.88\linewidth,height=.46\textheight,keepaspectratio]{figures/"+image+r".png}\end{center}"
    body.append(("\\clearpage\n" if i else "")+"{\\Huge\\bfseries "+title+"}\\par\\vspace{1cm}\n"+content)
(OUT / "demo_slides.tex").write_text(header+"\n".join(body)+"\n\\end{document}", encoding="utf-8")
