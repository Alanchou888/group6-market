# history-v2資料生成

完整生成規則與實測量在[第5份交接](../../report/handoff/05_data_sources_and_generation.md)。固定PostgreSQL seed60061211、Mongo60061212。full與benchmark均104場歷史、100,000訂單，small為8場3,000訂單。客戶有界長尾且每日最多6筆。歷史2026年9至11月，Demo另列。Mongo成功事件依真實生成訂單與時點，重送冪等。

在新_demo/_test/_benchmark庫先跑Alembic，再執行`python -m app.final_data --profile full --confirm-database <資料庫>`，設定獨立MONGO_DATABASE。後續品質、分析、效能、備份與還原步驟見README及REPORT_HANDOFF.md。
