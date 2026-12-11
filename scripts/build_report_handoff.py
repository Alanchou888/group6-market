"""Rebuild the report handoff from actual evidence and versioned implementation."""

import csv, hashlib, json, shutil, subprocess
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report/handoff"
RES = OUT / "results"
FIG = OUT / "figures"
for p in [OUT, RES, FIG]:
    p.mkdir(parents=True, exist_ok=True)


def read(p):
    return (ROOT / p).read_text(encoding="utf-8-sig")


def data(p):
    return json.loads(read(p))


def evidence(n):
    return data("report/handoff/results/" + n + ".json")


def write(n, s):
    (OUT / n).write_text(s.strip() + "\n", encoding="utf-8")


def fence(s, lang="sql"):
    return "\n```" + lang + "\n" + s.strip() + "\n```\n"


def table(headers, rows):
    return (
        "\n".join(
            [
                "| " + " | ".join(headers) + " |",
                "| " + " | ".join(["---"] * len(headers)) + " |",
            ]
            + [
                "| "
                + " | ".join(
                    str(v).replace("|", "\\|").replace("\n", "<br>") for v in row
                )
                + " |"
                for row in rows
            ]
        )
        + "\n"
    )


def git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8"
    ).strip()


for source, dest in [
    ("analysis", "analysis"),
    ("analysis/results", "analysis"),
    ("benchmark/results", "benchmark"),
    ("backend/alembic/versions", "migrations"),
]:
    for p in (ROOT / source).glob("*"):
        if p.is_file() and p.suffix in (".sql", ".json", ".csv", ".py", ".md"):
            target = RES / dest / p.name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(p, target)
for p in (ROOT / "output/handoff").glob("*"):
    if p.is_file() and p.name in [
        "pytest.log",
        "pytest.xml",
        "playwright.log",
        "playwright-restored.log",
        "typescript.log",
        "build.log",
        "evidence-export.log",
        "backup.log",
        "restore.log",
        "restore-validation.log",
        "host_cpu.json",
        "host_memory.json",
        "clean-install.json",
        "clean-install.log",
        "generation-final.log",
    ]:
        shutil.copyfile(p, RES / p.name)
shutil.copyfile(ROOT / "backups/manifest.json", RES / "backup_manifest.json")
for source in [
    "backend/app/final_data.py",
    "frontend/src/shared/behavior.ts",
    "backend/app/modules/orders/models.py",
    "backend/app/modules/orders/service.py",
    "backend/app/modules/orders/router.py",
    "backend/app/modules/behavior/router.py",
    "backend/app/modules/behavior/store.py",
    "backend/app/main.py",
    "backend/app/modules/operations/service.py",
    "backend/app/modules/accounts/security.py",
    "backend/app/modules/markets/service.py",
    "backend/app/modules/vendor_booth/service.py",
    "analysis/run_all.py",
    "benchmark/run.py",
    "benchmark/mongo.py",
    "scripts/export_handoff_evidence.py",
]:
    target = RES / "source" / source
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / source, target)
for source in ["schema_catalog.json", "figures/erd_attribute_manifest.json"]:
    shutil.copyfile(ROOT / "report/market_proposal" / source, RES / Path(source).name)
for source_dir, pattern in [("backend/tests", "*.py"), ("frontend/tests", "*.ts")]:
    for path in (ROOT / source_dir).glob(pattern):
        target = RES / "source" / source_dir / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
