"""All SaveDesk scoring. Reads saved data, returns plain values, writes nothing.

Every threshold carries its row id from docs/ASSUMPTIONS.md.
The test answer key in data/synthetic is never read here.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from src import config

AS_OF = date.fromisoformat(config.AS_OF_DATE)
LAST_WEEK = date.fromisoformat(config.LAST_WEEK_START)

BROKEN = "Broken"
HOLDING = "OK"
NOT_ENOUGH_DATA = "Not enough data"

HEALTHY, WATCH, AT_RISK = "Healthy", "Watch", "At Risk"
READY_NOW, FIX_FIRST, NOTHING_TO_ADD = "Ready now", "Fix first", "Nothing to add"
FULLY_EXPANDED = "Fully expanded"

MIN_SAMPLE = 50  # A21
HANDOFF_WEEKS = 6
RECENT_WEEKS = 4
BASELINE_WEEKS = 8

# A13 to A18. "limit" is the edge of normal; "below" or "above" says which side is broken.
HANDOFF_RULES = [
    {"code": "H1", "handoff": "Sales to Service", "part": "first_service_booked",
     "whole": "deliveries", "broken_when": "below", "limit": 0.18,
     "owner": "Sales Manager and Service Manager", "assumption": "A13"},
    {"code": "H2", "handoff": "Service to Sales", "part": "trade_offers",
     "whole": "service_visits", "broken_when": "below", "limit": 0.10,
     "owner": "Service Manager and Used Car Manager", "assumption": "A14"},
    {"code": "H3", "handoff": "Service to Parts", "part": "parts_waiting_3d",
     "whole": "repair_orders", "broken_when": "above", "limit": 0.15,
     "owner": "Service Manager and Parts Manager", "assumption": "A15"},
    {"code": "H4", "handoff": "Recall to Service", "part": "recall_contacted_7d",
     "whole": "recall_seen", "broken_when": "below", "limit": 0.60,
     "owner": "Recall Coordinator and Service Manager", "assumption": "A16"},
    {"code": "H5", "handoff": "Phone to Callback", "part": "callbacks_1h",
     "whole": "missed_calls", "broken_when": "below", "limit": 0.80,
     "owner": "Call Center Manager and Service Manager", "assumption": "A17"},
    {"code": "H6", "handoff": "F&I to Service", "part": "fi_plans_loaded_7d",
     "whole": "fi_plans_sold", "broken_when": "below", "limit": 0.85,
     "owner": "F&I Manager and Service Manager", "assumption": "A18"},
]
# No agent fixes these by itself.
PROCESS_ONLY = ("H2", "H3", "H6")

# A19: health score points and tiers
BIG_USAGE_DROP, BIG_USAGE_POINTS = 0.30, 25
SMALL_USAGE_DROP, SMALL_USAGE_POINTS = 0.15, 12
LONG_SILENCE_DAYS, LONG_SILENCE_POINTS = 60, 15
SHORT_SILENCE_DAYS, SHORT_SILENCE_POINTS = 30, 7
BREAK_POINTS, MAX_BREAK_POINTS = 10, 30
URGENT_TICKET_POINTS = 10
LOW_NPS, LOW_NPS_POINTS = 6, 10
MIN_SHOW_RATE, SHOW_RATE_POINTS = 0.60, 5
MAX_UNWORKED_LEADS, UNWORKED_POINTS = 0.432, 5  # limit from A5
RENEWAL_DAYS, RENEWAL_POINTS = 60, 10
HEALTHY_FROM, WATCH_FROM = 75, 50

VIP_ROOFTOPS = 20  # A20

LADDER = list(config.AGENT_PRICES)
METRIC_TO_WATCH = {
    "Merchandising": "New leads per week",
    "Sales": "Share of new leads not worked",
    "Service": "First service appointments booked at delivery",
    "Recall": "Recall vehicles contacted within 7 days",
    "Reputation": "New leads per week",
    "Managed Contact Service": "Missed calls returned within 1 hour",
}

LABOUR_RATE = 186  # A6
REPAIR_SPEND = 261  # A7
RECALL_REPAIRED = 0.61  # A8
RECALL_LABOUR_HOURS = 1.0  # A24
RECALL_ADDON_SHARE = 0.20  # A25
RECALL_BASE_SHARE = 0.10  # A26

STALE_DAYS = 14  # A30

# A22: manual minutes per task
TASK_MINUTES = {"Account review": 90, "Save plan": 60, "Expansion case": 45,
                "Monday brief": 120, "Investor update": 60}
MONDAYS_PER_MONTH = 52 / 12  # A23


@dataclass(frozen=True)
class Account:
    """One dealer group with everything the rules need."""

    account_id: str
    group_name: str
    segment: str
    rooftop_count: int
    csm_owner: str
    renewal_date: date
    products: tuple
    mrr_usd: int
    exec_last_touch_days: int
    nps: int
    weekly: pd.DataFrame
    tickets: pd.DataFrame
    rooftops: pd.DataFrame


@dataclass(frozen=True)
class Portfolio:
    accounts: tuple
    initiatives: pd.DataFrame
    mrr_movements: pd.DataFrame
    recall_summary: pd.DataFrame


def load_portfolio():
    """Read the saved files. The only function here that touches the disk."""
    def read(name):
        return pd.read_csv(config.SYNTHETIC_DIR / f"{name}.csv")

    weekly = read("weekly_metrics")
    weekly["week_start"] = pd.to_datetime(weekly["week_start"]).dt.date
    tickets, rooftops = read("tickets"), read("rooftops")
    accounts = tuple(
        Account(
            account_id=row.account_id, group_name=row.group_name, segment=row.segment,
            rooftop_count=int(row.rooftop_count), csm_owner=row.csm_owner,
            renewal_date=date.fromisoformat(row.renewal_date),
            products=tuple(row.products.split("|")), mrr_usd=int(row.mrr_usd),
            exec_last_touch_days=int(row.exec_last_touch_days), nps=int(row.nps),
            weekly=weekly[weekly["account_id"] == row.account_id],
            tickets=tickets[tickets["account_id"] == row.account_id],
            rooftops=rooftops[rooftops["account_id"] == row.account_id],
        )
        for row in read("accounts").itertuples()
    )
    return Portfolio(
        accounts=accounts,
        initiatives=read("initiatives"),
        mrr_movements=read("mrr_movements"),
        recall_summary=pd.read_csv(config.PROCESSED_DIR / "recall_summary.csv"),
    )


# ---------- helpers ----------

def divide(part, whole):
    """part / whole, or None when whole is zero."""
    return float(part / whole) if whole else None


def window(account, weeks, skip=0):
    """The last N weeks of data, after skipping the most recent ones."""
    end = LAST_WEEK - timedelta(weeks=skip)
    start = end - timedelta(weeks=weeks - 1)
    return account.weekly[account.weekly["week_start"].between(start, end)]


def rate(account, part, whole, weeks):
    """Total count over total count across all rooftops. Returns (rate, bottom number)."""
    rows = window(account, weeks)
    bottom = int(rows[whole].sum())
    return divide(int(rows[part].sum()), bottom), bottom


def unworked_leads(account):
    worked, _ = rate(account, "leads_worked", "leads_new", RECENT_WEEKS)
    return None if worked is None else 1 - worked


def agent_name(product):
    return product if product == "Managed Contact Service" else f"{product} Agent"


# ---------- 1 to 5: account health ----------

def usage_levels(account):
    """Average weekly agent actions: (last 4 weeks, the 8 weeks before)."""
    recent = window(account, RECENT_WEEKS)["agent_actions"].sum() / RECENT_WEEKS
    before = window(account, BASELINE_WEEKS, skip=RECENT_WEEKS)["agent_actions"].sum() / BASELINE_WEEKS
    return float(recent), float(before)


def usage_change(account):
    """Weekly agent actions, last 4 weeks against the 8 before. -0.45 means down 45%."""
    recent, before = usage_levels(account)
    ratio = divide(recent, before)
    return None if ratio is None else ratio - 1


def handoff_breaks(account):
    """All six handoff rules, each with a status: Broken, OK or Not enough data."""
    results = []
    for rule in HANDOFF_RULES:
        value, sample = rate(account, rule["part"], rule["whole"], HANDOFF_WEEKS)
        if sample < MIN_SAMPLE:
            status, value = NOT_ENOUGH_DATA, None
        elif rule["broken_when"] == "below":
            status = BROKEN if value < rule["limit"] else HOLDING
        else:
            status = BROKEN if value > rule["limit"] else HOLDING
        results.append({
            "code": rule["code"], "handoff": rule["handoff"], "status": status,
            "value": value, "threshold": rule["limit"], "broken_when": rule["broken_when"],
            "sample_size": sample, "suggested_owner": rule["owner"],
            "assumption_id": rule["assumption"],
        })
    return results


def broken_codes(account):
    return [r["code"] for r in handoff_breaks(account) if r["status"] == BROKEN]


def tier_for(score):
    if score >= HEALTHY_FROM:
        return HEALTHY
    return WATCH if score >= WATCH_FROM else AT_RISK


def health_score(account):
    """Start at 100 and subtract points for each rule that fires (A19)."""
    fired = []

    def subtract(rule, points, value):
        fired.append({"rule": rule, "points": points, "value": value})

    change = usage_change(account)
    if change is not None:
        drop = round(-change, 9)  # avoids 0.30000000000000004 landing on the wrong side
        if drop > BIG_USAGE_DROP:
            subtract("Usage down more than 30%", BIG_USAGE_POINTS, change)
        elif drop >= SMALL_USAGE_DROP:
            subtract("Usage down 15% to 30%", SMALL_USAGE_POINTS, change)

    silence = account.exec_last_touch_days
    if silence > LONG_SILENCE_DAYS:
        subtract("No executive contact for more than 60 days", LONG_SILENCE_POINTS, silence)
    elif silence > SHORT_SILENCE_DAYS:
        subtract("No executive contact for 31 to 60 days", SHORT_SILENCE_POINTS, silence)

    codes = broken_codes(account)
    if codes:
        subtract("Handoff breaks", min(BREAK_POINTS * len(codes), MAX_BREAK_POINTS), codes)

    urgent = account.tickets[(account.tickets["severity"] == 1) & (account.tickets["status"] == "Open")]
    if len(urgent):
        subtract("Open severity-1 ticket", URGENT_TICKET_POINTS, urgent["ticket_id"].tolist())

    if account.nps <= LOW_NPS:
        subtract("NPS 6 or lower", LOW_NPS_POINTS, account.nps)

    shown, _ = rate(account, "appts_shown", "appts_booked", RECENT_WEEKS)
    if shown is not None and shown < MIN_SHOW_RATE:
        subtract("Appointments shown below 60%", SHOW_RATE_POINTS, shown)

    unworked = unworked_leads(account)
    if unworked is not None and unworked > MAX_UNWORKED_LEADS:
        subtract("Unworked leads above 43.2%", UNWORKED_POINTS, unworked)

    score = 100 - sum(rule["points"] for rule in fired)
    days = (account.renewal_date - AS_OF).days
    # Checked last, because it depends on the score so far.
    if 0 <= days <= RENEWAL_DAYS and score < HEALTHY_FROM:
        subtract("Renewal within 60 days and score already below 75", RENEWAL_POINTS, days)
        score -= RENEWAL_POINTS

    score = max(score, 0)
    return {"score": score, "tier": tier_for(score), "rules": fired}


def is_vip(account):
    return account.rooftop_count >= VIP_ROOFTOPS


def needs_save_plan(account):
    tier = health_score(account)["tier"]
    if tier == AT_RISK:
        return True
    return is_vip(account) and (tier == WATCH or bool(broken_codes(account)))


# ---------- 6 to 8: what to do next ----------

def next_product(account):
    """First ladder step the account does not own, or None."""
    return next((p for p in LADDER if p not in account.products), None)


def process_fixes(account):
    """Broken handoffs that need a process change, because no agent fixes them alone."""
    return [
        {"code": r["code"], "handoff": r["handoff"], "owner": account.csm_owner,
         "fix": f"Process change led by {account.csm_owner}, with the {r['suggested_owner']}. "
                "No agent fixes this by itself."}
        for r in handoff_breaks(account)
        if r["status"] == BROKEN and r["code"] in PROCESS_ONLY
    ]


def next_best_agent(account):
    """The next product to discuss. The first matching rule wins."""
    codes, owned = broken_codes(account), account.products
    unworked = unworked_leads(account)
    metric = None

    if ("H1" in codes or "H5" in codes) and "Service" not in owned:
        product = "Service"
        if "H1" in codes:
            reason = "Too few buyers leave with a first service appointment (H1)"
        else:
            reason = "Too few missed calls are returned within 1 hour (H5)"
            metric = "Missed calls returned within 1 hour"
    elif "H4" in codes and "Recall" not in owned:
        product, reason = "Recall", "Too few recall vehicles are contacted within 7 days (H4)"
    elif unworked is not None and unworked > MAX_UNWORKED_LEADS and "Sales" not in owned:
        product, reason = "Sales", "Too many new leads are not worked (A5)"
    else:
        product, reason = next_product(account), "Next step on the ladder"

    result = {"process_fixes": process_fixes(account)}
    if product is None:
        return {"agent": FULLY_EXPANDED, "uplift_mrr": 0, "new_total_mrr": account.mrr_usd,
                "reason": "Owns every step on the ladder", "metric_to_watch": None,
                "timing": NOTHING_TO_ADD, **result}

    uplift = config.AGENT_PRICES[product] * account.rooftop_count
    healthy = health_score(account)["tier"] == HEALTHY  # A29
    return {"agent": agent_name(product), "uplift_mrr": uplift,
            "new_total_mrr": account.mrr_usd + uplift, "reason": reason,
            "metric_to_watch": metric or METRIC_TO_WATCH[product],
            "timing": READY_NOW if healthy else FIX_FIRST, **result}


def ladder_position(account):
    """Yearly revenue per rooftop, now and after the next step (A28).

    The next step is the agent from next_best_agent, so both always agree.
    """
    now = 12 * sum(config.AGENT_PRICES[p] for p in account.products)
    offer = next_best_agent(account)
    after = now + 12 * offer["uplift_mrr"] // account.rooftop_count
    return {"steps_owned": len(account.products), "steps_total": len(LADDER),
            "next_step": None if offer["agent"] == FULLY_EXPANDED else offer["agent"],
            "yearly_per_rooftop_now": now, "yearly_per_rooftop_after": after}


def metric_value(account, metric):
    """Current level of a metric to watch: (value, "share" or "count")."""
    rules = {METRIC_TO_WATCH["Service"]: "H1", METRIC_TO_WATCH["Recall"]: "H4",
             METRIC_TO_WATCH["Managed Contact Service"]: "H5"}
    if metric in rules:
        return next(r["value"] for r in handoff_breaks(account) if r["code"] == rules[metric]), "share"
    if metric == METRIC_TO_WATCH["Sales"]:
        return unworked_leads(account), "share"
    return float(window(account, RECENT_WEEKS)["leads_new"].sum() / RECENT_WEEKS), "count"


def recall_exposure(recall_summary, make):
    """Share of a make's model-year rows that have at least one recall."""
    rows = recall_summary[recall_summary["make"] == make]
    return divide(int((rows["campaigns"] > 0).sum()), len(rows))


