# 效能實驗

每種配置先暖機一次，再量測五次。所有結果來自相同資料與參數。

| 實驗 | 中位時間 ms | 平均 ms | 標準差 ms |
| --- | --- | --- | --- |
| 01_correlated | 165.290 | 166.317 | 13.154 |
| 01_grouped | 19.736 | 19.958 | 0.644 |
| 02_existing_keys | 0.906 | 0.944 | 0.114 |
| 02_single | 1.022 | 1.030 | 0.124 |
| 02_composite | 0.039 | 0.042 | 0.004 |
| 03_baseline | 1.395 | 1.402 | 0.157 |
| 03_covering | 0.037 | 0.039 | 0.004 |
| 03_partial_covering | 0.034 | 0.038 | 0.007 |
| 04_optimizer | 61.076 | 61.845 | 2.561 |
| 04_educational_nestloop | 113.492 | 111.614 | 11.378 |
| 04_educational_hashjoin | 58.020 | 57.519 | 1.297 |
| 04_educational_mergejoin | 88.785 | 88.821 | 5.295 |

01_correlated 至 01_grouped 的中位時間比為 8.38 倍。

02_existing_keys 至 02_composite 的中位時間比為 23.23 倍。

03_baseline 至 03_partial_covering 的中位時間比為 41.03 倍。

04_educational 為教學用的 planner 限制實驗。正式查詢由 04_optimizer 的正常最佳化器決定計畫。

既有 PK、UNIQUE 與約束索引全程保留。可用索引差異請連同各 JSON 的 Scan、Loops、Rows 和 Buffers 判讀。