for source in [
    "frontend/src/features/vendor-booth/organizer.tsx",
    "frontend/src/shared/hooks.ts",
]:
    target = RES / "source" / source
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / source, target)
stats = data("analysis/results/data_statistics.json")
q = {
    n: data("analysis/results/" + f)
    for n, f in [
        (1, "Q01_market_performance.json"),
        (2, "Q02_product_ranking.json"),
        (3, "Q03_booth_utilization.json"),
        (4, "Q04_hourly_orders.json"),
        (5, "Q05_customer_rfm.json"),
        (6, "Q06_search_demand.json"),
        (7, "Q07_activity_time.json"),
        (8, "Q08_order_view_ratio.json"),
    ]
}
metrics = data("analysis/results/summary.json")[0]["metrics"]
counts = stats["postgresql"]
cols = evidence("columns")
cons = evidence("constraints")
indexes = evidence("indexes")
triggers = evidence("user_triggers")
mongo = evidence("mongo_metadata")
perf = data("benchmark/results/measurements.json")
defs = data("benchmark/results/experiment_definitions.json")
base = "6d0208462c6bdf678f8b9cdfa4f034aa58397c8a"
write(
    "01_system_overview.md",
    f"""
# 系統與交接範圍

集日為臺大資訊管理學系資料庫管理課程第六組的市集營運與預訂系統。公開頁面連接主辦、攤商、消費者及工作人員四種角色。前端React、TypeScript、Vite、Tailwind，後端FastAPI、SQLAlchemy，交易儲存PostgreSQL，行為文件MongoDB，Alembic遷移，Docker Compose部署。

本輪由已合併PR #5的 `{base}` 開始，使用分支 `{git("branch", "--show-current")}` 及隔離工作樹。沿用A/B/C/D/E架構，正式報告正文保留，僅補B市集選單分頁，沒有改版UI。書面Chat應以本包的新結果取代舊報告中2025期間、663天RFM、單人2407筆、舊總筆數及效能倍數。

| 模組 | 已實作能力 | 權限 |
| --- | --- | --- |
| A | 會員登入註冊、角色、場地、市集、時段 | Organizer管理，公開內容排除Planning |
| B | 品牌、商品、分類、攤位、申請審核、分配及撤銷 | Vendor限自己品牌，Organizer審核分配 |
| C | 庫存、補貨、預訂、取貨、取消、逾時回補 | Customer限自己訂單，Vendor限自己分配 |
| D | 贊助、人力、器材容量、成交報表 | Organizer管理，Staff查本人職務 |
| E | 行為觀測、Q01–Q08、索引及查詢實驗 | 公開觀測限制欄位，成功交易由後端寫入 |

API前綴/api/v1，OpenAPI /api/openapi.json。各模組router/schema/service/model分離，共用DB、ApiError、Page、EntityId。前端沿用api/query、useResource/useAction、WorkspaceLayout、RequireRole及共用UI。架構與實際截圖見figures。

同帳號可有多角色，UI切換後，後端仍依端點角色及實庫owner檢查。Argon2密碼、隨機session token、資料庫HMAC-SHA256摘要及到期日，HttpOnly、SameSite=Lax、寫入Origin檢查，HTTPS部署可啟用Secure。登出、停用與密碼變更沿用既有撤銷機制。測試涵蓋跨帳號及跨角色操作。

日期鐘點依Asia/Taipei，交易timestamp為timestamptz，金額用Decimal/numeric。場地整日排斥重疊，時段左閉右開，申請截止早於營業。下單須Ongoing且在時段內，持鎖後重驗庫存和單價，明細、快照、總額及扣庫存同交易。十分鐘內取貨完成，逾時及取消回補。

Mongo為輔助觀測，與PostgreSQL沒有分散式原子提交。離線時主要業務繼續，失敗觀測可能遺失，沒有outbox或durable retry。正式報告檔保留原樣，hash在results/report_baseline.json，屬前一版文字草稿，技術數據以本包為準。
""",
)
parts = [
    "# Schema、約束與設計一致性",
    "PostgreSQL實庫回讀，共19張業務表、97欄，另有auth_session及alembic_version技術表。Alembic head為0003。orm_live_comparison.json逐表核對欄位，alembic check實際結果No new upgrade operations detected。19項參數化測試逐表比對目前提案v5字典型別、NULL、identity、PK、FK、UQ及值域。",
    "已直接讀取使用者提供的原v4 PDF第5、7、10頁，表13原有7欄，缺少完成與取消時間，Request_token原本即存在。v5新增兩欄後為9欄，並同步加入ERD及關聯綱要。original_proposal_comparison.json含來源hash，figures/original-proposal-v4-page-05/07/10.png保留原始證據。figures/existing-design-page-03至07為既有報告設計圖，原樣render，對應TikZ及manifest亦附於包內。",
]
for name in sorted(counts):
    if name in ("alembic_version", "auth_session"):
        continue
    cc = [c for c in cols if c["table_name"] == name]
    parts += [
        "## " + name,
        table(
            ["欄位", "型別", "NULL", "DEFAULT / identity"],
            [
                (
                    c["column_name"],
                    c["data_type"]
                    + (
                        f"({c['character_maximum_length']})"
                        if c["character_maximum_length"]
                        else f"({c['numeric_precision']},{c['numeric_scale']})"
                        if c["data_type"] == "numeric"
                        else ""
                    ),
                    c["is_nullable"],
                    c["column_default"]
                    or (
                        "GENERATED " + str(c["identity_generation"]) + " AS IDENTITY"
                        if c["is_identity"] == "YES"
                        else "無"
                    ),
                )
                for c in cc
            ],
        ),
    ]
    for c in cons:
        if c["table_name"] == name:
            parts += [
                f"`{c['conname']}`，type={c['contype']}，validated={c['convalidated']}",
                fence(c["definition"]),
            ]
parts += ["## 全部索引，含Partial unique與GiST exclusion"] + [
    fence(r["indexdef"] + ";") for r in indexes
]
parts += ["## 自訂triggers與完整函式"]
for t in triggers:
    parts += [fence(t["definition"] + ";"), fence(t["function"])]
parts += [
    "## Referential triggers",
    "所有FK為ON UPDATE RESTRICT及ON DELETE RESTRICT。下面是pg_trigger實際回讀的內建RI triggers，完整JSON亦在results/referential_triggers.json。",
] + [fence(t["definition"] + ";") for t in evidence("referential_triggers")]
parts += [
    "## 表13時間、程式及測試",
    fence(read("backend/app/modules/orders/models.py"), "python"),
    "completed_time及cancelled_time均timestamp with time zone，可NULL，無DEFAULT。state_timestamps要求Pending皆空、Completed僅完成非空、Cancelled僅取消非空。timestamp_order禁止早於order_time。complete_order同交易寫完成時間，_cancel_locked同交易寫取消時間及回補，重送保留原時間。完整原碼見results/source/backend/app/modules/orders/service.py。",
    fence(json.dumps(evidence("state_timestamps"), indent=2), "json"),
    "測試test_customer_order_timestamp_checks、test_pickup_within_ten_minutes_and_terminal_states、test_expiry_job_cancels_overdue_orders_once、test_concurrent_complete_and_cancel_leave_one_terminal_state及新增三方終態競爭，結果見第10節與pytest.xml。",
    "## 相較原計畫的變更及原因",
    "1. 依助教回饋表13新增兩個終態時間及CHECK，支援精確狀態追蹤。\n2. request_token及(user_id,request_token)唯一鍵保護下單重送，此欄已在目前提案v5。\n3. auth_session為登入技術表，alembic_version為遷移技術表，未混算業務表。\n4. lower(email)表達式唯一索引支援不分大小寫登入。\n5. 條件唯一、日期／時段exclusion及兩個trigger落實既有業務限制。跨表owner、金額、庫存與器材容量由持鎖service維持。\n6. 0003僅加顧客歷史複合索引，本輪沒有新增migration或核心schema。",
]
write("02_schema_and_constraints.md", "\n\n".join(parts))
parts = ["# 候選鍵、FD、MVD與正規化", "以下依已明定規則及實際鍵列出全部業務關係。"]
for name, _, fields in evidence("schema_catalog"):
    name = name.lower()
    pk = next(
        c["definition"].removeprefix("PRIMARY KEY ")
        for c in cons
        if c["table_name"] == name and c["contype"] == "p"
    )
    uq = [
        c["definition"].removeprefix("UNIQUE ")
        for c in cons
        if c["table_name"] == name and c["contype"] == "u"
    ]
    parts += [
        "## " + name,
        f"候選鍵 `{pk}`"
        + ("，另有 " + "、".join("`" + u + "`" for u in uq) if uq else "")
        + "。",
        f"重要FD：`{pk} → 該表其餘屬性`。",
    ]