def recall_opportunity(account, recall_summary):
    """Illustrative one-time value of open recall work, by rooftop and in total."""
    exposure = {make: recall_exposure(recall_summary, make)
                for make in account.rooftops["franchise_make"].unique()}
    rooftops = []
    for row in account.rooftops.itertuples():
        share = exposure[row.franchise_make]
        if share is None:
            raise ValueError(f"No recall data for make: {row.franchise_make}")
        vehicles = row.service_base_vehicles * RECALL_BASE_SHARE * share * (1 - RECALL_REPAIRED)
        rooftops.append({
            "rooftop_id": row.rooftop_id, "franchise_make": row.franchise_make,
            "exposure": share, "open_vehicles": vehicles,
            "labour_value": vehicles * RECALL_LABOUR_HOURS * LABOUR_RATE,
            "addon_value": vehicles * RECALL_ADDON_SHARE * REPAIR_SPEND,
        })
    totals = {key: sum(r[key] for r in rooftops)
              for key in ("open_vehicles", "labour_value", "addon_value")}
    return {"label": "Illustrative one-time value",
            "note": "The manufacturer normally pays for recall labour, at its own rate.",
            **totals, "total_value": totals["labour_value"] + totals["addon_value"],
            "rooftops": rooftops}


# ---------- 9 to 12: portfolio ----------

