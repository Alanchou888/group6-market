from pathlib import Path
import json
import re
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'report' / 'market_proposal'
FIG = SRC / 'figures'
FIG.mkdir(parents=True, exist_ok=True)


def esc(s):
    return str(s).replace('\\', r'\textbackslash{}').replace('_', r'\_').replace('&', r'\&').replace('%', r'\%').replace('#', r'\#')


def code(s):
    return r'\texttt{' + esc(s) + '}'


# name, meaning, type, keys, domain or local check. All columns are NOT NULL
# unless their dictionary constraint explicitly includes NULL.
TABLES = [
('APP_USER', '使用者', [
 ('User_id','使用者代號','bigint','PK','自動產生'),
 ('User_name','使用者姓名','varchar(50)','','非空白'),
 ('Email','登入信箱','varchar(100)','UQ','忽略大小寫後唯一'),
 ('Password_hash','密碼雜湊','varchar(255)','','僅保存雜湊值'),
 ('Status','帳號狀態','varchar(15)','','Active, Inactive')]),
('USER_ROLE', '使用者角色', [
 ('User_id','使用者代號','bigint','PK, FK APP_USER',''),
 ('Role','角色名稱','varchar(20)','PK','Customer, Vendor, Staff, Organizer')]),
('VENDOR_PROFILE', '攤商品牌', [
 ('Vendor_id','攤商代號','bigint','PK','自動產生'),
 ('User_id','帳號擁有者','bigint','FK APP_USER, UQ',''),
 ('Brand_name','品牌名稱','varchar(50)','','非空白'),
 ('Description','品牌介紹','varchar(500)','','NULL'),
 ('Phone','聯絡電話','varchar(20)','','非空白'),
 ('Status','攤商狀態','varchar(15)','','Active, Inactive')]),
('VENUE', '活動場地', [
 ('Venue_id','場地代號','bigint','PK','自動產生'),
 ('Venue_name','場地名稱','varchar(100)','','非空白'),
 ('Postal_code','郵遞區號','varchar(6)','','NULL'),
 ('Address','場地地址','varchar(200)','','非空白'),
 ('Status','場地狀態','varchar(15)','','Active, Inactive')]),
('MARKET_EVENT', '市集活動', [
 ('Market_id','市集代號','bigint','PK','自動產生'),
 ('Venue_id','舉辦場地','bigint','FK VENUE',''),
 ('Market_name','市集名稱','varchar(100)','','非空白'),
 ('Description','活動介紹','varchar(1000)','','NULL'),
 ('Start_date','活動開始日','date','',''),
 ('End_date','活動結束日','date','','不早於 Start_date'),
 ('Application_start','開放申請時間','timestamptz','',''),
 ('Application_end','申請截止時間','timestamptz','','不早於 Application_start'),
 ('Status','市集狀態','varchar(20)','','Planning, Applying, Ready, Ongoing, Finished, Cancelled')]),
('EVENT_SESSION', '市集營業時段', [
 ('Session_id','時段代號','bigint','PK','自動產生'),
 ('Market_id','所屬市集','bigint','FK MARKET_EVENT',''),
 ('Session_date','營業日期','date','',''),
 ('Start_time','開始時間','time','',''),
 ('End_time','結束時間','time','','大於 Start_time')]),
('BOOTH', '市集實體攤位', [
 ('Booth_id','攤位代號','bigint','PK','自動產生'),
 ('Market_id','所屬市集','bigint','FK MARKET_EVENT','UQ(Market_id, Booth_no)'),
 ('Booth_no','市集內攤位編號','varchar(20)','','非空白'),
 ('Area','所在區域','varchar(50)','','NULL'),
 ('Rental_fee','整場市集租金','numeric(10,2)','','大於等於 0'),
 ('Status','是否可供使用','varchar(15)','','Open, Closed')]),
('BOOTH_APPLICATION', '攤商申請', [
 ('Application_id','申請代號','bigint','PK','自動產生'),
 ('Vendor_id','申請攤商','bigint','FK VENDOR_PROFILE','UQ(Vendor_id, Market_id)'),
 ('Market_id','申請市集','bigint','FK MARKET_EVENT',''),
 ('Apply_time','申請送出時間','timestamptz','',''),
 ('Application_note','申請說明與需求','varchar(500)','','NULL'),
 ('Status','審核狀態','varchar(20)','','Pending, Approved, Waitlisted, Rejected, Cancelled')]),
('BOOTH_ASSIGNMENT', '實際攤位分配', [
 ('Assignment_id','分配紀錄代號','bigint','PK','自動產生'),
 ('Application_id','對應申請','bigint','FK BOOTH_APPLICATION','Active 時唯一'),
 ('Booth_id','分配的實體攤位','bigint','FK BOOTH','Active 時唯一'),
 ('Assigned_time','分配時間','timestamptz','',''),
 ('Status','分配狀態','varchar(15)','','Active, Cancelled')]),
('PRODUCT_CATEGORY', '商品分類', [
 ('Category_id','分類代號','bigint','PK','自動產生'),
 ('Category_name','分類名稱','varchar(50)','UQ','非空白')]),
('PRODUCT', '商品主檔', [
 ('Product_id','商品代號','bigint','PK','自動產生'),
 ('Vendor_id','所屬攤商','bigint','FK VENDOR_PROFILE',''),
 ('Category_id','商品分類','bigint','FK PRODUCT_CATEGORY',''),
 ('Product_name','商品名稱','varchar(100)','','非空白'),
 ('Description','商品說明','varchar(500)','','NULL'),
 ('Base_price','建議基本售價','numeric(10,2)','','大於等於 0'),
 ('Status','商品狀態','varchar(15)','','Active, Inactive')]),
('INVENTORY', '每次設攤的商品與庫存', [
 ('Assignment_id','攤位分配代號','bigint','PK, FK BOOTH_ASSIGNMENT',''),
 ('Product_id','商品代號','bigint','PK, FK PRODUCT',''),
 ('Stocked_qty','累計備貨量','integer','','大於等於 0'),
 ('Remaining_qty','目前可售量','integer','','0 至 Stocked_qty'),
 ('Selling_price','此場市集售價','numeric(10,2)','','大於等於 0'),
 ('Status','此場商品上架狀態','varchar(15)','','OnSale, OffSale')]),
('CUSTOMER_ORDER', '單一攤位訂單', [
 ('Order_id','訂單代號','bigint','PK','自動產生'),
 ('User_id','購買者','bigint','FK APP_USER',''),
 ('Assignment_id','購買的攤位分配','bigint','FK BOOTH_ASSIGNMENT',''),
 ('Order_time','建立時間','timestamptz','',''),
 ('Completed_time','訂單完成時間','timestamptz','','Completed 時必填，其餘為 NULL'),
 ('Cancelled_time','訂單取消時間','timestamptz','','Cancelled 時必填，其餘為 NULL'),
 ('Status','訂單狀態','varchar(15)','','Pending, Completed, Cancelled'),
 ('Total_amount','成交總金額','numeric(12,2)','','大於等於 0'),
 ('Request_token','送單識別碼','uuid','','UQ(User_id, Request_token)')]),
('ORDER_ITEM', '訂單商品明細', [
 ('Order_id','訂單代號','bigint','PK, FK CUSTOMER_ORDER',''),
 ('Product_id','成交商品','bigint','PK, FK PRODUCT',''),
 ('Unit_price','當時成交單價','numeric(10,2)','','大於等於 0'),
 ('Qty','購買數量','integer','','大於 0')]),
('SPONSOR', '贊助廠商', [
 ('Sponsor_id','贊助商代號','bigint','PK','自動產生'),
 ('Sponsor_name','贊助商名稱','varchar(100)','','非空白'),
 ('Contact_name','聯絡人','varchar(50)','','NULL'),
 ('Phone','聯絡電話','varchar(20)','','NULL'),
 ('Email','聯絡信箱','varchar(100)','','NULL'),
 ('Status','贊助商狀態','varchar(15)','','Active, Inactive')]),
('EVENT_SPONSOR', '市集贊助', [
 ('Market_id','受贊助市集','bigint','PK, FK MARKET_EVENT',''),
 ('Sponsor_id','贊助商','bigint','PK, FK SPONSOR',''),
 ('Sponsor_amount','現金贊助金額','numeric(12,2)','','大於等於 0，預設 0'),
 ('Sponsor_content','實物或其他贊助','varchar(500)','','NULL')]),
('STAFF_ASSIGNMENT', '市集工作人員', [
 ('Market_id','所屬市集','bigint','PK, FK MARKET_EVENT',''),
 ('User_id','工作人員帳號','bigint','PK, FK APP_USER',''),
 ('Duty','該場工作內容','varchar(100)','','非空白')]),
('EQUIPMENT', '共用器材', [
 ('Equipment_id','器材種類代號','bigint','PK','自動產生'),
 ('Equipment_name','器材名稱','varchar(100)','','非空白'),
 ('Total_qty','可調度總數量','integer','','大於等於 0'),
 ('Status','器材狀態','varchar(15)','','Active, Inactive')]),
('EVENT_EQUIPMENT', '市集器材配置', [
 ('Market_id','配置市集','bigint','PK, FK MARKET_EVENT',''),
 ('Equipment_id','器材種類','bigint','PK, FK EQUIPMENT',''),
 ('Qty','整場配置數量','integer','','大於 0')]),
]
BY_NAME = {x[0]: x for x in TABLES}
assert len(TABLES) == 19