parts += [
    "## 1NF、2NF、3NF與BCNF",
    "欄位保存原子值，user_role拆出多角色，event_session拆出多個營業時段。inventory整個(assignment_id,product_id)決定當場售價與數量，product_id無法決定當場價格。order_item整個(order_id,product_id)決定單價快照與數量。event_sponsor、event_equipment、staff_assignment的金額、配置量及職務依整個關係決定，沒有部分相依。名稱與品牌歸實體表，交易只保存FK，依明定FD符合3NF，多數表亦符合BCNF。",
    "app_user email的候選鍵需以lower(email)等價類解讀。booth_assignment的application_id、booth_id只在Active子集合唯一，是條件FD，取消後可重複，不能視為全表候選鍵。日期exclusion為區間限制，不是一般等值FD。",
    "## MVD與4NF",
    "若UserRoleOrder(user_id,role,order_id)合併會員角色及訂單，會有獨立的user_id ↠ role與user_id ↠ order_id，形成笛卡兒積。目前拆為user_role和customer_order。同場贊助、人員、器材若合成一表亦有獨立多值集合的交叉乘積，已拆為三個關係。就已明定相依關係，現有關係沒有額外獨立非平凡MVD，4NF結論限於這些規則。",
    "## 刻意保存的歷史與衍生值",
    "order_item.unit_price為成交快照，不由現在product.base_price決定。customer_order.total_amount可由明細加總，是刻意保存的衍生值。inventory.remaining_qty為持鎖交易維護的餘量。跨表一致性由service、rollback及整庫品質檢查維持，未宣稱CHECK可以跨表核算。保留Cancelled分配與訂單支援歷史分析，Q03不能只用Active推估過去績效。",
]
write("03_normalization.md", "\n\n".join(parts))
write(
    "04_nosql.md",
    f"""
# MongoDB設計與實際文件

版本 `{mongo["version"]}`，database `{mongo["database"]}`，collection `{mongo["collection"]}`，共{mongo["count"]:,}筆。下面文件由實庫find_one回讀，synthetic=true及dataset=history-v2明示歷史合成。BSON UTC日期匯出為UTC字串，沒有以理想化JSON代替實際文件。

{table(["action", "筆數", "首次UTC", "最後UTC"], [(r["_id"], r["count"], r["first"], r["last"]) for r in mongo["actions"]])}

共用event_id、action、session_id、user_id、timestamp，匿名user_id為null。本批匿名公開觀測{mongo["anonymous"]:,}筆。五種公開行為可依Observation選填market_id、product_id、vendor_id、category_id、keyword、result_count、filters。place_order及complete_order由後端寫order_id、assignment_id及登入user_id。合成標記屬生成器擴充，公開API不接受任意額外欄位。

`POST /api/v1/behavior/events`驗證UUID、BigInt上限、可見參照資源，拒絕額外欄位及偽造交易action，身分由cookie取得。公開搜尋的result_count及keyword來自前端，屬觀測值，不是不可竄改的稽核。搜尋市集、搜尋商品、點入市集、展開商品及品牌會觸發公開觀測，共用Hook排除純資源refresh及短時間相同路徑。成功訂單及取貨由orders/router.py在service commit後記錄，失敗交易不寫成功事件。

去重為event_id unique加updateOne($setOnInsert,upsert=True)。訂單event_id固定place_order:<id>及complete_order:<id>，重送不重複。公開事件為UUID，去重相同UUID，沒有把不同UUID自動歸因為同一人的重複點擊。

正式client connect/socket/wait queue預設300ms，retryWrites=False、retryReads=False，初始化或寫入PyMongoError回False並記log，主要HTTP可繼續。沒有跨庫交易、outbox或durable retry，離線期間可能漏觀測，重連只重試初始化及之後的寫入。實測test_real_observations_and_dedup、test_committed_order_events_are_idempotent、test_unavailable_mongo_does_not_fail_primary_api、test_order_commit_survives_unavailable_mongo均列於pytest.xml。

## 實際索引
{fence(json.dumps(mongo["indexes"], ensure_ascii=False, indent=2), "json")}

## 七種行為實際文件
{"".join("### " + r["action"] + "\n" + fence(json.dumps(r, ensure_ascii=False, indent=2), "json") for r in mongo["samples"])}

## 與PostgreSQL整合

Mongo沒有外鍵，API寫入及資料品質檢查驗證參照。Q08在同一歷史期間以product_id聚合瀏覽，再與PostgreSQL完成明細合併。完成訂單數除瀏覽事件數可以大於1，沒有記錄瀏覽的線下下單亦可成交。views=0回null，沒有稱為使用者層級轉換率。

{fence(json.dumps(evidence("mongo_quality"), ensure_ascii=False, indent=2), "json")}
""",
)
if (RES / "mongo_live_observations.json").exists():
    live = evidence("mongo_live_observations")
    path = OUT / "04_nosql.md"
    extra = (
        "\n## 實際UI/API觀測補充\n\n最終還原環境的真實瀏覽器操作另記錄於 "
        + live["database"]
        + "."
        + live["collection"]
        + "，這些操作仍使用課程合成帳號，沒有真實使用者資料。歷史350,000筆與這批未標記history-v2的Demo觀測分開。完整實際action數及每類find_one文件在results/mongo_live_observations.json。\n"
        + fence(json.dumps(live, ensure_ascii=False, indent=2), "json")
    )
    path.write_text(path.read_text(encoding="utf-8") + extra, encoding="utf-8")