def initiative_truth(row):
    """Check a reported Green against its own dates."""
    if row["reported_status"] != "Green":
        return {"truth": "OK", "reason": f"Reported {row['reported_status']}, not Green"}
    reasons = []
    due = date.fromisoformat(row["due_date"])
    age = (AS_OF - date.fromisoformat(row["last_update"])).days
    if due < AS_OF and row["pct_complete"] < 100:
        reasons.append(f"{(AS_OF - due).days} days overdue at {row['pct_complete']}% complete")
    if age > STALE_DAYS:
        reasons.append(f"not updated for {age} days")
    if reasons:
        return {"truth": "Status not true", "reason": "Reported Green, but " + " and ".join(reasons)}
    return {"truth": "OK", "reason": "Green matches the dates"}


def priority_accounts(portfolio, limit=5):
    """Accounts to act on first: At Risk VIPs, VIPs with a break, other At Risk.

    Larger MRR comes first within each group.
    """
    ranked = []
    for account in portfolio.accounts:
        at_risk = health_score(account)["tier"] == AT_RISK
        if at_risk and is_vip(account):
            group, why = 1, "At Risk VIP"
        elif is_vip(account) and broken_codes(account):
            group, why = 2, "VIP with a handoff break"
        elif at_risk:
            group, why = 3, "At Risk"
        else:
            continue
        ranked.append((group, -account.mrr_usd, account.account_id, account, why))
    ranked.sort(key=lambda item: item[:3])
    return [{"account": item[3], "why": item[4]} for item in ranked[:limit]]


