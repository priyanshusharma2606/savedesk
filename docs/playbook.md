# VIP Save and Handoff Playbook

This playbook explains how SaveDesk spots a dealer group in trouble and what to do in the next 48 hours. The account data is synthetic. Codes such as A13 point to rows in [ASSUMPTIONS.md](ASSUMPTIONS.md). Links to the studies are in [SOURCES.md](SOURCES.md).

## When a save starts

An account gets a save plan when either rule is true:

1. It is **At Risk**: its health score is below 50 (A19).
2. It is a **VIP** with 20 or more rooftops (A20), and it is on Watch or has at least one broken handoff.

A score of 75 or more is Healthy. A score from 50 to 74 is Watch. Every account starts at 100 and loses points (A19):

| Rule | Points lost |
|---|---|
| Agent use down more than 30%, last 4 weeks against the 8 before | 25 |
| Agent use down 15% to 30% | 12 |
| No executive contact for more than 60 days | 15 |
| No executive contact for 31 to 60 days | 7 |
| Each broken handoff, up to 30 in total | 10 |
| An open severity-1 ticket | 10 |
| NPS of 6 or lower | 10 |
| Fewer than 60% of appointments shown | 5 |
| More than 43.2% of new leads not worked (limit from A5) | 5 |
| Renewal within 60 days, when the score is already below 75 | 10 |

## The 48-hour sequence

The step times are my own choice (A32).

**Hours 0 to 4: call and confirm.** The account manager calls the general manager. For a VIP, the founder calls the group's most senior executive. For other accounts, the account manager asks for that call. Confirm the numbers before you discuss a fix. The data may be wrong.

**Hours 4 to 24: meet.** Bring the general manager and both department owners together. Agree what is broken and who owns the fix.

**Hours 24 to 48: write the fix.** Write one fix, one owner, one number and one re-check date for each break. Put them in the fix log.

**Re-check 14 days after the fix is written (A31).** Count only the weeks since the fix, because older weeks hide the change.

If no handoff is broken, use the same sequence for the usage drop or the missing executive contact.

## The six handoffs

Each check covers the last 6 weeks. With fewer than 50 records, the result is "Not enough data" (A21). The causes below are guesses. Confirm each one with the dealer group. The account manager owns every fix, with an owner on each side.

### H1: Sales to Service

- **What you notice:** buyers drive away without a first service appointment.
- **Number to check:** deliveries with a first service appointment booked. Below 18% is a break (A13). The benchmark is 23% of all buyers (A1).
- **Why it matters:** 74% of owners who returned for service are likely to buy from the same dealer again, against 44% of those who did not (A3). This is a link, not proof of cause.
- **Likely cause:** booking is not a fixed step at delivery.
- **Fix:** make the appointment a required step before the keys are handed over.
- **Owners:** Sales Manager and Service Manager.
- **Agent that helps:** Service Agent, if the group does not own it.
- **Re-check:** 14 days after the fix is written.

### H2: Service to Sales

- **What you notice:** service customers leave without hearing what their car is worth.
- **Number to check:** service visits with a trade-in value offered. Below 10% is a break (A14). The benchmark is 14%, while 33% are highly interested (A2).
- **Likely cause:** advisors do not know which customers should get a value.
- **Fix:** give advisors a daily list of those visits.
- **Owners:** Service Manager and Used Car Manager.
- **Agent that helps:** none, this is a process fix.
- **Re-check:** 14 days after the fix is written.

### H3: Service to Parts

- **What you notice:** repairs stop because parts have not arrived.
- **Number to check:** repair orders waiting more than 3 days for parts. Above 15% is a break (A15). There is no outside benchmark.
- **Likely cause:** parts are ordered only after the vehicle arrives.
- **Fix:** check and order parts when the appointment is booked. Review waiting orders daily.
- **Owners:** Service Manager and Parts Manager.
- **Agent that helps:** none, this is a process fix.
- **Re-check:** 14 days after the fix is written.

### H4: Recall to Service

- **What you notice:** vehicles have open recalls and nobody has called the owners.
- **Number to check:** recall vehicles contacted within 7 days. Below 60% is a break (A16). There is no outside benchmark for contact speed. For context, 61% of recalled vehicles are repaired by the fifth quarter (A8).
- **Likely cause:** nobody owns the open recall list.
- **Fix:** give one person the list and a daily contact target.
- **Owners:** Recall Coordinator and Service Manager.
- **Agent that helps:** Recall Agent, if the group does not own it.
- **Re-check:** 14 days after the fix is written.