sources = [
    (
        "花博公園長廊廣場",
        "臺北市中山區玉門街1號",
        "https://m.moa.gov.tw/FarmerMarket/Detail/11",
    ),
    (
        "松山文創園區",
        "臺北市信義區光復南路133號",
        "https://www.songshanculturalpark.org/index.php",
    ),
    (
        "華山1914文化創意產業園區",
        "臺北市中正區八德路一段1號",
        "https://media.huashan1914.com/w/huashan1914/Park",
    ),
    (
        "希望廣場",
        "臺北市中正區北平東路31號",
        "https://www.ehope.org.tw/assets/exhibition_hint_2023.162a53e1.pdf",
    ),
]
write(
    "05_data_sources_and_generation.md",
    f"""
# 資料來源、期間與品質

公開場地名稱地址於2026-12-11查核，僅取事實，未複製照片或整篇文字。希望廣場採活動規範的北平東路31號，未採舊農業資料頁的林森北路27-1號。

{table(["場地", "地址", "來源"], sources)}

活動日期、品牌、商品、會員、人員、贊助、器材配置、價格、庫存、訂單及行為均為課程合成。使用公開場地不表示確有這些活動。email使用example.test，電話為示例號碼，無真實消費者資料。品牌及商品為自然中文名稱，description保留合成標示。

## 三種資料範圍

1. history-v2：104場合成歷史，2026-09-05至11-29，13週六日四場地，每場10:00–18:00。分析統一為臺北`[2026-09-01,2026-12-01)`，RFM參考日2026-12-01。PostgreSQL description含[history-v2]，Mongo dataset=history-v2。
2. Demo：seed的6場不同狀態與1筆完成訂單，日期依執行當日，全部排除歷史分析。初次瀏覽器測試寫market測試庫，完整資料驗證另用還原副本。原始handoff_history_demo與正式備份不接受測試寫入，分析以history-v2標記排除所有新增Demo資料。
3. benchmark：從handoff_history_demo複製至handoff_benchmark，量測時無API寫入，不擴大資料。實驗DDL及planner設定rollback。

## 生成規則

PostgreSQL固定亂數60061211，Mongo60061212。Decimal、ORM批次寫入、全部約束啟用，PostgreSQL同交易生成失敗回滾。確認名稱須等於目前_demo/_test/_benchmark，已有history-v2拒絕再次加入。Mongo固定event_id，可--behavior-only冪等重跑。

5,000位顧客中20%為1–3次偶爾購買者，其餘bounded lognormal，最多72張下單機會，打散抽樣且同日最多6筆。實際下單者{evidence("customer_distribution")[0]["customers"]:,}人，最多下單{evidence("customer_distribution")[0]["max_orders"]}筆、最多完成{evidence("completed_customer_max")[0]["max_completed"]}筆，RFM最大回溯{metrics["max_recency_days"]}天。

市場需求採lognormal、場地與週末權重，攤位再採lognormal，保留長尾。每場20/24/28/32個攤位、約72–92%分配，至少一個已分配攤位無訂單。一個歷史分配在營業後退場為Cancelled，過去成交仍保留。300品牌輪替，5分類各10種商品名稱，依分類及品牌調整價格。每訂單1/2/3品項機率0.2/0.6/0.2，每品數量1/2/3機率0.80/0.18/0.02。

午間主要尖峰、下午次尖峰，下午較高取消機率。完成時間為下單後1–8分鐘，取消10分鐘，皆在營業內。以上為生成假設，不能作真實市場調查結論。實際客單與價格如下及附件。

{fence(json.dumps(evidence("order_distribution"), ensure_ascii=False, indent=2), "json")}

80合成Staff加seed1人，歷史每場6職務，同日四場不重用。12器材類型，每場配置，通過重疊容量檢查。24合成贊助商加seed1個，每場2–4個。歷史100,000訂單，含Demo為{counts["customer_order"]:,}，明細{counts["order_item"]:,}，Mongo{mongo["count"]:,}。

{table(["表", "筆數"], sorted(counts.items()))}

成功交易行為對應實際訂單，place_order100,000筆，complete_order89,767筆，時間為對應交易後100ms。其餘160,233公開行為由相同市場及時段抽樣，搜尋／瀏覽在相關訂單之前5–1,800秒。約四分之一匿名，搜尋字不空白、結果數依當時市場商品供給核算。沒有生成取消API action或宣稱每位顧客完整funnel。

## 實際品質結果
{fence(json.dumps(stats["failures"], indent=2), "json")}
{fence(json.dumps(evidence("mongo_quality"), indent=2), "json")}

customer_distribution、price_distribution、dataset_counts及engineering_names包含完整分布與工程名稱檢查。small生成回歸測試另核對期間、上限、營收等價、歷史分配及Mongo冪等。
""",
)
write(
    "06_functional_sql.md",
    read("docs/functional-sql.md")
    + """

## 實際ORM發出的SQL

results/functional_sql_trace.jsonl由本輪pytest的SQLAlchemy before_cursor_execute擷取，每列附test nodeid及真正送至PostgreSQL的SQL，未保存parameters，避免密碼摘要、cookie及個人值。可依測試名稱定位市集搜尋、申請、分配、庫存、下單、取貨、取消、器材及報表。

上文:name為參數化業務語意，trace是psycopg的%(name)s形式。第9節記載精確lock order及mode，包含C的market/assignment FOR SHARE，完整service原碼隨包附上。共8項功能，非假API或未執行的理想流程。
""",
)
parts = [
    "# 八項營運分析定稿",
    "完整CSV/JSON在results/analysis，期間及參考日在scope.json，全部由analysis/run_all.py實際查詢。",
    "Q01只比Finished，同venue、同系列（名稱｜前）、同星期及總營業秒數，前場不存在或零營收則null。它是可比場次變動，沒有控制天氣或品牌組合，不能推論因果。",
    "Q02 category_share_pct為分類完成明細營收/全體完成明細營收，同分類各商品重複比例，不能再加總重複值。另計top10商品及top10%商品集中度。",
    "Q03 current_allocated_pct=有Active分配攤位/實體攤位，historical_ever_allocated_pct=曾有任何分配攤位/實體攤位，revenue_per_ever_allocated_booth=歷史全部完成營收/曾分配攤位。zero_sales_booths=曾分配且完成營收為0，含只有取消訂單者，未分配不計。缺少分配取消時間，無法重建逐分鐘佔用，沒有稱時間加權使用率。",
    "Q04依下單的臺北星期及小時，訂單分母含Completed/Cancelled/Pending，收入僅Completed，取消率=Cancelled/全部訂單。",
    "Q05 F為區間內完成訂單，M為其總額，R為固定參考日期減最後完成的臺北日期。回購為F>=2的完成購買者比例。分群使用明確R/F門檻。NTILE以user_id破同分，不當作自然客群。5,000位候選顧客中零完成者另列，不進RFM。",
    "Q06限兩種search action、trim非空字串、數值result_count，依action+keyword分組。零結果率=該組result_count=0事件/有效搜尋事件。不同session只作輔助指標，缺失result_count不算零。",
    "Q07 BSON UTC儲存，$isoDayOfWeek及$hour明確timezone=Asia/Taipei，UTC02時為臺北10時。",
    "Q08同期間商品完成訂單事件/商品瀏覽事件，union兩端product_id，views=0回null，可大於1。沒有使用者層級歸因，名稱固定瀏覽成交比。",
]
for i in range(1, 9):
    parts += ["## Q0" + str(i)]
    file = next((ROOT / "analysis").glob(f"Q0{i}*"), None)
    if file and file.suffix == ".sql":
        parts += [fence(file.read_text(encoding="utf-8"))]
    elif file:
        parts += [
            fence(
                (RES / "analysis" / (file.stem + "_executed_pipeline.json")).read_text(
                    encoding="utf-8"
                ),
                "json",
            )
        ]
    else:
        parts += [fence(read("analysis/run_all.py"), "python")]
    parts += [
        "代表性前3列，完整結果保存在附件。",
        fence(json.dumps(q[i][:3], ensure_ascii=False, indent=2), "json"),
    ]
