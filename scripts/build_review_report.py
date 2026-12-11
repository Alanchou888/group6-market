"""Typeset the supplied complete Markdown body without regenerating analytical data."""
from pathlib import Path
import json,subprocess,re,shutil,textwrap
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'report/review_20261211';TMP=ROOT/'output/report-review'
import os,hashlib
TMP.mkdir(parents=True,exist_ok=True)
pandoc_hint=os.environ.get('PANDOC_PATH') or shutil.which('pandoc')
if not pandoc_hint and (TMP/'pandoc-path.log').exists():pandoc_hint=(TMP/'pandoc-path.log').read_text(encoding='utf-8').splitlines()[-1].strip()
if not pandoc_hint:raise SystemExit('Set PANDOC_PATH to regenerate TeX. To compile supplied TeX, only XeLaTeX is needed.')
PANDOC=Path(pandoc_hint)
source=OUT/'REPORT_BODY_CHATGPT_20261211.md'
assert hashlib.sha256(source.read_bytes()).hexdigest().upper()=='AA32F826846CE3FE8F0605DF49D1E02DAC2587696BFA1B85530EE442AC0D36AC'
body=source.read_text(encoding='utf-8');body=body[body.index('## 1 系統分析'):]
body=body.replace('成功下單及完成取貨事件由後端寫入 order_id 與 assignment_id，並以\n`synthetic: true`、`dataset: "history-v2"` 標記合成歷史資料。','成功下單及完成取貨的正式 API 事件在 PostgreSQL 提交後，由後端寫入 order_id 與 assignment_id。合成歷史事件由生成器依實際訂單及時間建立，另加上 `synthetic: true`、`dataset: "history-v2"`；正式 API 不會自動加上這兩個合成標記。')
body=body.replace('確認容量足夠後，執行下列指令新增或更新 EVENT_EQUIPMENT；若超出可調度總量則 rollback\n並回傳 409。','確認容量足夠後，ORM 依主鍵查得的配置是否存在，分別執行 INSERT 或 UPDATE，再提交。若超出可調度總量則 rollback 並回傳 409。以下為對應的參數化 SQL 摘錄。')
body=body.replace('INSERT INTO event_equipment(market_id,equipment_id,qty)\nVALUES(:market_id,:equipment_id,:qty)\nON CONFLICT(market_id,equipment_id) DO UPDATE SET qty=excluded.qty;','-- 配置不存在時新增\nINSERT INTO event_equipment(market_id,equipment_id,qty)\nVALUES(:market_id,:equipment_id,:qty);\n-- 配置已存在時更新，同筆交易僅執行對應分支\nUPDATE event_equipment SET qty=:qty\nWHERE market_id=:market_id AND equipment_id=:equipment_id;')
# Final review: terminology only, with SQL and measured outputs preserved.
body=body.replace('Q03：攤位使用率與營收效率','Q03：攤位分配率與營收效率')
body=body.replace('此分析分開計算目前仍為 Active\n的攤位、歷史上曾經分配的攤位，以及曾分配但沒有完成營收的攤位。這樣可以保留取消分配後的歷史績效。','此分析分開計算資料庫中狀態為 Active 的分配攤位、歷史上曾經分配的攤位，以及曾分配但沒有完成營收的攤位。104 場 history-v2 市集均已結束，Active 狀態分配比例呈現資料庫保存的分配狀態。歷史曾分配比例則涵蓋取消分配後的紀錄。')
body=body.replace('其中目前有效分配 2,044','其中資料庫中狀態為 Active 的分配攤位 2,044')
body=body.replace('當前有效及歷史曾分配比例分別為','Active 狀態分配比例及歷史曾分配比例分別為')
body=body.replace('2,044 個目前有效分配','2,044 個 Active 分配')
body=body.replace('為「長期未回購」。','為「長期未回購」。客群依預先定義的 Recency／Frequency 門檻分組，Monetary 用於價值排序與營收貢獻分析，未使用三維自動分群。',1)
marker='"timestamp": "2026-09-05 01:37:25+00:00",'
start=body.index(marker);end=body.index('```',start)+3
body=body[:end]+'\n\n範例的 timestamp 經 JSON 匯出後以 UTC 字串呈現，實際在 MongoDB 儲存為 BSON Date。'+body[end:]
(OUT/'body_integrated.md').write_bytes(body.encode('utf-8'))
ast=json.loads(subprocess.check_output([str(PANDOC),str(OUT/'body_integrated.md'),'-f','markdown','-t','json']))
(TMP/'body.ast.json').write_text(json.dumps(ast,ensure_ascii=False,indent=2),encoding='utf-8')
for p in (ROOT/'report/market_proposal/figures').glob('*.tex'):
 (OUT/'figures').mkdir(exist_ok=True);shutil.copyfile(p,OUT/'figures'/p.name)
