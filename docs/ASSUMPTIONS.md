# Assumptions

Every threshold, price and benchmark in SaveDesk points to a row in this table. Links are in [SOURCES.md](SOURCES.md).

Types:

- **SOURCED**: taken from a primary page.
- **SECONDHAND**: quoted by another site, not read at the original.
- **ASSUMPTION**: my own choice.

| id | parameter | value | type | source and date | note |
|---|---|---|---|---|---|
| A1 | First service appointment booked at purchase, all buyers | 23% | SOURCED | Cox Automotive ownership study, 2025 | All buyers, not new-car buyers only |
| A2 | Customers offered a trade-in value during a service visit | 14%, while 33% are highly interested | SOURCED | Cox Automotive ownership study, 2025 | The page describes the group as "consumers" |
| A3 | Likely to buy from the same dealer again | 74% if they returned for service, 44% if not | SOURCED | Cox Automotive ownership study, 2025 | An association, not proof that service visits cause repeat purchases |
| A4 | Service customers who hit a problem when phoning | 40% | SOURCED | CDK, February 2025 | Covers holds, phone menus, transfers, having to call back and unanswered calls |
| A5 | Sales leads mishandled | 43.2% | SECONDHAND | Foureyes, March 2025 | Quoted by Flai |
| A6 | Dealer labour rate | $186 per hour | SECONDHAND | NADA Data 2025 | Quoted by Convocore as an average for franchised dealers |
| A7 | Average dealer repair spend | $261 | SOURCED | Cox Automotive press release, November 2025 | |
| A8 | Recalled vehicles repaired by the fifth quarter | 61% | SOURCED | NHTSA report DOT HS 813 687, January 2025 | About 67% if a remedy is available within 60 days, about 45% if not available until a year later. Covers major light-vehicle manufacturers |
| A9 | Sales Agent and Service Agent price | $1,250 per rooftop per month each | ASSUMPTION | Midpoint of a vendor's published $1,000 to $1,500 per agent per month | Assumes one agent of each type per rooftop. The vendor does not state a per-rooftop price |
| A10 | Other prices per rooftop per month | Merchandising $600, Recall $500, Reputation $400, Managed Contact Service $2,500 | ASSUMPTION | My own choice | |
| A11 | Public dealer group store counts | Lithia 447, Penske 357, Group 1 254, Asbury 172 | SOURCED | Automotive News Top 150, 2026 | Context only. The Lithia, Penske and Group 1 counts include dealerships outside the United States |
| A12 | GM iMR co-op | Dealer contributes 0.5% of MSRP, optionally 1%, and GM matches | SECONDHAND | Carbuki, July 2026 | Carbuki cites Dealerslink and 9Clouds |
| A13 | H1 Sales to Service break | Below 18% | ASSUMPTION | My own choice | 5 points under A1 |
| A14 | H2 Service to Sales break | Below 10% | ASSUMPTION | My own choice | 4 points under A2 |
| A15 | H3 Service to Parts break | Above 15% of repair orders waiting more than 3 days for parts | ASSUMPTION | My own choice | |
| A16 | H4 Recall to Service break | Below 60% of recall vehicles contacted within 7 days | ASSUMPTION | My own choice | |
| A17 | H5 Phone to Callback break | Below 80% of missed calls returned within 1 hour | ASSUMPTION | My own choice | |
| A18 | H6 F&I to Service break | Below 85% of service plans sold in F&I loaded in the service system within 7 days | ASSUMPTION | My own choice | |
| A19 | Health score points and tiers | As listed under "A19" in [engine.py](../src/engine.py) | ASSUMPTION | My own choice | |
| A20 | VIP account | 20 or more rooftops | ASSUMPTION | My own choice | |
| A21 | Smallest sample for a handoff rule | 50 records in 6 weeks | ASSUMPTION | My own choice | |
| A22 | Manual minutes per task | Account review 90, save plan 60, expansion case 45, Monday brief 120, investor update 60 | ASSUMPTION | My own choice | To be timed with real account managers |
| A23 | How often a person would do each task | Review monthly per account, save plan once per flagged account per month, expansion case monthly per ready account, Monday brief 52/12 times a month, investor update monthly | ASSUMPTION | My own choice | |
| A24 | Labour per recall repair | 1.0 hour | ASSUMPTION | My own choice | |
| A25 | Recall visits that add customer-paid work | 20% | ASSUMPTION | My own choice | |
| A26 | Share of a store's service base affected by a recall | 10% | ASSUMPTION | My own choice | |
| A27 | Normal ranges used to create synthetic data | As listed in [DATA_DICTIONARY.md](../data/synthetic/DATA_DICTIONARY.md) | ASSUMPTION | My own choice | |
| A28 | Expansion ladder view | Revenue per rooftop per year | ASSUMPTION | Calculated from A9 and A10 | $7,200 for the first step, $48,000 for all five agents, $78,000 with Managed Contact Service |
| A29 | Expansion rule | Sell only to Healthy accounts; At Risk and Watch accounts are fixed first | ASSUMPTION | My own choice | |
| A30 | Stale initiative | A Green status with no update for more than 14 days is not true | ASSUMPTION | My own choice | |
| A31 | Save plan re-check | 14 days after the fix is written | ASSUMPTION | My own choice | |
| A32 | Save plan steps | Call within 4 hours, meet within 24, write the fix within 48 | ASSUMPTION | My own choice | |