peak = max(q[4], key=lambda r: r["orders"])
lo = min(q[4], key=lambda r: r["cancelled_pct"])
hi = max(q[4], key=lambda r: r["cancelled_pct"])
category = {
    r["category_name"]: (r["category_revenue"], r["category_share_pct"]) for r in q[2]
}
parts += [
    "## 可引用摘要",
    f"全期完成{sum(r['completed_orders'] for r in q[1]):,}筆，收入NT${sum(float(r['revenue']) for r in q[1]):,.2f}。最高收入場為{q[1][0]['market_name']}，NT${q[1][0]['revenue']}，{q[1][0]['completed_orders']}筆，客單{q[1][0]['basket']}。可比較成長率{sum(r['venue_growth_pct'] is not None for r in q[1])}列，其餘無前期。",
    table(["分類", "營收", "營收占比%"], [(k, *v) for k, v in category.items()]),
    f"前10商品占{metrics['top10_product_revenue_share_pct']:.4f}%，前10%商品占{metrics['top10pct_product_revenue_share_pct']:.4f}%。",
    f"Q03實體{sum(r['physical_booths'] for r in q[3]):,}攤，當前有效{sum(r['active_booths'] for r in q[3]):,}，曾分配{sum(r['ever_allocated_booths'] for r in q[3]):,}，零銷售{sum(r['zero_sales_booths'] for r in q[3])}。",
    f"Q04尖峰星期{peak['weekday']}、{peak['hour']}時，{peak['orders']:,}筆，收入{peak['revenue']}，取消{peak['cancelled_pct']}%。取消率最低{lo['weekday']}/{lo['hour']}時{lo['cancelled_pct']}%，最高{hi['weekday']}/{hi['hour']}時{hi['cancelled_pct']}%。",
    f"Q05回購{metrics['repurchase_buyers']:,}/{metrics['buyers']:,}={metrics['repurchase_rate']:.4%}，最大R={metrics['max_recency_days']}天，5,000候選顧客中{5000 - metrics['buyers']}人無完成訂單。",
    table(
        ["分群", "人數", "營收", "營收占比%"],
        [
            (k, v["buyers"], v["revenue"], round(v["revenue_share_pct"], 5))
            for k, v in metrics["segments"].items()
        ],
    ),
    f"Q06有效搜尋{sum(r['searches'] for r in q[6]):,}，零結果{sum(r['zero_results'] for r in q[6]):,}，加權零結果率{sum(r['zero_results'] for r in q[6]) / sum(r['searches'] for r in q[6]):.4%}。首位{q[6][0]['_id']}，{q[6][0]['searches']}次。無麩質等零結果字詞是合成供需缺口，可示範招商分析。",
    f"Q07最大分組{q[7][0]['_id']}，{q[7][0]['events']:,}筆。Q08共{len(q[8]):,}商品，比率須按事件觀測強度解讀。",
]
write("07_business_analytics.md", "\n\n".join(parts))
flat = []


def walk(node, name, sample, path="0"):
    flat.append(
        dict(
            experiment=name,
            sample=sample,
            path=path,
            node_type=node["Node Type"],
            join_type=node.get("Join Type"),
            relation=node.get("Relation Name"),
            index=node.get("Index Name"),
            actual_rows=node.get("Actual Rows"),
            loops=node.get("Actual Loops"),
            shared_hit=node.get("Shared Hit Blocks"),
            shared_read=node.get("Shared Read Blocks"),
            temp_read=node.get("Temp Read Blocks"),
            temp_written=node.get("Temp Written Blocks"),
            heap_fetches=node.get("Heap Fetches"),
        )
    )
    for i, child in enumerate(node.get("Plans", [])):
        walk(child, name, sample, path + "." + str(i))


for exp in defs["experiments"]:
    for i, p in enumerate(data("benchmark/results/" + exp["name"] + ".json")):
        walk(p["Plan"], exp["name"], i + 1)
(RES / "benchmark/plan_nodes.json").write_text(
    json.dumps(flat, indent=2), encoding="utf-8"
)
with (RES / "benchmark/plan_nodes.csv").open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    w = csv.DictWriter(f, fieldnames=flat[0])
    w.writeheader()
    w.writerows(flat)