for name in ['existing-architecture.png','homepage-current.png','performance-v2.png']:shutil.copyfile(ROOT/'report/handoff/figures'/name,OUT/'figures'/name)
def plain(obj):
 if isinstance(obj,list):return ''.join(plain(v) for v in obj)
 if isinstance(obj,dict):
  t=obj.get('t');c=obj.get('c','')
  if t=='Str':return c
  if t in ('Space','SoftBreak','LineBreak'):return ' '
  if t in ('Code','Math'):return c[-1]
  return plain(c)
 return ''
def raw(s):return dict(t='RawBlock',c=['latex',s])
blocks=[];fig=0;table_no=0
for b in ast['blocks']:
 t=b['t']
 if t=='HorizontalRule':continue
 if t=='Header':
  b['c'][0]-=1
  title=plain(b['c'][2])
  if re.match(r'^\d+(?:\.\d+)* ',title):b['c'][2]=b['c'][2][2:]
  else:b['c'][1][1].append('unnumbered')
 if t=='Figure':
  fig+=1;caption=plain(b['c'][1][1]);caption=re.sub(r'^圖\s*\d+[：:]\s*','',caption)
  if fig<=3:
   pairs=[('er_accounts','er_events'),('er_registration','er_products'),('er_sales','er_resources')][fig-1]
   content='\\par\\smallskip\n'.join(r'\resizebox{.96\linewidth}{!}{\input{figures/'+p+'.tex}}' for p in pairs)
  elif fig<=5:
   file=['schema_registration','schema_sales_resources'][fig-4]
   content=r'\resizebox{.99\linewidth}{!}{\input{figures/'+file+'.tex}}'
  else:
   name=['homepage-current.png','existing-architecture.png','performance-v2.png'][fig-6]
   height=['.30','.27','.23'][fig-6]
   content=r'\includegraphics[width=.96\linewidth,height='+height+r'\textheight,keepaspectratio]{figures/'+name+'}'
   if fig==7: content=r'\resizebox{.76\linewidth}{!}{\input{figures/system_architecture.tex}}'
   if fig==8: content=r'\includegraphics[width=.99\linewidth]{figures/performance-v2-vector.pdf}'
  blocks.append(raw('\\begin{figure}[H]\n\\centering\n'+content+'\n\\caption{'+caption+'}\\label{fig:'+str(fig)+'}\n\\end{figure}'))
  continue
 if t=='Para' and b['c'] and b['c'][0]['t']=='Strong' and re.match(r'^圖\s*\d+',plain(b['c'][0])):
  b['c']=b['c'][1:]
  while b['c'] and b['c'][0]['t'] in ('Space','SoftBreak'):b['c'].pop(0)
 if t=='Table':
  rows=sum(len(part[3]) for part in b['c'][4])
  if rows==5 and '生活陶器' in plain(b):blocks.append(raw(r'\Needspace{100pt}'))
  table_no+=1;cols=b['c'][2];n=len(cols);whole=plain(b)
  if n==2: widths=[.25,.75] if '主要功能' in whole or '欄位、型別' in whole or '驗證項目' in whole else [.38,.62]
  elif n==3:widths=[.25,.25,.50] if '主要發現' in whole or 'Git 作者' in whole else [.34,.36,.30]
  elif n==4:widths=[.25,.25,.25,.25]
  else:widths=[.08,.38,.18,.18,.18]
  for col,w in zip(cols,widths):col[1]={'t':'ColWidth','c':w}
 if t=='CodeBlock':
  code='\n'.join(line for line in b['c'][1].splitlines() if line.strip())
  listing='\\par\\noindent\\begin{minipage}{\\linewidth}\n\\begin{lstlisting}\n'+code.strip()+'\n\\end{lstlisting}\n\\end{minipage}\\par'
  blocks.append(raw(listing))
 else:blocks.append(b)