def dictionary(names):
    out = []
    for name in names:
        _, meaning, rows = BY_NAME[name]
        number = next(i+1 for i,t in enumerate(TABLES) if t[0] == name)
        out += [r'\par\medskip\noindent{\small\bfseries 表 '+str(number)+' '+code(name)+' '+meaning+r'}\par\nobreak\smallskip',
                r'{\renewcommand{\baselinestretch}{1.0}\fontsize{8.3}{10.1}\selectfont\renewcommand{\arraystretch}{1.10}',
                r'\noindent\begin{tabularx}{\linewidth}{@{}L{3.55cm}L{2.55cm}L{2.45cm}L{3.55cm}Y@{}}\toprule',
                r'欄位 & 意義 & 型別 & 鍵與參照 & 值域與限制 \\\midrule']
        for field, mean, typ, keys, dom in rows:
            keytext = esc(keys)
            if 'FK ' in keys:
                before, target = keys.split('FK ',1)
                target, *rest = target.split(', ')
                keytext = esc(before)+r'FK '+code(target)+((', '+esc(', '.join(rest))) if rest else '')
            out.append(' & '.join([code(field),mean,code(typ),keytext,esc(dom) if dom else ''])+r' \\')
        out += [r'\bottomrule\end{tabularx}\par}']
    return '\n'.join(out)


