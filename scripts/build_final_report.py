"""Build a reproducible final-report source from measured artifacts and the existing diagrams."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report/final"
OUT.mkdir(parents=True, exist_ok=True)


def esc(value):
    result = str(value)
    for char, replacement in [("\\", r"\textbackslash{}"), ("_", r"\_"), ("%", r"\%"), ("&", r"\&"), ("#", r"\#")]:
        result = result.replace(char, replacement)
    return result


def code(source):
    return "\\begin{lstlisting}\n"+source.strip()+"\n\\end{lstlisting}\n"


def page(title, body):
    return r"\clearpage\section*{" + title + "}\n" + body + "\n"


catalog = json.loads((ROOT / "report/market_proposal/schema_catalog.json").read_text(encoding="utf-8"))
stats = json.loads((ROOT / "analysis/results/data_statistics.json").read_text(encoding="utf-8"))
summary = json.loads((ROOT / "analysis/results/summary.json").read_text(encoding="utf-8"))[0]
measure = json.loads((ROOT / "benchmark/results/measurements.json").read_text(encoding="utf-8"))
parts = [r"""% !TEX program = xelatex
\documentclass[11pt,a4paper]{article}
\usepackage[a4paper,margin=1.55cm]{geometry}
\usepackage{fontspec,xeCJK,booktabs,tabularx,array,graphicx,tikz,hyperref,listings,enumitem}
\usetikzlibrary{shapes.geometric,arrows.meta,calc,positioning}
\setmainfont{Times New Roman}
\setCJKmainfont{PMingLiU}[AutoFakeBold=2]
\setCJKsansfont{Microsoft JhengHei}
\setmonofont{Consolas}[Scale=.85]
\hypersetup{hidelinks}
\setlength{\parskip}{4pt}
\setlength{\parindent}{1.8em}
\emergencystretch=3em
\renewcommand{\baselinestretch}{1.08}
\lstset{basicstyle=\ttfamily\footnotesize,breaklines=true,columns=fullflexible,keepspaces=true,showstringspaces=false,frame=single,rulecolor=\color{black!20}}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}
\newcommand{\rel}[1]{\nolinkurl{#1}}
\newcommand{\mrel}[1]{\text{\texttt{\detokenize{#1}}}}
\usepackage{amsmath,xcolor}
\setlist{nosep,leftmargin=1.5em}
\begin{document}
\begin{center}
{\Large 資料庫管理（115-1）期末完整報告}\par\bigskip
{\LARGE\bfseries 集日｜市集營運與攤商管理系統}\par\bigskip
第 6 組\par
b13701136 周世倫\quad b13705051 周孟承\par
b13705054 陳允直\quad b13705057 黃妍僖\par\medskip
\url{https://github.com/Alanchou888/group6-market}\par
YouTube 展示影片連結：待組員錄製與補入\par
實驗日期 2026 年 12 月 11 日
\end{center}
\section*{1 系統分析}
集日供市集主辦人員、攤商、消費者與工作人員共用。每場活動綁定場地與日期，攤商申請核准後分配攤位，再依當場備貨量接單。消費者在預訂後十分鐘內現場付款取貨，取消或逾時由同一筆交易補回庫存。主辦端安排贊助、人員及器材，依成交結果決定資源投入。

一個帳號可以兼具多種角色，前端切換工作區，後端每次重新驗證角色和資源擁有者。公開註冊僅授予 Customer。Vendor 維護自己品牌、商品與庫存，Staff 查本人工作，Organizer 維護與查詢整體營運。

資料分析直接連接資料庫，SQL 使用定點金額與歷史成交價，MongoDB 保存搜尋與瀏覽事件，兩者共同支持營運判斷。書面所用數據皆為實際執行的合成資料結果，呈現查詢方法與資料特徵。
"""]
parts[0] += r"\begin{center}\includegraphics[width=.85\linewidth,height=.27\textheight,keepaspectratio]{figures/system.png}\end{center}"
parts.append(page("1.1 業務流程與系統架構", r"""
主辦建立場地、活動與時段，依序切換 Planning、Applying、Ready、Ongoing、Finished。可進行狀態可取消。攤商在報名期間申請，主辦審核並分配。Active 分配才能上架，商品必須屬相同品牌。Customer 預訂同攤位商品，攤商確認付款取貨後轉 Completed。歷史申請、訂單與分配以狀態保留。

\begin{center}
\begin{tikzpicture}[node distance=1.3cm, every node/.style={draw,align=center,rounded corners=2pt,minimum height=1cm,font=\small}]
\node (browser) {React + TypeScript\\多個獨立瀏覽器 context};
\node[below=of browser] (api) {nginx / REST JSON\\FastAPI 認證與 A、B、C、D、E};
\node[below left=1.4cm and .2cm of api] (pg) {SQLAlchemy 連線池\\PostgreSQL 17\\交易、庫存、角色};
\node[below right=1.4cm and .2cm of api] (mongo) {共用 PyMongo client\\MongoDB 8.0.17\\搜尋、瀏覽、成功事件};
\node[below=of pg] (expiry) {Order Expirer\\十分鐘逾時取消};
\node[below=of mongo] (analysis) {Analysis / Benchmark\\分析者直接讀資料庫};
\draw[-{Latex}] (browser)--node[right,draw=none]{HTTP API}(api);
\draw[-{Latex}] (api)--(pg);\draw[-{Latex}] (api)--(mongo);
\draw[-{Latex}] (expiry)--(pg);\draw[-{Latex}] (analysis)--(mongo);
\draw[-{Latex}] (analysis)--(pg);
\end{tikzpicture}
\end{center}
Cookie 為 HttpOnly、SameSite=Lax，伺服器以摘要保存登入 session，停用或改密碼會撤銷。寫入驗證來源，SQL 使用綁定參數。瀏覽器不直接連到資料庫，MongoDB 亦未對外開 port。

前端以米白底色與共用版型組成，公開市集提供搜尋、詳情和商品預訂。會員、攤商、工作人員與主辦工作區分別呈現本人授權的操作，所有資料經 API 寫入。
"""))
for title, names in [("2.1 ER Diagram：會員與活動", ["er_accounts", "er_events"]), ("2.1 ER Diagram：攤位與商品", ["er_registration", "er_products"]), ("2.1 ER Diagram：交易與營運", ["er_sales", "er_resources"])]:
    body = "課堂 ER 符號沿用提案，矩形為實體、菱形為關係、橢圓為屬性，主鍵有底線。分圖的相同實體代表同一張表。\n"
    for name in names:
        body += r"\begin{center}\resizebox{.94\linewidth}{!}{\input{../market_proposal/figures/"+name+r".tex}}\end{center}"+"\n"
    parts.append(page(title, body))
for name in ["schema_registration", "schema_sales_resources"]:
    parts.append(page("2.2 Relational Schema Diagram", "業務表共 19 張。FK 的 ON DELETE、ON UPDATE 皆 RESTRICT，保留被交易參考的歷史資料。圖中的欄位名稱對應實作 snake\\_case。\n"+r"\begin{center}\resizebox{\linewidth}{!}{\input{../market_proposal/figures/"+name+r".tex}}\end{center}"+"\n技術表 auth\\_session 另存 token 摘要、user\\_id 與 expires\\_at，alembic\\_version 保存目前 revision。MongoDB 文件以 event\\_id 與 UTC timestamp 識別事件，沒有關聯式 FK。"))
for offset, end in [(0, 5), (5, 10), (10, 14), (14, 19)]:
    body = "欄位除明列 NULL 外皆 NOT NULL。所有 FK 的 ON UPDATE 與 ON DELETE 為 RESTRICT。金額 numeric 排除負數及 NaN。\n"
    for name, meaning, fields in catalog[offset:end]:
        body += r"\subsection*{"+esc(name+" "+meaning)+"}\n{\\fontsize{7.4}{9}\\selectfont\n"
        body += r"\begin{tabularx}{\linewidth}{p{3cm}p{2.1cm}p{2cm}p{2.3cm}Y}\toprule 欄位 & 意義 & 型別 & 鍵 & 預設／值域／限制 \\\midrule"+"\n"
        for field, label, typ, key, domain in fields:
            body += " & ".join(esc(s).replace(r"\_",r"\_\allowbreak ") for s in [field.lower(), label, typ, key, domain])+r" \\"+"\n"
        body += r"\bottomrule\end{tabularx}}"+"\n"
    if end == 19:
        body += r"""
\subsection*{技術表}
\small auth\_session 的 token\_digest 為 varchar(64) PK，user\_id 為 bigint FK 指向 app\_user，expires\_at 為 timestamptz，三者均 NOT NULL。登入摘要與到期時間支援撤銷及清理，FK 為 RESTRICT。alembic\_version 的 version\_num 為 varchar(32) PK、NOT NULL，用於遷移版本，兩者均不列入 19 張業務表。\normalsize
"""
    parts.append(page("2.3 Data Dictionary", body))
parts.append(page("2.4 正規化、限制與歷史策略", r"""
\textbf{1NF 與候選鍵。}使用者角色獨立為 user\_role，營業時段獨立 event\_session。單欄代號為各實體的候選鍵。vendor\_profile 的 user\_id 也是候選鍵。booth 的 (market\_id,booth\_no)、booth\_application 的 (vendor\_id,market\_id)、customer\_order 的 (user\_id,request\_token) 也是候選鍵，email 的唯一性按 lower(email) 定義。

\textbf{2NF 與 3NF。}inventory 的 (assignment\_id,product\_id) 決定 stocked\_qty、remaining\_qty、selling\_price 與狀態，單一商品不能決定當場所售價格。order\_item 的 (order\_id,product\_id) 決定單價快照與數量。event\_sponsor、staff\_assignment、event\_equipment 的數量、內容或職務均屬整個關係，未將品牌或場地名稱重複存在交易明細。

product\_category 的 category\_name 也是候選鍵。event\_session 的 (market\_id,session\_date,start\_time) 為額外候選鍵。其餘單欄主鍵均決定該表其餘屬性，關係表的全部複合主鍵決定其非鍵屬性。user\_role 只有兩個鍵屬性。

\textbf{BCNF 與 4NF。}依本次明定業務語意，多數單表的非平凡 FD 由候選鍵決定。角色集合被拆為獨立關係，沒有把一個會員的不同角色與品牌／訂單組成笛卡兒積。沒有證據支持其他獨立非平凡 MVD，故限定於目前已明定的相依關係判讀，未對未知規則無條件宣稱 4NF。

\textbf{冗餘取捨。}total\_amount 是跨明細可推導的聚合，remaining\_qty 是備貨減去 Pending 與 Completed 的數量。它們使下單與列表能快速查驗，必須靠同一交易和資料品質腳本維持一致。成交 unit\_price 是歷史事實，商品後來改價不應改寫該快照。狀態依附相應實體或關係，屬於正常非鍵屬性。

\textbf{條件唯一與日期。}booth\_assignment 的 application\_id、booth\_id 只在 Active 時分別唯一，取消後的新分配以新主鍵保留歷史。這是狀態條件下的限制，無法作全表一般 FD。場地日期 daterange 排斥重疊，時段用 tsrange 防重疊，trigger 重驗活動日期與申請截止。Completed／Cancelled 各自必須有對應時間，且不早於下單時間。

\textbf{刪除與權限。}交易、會員與商品以取消或停用保留，FK RESTRICT 阻止連帶破壞。D 的尚可編輯配置關係可解除，已結束的配置供查詢。密碼使用 Argon2id，角色在每次受保護操作中查 PostgreSQL，Vendor 僅能處理自己的分配和商品。
"""))
functional = (ROOT / "docs/functional-sql.md").read_text(encoding="utf-8")
blocks = functional.split("```sql\n")[1:]
for start in [0, 4]:
    body = "等價 SQL 使用綁定參數，角色與狀態由同一 Session 驗證。以下步驟在各 API 的交易中一起完成，錯誤時 rollback。完整服務位置與前置驗證見 docs/functional-sql.md。\n"
    for index, block in enumerate(blocks[start:start+4], start+1):
        titles = ["公開市集搜尋", "Vendor 申請市集", "Organizer 核准後分配", "Customer 下單與扣庫存",
                  "取消及庫存回補", "Vendor 確認付款取貨", "Organizer 配置器材", "背景逾時取消"]
        notes = ["日期篩選採交集，訪客排除 Planning，列表分頁另查總筆數。",
                 "持市集鎖驗證 Applying 與申請期間，品牌從登入者追溯；同品牌同場衝突回 409。",
                 "依市集、申請、攤位取鎖，持鎖後驗 Approved、Open 及同場；條件唯一索引保護最後防線。",
                 "先驗 request_token，再依市集、分配、庫存排序取鎖。持鎖驗營業時段與餘量，明細快照和總額一起 commit。",
                 "先鎖市集、分配、訂單與庫存，只對 Pending 改終態和回補，重送保留原時間。",
                 "持鎖以資料庫時間重核十分鐘期限；逾時先取消回補，Completed 再送回原訂單。",
                 "先鎖市集與器材，再依日期區間掃描最大同日需求。超容量回 409，整筆 rollback。",
                 "候選列仍需按市集、分配、訂單重鎖後核對。C 的共同取消函式在同交易回補，MongoDB 成功事件另於 commit 後記錄。"]
        body += r"\subsection*{"+titles[index-1]+"}\n"+esc(notes[index-1])+"\n"+code(block.split("```",1)[0])
    parts.append(page("3.1 使用者功能與實際 SQL", body))
for names in [["Q01_market_performance", "Q02_product_ranking", "Q03_booth_utilization"], ["Q04_hourly_orders", "Q05_customer_rfm"]]:
    body = "資料中金額僅計 Completed。以下查詢實際在展示資料庫成功執行，CSV、JSON 保存在 analysis/results。\n"
    for name in names:
        body += r"\subsection*{"+esc(name)+"}\n"+code((ROOT / f"analysis/{name}.sql").read_text())
        body += "結果共 "+str(summary[name]["rows"])+" 列，首列摘要為 "+esc(str(summary[name]["top"][0]))+"。\n"
    parts.append(page("3.2 營運分析與實測結果", body))
body = "Q06 按搜尋字詞彙總次數、distinct session 與零結果比，供招商及搜尋改善。Q07 把 BSON UTC 時間以 Asia/Taipei 轉成星期與小時，決定通知或維護時段。\n"
for name in ["Q06_search_demand", "Q07_activity_time"]:
    body += code((ROOT / f"analysis/{name}.json").read_text())
    body += esc(str(summary[name]["top"][0]))+"\n\n"
body += "Q08 先由 MongoDB 統計 2025 年 UTC 視窗的商品瀏覽次數，再以 PostgreSQL 的相同視窗 Completed 明細按商品計數，左連瀏覽結果。定義為完成訂單數除瀏覽事件數；沒有瀏覽的商品比值為 NULL。不同生成來源沒有使用者層級歸因，故只提供瀏覽成交比。結果為 "+str(summary["Q08_order_view_ratio"]["rows"])+" 個商品。\n"
parts.append(page("3.3 NoSQL 與跨資料庫分析", body))
body = "相同資料集與參數，每種配置暖機一次，正式 EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) 五次。\n"
body += r"\begin{tabularx}{\linewidth}{Yrrr}\toprule 實驗 & 中位 ms & 平均 ms & 標準差 ms \\\midrule"+"\n"
for row in measure["results"]:
    body += esc(row["experiment"])+f" & {row['median_ms']:.3f} & {row['mean_ms']:.3f} & {row['stddev_ms']:.3f}"+r" \\"+"\n"
body += r"\bottomrule\end{tabularx}"+"\n"
body += r"\begin{center}\includegraphics[width=.85\linewidth,height=3.8cm,keepaspectratio]{figures/performance.png}\end{center}"+"\n"
body += "MongoDB 同一搜尋 aggregation 以 natural 與索引 hint 各實測五次，中位時間從 84 ms 降至 2 ms，documents examined 由 350,004 降為 1,471。兩種結果逐列相等，完整 executionStats 保存在 benchmark/results。\n"
body += "相關子查詢與預先聚合經逐列相等驗證。高頻顧客依成交量最大選定，複合索引依 user\\_id 篩選與 order\\_time、order\\_id 降冪排序，透過 0003 加到正式 schema。部分 covering 索引僅作實驗，保留在交易 rollback 中，避免額外寫入負擔。PK、UNIQUE 全程保留。低頻顧客的原有複合唯一鍵已可快速查找，高頻個案效益較顯著。\n"
body += "JOIN 的預設 optimizer 與強制 Nested Loop、Hash、Merge 分別保存，強制項目為教學對照。原始計畫包含 actual rows、loops、Scan、Join 和 shared buffers，完整記錄在 benchmark/results。實驗環境為 Windows Docker Desktop Linux 容器，資料在 VM 快取中。\n"
parts.append(page("3.4 Query Optimization 與 Indexing", body))
body = "\n".join([f"{esc(name)} 共 {count} 筆。" for name, count in stats["postgresql"].items()])
parts.append(page("3.5 資料、交易與驗收", body + r"""

MongoDB 合成行為共 350,000 筆。花博場地與地址參考農業部公開資料，所有交易、顧客、品牌與日期均合成。固定亂數種子及偏態分布避免完全均勻生成。資料品質腳本檢查金額、狀態時間、營業時段、庫存、分配、攤商、器材及 MongoDB 引用，第一輪皆零違規。

下單鎖定市集 FOR SHARE、分配與按商品代號排序的庫存。取消或取貨再鎖訂單，A 的市集取消和 B 的分配取消接用 C 同一 Session。A 持市集 FOR UPDATE 後，D 在同交易中驗器材容量。相同資源依主鍵排序，降低反向鎖定造成的 deadlock。資料庫鎖於 commit／rollback 釋放。

基準測試 81 項 PostgreSQL pytest、22 項 Chromium E2E 通過。追加 MongoDB 與固定資料分析後，全套 86 項 pytest 通過，涵蓋匿名、登入、BSON 時間、去重、拒絕偽造交易事件、MongoDB 離線仍成功下單、失敗訂單與完成事件。交易測試用獨立連線與 barrier／持鎖同步驗證最後一件商品、重送 token、取消與完成競爭、器材容量及整筆回滾。瀏覽器測試用多 context 同時送出，驗 201 與 409 並對帳成交。

備份 pg\_dump 與 mongodump 分別保存交易及行為，SHA-256 與版本寫入 manifest。還原到全新的 PostgreSQL 與空 MongoDB namespace，重新執行品質與八項分析，筆數一致且 alembic check 沒有模型差異。auth\_session 的登入摘要從備份排除。
"""))
parts.append(page("4 分工資訊與 5 個別心得", r"""
\begin{tabularx}{\linewidth}{lY}\toprule 模組 & 工作及提交紀錄 \\\midrule
A & 周世倫，帳號、多角色、場地、市集、時段、共用架構與首次交接。GitHub Alanchou888。\\
B & 攤商、商品、申請、攤位與歷史分配。提交作者 Lynn903221，姓名對應待組員確認。\\
C & 庫存、訂單、取貨、取消、逾時與 A/B 回呼。提交作者 wan，姓名對應待組員確認。\\
D & 贊助、工作指派、器材容量、報表與跨模組整合。提交作者 LeoChou2005，姓名對應待組員確認。\\
E 最終整合 & 本分支新增 MongoDB、資料生成、分析、效能量測、備份還原、文件與展示準備。\\\bottomrule
\end{tabularx}

以上職責由實際 Git 紀錄與原分工文件核對。原提案四位組員姓名學號列於封面，B/C/D 的姓名與帳號對應以及實際共同貢獻請組員最後確認。

\subsection*{周世倫 b13701136}
待本人撰寫在架構、資料庫與整合中學到的內容及遇到的困難。
\subsection*{周孟承 b13705051}
待本人補入心得。
\subsection*{陳允直 b13705054}
待本人補入心得。
\subsection*{黃妍僖 b13705057}
待本人補入心得。

\subsection*{展示影片及繳交}
10 至 15 分鐘的旁白稿、時間表、操作手冊與問答放在 docs/final。由組員錄製真人講解、上傳 YouTube 後，補入封面連結。提交前核對 FINAL\_CHECKLIST.md，最後一次回歸結果與所有實測資料以分支檔案為準。
"""))
parts.append("\\end{document}\n")
source = "\n".join(parts).replace(r"\begin{tabularx}", r"\par\smallskip\noindent\begin{tabularx}").replace(r"\end{tabularx}", r"\end{tabularx}\par\smallskip")
(OUT / "final_report.tex").write_text(source, encoding="utf-8")
print("Report source generated", len(parts)-2, "page sections")