parts = [
    "# 效能實驗與完整重現資料",
    "業務對應：01為主辦／顧客績效的每位顧客完成筆數與營收，02為顧客歷史列表user_id+時間倒序+LIMIT20，03為本人完成訂單歷史且選必要欄位，04為商品分類成交報表三表聚合JOIN，Mongo為單日熱門商品搜尋字詞統計。",
    "標準差使用五次量測的母體pstdev。PostgreSQL各配置1次暖機、5次正式EXPLAIN ANALYZE BUFFERS，Mongo先取聚合結果再5次executionStats。01/02/03比較有序結果hash，04排序聚合列再比，Mongo比較兩次實際聚合結果，等價assertion全部通過。單機Docker VM快取及背景服務共享，數值為查詢內部時間，未含API網路延遲。",
    fence(
        json.dumps(
            dict(
                counts=counts,
                benchmark_database="handoff_benchmark",
                buyer=perf["buyer"],
                samples=perf["samples"],
            ),
            indent=2,
        ),
        "json",
    ),
    "## 環境",
    fence(
        json.dumps(
            dict(
                database=evidence("environment"),
                host_cpu=data("output/handoff/host_cpu.json"),
                host_memory=data("output/handoff/host_memory.json"),
                settings=evidence("pg_settings"),
            ),
            ensure_ascii=False,
            indent=2,
        ),
        "json",
    ),
    read("benchmark/results/performance_report.md"),
]
pby = {r["experiment"]: r for r in perf["results"]}
pairs = [
    ("01_correlated", "01_grouped"),
    ("02_single", "02_composite"),
    ("03_baseline", "03_covering"),
    ("03_covering", "03_partial_covering"),
]
parts += [
    "## 對應基準比較",
    table(
        ["前", "後", "中位數改善倍數"],
        [(a, b, round(pby[a]["median_ms"] / pby[b]["median_ms"], 4)) for a, b in pairs],
    ),
    "03 partial版本同時是covering，不能把所有改善僅歸因partial。Heap Fetches見plan_nodes，資料更新後visibility map可能仍需回heap，不能只憑INCLUDE宣稱完全免heap。",
]
for exp in defs["experiments"]:
    nodes = [n for n in flat if n["experiment"] == exp["name"] and n["sample"] == 1]
    parts += [
        "## " + exp["name"],
        fence(exp["sql"]),
        "DDL執行歷程：",
        fence("\n".join(exp["index_changes"]) or "-- 尚未執行實驗DDL，使用原有索引"),
        f"結果列{exp['result_rows']}，等價檢查SHA-256 `{exp['result_sha256']}`。",
        table(
            ["Node", "Rows", "Loops", "Hit", "Read", "Index"],
            [
                (
                    n["node_type"],
                    n["actual_rows"],
                    n["loops"],
                    n["shared_hit"],
                    n["shared_read"],
                    n["index"],
                )
                for n in nodes
            ],
        ),
        f"全部5次raw計畫在results/benchmark/{exp['name']}.json，plan_nodes.csv/json展平所有sample節點、Scan、Join、rows、loops及buffers。",
    ]
parts += [
    "## MongoDB",
    fence(read("benchmark/results/mongo_pipeline.json"), "json"),
    fence(read("benchmark/results/mongo_measurements.json"), "json"),
    "索引DDL為db.user_actions.createIndex({action:1,timestamp:1})。COLLSCAN使用hint {$natural:1}，索引使用action_1_timestamp_1，條件、期間及dataset完全相同，結果等價。完整executionStats在mongo_natural.json和mongo_index.json。",
    f"MongoDB自然掃描與索引掃描的中位時間比為 {data('benchmark/results/mongo_measurements.json')[0]['median_ms'] / data('benchmark/results/mongo_measurements.json')[1]['median_ms']:.2f} 倍。MongoexecutionTimeMillis為整數ms，需連同各次樣本與掃描文件數解讀。",
    "## 正式Schema決策",
    "0003的ix_customer_order_user_history(user_id,order_time DESC,order_id DESC)與顧客歷史API過濾排序相符，繼續保留。顧客分布修正後單次查詢為微秒等級，報告同時列絕對ms，避免只報倍數。single、covering及partial covering僅用於隔離實驗，不繼續疊加正式索引，降低重複索引及寫入成本。04強制演算法是教學比較，正式查詢由optimizer選擇。Mongo沿用store.initialize的3個業務索引，測試不修改collection索引。",
]
write("08_performance_experiments.md", "\n\n".join(parts))
write(
    "09_transactions_and_concurrency.md",
    """
# 交易與併行實測

PostgreSQL預設READ COMMITTED，service在持鎖後重驗資料。不同Session的鎖定競爭及實際SQL可由functional_sql_trace核對。

1. A改期或取消先market FOR UPDATE，再依id鎖場地及器材等相關資源，回呼共用原Session。
2. B審核及分配先market，再application、booth及assignment。Active申請及攤位兩個partial unique保護直接寫入。
3. C下單market FOR SHARE、assignment FOR SHARE，再inventory依(assignment_id,product_id) FOR UPDATE。終態操作同前兩級，再customer_order FOR UPDATE，取消最後鎖inventory回補。多商品依鍵排序。
4. D先market，再依equipment_id FOR UPDATE，核算非取消且日期相交的最大同日需求，改期與下修器材總量也重驗。

C對不同攤位可SHARE並行。等待鎖後再查(user_id,request_token)，同token且同內容回原訂單，內容不同回409。唯一鍵衝突時rollback再重查原訂單。

C完整下單、完成及手動取消各自commit，例外退出request Session時rollback。A/B回呼可flush且由外層commit，不能在hook自行提交。逾時job每分配一筆交易，重鎖後重讀clock_timestamp，與transaction-start now()區分。Mongo成功事件在PostgreSQL commit後，輔助寫入失敗不撤銷已完成交易。

| 需求 | 實際測試 |
| --- | --- |
| 最後一件商品 | test_two_customers_race_for_the_last_item |
| 重送token競爭 | test_concurrent_requests_with_one_token_create_one_order、test_token_unique_key_wait_resolves_to_one_order |
| 重複攤位／申請分配 | test_concurrent_assignment_of_same_booth、test_concurrent_assignment_of_same_application |
| Partial UNIQUE | test_partial_unique_index_is_last_line_of_defence |
| 器材容量與改期 | test_concurrent_capacity_and_reschedule、test_reschedule_competes_with_allocation_and_total_reduction |
| 完成／取消競爭 | test_concurrent_complete_and_cancel_leave_one_terminal_state |
| 完成／取消／逾時三方 | test_expiry_completion_and_manual_cancel_compete_once |
| 相反商品順序 | test_opposite_line_order_does_not_deadlock |
| 明細失敗rollback | test_order_rejections_roll_back_every_line |
| hook失敗rollback | test_market_cancellation_rolls_back_when_restock_fails、test_cancellation_rejects_wrong_status_stock_or_transaction |
| 整場取消與下單競爭 | test_market_cancellation_waits_for_concurrent_order_transaction |
| Mongo離線及去重 | test_order_commit_survives_unavailable_mongo、test_committed_order_events_are_idempotent |

race helper使用獨立Session及pg_backend_pid，先持有衝突列鎖，以pg_blocking_pids確認排隊再釋放。新增三方終態測試鎖市集，確認3個操作同時排隊，釋放後檢查Cancelled只回補一次、completed_time為NULL、再次expiry為0。

operations-integration.spec.ts使用4個獨立browser context爭攤位及最後商品，並核對D報表和PostgreSQL。這些是多連線一致性測試，未執行千人壓力測試。完整原碼及實測結果見附件。
""",
)
validation = {}
xml = ROOT / "output/handoff/pytest.xml"
if xml.exists():
    tests = list(ET.parse(xml).getroot().iter("testcase"))
    validation["pytest"] = dict(
        tests=len(tests),
        failed=sum(
            t.find("failure") is not None or t.find("error") is not None for t in tests
        ),
        skipped=sum(t.find("skipped") is not None for t in tests),
    )
    validation["concurrency_and_data_test_nodes"] = [
        t.attrib
        for t in tests
        if any(
            k in t.attrib.get("name", "")
            for k in [
                "race",
                "concurrent",
                "compete",
                "rollback",
                "roll_back",
                "timestamp",
                "unavailable",
                "dedup",
                "history_scope",
            ]
        )
    ]