from market_erd import generate_er_diagrams

ER_MANIFEST = generate_er_diagrams(TABLES, FIG)


def schema(names_left,names_right,external=False):
    # Match the course example: one horizontal attribute strip per relation,
    # underlined primary keys, and arrows from FK cells to the referenced PK.
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',1000)
    fontsize=8.8
    height=16.5
    names=names_left+names_right
    dy=51 if not external else 43
    nodes={}
    for index,name in enumerate(names):
        x=0.0
        fields={}
        for field,meaning,typ,keys,dom in BY_NAME[name][2]:
            width=font.getlength(field)/1000*fontsize+5.0
            fields[field]={'x':x,'width':width,'keys':keys}
            x+=width
        nodes[name]={'y':18+(len(names)-index-1)*dy,'width':x,'fields':fields,'reference':False}
    row_width=max(n['width'] for n in nodes.values())
    if external:
        refs=['APP_USER','VENDOR_PROFILE','BOOTH_ASSIGNMENT','MARKET_EVENT']
        refwidth=max(row_width/4-3,100)
        for index,name in enumerate(refs):
            field=next(r[0] for r in BY_NAME[name][2] if 'PK' in r[3])
            nodes[name]={'y':18+len(names)*dy+17,'width':refwidth,'reference':True,
                         'fields':{field:{'x':index*(refwidth+4),'width':refwidth,'keys':'PK'}}}
        row_width=max(row_width,len(refs)*(refwidth+4)-4)
    edges=[]
    for name in names:
        for field,meaning,typ,keys,dom in BY_NAME[name][2]:
            if 'FK ' in keys:
                target=keys.split('FK ',1)[1].split(',')[0]
                assert target in nodes,(name,field,target)
                edges.append((name,field,target))
    lines=[r'\begin{tikzpicture}[x=1pt,y=1pt,>={Stealth[length=3.2pt,width=2.7pt]},font=\sffamily\fontsize{8.8}{10}\selectfont]']
    outgoing={};incoming={}
    for index,(name,field,target) in enumerate(edges):
        child,parent=nodes[name],nodes[target]
        pkfield=next(r[0] for r in BY_NAME[target][2] if 'PK' in r[3])
        sf=child['fields'][field];tf=parent['fields'][pkfield]
        sx=sf['x']+sf['width']/2;tx=tf['x']+tf['width']/2
        sy=child['y']+height;ty=parent['y']
        above=sy+3.7+outgoing.get(name,0)*2.8
        below=ty-4.5-incoming.get(target,0)*2.5
        outgoing[name]=outgoing.get(name,0)+1
        incoming[target]=incoming.get(target,0)+1
        rail=row_width+6+index*3.2
        lines.append(r'\draw[->,line width=.37pt,black!75] '+
                     f'({sx:.3f},{sy:.3f}) -- ({sx:.3f},{above:.3f}) -- ({rail:.3f},{above:.3f}) -- ({rail:.3f},{below:.3f}) -- ({tx:.3f},{below:.3f}) -- ({tx:.3f},{ty:.3f});')
    for name,node in nodes.items():
        title_x=min(f['x'] for f in node['fields'].values())
        title_y=node['y']+height+10.8
        title_size=8.3 if node['reference'] else 9.4
        lines.append(r'\node[anchor=west,inner sep=0pt,font=\sffamily\bfseries\fontsize{'+str(title_size)+r'}{11}\selectfont] at '+f'({title_x:.3f},{title_y:.3f})'+' {'+esc(name)+'};')
        for field,f in node['fields'].items():
            x=f['x'];y=node['y'];w=f['width']
            shade='black!12' if node['reference'] else 'black!6'
            lines.append(r'\filldraw[fill='+shade+r',draw=black,line width=.4pt] '+f'({x:.3f},{y:.3f}) rectangle ({x+w:.3f},{y+height:.3f});')
            label=esc(field)
            if 'PK' in f['keys']:label=r'\underline{'+label+'}'
            lines.append(r'\node[inner sep=0pt] at '+f'({x+w/2:.3f},{y+height/2:.3f})'+' {'+label+'};')
    ymax=max(n['y']+height+17 for n in nodes.values())
    xmax=row_width+6+(len(edges)-1)*3.2+4
    lines += [r'\path[use as bounding box] (-2,8) rectangle '+f'({xmax:.3f},{ymax:.3f});',r'\end{tikzpicture}']
    return '\n'.join(lines)

