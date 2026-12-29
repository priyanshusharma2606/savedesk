# Data dictionary

Every file in this folder is made up by `src/generate_portfolio.py` with seed 42. No row describes a real company, person or store. "Today" is 2026-12-21.

The first column of every CSV is `is_synthetic`, always True.

## accounts.csv (one row per dealer group)

| column | meaning |
|---|---|
| account_id | ACC-001 to ACC-060 |
| group_name | Fictional name |
| segment | Single (1 rooftop), Small (2 to 5), Mid (6 to 15), VIP (20 to 30) |
| rooftop_count | Number of stores |
| hq_state | US state code |
| csm_owner | Account manager, fictional |
| start_date | Contract start |
| renewal_date | Next renewal, 1 to 365 days after today |
| ladder_steps | How many products the account has bought, 1 to 6 |
| products | The products, separated by a vertical bar, in ladder order |
| mrr_usd | Monthly recurring revenue: rooftop_count x product prices (A9, A10) |
| exec_last_touch_days | Days since the last contact with an executive |
| nps | Latest score, 0 to 10 |

## rooftops.csv (one row per store)

| column | meaning |
|---|---|
| rooftop_id, account_id | Store id and its dealer group |
| franchise_make | One of the 8 makes in the recall data |
| monthly_new_units | 40 to 250 |
| monthly_used_units | 30 to 200 |
| monthly_repair_orders | 600 to 2,000 |
| service_base_vehicles | 4,000 to 15,000 |

## weekly_metrics.csv (one row per store per week, 12 weeks)

| column | meaning |
|---|---|
| week_start | Monday. The last one is 2026-12-14 |
| rooftop_id, account_id | Store id and its dealer group |
| inbound_calls | 300 to 900. One level per store, with 5% weekly noise |
| missed_calls | 36% of inbound_calls |
| callbacks_1h | Missed calls returned within 1 hour |
| leads_new, leads_worked | 6 x deliveries, and those followed up |
| appts_booked, appts_shown | 1.5 x deliveries, and those who came |
| deliveries | (new + used units) / 4.33 |
| first_service_booked | Deliveries with a first service appointment booked |
| repair_orders | monthly_repair_orders / 4.33 |
| service_visits | 0.9 x repair_orders |
| trade_offers | Service visits where a trade-in value was offered |
| parts_waiting_3d | Repair orders waiting more than 3 days for parts |
| recall_seen | 8 to 30 vehicles with an open recall |
| recall_contacted_7d | Those contacted within 7 days |
| fi_plans_sold | 0.4 x deliveries |
| fi_plans_loaded_7d | Those loaded in the service system within 7 days |
| agent_actions | (200 to 600) x ladder_steps, with 5% weekly noise |

### Normal rates (row A27)

Each store gets one rate, then weekly noise with a spread of 0.02. Counts are rounded.

| rate | average | spread between stores |
|---|---|---|
| first_service_booked / deliveries | 0.23 | 0.02 |
| trade_offers / service_visits | 0.14 | 0.013 |
| parts_waiting_3d / repair_orders | 0.1 | 0.015 |
| recall_contacted_7d / recall_seen | 0.78 | 0.05 |
| callbacks_1h / missed_calls | 0.88 | 0.02 |
| fi_plans_loaded_7d / fi_plans_sold | 0.93 | 0.02 |
| appts_shown / appts_booked | 0.72 | 0.04 |
| leads_worked / leads_new | 0.75 | 0.05 |

## tickets.csv (one row per support ticket)

| column | meaning |
|---|---|
| ticket_id, account_id | Ticket id and its dealer group |
| opened_date | Date opened |
| severity | 1 (most serious) to 3 |
| status | Open or Closed |
| topic | Short subject |

## initiatives.csv (12 internal projects)

| column | meaning |
|---|---|
| initiative, owner, due_date | What, who and when |
| reported_status | Green, Amber or Red, as the owner reported it. Some are wrong on purpose |
| last_update | Date of the last update |
| pct_complete | 0 to 100 |
| next_step | Next action |

## mrr_movements.csv (one row per month)

| column | meaning |
|---|---|
| month | YYYY-MM |
| start_mrr, expansion, contraction, churn, end_mrr | USD. end = start + expansion - contraction - churn |

The last end_mrr equals total mrr_usd in accounts.csv.

## scenarios.csv (the answer key)

Accounts with a planted problem or opportunity. The engine must never read this file. It is only for testing whether the engine finds them.

| code | scenario | accounts |
|---|---|---|
| S1 | Gone quiet | 6 |
| S2 | Sales to Service break | 3 |
| S3 | Service to Parts break | 2 |
| S4 | Recall to Service break | 4 |
| S5 | Ready to expand | 5 |
| S6 | F&I to Service break | 2 |

Columns: account_id, scenario, scenario_name. An account has at most one scenario.
