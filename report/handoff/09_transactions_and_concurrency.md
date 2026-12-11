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