def hours_covered(portfolio):
    """Estimated manual hours per month (A22 x A23). Never counts agent runs."""
    ready = sum(next_best_agent(a)["timing"] == READY_NOW for a in portfolio.accounts)
    times = {
        "Account review": len(portfolio.accounts),
        "Save plan": sum(needs_save_plan(a) for a in portfolio.accounts),
        "Expansion case": ready,
        "Monday brief": MONDAYS_PER_MONTH,
        "Investor update": 1,
    }
    tasks = [{"task": task, "times_per_month": n, "minutes_each": TASK_MINUTES[task],
              "hours": n * TASK_MINUTES[task] / 60} for task, n in times.items()]
    return {"hours_per_month": sum(t["hours"] for t in tasks), "tasks": tasks}


def portfolio_kpis(portfolio):
    tiers = {HEALTHY: 0, WATCH: 0, AT_RISK: 0}
    mrr_at_risk = ready_uplift = 0
    for account in portfolio.accounts:
        tier = health_score(account)["tier"]
        tiers[tier] += 1
        if tier == AT_RISK:
            mrr_at_risk += account.mrr_usd
        offer = next_best_agent(account)
        if offer["timing"] == READY_NOW:
            ready_uplift += offer["uplift_mrr"]
    rooftops = sum(a.rooftop_count for a in portfolio.accounts)
    steps = sum(len(a.products) * a.rooftop_count for a in portfolio.accounts)
    return {
        "total_mrr": sum(a.mrr_usd for a in portfolio.accounts),
        "mrr_at_risk": mrr_at_risk,
        "accounts_by_tier": tiers,
        "ready_now_expansion_mrr": ready_uplift,
        "average_ladder_steps_per_rooftop": divide(steps, rooftops),
        "hours_covered": hours_covered(portfolio)["hours_per_month"],
    }


def investor_metrics(portfolio, month):
    """NRR and GRR for one month, such as '2026-11'."""
    rows = portfolio.mrr_movements[portfolio.mrr_movements["month"] == month]
    if len(rows) != 1:
        raise ValueError(f"No single row for month {month} in mrr_movements.csv")
    names = ("start_mrr", "expansion", "contraction", "churn", "end_mrr")
    move = {name: int(rows.iloc[0][name]) for name in names}
    kept = move["start_mrr"] - move["contraction"] - move["churn"]
    return {"month": month, **move,
            "nrr": divide(kept + move["expansion"], move["start_mrr"]),
            "grr": divide(kept, move["start_mrr"])}