(FIG/'schema_registration.tex').write_text(schema(
 ['APP_USER','USER_ROLE','VENDOR_PROFILE','VENUE'],
 ['MARKET_EVENT','EVENT_SESSION','BOOTH','BOOTH_APPLICATION','BOOTH_ASSIGNMENT']),encoding='utf-8')
(FIG/'schema_sales_resources.tex').write_text(schema(
 ['PRODUCT_CATEGORY','PRODUCT','INVENTORY','CUSTOMER_ORDER','ORDER_ITEM'],
 ['SPONSOR','EVENT_SPONSOR','STAFF_ASSIGNMENT','EQUIPMENT','EVENT_EQUIPMENT'],True),encoding='utf-8')

MAIN = r'''% !TEX program = xelatex
\documentclass[11pt,a4paper]{article}
\usepackage[a4paper,top=1.8cm,bottom=1.8cm,left=1.8cm,right=1.8cm,footskip=.8cm]{geometry}
\usepackage{fontspec}
\usepackage{xeCJK}
\setmainfont{Times New Roman}
\setsansfont{Arial}
\setmonofont{Consolas}[Scale=.90]
\setCJKmainfont{PMingLiU}[AutoFakeBold=2]
\setCJKsansfont{Microsoft JhengHei}
\setCJKmonofont{PMingLiU}
\usepackage{amsmath,amssymb,booktabs,tabularx,array,enumitem,graphicx,float,caption,xcolor,tikz,hyperref}
\usetikzlibrary{shapes.geometric,arrows.meta,calc}
\hypersetup{hidelinks,pdftitle={市集營運與攤商管理系統 期末專案計畫書},pdfauthor={第6組}}
\newcolumntype{L}[1]{>{\raggedright\arraybackslash}p{#1}}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}
\setlength{\parindent}{2em}
\setlength{\parskip}{.30em}
\renewcommand{\baselinestretch}{1.14}
\setlist[enumerate]{leftmargin=1.7em,itemsep=.28em,topsep=.25em,parsep=0pt}
\captionsetup{font=small,skip=5pt}
\setlength{\intextsep}{5pt}
\renewcommand{\figurename}{圖}
\renewcommand{\tablename}{表}
\newcommand{\rel}[1]{\nolinkurl{#1}}
\newcommand{\mrel}[1]{\text{\texttt{\detokenize{#1}}}}
\Urlmuskip=0mu plus 1mu
\emergencystretch=1em
\newcommand{\smalltitle}[1]{\par\smallskip\noindent\textbf{#1}\par\nobreak}
\newcommand{\ddhead}[1]{\noindent{\large\bfseries #1}\par\smallskip}
\pagestyle{plain}
\raggedbottom
\begin{document}
\begin{center}
{\Large 資料庫管理（115-1）期末專案計畫書}\par\vspace{.30cm}
{\LARGE\bfseries 市集營運與攤商管理系統}\par\vspace{.25cm}
{\large 第 6 組}\par\vspace{.12cm}
\end{center}

\section{系統分析}
一場市集從接受攤商報名到實際營業，需要處理申請審核、攤位分配、商品庫存、交易紀錄，也要安排工作人員、器材與贊助。如果分別用表單和試算表管理，就要反覆核對同一攤商參加哪些場次、分到哪個攤位，以及每場商品的剩餘數量。

我們想做一個供市集主辦單位、攤商與一般民眾使用的網站。主辦人員處理報名及攤位分配，攤商管理自己各場的商品與庫存，民眾可以查詢市集並下單取貨。例如同一攤商參加兩場市集時，可以使用同一份商品資料，但兩場的售價與庫存分開計算。主辦人員也能查詢各場的攤位使用情況與銷售結果。

\subsection{市集與交易的相關設定}
\begin{enumerate}
\item \textbf{市集場次。}系統由一個主辦單位管理多場市集，每次舉辦都建立一筆 \rel{MARKET_EVENT}。每場使用一個主要場地，可安排數個營業時段。同一場地的活動日期不能重疊。
\item \textbf{報名與攤位。}一個攤商對同一市集保留一筆申請，通過後才能分配攤位。攤位按整場市集分配，一個攤商最多取得一個攤位，一個攤位同時也只能分給一個攤商。
\item \textbf{商品與庫存。}商品名稱、分類等資料由攤商維護，各場的售價與庫存另行記錄。補貨時增加累計備貨量與可售量，下單時扣除可售量，取消時加回。
\item \textbf{訂單與取貨。}一筆訂單只能向一個攤位購買，跨攤位需分別下單。系統保留 10 分鐘的庫存，消費者在期限內現場付款取貨，由攤商確認完成。取消或逾時的訂單會釋放庫存。付款採現場收款，完成後不提供系統內退貨。
\item \textbf{歷史資料。}帳號停用、商品下架、申請撤回、市集與訂單取消時，只調整狀態，原有紀錄仍可查詢。
\end{enumerate}

\newpage
\subsection{各類使用者的功能}
所有角色使用同一個網站，一個帳號可以兼具多種角色。登入後依權限顯示可用功能，後端也會檢查資料是否屬於該使用者。註冊、登入與修改基本資料等功能不另詳述。

\subsubsection{給一般民眾的功能}
\begin{enumerate}
\item \textbf{搜尋市集與商品。}依日期、場地、品牌、商品分類或價格篩選，查看市集介紹、營業時段、攤位位置與目前可售商品。未登入也可瀏覽公開資訊。
\item \textbf{建立現場取貨訂單。}登入後選擇單一攤位的商品與數量，確認成交金額。後端重新檢查營業時間、商品狀態與庫存，成功後顯示訂單編號及取貨期限。
\item \textbf{查詢及取消自己的訂單。}查看商品明細、成交單價、金額及狀態，取消仍為 Pending 的訂單。完成或取消的訂單保留供查詢。
\end{enumerate}

\subsubsection{給攤商的功能}
攤商同時可以使用一般民眾的功能，另可執行下列操作。
\begin{enumerate}
\item \textbf{維護品牌與商品。}新增或修改品牌介紹、商品名稱、分類與基本售價，停用不再販售的商品。
\item \textbf{申請市集與查看結果。}在申請期間內填寫需求，查看待審核、通過、候補、拒絕或取消狀態。待審核或候補時可修改說明與撤回，通過後如需退出由主辦人員處理。
\item \textbf{查看分配並管理各場庫存。}查看攤位編號及區域，對自己的有效分配上架商品、設定當場售價與備貨數量，後續可補貨或停止接單。攤商只能維護自己的商品及分配。
\item \textbf{處理取貨與查詢銷售。}查看自己的攤位訂單，在消費者付款取貨後確認完成，或取消尚未完成的訂單。依市集查詢已完成訂單數、商品銷量與成交金額。
\end{enumerate}

\subsubsection{給主辦單位人員的功能}
主辦單位人員為系統的業務經營者。
\begin{enumerate}
\item \textbf{維護市集與攤位。}設定場地、活動日期、營業時段與申請期限，建立該場攤位、區域及租金，調整活動與攤位是否開放。
\item \textbf{審核並分配攤位。}查看申請需求，決定通過、候補或拒絕，將通過申請分配至同一場市集的開放攤位。取消分配後可以重新指派，原分配紀錄持續保留。
\item \textbf{安排工作人員與器材。}設定每場工作人員的職務，配置桌椅、帳篷等器材數量，檢查活動日期重疊時的器材總需求是否超過可調度量。
\item \textbf{管理贊助與查詢成果。}記錄贊助商及各場的現金、實物贊助，查詢報名結果、攤位使用率、攤商數、商品銷量及成交金額。銷量與金額只計 Completed 訂單，贊助金額另外統計。
\end{enumerate}
工作人員與贊助商的資料由主辦人員維護。使用者在瀏覽器操作網站，前端以 HTTP API 傳送與接收 JSON 資料，後端和 PostgreSQL 放在伺服器上。展示時以兩個瀏覽器視窗連至同一後端，檢查分配攤位與購買最後一件商品時的資料同步及併行控制。

\newpage
\section{系統設計}
\subsection{ER Diagram}
以下依功能將 ERD 分為六張圖。矩形為實體，菱形為關係，橢圓列出屬性，主鍵屬性加下劃線。雙橢圓表示多值屬性，虛線橢圓表示可由其他資料計算的屬性。外部鍵透過關係連線表示，$(m,n)$ 表示參與關係的最少與最多次數。六張圖屬於同一份 ER 模型，以同名實體銜接，重複實體只列識別屬性。
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/er_accounts.tex}}
\caption{使用者、角色與攤商品牌}
\end{figure}
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/er_events.tex}}
\caption{場地、市集與營業時段}
\end{figure}
一個帳號最多建立一個攤商品牌，Role 可包含多種角色，轉換時另建 \rel{USER_ROLE}。每場市集使用一個場地，並可劃分數個營業時段。場地、帳號與活動各自的名稱、日期及狀態均以屬性表示。

\newpage
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/er_registration.tex}}
\caption{攤商申請、實體攤位與分配紀錄}
\end{figure}
申請與分配分開記錄，未通過的申請也能保留。取消後重新分配會產生新紀錄，因此申請、攤位都可能連到多筆歷史分配，圖中標為 $(0,N)$。Active 分配各自最多一筆，另以部分唯一索引限制。申請與攤位必須屬於同一場市集。
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/er_products.tex}}
\caption{攤商、商品與商品分類}
\end{figure}
商品記錄品牌、名稱、分類與基本售價。同一商品可參加不同市集，實際售價與庫存由圖 5 的 \rel{INVENTORY} 關係記錄。

\newpage
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/er_sales.tex}}
\caption{訂單、交易明細與各場庫存}
\end{figure}
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/er_resources.tex}}
\caption{贊助、工作人員與器材配置}
\end{figure}
\rel{INVENTORY} 連接分配與商品，\rel{ORDER_ITEM} 連接訂單與商品。明細中的商品須存在於訂單所屬分配的庫存，每筆訂單至少一項明細。贊助金額、工作內容與器材數量則是各自多對多關係的屬性，轉換時分別建立關係表。

\newpage
\subsection{Relational Database Schema Diagram}
轉換後共有 \textbf{19 張資料表}，如圖 7、圖 8。每張表以一列欄位表示，主鍵加下劃線，箭頭由外部鍵指向被參照的主鍵。同表有數個下劃線欄位時，這些欄位共同組成主鍵。型別與其他限制列在資料字典中。
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/schema_registration.tex}}
\caption{帳號、市集及攤位申請的關聯綱要圖}
\end{figure}
\rel{APP_USER} 儲存帳號資料，\rel{USER_ROLE} 由多值屬性 Role 拆出，以 \rel{(User_id, Role)} 為主鍵。申請與分配使用各自的代號作為主鍵，申請中的攤商、市集，以及分配中的申請、攤位則以外部鍵連接。

\newpage
\begin{figure}[H]\centering
\resizebox{.98\linewidth}{!}{\input{figures/schema_sales_resources.tex}}
\caption{商品交易與營運資源的關聯綱要圖}
\end{figure}
圖 8 上方重列圖 7 的四張表，只顯示主鍵，供跨頁外部鍵連線使用。這四個方框與前頁為同一張表。

\rel{ORDER_ITEM} 以 \rel{(Order_id, Product_id)} 為主鍵。由訂單已可查得分配代號，明細不再重複儲存 \rel{Assignment_id}。除了圖中的外部鍵，還要檢查該商品是否存在於訂單所屬分配的 \rel{INVENTORY}。

\rel{INVENTORY} 以分配與商品為複合主鍵。贊助、工作人員與器材的多對多關係也各自轉成資料表。\rel{CUSTOMER_ORDER} 另限制 \rel{(User_id, Request_token)} 唯一，重送同一筆下單請求時回傳原訂單。

\newpage
\subsection{Data Dictionary}
以下依序列出 19 張表的欄位、型別、鍵及值域。\textbf{除標示 NULL 的欄位外，一律為 NOT NULL}。PK 自帶唯一限制，複合 PK／UQ 以完整欄位組合判斷。單欄 bigint 主鍵規劃採 identity 產生。所有 FK 均參照同名識別欄位，採 \rel{ON DELETE RESTRICT} 及 \rel{ON UPDATE RESTRICT}，識別碼建立後不變更。時間戳採 \rel{timestamptz}，介面以臺北時間顯示。
@@DD1@@
\smallskip
{\small 市集日期與申請時間另須符合第 2.5 節規則。Email 先去除首尾空白，以 \rel{lower(Email)} 建立唯一索引。}

\newpage
\ddhead{資料字典　市集時段與攤位申請}
@@DD2@@
\smallskip
{\small \rel{EVENT_SESSION} 設 \rel{UQ(Market_id, Session_date, Start_time)}。\rel{BOOTH_ASSIGNMENT} 分別對 \rel{Application_id} 與 \rel{Booth_id} 建立條件為 \rel{Status = 'Active'} 的唯一索引。取消的分配不受這兩個索引限制，因此可以保留歷史並重新指派。}

\newpage
\ddhead{資料字典　商品庫存與訂單}
@@DD3@@
\smallskip
{\small \rel{Stocked_qty} 為累計撥入該場的備貨量，補貨時與 \rel{Remaining_qty} 同量增加。\rel{Unit_price} 取自下單時的 \rel{Selling_price}，成立後不隨商品價格變動。\rel{Total_amount} 為各明細 \rel{Unit_price} 乘 \rel{Qty} 的加總。}

\newpage
\ddhead{資料字典　贊助與營運資源}
@@DD4@@
\smallskip
{\small \rel{EVENT_SPONSOR} 的現金金額須大於 0，或具有非空白的實物贊助內容，允許同時提供兩者。工作人員須具有 Staff 或 Organizer 角色。器材按整場市集日期保留，數量上限依重疊日期的合計配置檢查。}

\newpage
\subsection{正規化分析}
\smalltitle{1NF 與 2NF}
各欄位保存單一值，帳號的多個角色拆為 \rel{USER_ROLE}，符合 1NF。庫存與明細的非鍵屬性依賴完整的複合主鍵，例如：
\begin{align*}
\rel{(Assignment_id, Product_id)} &\to \rel{Stocked_qty, Remaining_qty, Selling_price, Status} \\
\rel{(Order_id, Product_id)} &\to \rel{Unit_price, Qty}
\end{align*}
商品名稱只依賴 \rel{Product_id}，留在 \rel{PRODUCT}。成交單價會因訂單而異，依賴完整的 \rel{(Order_id, Product_id)}，沒有部分相依，符合 2NF。

\smalltitle{3NF 與 BCNF}
市集只記錄場地代號，名稱與地址留在 \rel{VENUE}。分配可經申請查到市集、攤商，不再重複儲存，避免遞移相依。取貨期限由下單時間加 10 分鐘計算，也不另存欄位。

在目前業務規則下，非平凡功能相依均由候選鍵決定其他屬性，可滿足 3NF 與 BCNF。其他候選鍵包括攤位的 \rel{(Market_id, Booth_no)}、申請的 \rel{(Vendor_id, Market_id)} 等唯一組合。分配表的 \rel{Application_id}、\rel{Booth_id} 只在 Active 資料中唯一，各自都不是整張歷史表的候選鍵。

\smalltitle{4NF 與衍生資料}
贊助商、工作人員與器材是市集的三組獨立多值資料，分別拆成關係表，避免重複儲存三者的各種組合。帳號角色也另行拆表，在目前規則下可滿足 4NF。訂單總額與可售量則因查詢頻繁而保留，與明細在同一交易內更新，並以明細加總核對。這些是跨表計算的重複資料，表內功能相依仍由鍵決定。

\subsection{資料限制與交易處理}
\smalltitle{申請與分配}
報名須在開放期間內，且在首個營業時段開始前截止。營業時段須落在活動日期內且不得重疊。分配前鎖定申請與攤位，確認申請為 Approved、攤位為 Open 且屬於同一市集。部分唯一索引限制同一申請、攤位各自最多一筆 Active 分配。已有分配或交易後，不直接更換市集、攤商或攤位，需取消後另建紀錄。攤位有 Active 分配時，先取消分配後才能關閉。

\smalltitle{下單與取消}
下單先以共享鎖讀取市集，再鎖定分配，依商品代號排序鎖定庫存。確認營業時間、上架狀態及數量後，同時扣庫存、寫入訂單與至少一項明細，失敗則全部回滾。明細商品須屬於該攤商及分配的庫存。訂單成立後不更換買家、分配與明細。重送相同 Request\_token 時回傳原訂單。

補貨、取消及取貨確認也先鎖分配，再鎖訂單與庫存。只有 Pending 可轉為 Completed 或 Cancelled。狀態變更時，在同一交易寫入對應的 \rel{Completed_time} 或 \rel{Cancelled_time}。資料庫以 \rel{CHECK} 約束檢查兩欄是否符合表 13 的狀態條件，且有值時不得早於 \rel{Order_time}。

逾時與使用者取消共用程序。重複取消時保留原取消時間，也不再回補庫存。取貨期限為下單後 10 分鐘，逾時不能確認完成。每項庫存維持「可售量＝累計備貨量－Pending 與 Completed 明細數量」的一致性。

\smalltitle{場地、器材與活動取消}
調整活動日期時鎖定場地，檢查非取消活動是否重疊。器材同樣先鎖定，再逐日檢查配置總量不超過可調度量。取消市集須取得市集排他鎖，再按分配代號順序以同一程序取消 Pending 訂單並回補庫存，成交紀錄保留。活動資料預計整理公開資訊，顧客與交易資料自行產生，訂單明細至少一萬筆，並核對日期、庫存與金額是否合理。
\end{document}
'''

groups = [
 ['APP_USER','USER_ROLE','VENDOR_PROFILE','VENUE','MARKET_EVENT'],
 ['EVENT_SESSION','BOOTH','BOOTH_APPLICATION','BOOTH_ASSIGNMENT','PRODUCT_CATEGORY'],
 ['PRODUCT','INVENTORY','CUSTOMER_ORDER','ORDER_ITEM'],
 ['SPONSOR','EVENT_SPONSOR','STAFF_ASSIGNMENT','EQUIPMENT','EVENT_EQUIPMENT']]
for i,group in enumerate(groups,1):
    MAIN = MAIN.replace(f'@@DD{i}@@',dictionary(group))
MAIN = MAIN.replace('；','。')
MAIN = re.sub(r'\\begin\{align\*\}.*?\\end\{align\*\}|\\\[.*?\\\]',lambda m:m.group().replace(r'\rel{',r'\mrel{'),MAIN,flags=re.S)
(SRC/'DB115-1_project_proposal_group6.tex').write_text(MAIN,encoding='utf-8')
(SRC/'schema_catalog.json').write_text(json.dumps(TABLES,ensure_ascii=False,indent=2),encoding='utf-8')
print(SRC/'DB115-1_project_proposal_group6.tex')
