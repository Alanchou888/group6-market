# 效能實驗

每種配置先暖機一次，再量測五次。所有結果來自相同資料與參數。

| 實驗 | 中位時間 ms | 平均 ms | 標準差 ms |
| --- | --- | --- | --- |
| 01_correlated | 147.418 | 152.698 | 11.739 |
| 01_grouped | 20.407 | 20.404 | 0.211 |
| 02_existing_keys | 0.070 | 0.072 | 0.004 |
| 02_single | 0.067 | 0.075 | 0.015 |
| 02_composite | 0.038 | 0.040 | 0.005 |
| 03_baseline | 0.071 | 0.079 | 0.017 |
| 03_covering | 0.044 | 0.062 | 0.040 |
| 03_partial_covering | 0.032 | 0.032 | 0.001 |
| 04_optimizer | 59.392 | 60.188 | 2.153 |
| 04_educational_nestloop | 101.492 | 101.802 | 2.079 |
| 04_educational_hashjoin | 57.906 | 58.119 | 1.568 |
| 04_educational_mergejoin | 85.025 | 85.791 | 3.076 |

01_correlated 至 01_grouped 的中位時間比為 7.22 倍。

02_existing_keys 至 02_composite 的中位時間比為 1.84 倍。

03_baseline 至 03_partial_covering 的中位時間比為 2.22 倍。

04_educational 為教學用的 planner 限制實驗。正式查詢由 04_optimizer 的正常最佳化器決定計畫。

既有 PK、UNIQUE 與約束索引全程保留。可用索引差異請連同各 JSON 的 Scan、Loops、Rows 和 Buffers 判讀。