### H5: Phone to Callback

- **What you notice:** customers call, nobody answers, and nobody calls back.
- **Number to check:** missed calls returned within 1 hour. Below 80% is a break (A17). There is no outside benchmark for callbacks. For context, 40% of service customers hit a problem when phoning (A4).
- **Likely cause:** missed calls have no named owner.
- **Fix:** send every missed call to a named person. Review the open list twice a day.
- **Owners:** Call Center Manager and Service Manager.
- **Agent that helps:** Service Agent, if the group does not own it.
- **Re-check:** 14 days after the fix is written.

### H6: F&I to Service

- **What you notice:** a customer has bought a service plan, but the service desk cannot see it.
- **Number to check:** service plans loaded in the service system within 7 days of sale. Below 85% is a break (A18). There is no outside benchmark.
- **Likely cause:** staff type plans in by hand, in batches.
- **Fix:** load each plan on the day it is sold. Check the list every week.
- **Owners:** F&I Manager and Service Manager.
- **Agent that helps:** none, this is a process fix.
- **Re-check:** 14 days after the fix is written.

## What agents do and what people must do

In SaveDesk, the document agents are written rules, not live AI models.

| Agents do | People must do |
|---|---|
| Score every account by the same rules | Check that the data is right |
| Find broken handoffs | Find the real cause |
| Draft reviews, save plans and expansion cases | Call the general manager and the executive |
| Name the next product to discuss | Decide whether to offer it |
| Flag a Green status that its dates do not support | Give a new date or an honest status |

An agent can support a fix. It cannot make two departments agree on one.

## The expansion ladder

Two things must be true before any step. The account is **Healthy** (A29), and it does not already own that step. At Risk and Watch accounts are fixed first. Agree a target for the number to watch before the start.

| Step | Price per rooftop a month | Yearly revenue per rooftop so far (A28) | Offer it when | Number to watch |
|---|---|---|---|---|
| 1. Merchandising Agent | $600 (A10) | $7,200 | It is the first step not owned | New leads per week |
| 2. Sales Agent | $1,250 (A9) | $22,200 | It is next, or more than 43.2% of leads are not worked (A5) | Share of new leads not worked |
| 3. Service Agent | $1,250 (A9) | $37,200 | It is next, or H1 or H5 is broken | First services booked, or missed calls returned |
| 4. Recall Agent | $500 (A10) | $43,200 | It is next, or H4 is broken | Recall vehicles contacted within 7 days |
| 5. Reputation Agent | $400 (A10) | $48,000 | It is next | New leads per week |
| 6. Managed Contact Service | $2,500 (A10) | $78,000 | It is next | Missed calls returned within 1 hour |

If several reasons apply, the order is: H1 or H5, then H4, then unworked leads, then the next step. All prices are assumptions.

## Fix log template

| Break | Likely cause (confirmed?) | Fix | Owner | Metric: now and target | Re-check date | Result |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |
| | | | | | | |

## Week one with real accounts

1. **Day 1: load a few accounts.** Include at least one you know is healthy and one you know is in trouble.
2. **Day 2: check the data.** Ask each account manager whether the six handoff numbers look right. Fix wrong data before you trust a score.
3. **Day 3: reset the thresholds**, in the order below.
4. **Day 4: compare.** Do the rules flag the accounts your team already worries about? Write down every miss and false alarm.
5. **Day 5: run one save.** Pick one flagged account and start the 48-hour sequence.

Reset these first:

1. **H3 to H6 limits (A15 to A18).** They are my own choices, with no outside benchmark. Start from your own accounts' normal range.
2. **H1 and H2 limits (A13, A14).** They sit just under published benchmarks (A1, A2), but those cover broad groups, not your customers.
3. **Health points and tiers (A19).** Test them against accounts that left and accounts that stayed.
4. **VIP size (A20) and smallest sample (A21).** Match them to your customer base.
5. **Prices (A9, A10).** Replace them with real prices before you show any revenue figure.
6. **Manual minutes (A22).** Time real account managers before you claim any hours covered.

Do not use these thresholds to judge people until you have reset them.
