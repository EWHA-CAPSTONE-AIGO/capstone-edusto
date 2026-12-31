# KKBox 열 사전 (v1)
## `transactions_clean.parquet` (1행 = 거래 1건)
원본 열
| 열 | 타입 | 뜻 |
| --- | --- | --- |
| `payment_method_id` | int | 결제수단 번호(의미는 비공개) |
| `payment_plan_days` | int | 원본 이용일수. 0이 있음 |
| `plan_list_price` / `actual_amount_paid` | int | 정가 / 실결제액(TWD). 취소 행에도 금액이 있을 수 있음 |
| `is_auto_renew` / `is_cancel` | 0·1 | 자동갱신 / 취소 거래 |
| `transaction_date` / `membership_expire_date` | date | 거래일 / 원본 만료일 |

추가한 열
| 열 | 타입 | 뜻 |
| --- | --- | --- |
| `source_file`, `source_row` | str, int | 원본 파일과 행 번호(헤더 = 1행) |
| `user_id` | str | 가명 ID. `users.parquet`와 연결 |
| `plan_days_adj` | int | 0을 복원한 이용일수 |
| `list_price_adj` | int | 0을 보정한 정가(TWD) |
| `expire_adj` | date | 거래일보다 이른 값을 보정한 만료일 |
| `active_until` | date | 기록 누락까지 연결한 이용 종료일. 유지율·이탈 계산에 사용 |
| `revenue` | int | 매출(TWD). 취소 행은 0 |
| `event_type` | new·renew·cancel | 첫 결제(0원 포함) / 이후 결제 / 취소 |
| `is_first_paid`, `is_free` | bool | 첫 유료 결제 / 0원 결제 |
| `is_churn` | 0·1·빈 값 | 30일 기준 이탈. 빈 값은 관측 종료로 알 수 없음 |
| `is_return` | bool | 이탈 뒤 첫 결제 |
| `same_day_n` | int | 같은 사용자의 같은 날 거래 수 |
| `flag_*` | bool | 이용일수 0, 정가 0, 이른 만료일, 먼 만료일, 기록 누락 |

## `users.parquet` (1행 = 사용자 1명)
`msno`(원본 ID, **외부 공유 금지**), `user_id`, `first_payment_date`(0원 포함), `first_paid_date`, `n_payments`, `n_cancels`, `n_churn`, `revenue_total`(TWD), `gap_method_user`(누락 수단 31·33·34·39 사용), `started_free`, `registration_date`(회원 가입일, 구독 시작일 아님), `no_member_info`, `cohort_reliable`(첫 결제가 2015-04 이후)

## `cohort_monthly_*.csv` (1행 = 코호트 × 달)
`cohort_month`, `month`, `age_months`, `cohort_size`, `active_users`, `retention`(0~1), `paying_users`(0원 결제 포함), `revenue_cash_twd`(결제월), `revenue_accrual_twd`(이용일 배분), `cohort_reliable`

## `sample_v1/`
- `dev_transactions.csv`, `val_transactions.csv`: F1 템플릿 v0의 17열. 금액은 원(1 TWD = 36원 가정). `event_type`의 new는 첫 **유료** 결제. `settlement_*`, `source_grade`, `grade_or_course`, `stage_end_date`는 비어 있고 `segment`는 D.
- `*_labels.csv`: `record_id`로 연결하는 `is_churn`, `is_return`, `is_free`, `flag_far_expire`
- `manifest.json`: seed, 환율, 원본과 결과의 SHA-256
