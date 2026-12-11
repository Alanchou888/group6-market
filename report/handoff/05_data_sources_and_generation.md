# 資料來源、期間與品質

公開場地名稱地址於2026-12-11查核，僅取事實，未複製照片或整篇文字。希望廣場採活動規範的北平東路31號，未採舊農業資料頁的林森北路27-1號。

| 場地 | 地址 | 來源 |
| --- | --- | --- |
| 花博公園長廊廣場 | 臺北市中山區玉門街1號 | https://m.moa.gov.tw/FarmerMarket/Detail/11 |
| 松山文創園區 | 臺北市信義區光復南路133號 | https://www.songshanculturalpark.org/index.php |
| 華山1914文化創意產業園區 | 臺北市中正區八德路一段1號 | https://media.huashan1914.com/w/huashan1914/Park |
| 希望廣場 | 臺北市中正區北平東路31號 | https://www.ehope.org.tw/assets/exhibition_hint_2023.162a53e1.pdf |


活動日期、品牌、商品、會員、人員、贊助、器材配置、價格、庫存、訂單及行為均為課程合成。使用公開場地不表示確有這些活動。email使用example.test，電話為示例號碼，無真實消費者資料。品牌及商品為自然中文名稱，description保留合成標示。

## 三種資料範圍

1. history-v2：104場合成歷史，2026-09-05至11-29，13週六日四場地，每場10:00–18:00。分析統一為臺北`[2026-09-01,2026-12-01)`，RFM參考日2026-12-01。PostgreSQL description含[history-v2]，Mongo dataset=history-v2。
2. Demo：seed的6場不同狀態與1筆完成訂單，日期依執行當日，全部排除歷史分析。初次瀏覽器測試寫market測試庫，完整資料驗證另用還原副本。原始handoff_history_demo與正式備份不接受測試寫入，分析以history-v2標記排除所有新增Demo資料。
3. benchmark：從handoff_history_demo複製至handoff_benchmark，量測時無API寫入，不擴大資料。實驗DDL及planner設定rollback。

## 生成規則

PostgreSQL固定亂數60061211，Mongo60061212。Decimal、ORM批次寫入、全部約束啟用，PostgreSQL同交易生成失敗回滾。確認名稱須等於目前_demo/_test/_benchmark，已有history-v2拒絕再次加入。Mongo固定event_id，可--behavior-only冪等重跑。

5,000位顧客中20%為1–3次偶爾購買者，其餘bounded lognormal，最多72張下單機會，打散抽樣且同日最多6筆。實際下單者4,873人，最多下單61筆、最多完成56筆，RFM最大回溯87天。

市場需求採lognormal、場地與週末權重，攤位再採lognormal，保留長尾。每場20/24/28/32個攤位、約72–92%分配，至少一個已分配攤位無訂單。一個歷史分配在營業後退場為Cancelled，過去成交仍保留。300品牌輪替，5分類各10種商品名稱，依分類及品牌調整價格。每訂單1/2/3品項機率0.2/0.6/0.2，每品數量1/2/3機率0.80/0.18/0.02。

午間主要尖峰、下午次尖峰，下午較高取消機率。完成時間為下單後1–8分鐘，取消10分鐘，皆在營業內。以上為生成假設，不能作真實市場調查結論。實際客單與價格如下及附件。


```json
[
  {
    "status": "Cancelled",
    "orders": 10233,
    "min_amount": "45.00",
    "max_amount": "3780.00",
    "mean_amount": "437.9253395876087169",
    "percentiles": [
      "265.00",
      "1055.00",
      "2015.00"
    ],
    "first_order": "2026-09-05 02:24:17+00:00",
    "last_order": "2026-11-29 09:32:58+00:00"
  },
  {
    "status": "Completed",
    "orders": 89767,
    "min_amount": "45.00",
    "max_amount": "3910.00",
    "mean_amount": "442.1349716488241782",
    "percentiles": [
      "270.00",
      "1065.00",
      "2040.00"
    ],
    "first_order": "2026-09-05 02:04:15+00:00",
    "last_order": "2026-11-29 09:36:06+00:00"
  }
]
```


80合成Staff加seed1人，歷史每場6職務，同日四場不重用。12器材類型，每場配置，通過重疊容量檢查。24合成贊助商加seed1個，每場2–4個。歷史100,000訂單，含Demo為100,001，明細199,907，Mongo350,000。

| 表 | 筆數 |
| --- | --- |
| alembic_version | 1 |
| app_user | 5385 |
| auth_session | 0 |
| booth | 2669 |
| booth_application | 2149 |
| booth_assignment | 2149 |
| customer_order | 100001 |
| equipment | 12 |
| event_equipment | 1248 |
| event_session | 112 |
| event_sponsor | 310 |
| inventory | 21481 |
| market_event | 110 |
| order_item | 199907 |
| product | 3001 |
| product_category | 6 |
| sponsor | 25 |
| staff_assignment | 625 |
| user_role | 5688 |
| vendor_profile | 301 |
| venue | 7 |


成功交易行為對應實際訂單，place_order100,000筆，complete_order89,767筆，時間為對應交易後100ms。其餘160,233公開行為由相同市場及時段抽樣，搜尋／瀏覽在相關訂單之前5–1,800秒。約四分之一匿名，搜尋字不空白、結果數依當時市場商品供給核算。沒有生成取消API action或宣稱每位顧客完整funnel。

## 實際品質結果

```json
{
  "order_amount": 0,
  "state_clock": 0,
  "business_hours": 0,
  "inventory": 0,
  "vendor": 0,
  "assignment": 0,
  "duplicate_booths": 0,
  "equipment": 0,
  "unvalidated_fk": 0,
  "mongo_market_id": 0,
  "mongo_product_id": 0,
  "mongo_vendor_id": 0,
  "mongo_user_id": 0,
  "mongo_category_id": 0
}
```


```json
{
  "blank_searches": 0,
  "outside_analysis_period": 0,
  "duplicate_event_ids": 0,
  "transaction_event_mismatches": 0
}
```


customer_distribution、price_distribution、dataset_counts及engineering_names包含完整分布與工程名稱檢查。small生成回歸測試另核對期間、上限、營收等價、歷史分配及Mongo冪等。