log = read("output/handoff/playwright.log")
start = log.find('{\n  "config"')
if start >= 0:
    validation["playwright"] = json.loads(log[start:])["stats"]
restore_runs = []
for restored_log in sorted(
    (ROOT / "output/handoff").glob("playwright-restored*.log"),
    key=lambda p: p.stat().st_mtime,
):
    raw = restored_log.read_text(encoding="utf-8-sig")
    start = raw.find('{\n  "config"')
    if start >= 0:
        stats_run = json.loads(raw[start:])["stats"]
        restore_runs.append(dict(file=restored_log.name, stats=stats_run))
        shutil.copyfile(restored_log, RES / restored_log.name)
if restore_runs:
    validation["playwright_restored_runs"] = restore_runs
    validation["playwright_fresh_restored"] = restore_runs[-1]["stats"]
validation["typescript"] = dict(
    executed=(ROOT / "output/handoff/typescript.log").exists(),
    output=read("output/handoff/typescript.log"),
)
validation["production_build"] = dict(
    passed="built in" in read("output/handoff/build.log")
)
validation["schema_drift"] = dict(
    passed="No new upgrade operations detected."
    in read("output/handoff/evidence-export.log")
)
validation["quality"] = stats["failures"]
validation["mongo_quality"] = evidence("mongo_quality")
if (ROOT / "output/handoff/restore-validation/data_statistics.json").exists():
    restored = data("output/handoff/restore-validation/data_statistics.json")
    validation["restore_same_services_new_databases"] = dict(
        counts_equal=restored["postgresql"] == counts,
        mongo_count_equal=restored["mongo"] == mongo["count"],
        failures=restored["failures"],
    )
    validation["restore_analysis_byte_equal"] = {
        p.name: p.read_bytes()
        == (ROOT / "output/handoff/restore-analysis" / p.name).read_bytes()
        for p in (ROOT / "analysis/results").glob("Q0*.json")
        if "executed_pipeline" not in p.name
    }
validation["clean_install_initial_uncached"] = (
    data("output/handoff/clean-install.json")
    if (ROOT / "output/handoff/clean-install.json").exists()
    else dict(status="尚未完成，禁止列通過")
)
if (ROOT / "output/handoff/clean-install-final.json").exists():
    validation["clean_install"] = data("output/handoff/clean-install-final.json")
    for name in ["clean-install-final.json", "clean-install-final.log"]:
        shutil.copyfile(ROOT / "output/handoff" / name, RES / name)
else:
    validation["clean_install"] = validation["clean_install_initial_uncached"]
if (RES / "post_browser_analysis_equivalence.json").exists():
    validation["post_browser_scope_isolation"] = evidence(
        "post_browser_analysis_equivalence"
    )