def fix_math(x):
 if isinstance(x,list):return [fix_math(v) for v in x]
 if isinstance(x,dict):
  if x.get('t')=='Code' and '↠' in x['c'][1]:
   a,b=x['c'][1].split('↠')
   esc=lambda v:v.strip().replace('_',r'\_')
   return dict(t='RawInline',c=['latex',r'\texttt{'+esc(a)+r'} $\twoheadrightarrow$ \texttt{'+esc(b)+'}'])
  return {k:fix_math(v) for k,v in x.items()}
 return x
ast['blocks']=fix_math(blocks)
(TMP/'typeset.ast.json').write_text(json.dumps(ast,ensure_ascii=False),encoding='utf-8')
preamble=r'''% !TEX program = xelatex
\RequirePackage{fix-cm}
\documentclass[10pt,a4paper]{article}
\usepackage[a4paper,margin=1.45cm]{geometry}
\usepackage{fontspec,xeCJK,amsmath,amssymb,booktabs,longtable,tabularx,array,graphicx,tikz,hyperref,listings,enumitem,float,caption,calc,etoolbox,titlesec,fancyhdr,needspace}
\usetikzlibrary{shapes.geometric,arrows.meta,calc,positioning}
\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{\setmainfont{TeX Gyre Termes}}
\IfFontExistsTF{PMingLiU}{\setCJKmainfont{PMingLiU}[AutoFakeBold=2]}{\setCJKmainfont{FandolSong-Regular}[BoldFont=FandolSong-Bold]}
\IfFontExistsTF{Microsoft JhengHei}{\setCJKsansfont{Microsoft JhengHei}}{\setCJKsansfont{FandolHei-Regular}}
\IfFontExistsTF{Consolas}{\setmonofont{Consolas}[Scale=.88]}{\setmonofont{Latin Modern Mono}[Scale=.88]}
\IfFontExistsTF{Microsoft JhengHei}{\setCJKmonofont{Microsoft JhengHei}}{\setCJKmonofont{FandolHei-Regular}}
\hypersetup{hidelinks,pdftitle={集日｜市集營運與攤商管理系統}}
\setlength{\parindent}{1.8em}
\setlength{\parskip}{1.8pt}
\emergencystretch=3em
\renewcommand{\baselinestretch}{1.0}
\setlist{nosep,leftmargin=1.6em,topsep=2pt}
\setlength{\tabcolsep}{4pt}
\renewcommand{\arraystretch}{1.02}
\setlength{\LTpre}{3pt}\setlength{\LTpost}{3pt}
\AtBeginEnvironment{longtable}{\setlength{\parskip}{0pt}\fontsize{9.1}{10.8}\selectfont}
\renewcommand{\figurename}{圖}\captionsetup{font=small,skip=4pt}
\lstset{basicstyle=\ttfamily\fontsize{8.3}{9.5}\selectfont,breaklines=true,columns=fullflexible,keepspaces=true,showstringspaces=false,frame=single,rulecolor=\color{black!18},aboveskip=3pt,belowskip=3pt,xleftmargin=3pt,xrightmargin=3pt,framesep=3pt}
\titleformat{\section}{\large\bfseries}{\thesection}{.5em}{}
\titleformat{\subsection}{\normalsize\bfseries}{\thesubsection}{.5em}{}
\titleformat{\subsubsection}{\normalsize\bfseries}{\thesubsubsection}{.5em}{}
\titlespacing*{\section}{0pt}{8pt}{4pt}
\titlespacing*{\subsection}{0pt}{6pt}{3pt}
\titlespacing*{\subsubsection}{0pt}{5pt}{2pt}
\setcounter{secnumdepth}{3}
\providecommand{\tightlist}{\setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}}
\providecommand{\passthrough}[1]{#1}\newcounter{none}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}
\pagestyle{fancy}\fancyhf{}\fancyfoot[C]{\thepage}\renewcommand{\headrulewidth}{0pt}
\clubpenalty=10000\widowpenalty=10000\raggedbottom
\begin{document}
\begin{center}
{\Large 資料庫管理（115-1）期末完整報告}\par\smallskip
{\LARGE\bfseries 集日｜市集營運與攤商管理系統}\par\smallskip
第6組\quad b13701136 周世倫\quad b13705051 周孟承\par
b13705054 陳允直\quad b13705057 黃妍僖\par\smallskip
{\IfFontExistsTF{Arial}{\fontspec{Arial}}{\fontspec{TeX Gyre Heros}}\href{https://github.com/Alanchou888/group6-market}{\detokenize{https://github.com/Alanchou888/group6-market}}}\par
展示影片 YouTube 連結：【待補：由組員錄製並上傳後填入】\par
資料與效能實驗日期：2026年12月11日
\end{center}
$body$
\end{document}
'''
(OUT/'template.tex').write_text(preamble,encoding='utf-8')
subprocess.run([str(PANDOC),str(TMP/'typeset.ast.json'),'-f','json','-t','latex','--number-sections','--standalone','--template',str(OUT/'template.tex'),'-o',str(OUT/'final_report.tex')],check=True)
texpath=OUT/'final_report.tex'
tex=texpath.read_text(encoding='utf-8').replace(r'\_',r'\_\allowbreak{}')
tex=tex.replace('分圖中同名實體代表同一個實體。','分圖中同名實體代表同一個實體，見圖\\ref{fig:1}至圖\\ref{fig:3}。')
tex=tex.replace('圖中沿用提案的表名與欄位呈現方式。','圖中沿用提案的表名與欄位呈現方式，見圖\\ref{fig:4}及圖\\ref{fig:5}。')
tex=tex.replace('以下列出八項已實作的使用者與營運功能。', '以下列出八項已實作的使用者與營運功能。SQL為業務邏輯的參數化摘錄，省略部分查核與回傳欄位，完整ORM指令可核對交接包的functional\\_sql\\_trace.jsonl。')
tex=tex.replace('所有資料存取均透過','首頁與系統架構見圖\\ref{fig:6}、圖\\ref{fig:7}。所有資料存取均透過')
tex=tex.replace('量測為資料庫查詢時間，不含','圖\\ref{fig:8}彙整三組SQL比較。量測為資料庫查詢時間，不含')
tex=tex.replace(r'\section{系統設計}',r'\clearpage\section{系統設計}')
tex=tex.replace(r'\subsection*{周',r'\phantomsection\subsection*{周').replace(r'\subsection*{陳',r'\phantomsection\subsection*{陳').replace(r'\subsection*{黃',r'\phantomsection\subsection*{黃')
tex=tex.replace('Q03 攤位效率 &','Q03 攤位分配率與營收效率 &').replace('2,044 個 Active 分配','2,044 個 Active 狀態分配攤位')
texpath.write_text(tex,encoding='utf-8')
print('Figures',fig,'tables',table_no)