(RES / "validation_summary.json").write_text(
    json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8"
)
write(
    "10_final_validation.md",
    f"""
# 最終驗證、備份與未完成項目

測試於2026-12-11 Asia/Taipei實跑，原始UTC時間保留。只依原始結果列狀態，未執行不列通過。

{fence(json.dumps(validation, ensure_ascii=False, indent=2), "json")}

pytest log/JUnit XML、Playwright完整輸出、TypeScript、build及Alembic check均在results。首次SQL回歸發現Q04的hour別名語法，已補AS並重跑完整測試，證據匯出工具的alias及括號亦已修正，沒有將失敗輪次列通過。完整還原資料首輪另發現B市集選單100筆截斷，已補分頁並保留URL頁碼。瀏覽器測試改為精確文字匹配、分開市集及資源分頁、等待新選項完成換頁。playwright_restored_runs保留每輪實際結果，最後一輪才是完成驗收狀態。原始小Demo環境22項通過及完整還原環境最終22項通過均分開記錄。

正式backups已更新history-v2，含custom PostgreSQL dump、Mongo gzip archive及SHA-256 manifest。auth_session排除於備份。交接ZIP只放manifest與驗證結果，避免重複整批原始資料，完整備份由Repository backups取得。

先還原到新handoff_restored_demo及handoff_restored_behavior，不覆寫原庫，重跑品質及八項分析，逐檔byte比較見上。全新Compose網路與volume的clean installation及restore另記clean_install，未用新database冒充全新環境。

## 書面及人工接手

1. 書面Chat依本包更新正式報告數字與敘述，本輪保留final_report.tex/pdf。效能圖採figures/performance-v2.png。
2. Git帳號與真實姓名、工時、分工比例、個別心得由組員核實。
3. YouTube網址及課程平台上傳繳交由組員完成。
4. Mongo離線可能漏觀測，沒有跨庫exactly-once保證，Q08為事件比值。
5. 未執行公開HTTPS部署或大量負載測試，本輪為本機隔離Docker、真實資料庫、多連線及瀏覽器驗證。

獨立分支未合併main、未代繳，migration仍0003。clean_install_initial_uncached記錄依賴從零下載的首輪安裝，clean_install記錄修正分頁後的最終Git版本在另一個全新Compose專案及volume的安裝、兩庫還原與八項分析核對。後者使用已驗證的Docker依賴快取，不混稱再次無快取下載。
""",
)
log = git("log", "--no-merges", "--format=%H%x09%an%x09%s", base)
records = [
    dict(zip(["commit", "author", "subject"], line.split("\t", 2)))
    for line in log.splitlines()
]
(RES / "git_contributions.json").write_text(
    json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
)
write(
    "11_team_contributions.md",
    """
# 分工與Git可核實貢獻

| 角色 | Git作者帳號 | 可核實內容 |
| --- | --- | --- |
| A及共用架構 | Alanchou888 | 51b664a Schema，edd337e A，fb1331d驗證，97dd34d交接，fca77f0首頁 |
| B | Lynn903221 | e15e02e品牌商品攤位申請分配，35b5379瀏覽器驗收 |
| C | wan | d3481e8庫存訂單API，130d050前端，2ad5223逾時job，0ab634f callbacks，a31e8e7及10d914a整合測試 |
| D | LeoChou2005 | 6d3e1a9營運資源報表及驗收，c18aa6a表單定位 |
| E與期末整合 | Alanchou888 | b48e6f7 Mongo，c0aaee6資料與分析，71127dc報告素材，9b7df60觀測修正，6a7cb25還原驗收 |

PR #5於6d0208462c6bdf678f8b9cdfa4f034aa58397c8a合併。本輪在codex/report-data-handoff修正資料分析及建立素材包，未合併main。完整commit、作者及subject在results/git_contributions.json，沒有匯出私人email。

Git作者只證明版本紀錄，真實姓名／學號對應、工時、個人心得及百分比需組員確認。不得用commit數推算工時或捏造個人經歷。Codex協作揭露依課程規範處理。
""",
)
report_base = {}
for name in ["final_report.tex", "final_report.pdf"]:
    p = ROOT / "report/final" / name
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    report_base[name] = dict(
        bytes=p.stat().st_size,
        sha256=digest,
        same_as_merged_baseline=hashlib.sha256(
            subprocess.check_output(
                ["git", "show", base + ":report/final/" + name], cwd=ROOT
            )
        ).hexdigest()
        == digest,
    )
(RES / "report_baseline.json").write_text(
    json.dumps(report_base, indent=2), encoding="utf-8"
)
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
for ax, (title, names) in zip(
    axes,
    [
        ("SQL rewrite", ["01_correlated", "01_grouped"]),
        ("Customer history", ["02_single", "02_composite"]),
        ("Completed history", ["03_baseline", "03_covering", "03_partial_covering"]),
    ],
):
    vals = [pby[n]["median_ms"] for n in names]
    bars = ax.bar(
        range(len(names)), vals, color=["#55766b", "#c58f66", "#a4af91"][: len(names)]
    )
    ax.set_xticks(
        range(len(names)),
        [n.split("_", 1)[1].replace("_", "\n") for n in names],
        fontsize=8,
    )
    ax.set_title(title)
    ax.set_ylabel("Median execution (ms)")
    for bar, v in zip(bars, vals):
        ax.annotate(
            f"{v:.3f}",
            (bar.get_x() + bar.get_width() / 2, v),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            fontsize=8,
        )
    ax.set_ylim(0, max(vals) * 1.25)
fig.suptitle(
    "history-v2, five measured EXPLAIN ANALYZE samples per configuration", fontsize=10
)
fig.tight_layout()
fig.savefig(FIG / "performance-v2.png", dpi=180)
plt.close(fig)
write(
    "figures/README.md",
    """
# 圖表來源

existing-design-page-03/04/05.png為既有final_report.pdf的ERD，06/07為關聯綱要，原樣render，proposal-sources含TikZ與屬性manifest。original-proposal-v4-page-05/07/10.png是使用者原v4 PDF的ERD、綱要及表13，用於與新增兩個時間欄位對照。existing-architecture.png沿用既有架構圖。

homepage-current.png與organizer-current.png由scripts/capture_handoff.mjs操作本機實際服務後擷取，狀態在results/browser-capture.json。performance-v2.png由本輪五次實測中位數繪製，單位ms，三個量級分開呈現，沒有自行編造數據。
""",
)
front = """# 集日｜書面報告交接包

供既有書面Chat完整閱讀。只做技術定稿，正式報告正文保留原樣。請以本包替換舊報告的2025期間、663天、單人2407筆、舊總筆數及效能倍數。營運數字為明示的合成課程資料。來源為已合併PR #5，獨立分支codex/report-data-handoff，未合併main、未代繳或改版UI。原始CSV與執行計畫隨ZIP附上。測試狀態見第10節，人工分工見第11節。

"""
sections = sorted(OUT.glob("[01][0-9]_*.md"))
combined = front + "\n\n".join(
    "<!-- " + p.name + " -->\n\n" + p.read_text(encoding="utf-8") for p in sections
)
(ROOT / "REPORT_HANDOFF.md").write_text(combined, encoding="utf-8")
shutil.copyfile(ROOT / "REPORT_HANDOFF.md", OUT / "REPORT_HANDOFF.md")
(OUT / "package_context.json").write_text(
    json.dumps(
        dict(
            branch=git("branch", "--show-current"),
            source_revision=git("rev-parse", "HEAD"),
            merged_baseline=base,
            report_unchanged=report_base,
            scope=data("analysis/results/scope.json")[0],
        ),
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
print("Built", len(sections), "chapters, combined bytes", len(combined.encode("utf-8")))
