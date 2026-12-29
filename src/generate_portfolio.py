"""Create the synthetic dealer portfolio. Every value here is made up.

Run from the project folder:
    python -m src.generate_portfolio

The same seed always gives the same files. All rules are checked before
anything is written, so a broken rule never replaces good files.
"""

import hashlib
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src import config
from src.fetch_nhtsa import MODELS

AS_OF = date.fromisoformat(config.AS_OF_DATE)
LAST_WEEK = date.fromisoformat(config.LAST_WEEK_START)
WEEK_STARTS = [LAST_WEEK - timedelta(weeks=n) for n in reversed(range(config.WEEKS))]
WEEKS_PER_MONTH = 4.33

PRODUCTS = list(config.AGENT_PRICES)
MAKES = list(MODELS)

# segment: (accounts, fewest rooftops, most rooftops)
SEGMENTS = {"Single": (25, 1, 1), "Small": (15, 2, 5), "Mid": (12, 6, 15), "VIP": (8, 20, 30)}
LADDER_PROBS = [0.35, 0.27, 0.18, 0.10, 0.06, 0.04]
OWNERS = ["Aarav", "Meera", "Kabir", "Sara"]
STATES = ["AL", "AZ", "CA", "CO", "FL", "GA", "IL", "IN", "KS", "MI", "MN", "MO",
          "NC", "NJ", "NV", "NY", "OH", "OR", "PA", "SC", "TN", "TX", "VA", "WA", "WI"]
START_FIRST, START_LAST = date(2024, 1, 1), date(2026, 6, 30)
HIGH_NPS_SHARE = 0.80

# Invented surnames, one per account.
SURNAMES = [
    "Abbenthorpe", "Aldermoss", "Averlock", "Barrowick", "Bexcombe", "Brackenfold",
    "Brindlemar", "Calderwyn", "Carrowmede", "Chelverton", "Corriswell", "Crannoway",
    "Dallowmere", "Darrowfen", "Dunmarrow", "Eddlestrom", "Elverstoke", "Emberlane",
    "Fallowmark", "Fenwarren", "Fernsby", "Garrowhill", "Gilderoak", "Greymantle",
    "Hallowdene", "Harkenfell", "Hollinrake", "Inglemoor", "Ivorsen", "Jarrowby",
    "Kelderman", "Kestrelow", "Kinnaway", "Larkhollow", "Lindermoss", "Lorrimede",
    "Marrowdale", "Merriweld", "Mossgrave", "Netherwick", "Norrowby", "Oakhallow",
    "Orrindale", "Pellworthy", "Penhallick", "Quillfeather", "Ravensmoor", "Rookhurst",
    "Rowanfeld", "Sallowfield", "Selwickham", "Stannermoor", "Tarrowgate", "Thistlemont",
    "Ullsworthy", "Vennerholt", "Wetherlow", "Willowmarsh", "Wrenfield", "Yarrowick",
]
WORDS = ["Ridge", "Harbor", "Valley", "Prairie", "Lakeside", "Canyon", "Meadow",
         "Summit", "River", "Coastal", "Pine", "Crossing"]

# Planted scenarios: code -> (name, [(segments to pick from, accounts)])
SCENARIOS = {
    "S1": ("Gone quiet", [(["VIP"], 2), (["Single", "Small", "Mid"], 4)]),
    "S2": ("Sales to Service break", [(["VIP"], 3)]),
    "S3": ("Service to Parts break", [(["VIP"], 2)]),
    "S4": ("Recall to Service break", [(["Small", "Mid"], 4)]),
    "S5": ("Ready to expand", [(["Single", "Small", "Mid"], 5)]),
    "S6": ("F&I to Service break", [(["Mid"], 2)]),
}
NORMAL_TOUCH = (3, 45)
SCENARIO_TOUCH = {"S1": (61, 110), "S2": (31, 75), "S3": (31, 75)}
SCENARIO_NPS = {"S1": (2, 5), "S2": (4, 6), "S3": (4, 6), "S5": (8, 10)}
SHORT_LADDER = ["S2", "S5"]  # ladder_steps 1 or 2
# scenario: (part column, low, high) for the last 6 weeks
SCENARIO_RATES = {
    "S2": ("first_service_booked", 0.08, 0.12),
    "S3": ("parts_waiting_3d", 0.22, 0.28),
    "S4": ("recall_contacted_7d", 0.25, 0.38),
    "S6": ("fi_plans_loaded_7d", 0.60, 0.75),
}
RATE_WEEKS = 6
# scenario: agent actions in the last 4 weeks compared with the weeks before
SCENARIO_ACTIONS = {"S1": 0.55, "S5": 1.12}
ACTION_WEEKS = 4

ROOFTOP_RANGES = {
    "monthly_new_units": (40, 250),
    "monthly_used_units": (30, 200),
    "monthly_repair_orders": (600, 2000),
    "service_base_vehicles": (4000, 15000),
}
CALL_RANGE = (300, 900)
RECALL_SEEN_RANGE = (8, 30)
ACTION_RANGE = (200, 600)
VOLUME_NOISE = 0.05
RATE_NOISE = 0.02
# part column: (whole column, average, spread between rooftops)
RATES = {
    "first_service_booked": ("deliveries", 0.23, 0.02),
    "trade_offers": ("service_visits", 0.14, 0.013),
    "parts_waiting_3d": ("repair_orders", 0.10, 0.015),
    "recall_contacted_7d": ("recall_seen", 0.78, 0.05),
    "callbacks_1h": ("missed_calls", 0.88, 0.02),
    "fi_plans_loaded_7d": ("fi_plans_sold", 0.93, 0.02),
    "appts_shown": ("appts_booked", 0.72, 0.04),
    "leads_worked": ("leads_new", 0.75, 0.05),
}
WEEKLY_COLUMNS = [
    "inbound_calls", "missed_calls", "callbacks_1h", "leads_new", "leads_worked",
    "appts_booked", "appts_shown", "deliveries", "first_service_booked",
    "repair_orders", "service_visits", "trade_offers", "parts_waiting_3d",
    "recall_seen", "recall_contacted_7d", "fi_plans_sold", "fi_plans_loaded_7d",
    "agent_actions",
]

SEV1_SHARE = 0.08
TICKET_TOPICS = ["Lead routing", "Appointment sync", "Call transfer", "Inventory photos",
                 "Report access", "User login", "Data feed delay", "Message templates"]

# initiative, owner, due (days from AS_OF), status, last update (days ago), % done, next step
INITIATIVES = [
    ("Service booking step at vehicle delivery", "Meera", -11, "Green", 3, 70,
     "Agree a new finish date with the pilot stores"),
    ("Parts delay alert for service advisors", "Kabir", 24, "Green", 23, 45,
     "Post an update on the test at the first store"),
    ("Recall contact list clean-up", "Sara", -6, "Green", 19, 80,
     "Confirm which stores still have old lists"),
    ("Monday dashboard template", "Aarav", -4, "Green", 5, 100,
     "None, complete"),
    ("Renewal calendar for the next two quarters", "Meera", 10, "Green", 4, 85,
     "Add the last group of renewal dates"),
    ("Missed-call callback checklist", "Sara", 18, "Green", 6, 75,
     "Review the checklist with two service managers"),
    ("Account review template", "Kabir", 38, "Green", 2, 55,
     "Try the template on three accounts"),
    ("F&I plan loading check", "Aarav", 14, "Amber", 7, 50,
     "Get the plan export from the remaining stores"),
    ("Trade-in offer script for service visits", "Sara", 21, "Amber", 9, 40,
     "Collect comments from service advisors"),
    ("Agent run log format", "Kabir", 9, "Amber", 5, 60,
     "Decide which fields are required"),
    ("Quiet account outreach", "Meera", -8, "Red", 4, 35,
     "Book calls with the accounts not yet reached"),
    ("Executive contact list update", "Aarav", 5, "Red", 12, 20,
     "Find a named contact for each missing account"),
]
STALE_DAYS = 14
FALSE_GREENS = 3

MRR_MONTHS = ["2026-09", "2026-10", "2026-11"]
# Share of end_mrr, drawn once per month and rounded to $50
MRR_SHARES = {"expansion": (0.020, 0.040), "contraction": (0.003, 0.010), "churn": (0.005, 0.015)}


class RuleBroken(Exception):
    """A rule for the synthetic data does not hold."""


def check(is_true, message):
    if not is_true:
        raise RuleBroken(message)


def draw_int(rng, bounds, size=None):
    """Whole numbers from low to high, both included."""
    return rng.integers(bounds[0], bounds[1], size=size, endpoint=True)


def round_int(values):
    return np.rint(values).astype(int)


# ---------- create ----------

def make_scenarios(rng, segments):
    """Pick accounts for each scenario. Returns {row position: code}."""
    chosen = {}
    # Fill the VIP-only and Mid-only picks first so the wider picks cannot use them up.
    picks = [(code, allowed, n) for code, (_, groups) in SCENARIOS.items()
             for allowed, n in groups]
    for code, allowed, n in sorted(picks, key=lambda pick: len(pick[1])):
        free = [i for i, seg in enumerate(segments) if seg in allowed and i not in chosen]
        for i in rng.choice(free, size=n, replace=False):
            chosen[int(i)] = code
    return chosen


def make_accounts(rng):
    segments = rng.permutation(
        [name for name, (n, _, _) in SEGMENTS.items() for _ in range(n)]).tolist()
    total = len(segments)
    planted = make_scenarios(rng, segments)
    codes = [planted.get(i, "") for i in range(total)]

    surnames = rng.permutation(SURNAMES)
    words = rng.choice(WORDS, size=total)
    owners = rng.permutation([OWNERS[i % len(OWNERS)] for i in range(total)])
    states = rng.choice(STATES, size=total)

    # The 80/20 NPS split covers accounts whose scenario does not set its own NPS.
    open_nps = [i for i in range(total) if codes[i] not in SCENARIO_NPS]
    n_high = round(HIGH_NPS_SHARE * len(open_nps))
    high_nps = set(rng.permutation(open_nps)[:n_high].tolist())

    rows = []
    for i, (segment, code) in enumerate(zip(segments, codes)):
        rooftops = int(draw_int(rng, SEGMENTS[segment][1:]))
        if code in SHORT_LADDER:
            probs = np.array(LADDER_PROBS[:2]) / sum(LADDER_PROBS[:2])
        else:
            probs = np.array(LADDER_PROBS)
        steps = int(rng.choice(len(probs), p=probs)) + 1
        products = PRODUCTS[:steps]
        nps_range = SCENARIO_NPS.get(code, (7, 10) if i in high_nps else (5, 6))
        start = START_FIRST + timedelta(
            days=int(draw_int(rng, (0, (START_LAST - START_FIRST).days))))
        rows.append({
            "is_synthetic": True,
            "account_id": f"ACC-{i + 1:03d}",
            "group_name": f"{surnames[i]} {words[i]} Auto Group",
            "segment": segment,
            "rooftop_count": rooftops,
            "hq_state": states[i],
            "csm_owner": owners[i],
            "start_date": start.isoformat(),
            "renewal_date": (AS_OF + timedelta(days=int(draw_int(rng, (1, 365))))).isoformat(),
            "ladder_steps": steps,
            "products": "|".join(products),
            "mrr_usd": rooftops * sum(config.AGENT_PRICES[p] for p in products),
            "exec_last_touch_days": int(draw_int(rng, SCENARIO_TOUCH.get(code, NORMAL_TOUCH))),
            "nps": int(draw_int(rng, nps_range)),
        })
    accounts = pd.DataFrame(rows)
    scenarios = pd.DataFrame([
        {"is_synthetic": True, "account_id": f"ACC-{i + 1:03d}",
         "scenario": code, "scenario_name": SCENARIOS[code][0]}
        for i, code in enumerate(codes) if code
    ])
    return accounts, scenarios


def make_rooftops(rng, accounts):
    owners = accounts["account_id"].repeat(accounts["rooftop_count"]).tolist()
    n = len(owners)
    return pd.DataFrame({
        "is_synthetic": True,
        "rooftop_id": [f"RT-{i + 1:04d}" for i in range(n)],
        "account_id": owners,
        "franchise_make": rng.choice(MAKES, size=n),
        **{name: draw_int(rng, bounds, n) for name, bounds in ROOFTOP_RANGES.items()},
    })


def make_weekly(rng, accounts, rooftops, scenarios):
    """One row per rooftop per week. Arrays are rooftops down, weeks across."""
    shape = (len(rooftops), config.WEEKS)
    codes = rooftops["account_id"].map(
        scenarios.set_index("account_id")["scenario"]).fillna("").to_numpy()
    steps = rooftops["account_id"].map(
        accounts.set_index("account_id")["ladder_steps"]).to_numpy()

    def every_week(values):
        return np.repeat(np.asarray(values)[:, None], config.WEEKS, axis=1)

    data = {}
    calls = every_week(rng.uniform(*CALL_RANGE, shape[0]))
    calls = calls * rng.normal(1, VOLUME_NOISE, shape)
    data["inbound_calls"] = round_int(np.clip(calls, *CALL_RANGE))
    data["missed_calls"] = round_int(0.36 * data["inbound_calls"])
    units = rooftops["monthly_new_units"] + rooftops["monthly_used_units"]
    data["deliveries"] = every_week(round_int(units / WEEKS_PER_MONTH))
    data["leads_new"] = 6 * data["deliveries"]
    data["appts_booked"] = round_int(1.5 * data["deliveries"])
    data["repair_orders"] = every_week(
        round_int(rooftops["monthly_repair_orders"] / WEEKS_PER_MONTH))
    data["service_visits"] = round_int(0.9 * data["repair_orders"])
    data["fi_plans_sold"] = round_int(0.4 * data["deliveries"])
    data["recall_seen"] = draw_int(rng, RECALL_SEEN_RANGE, shape)

    for part, (whole, average, spread) in RATES.items():
        level = every_week(rng.normal(average, spread, shape[0]))
        rate = np.clip(level + rng.normal(0, RATE_NOISE, shape), 0, 1)
        for code, (column, low, high) in SCENARIO_RATES.items():
            if column != part:
                continue
            level = every_week(rng.uniform(low, high, shape[0]))
            broken = np.clip(level + rng.normal(0, RATE_NOISE, shape), low, high)
            hit = codes == code
            rate[hit, -RATE_WEEKS:] = broken[hit, -RATE_WEEKS:]
        data[part] = np.minimum(round_int(rate * data[whole]), data[whole])

    noise = rng.normal(1, VOLUME_NOISE, shape)
    for code, change in SCENARIO_ACTIONS.items():
        hit = codes == code
        # Center the noise in each period so the planted change is exact, not blurred.
        for weeks, factor in ((slice(None, -ACTION_WEEKS), 1), (slice(-ACTION_WEEKS, None), change)):
            period = noise[hit, weeks]
            noise[hit, weeks] = factor * period / period.mean(axis=1, keepdims=True)
    base = rng.uniform(*ACTION_RANGE, shape[0]) * steps
    data["agent_actions"] = round_int(every_week(base) * noise)

    return pd.DataFrame({
        "is_synthetic": True,
        "week_start": np.tile([day.isoformat() for day in WEEK_STARTS], shape[0]),
        "rooftop_id": rooftops["rooftop_id"].repeat(config.WEEKS).to_numpy(),
        "account_id": rooftops["account_id"].repeat(config.WEEKS).to_numpy(),
        **{name: data[name].reshape(-1) for name in WEEKLY_COLUMNS},
    })


def make_tickets(rng, accounts, scenarios):
    codes = scenarios.set_index("account_id")["scenario"]
    ids = accounts["account_id"].tolist()
    clean = [a for a in ids if a not in codes.index]
    n_clean = round(SEV1_SHARE * len(clean))
    urgent = set(codes.index[codes == "S1"]) | set(
        rng.choice(clean, size=n_clean, replace=False).tolist())

    rows = []

    def add(account_id, severity, status, days_ago):
        rows.append({
            "account_id": account_id,
            "opened_date": (AS_OF - timedelta(days=int(days_ago))).isoformat(),
            "severity": severity, "status": status,
            "topic": str(rng.choice(TICKET_TOPICS)),
        })

    for account_id in ids:
        if account_id in urgent:
            add(account_id, 1, "Open", draw_int(rng, (2, 21)))
        for _ in range(rng.poisson(1.5)):
            severity = int(rng.choice([1, 2, 3], p=[0.1, 0.4, 0.5]))
            # Every other severity-1 ticket is closed.
            is_open = severity > 1 and rng.random() < 0.3
            add(account_id, severity, "Open" if is_open else "Closed",
                draw_int(rng, (2, 30) if is_open else (15, 120)))
    rows.sort(key=lambda row: (row["opened_date"], row["account_id"]))
    return pd.DataFrame([
        {"is_synthetic": True, "ticket_id": f"TCK-{n:04d}", **row}
        for n, row in enumerate(rows, start=1)
    ])


def make_initiatives():
    return pd.DataFrame([
        {"is_synthetic": True, "initiative": name, "owner": owner,
         "due_date": (AS_OF + timedelta(days=due)).isoformat(),
         "reported_status": status,
         "last_update": (AS_OF - timedelta(days=updated)).isoformat(),
         "pct_complete": done, "next_step": next_step}
        for name, owner, due, status, updated, done, next_step in INITIATIVES
    ])


def make_mrr(rng, total_mrr):
    """Work backwards from today's total so the months always join up."""
    rows, end = [], int(total_mrr)
    for month in reversed(MRR_MONTHS):
        move = {name: int(round(end * rng.uniform(*bounds) / 50)) * 50
                for name, bounds in MRR_SHARES.items()}
        start = end - move["expansion"] + move["contraction"] + move["churn"]
        rows.append({"is_synthetic": True, "month": month, "start_mrr": start,
                     **move, "end_mrr": end})
        end = start
    return pd.DataFrame(rows[::-1])


# ---------- check ----------

def check_accounts(accounts, scenarios):
    check(accounts["account_id"].tolist() == [f"ACC-{n:03d}" for n in range(1, 61)],
          "account_id must run from ACC-001 to ACC-060")
    check(config.N_ACCOUNTS == 60, "N_ACCOUNTS in config.py must be 60")
    check(accounts["group_name"].is_unique, "group_name must be unique")
    check(accounts["group_name"].str.fullmatch(r"\w+ \w+ Auto Group").all(),
          "group_name must look like '{Surname} {Word} Auto Group'")
    check(not any("scenario" in column for column in accounts), "accounts.csv must not show scenarios")
    for segment, (n, low, high) in SEGMENTS.items():
        rooftops = accounts.loc[accounts["segment"] == segment, "rooftop_count"]
        check(len(rooftops) == n and rooftops.between(low, high).all(),
              f"{segment} must have {n} accounts with {low} to {high} rooftops")
    check(set(accounts["csm_owner"]) == set(OWNERS), "csm_owner has a wrong name")
    check(accounts["start_date"].between(START_FIRST.isoformat(), START_LAST.isoformat()).all(),
          "start_date out of range")
    days = (pd.to_datetime(accounts["renewal_date"]) - pd.Timestamp(AS_OF)).dt.days
    check(days.between(1, 365).all(), "renewal_date must be 1 to 365 days after AS_OF_DATE")
    check(accounts["ladder_steps"].between(1, 6).all(), "ladder_steps must be 1 to 6")
    for row in accounts.itertuples():
        products = row.products.split("|")
        check(products == PRODUCTS[:row.ladder_steps], f"{row.account_id}: products do not match ladder_steps")
        price = sum(config.AGENT_PRICES[p] for p in products)
        check(row.mrr_usd == row.rooftop_count * price, f"{row.account_id}: mrr_usd is wrong")

    check(scenarios["account_id"].is_unique, "an account has more than one scenario")
    check(scenarios["account_id"].isin(accounts["account_id"]).all(), "scenario for an unknown account")
    merged = accounts.merge(scenarios[["account_id", "scenario"]], how="left").fillna({"scenario": ""})
    for code, (_, groups) in SCENARIOS.items():
        segments = merged.loc[merged["scenario"] == code, "segment"]
        check(len(segments) == sum(n for _, n in groups), f"{code}: wrong number of accounts")
        for allowed, n in groups:
            check(segments.isin(allowed).sum() == n, f"{code}: needs {n} accounts from {allowed}")
    for row in merged.itertuples():
        low, high = SCENARIO_TOUCH.get(row.scenario, NORMAL_TOUCH)
        check(low <= row.exec_last_touch_days <= high, f"{row.account_id}: exec_last_touch_days out of range")
        low, high = SCENARIO_NPS.get(row.scenario, (5, 10))
        check(low <= row.nps <= high, f"{row.account_id}: nps out of range")
        if row.scenario in SHORT_LADDER:
            check(row.ladder_steps <= 2, f"{row.account_id}: ladder_steps must be 1 or 2")
    normal_nps = merged.loc[~merged["scenario"].isin(list(SCENARIO_NPS)), "nps"]
    check((normal_nps >= 7).sum() == round(HIGH_NPS_SHARE * len(normal_nps)),
          "80% of accounts without a scenario NPS must score 7 to 10")


def check_rooftops(accounts, rooftops):
    check(rooftops["rooftop_id"].is_unique, "rooftop_id must be unique")
    counts = rooftops["account_id"].value_counts()
    check((accounts.set_index("account_id")["rooftop_count"] == counts.reindex(accounts["account_id"])).all(),
          "rooftops.csv does not match rooftop_count")
    check(rooftops["franchise_make"].isin(MAKES).all(), "unknown franchise_make")
    for name, bounds in ROOFTOP_RANGES.items():
        check(rooftops[name].between(*bounds).all(), f"{name} out of range")


def check_weekly(rooftops, weekly, scenarios):
    check(all(day.weekday() == 0 for day in WEEK_STARTS), "every week_start must be a Monday")
    check(len(weekly) == len(rooftops) * 12, "weekly_metrics.csv needs 12 rows per rooftop")
    check(not weekly.duplicated(["rooftop_id", "week_start"]).any(), "a rooftop has a week twice")
    check(weekly["week_start"].max() == config.LAST_WEEK_START and weekly["week_start"].nunique() == 12,
          "the 12 weeks must end at LAST_WEEK_START")
    for name in WEEKLY_COLUMNS:
        check(pd.api.types.is_integer_dtype(weekly[name]) and (weekly[name] >= 0).all(),
              f"{name} must be whole numbers, 0 or more")
    check(weekly["inbound_calls"].between(*CALL_RANGE).all(), "inbound_calls out of range")
    check(weekly["recall_seen"].between(*RECALL_SEEN_RANGE).all(), "recall_seen out of range")
    wholes = {part: whole for part, (whole, _, _) in RATES.items()} | {"missed_calls": "inbound_calls"}
    for part, whole in wholes.items():
        check((weekly[part] <= weekly[whole]).all(), f"{part} is larger than {whole}")

    base = weekly.merge(rooftops.drop(columns=["is_synthetic", "account_id"]), on="rooftop_id")
    expected = {
        "missed_calls": 0.36 * base["inbound_calls"],
        "deliveries": (base["monthly_new_units"] + base["monthly_used_units"]) / WEEKS_PER_MONTH,
        "leads_new": 6 * base["deliveries"],
        "appts_booked": 1.5 * base["deliveries"],
        "repair_orders": base["monthly_repair_orders"] / WEEKS_PER_MONTH,
        "service_visits": 0.9 * base["repair_orders"],
        "fi_plans_sold": 0.4 * base["deliveries"],
    }
    for name, value in expected.items():
        check(((base[name] - value).abs() <= 0.5 + 1e-9).all(), f"{name} does not follow its formula")

    weeks = [day.isoformat() for day in WEEK_STARTS]
    codes = weekly["account_id"].map(scenarios.set_index("account_id")["scenario"]).fillna("")
    late = weekly["week_start"].isin(weeks[-RATE_WEEKS:])
    for part, (whole, average, _) in RATES.items():
        planted = [c for c, rule in SCENARIO_RATES.items() if rule[0] == part]
        normal = weekly[~(codes.isin(planted) & late)]
        rate = normal[part].sum() / normal[whole].sum()
        check(abs(rate - average) <= 0.01, f"normal {part} rate is {rate:.3f}, expected about {average}")
    for code, (part, low, high) in SCENARIO_RATES.items():
        sums = weekly[(codes == code) & late].groupby("account_id")[[part, RATES[part][0]]].sum()
        rate = sums[part] / sums[RATES[part][0]]
        check(rate.between(low, high).all(), f"{code}: 6-week rate outside {low:.0%} to {high:.0%}: {rate.to_dict()}")
    recent = weekly["week_start"].isin(weeks[-ACTION_WEEKS:])
    for code, change in SCENARIO_ACTIONS.items():
        hit = codes == code
        now = weekly[hit & recent].groupby("account_id")["agent_actions"].mean()
        before = weekly[hit & ~recent].groupby("account_id")["agent_actions"].mean()
        check(((now / before - change).abs() <= 0.01).all(), f"{code}: agent actions must be {change:.0%} of normal")


def check_tickets(accounts, tickets, scenarios):
    check(tickets["ticket_id"].is_unique, "ticket_id must be unique")
    check(tickets["severity"].isin([1, 2, 3]).all(), "severity must be 1 to 3")
    check(tickets["status"].isin(["Open", "Closed"]).all(), "ticket status must be Open or Closed")
    check((tickets["opened_date"] <= config.AS_OF_DATE).all(), "a ticket was opened after AS_OF_DATE")
    starts = tickets["account_id"].map(accounts.set_index("account_id")["start_date"])
    check((tickets["opened_date"] >= starts).all(), "a ticket was opened before the account started")
    urgent = tickets[(tickets["severity"] == 1) & (tickets["status"] == "Open")]["account_id"]
    check(urgent.is_unique, "an account has more than one open severity-1 ticket")
    codes = scenarios.set_index("account_id")["scenario"]
    quiet = set(codes.index[codes == "S1"])
    check(quiet <= set(urgent), "every S1 account needs an open severity-1 ticket")
    check(not (set(codes.index) - quiet) & set(urgent), "S2 to S6 must have no open severity-1 ticket")
    n_clean = len(accounts) - len(codes)
    check(len(set(urgent) - quiet) == round(SEV1_SHARE * n_clean),
          "about 8% of accounts with no scenario need an open severity-1 ticket")


def check_initiatives(initiatives):
    check(len(initiatives) == 12, "initiatives.csv needs 12 rows")
    check(initiatives["reported_status"].isin(["Green", "Amber", "Red"]).all(), "unknown reported_status")
    check(initiatives["pct_complete"].between(0, 100).all(), "pct_complete must be 0 to 100")
    check((initiatives["last_update"] <= config.AS_OF_DATE).all(), "an update is after AS_OF_DATE")
    overdue = (initiatives["due_date"] < config.AS_OF_DATE) & (initiatives["pct_complete"] < 100)
    age = (pd.Timestamp(AS_OF) - pd.to_datetime(initiatives["last_update"])).dt.days
    false_green = (initiatives["reported_status"] == "Green") & (overdue | (age > STALE_DAYS))
    check(false_green.sum() == FALSE_GREENS,
          f"exactly {FALSE_GREENS} Green initiatives must be off track, found {false_green.sum()}")


def check_mrr(accounts, mrr):
    check(mrr["month"].tolist() == MRR_MONTHS, "mrr_movements.csv has the wrong months")
    net = mrr["start_mrr"] + mrr["expansion"] - mrr["contraction"] - mrr["churn"]
    check((net == mrr["end_mrr"]).all(), "end_mrr does not add up")
    check(mrr["start_mrr"].tolist()[1:] == mrr["end_mrr"].tolist()[:-1], "MRR months do not join up")
    check(mrr["end_mrr"].iloc[-1] == accounts["mrr_usd"].sum(), "last end_mrr must equal total mrr_usd")


def check_all(tables):
    accounts, scenarios = tables["accounts"], tables["scenarios"]
    for name, table in tables.items():
        check(table.columns[0] == "is_synthetic" and table["is_synthetic"].eq(True).all(),
              f"{name}.csv: the first column must be is_synthetic = True")
        check(not table.isna().any().any(), f"{name}.csv has empty values")
    check_accounts(accounts, scenarios)
    check_rooftops(accounts, tables["rooftops"])
    check_weekly(tables["rooftops"], tables["weekly_metrics"], scenarios)
    check_tickets(accounts, tables["tickets"], scenarios)
    check_initiatives(tables["initiatives"])
    check_mrr(accounts, tables["mrr_movements"])


# ---------- write ----------

def data_dictionary():
    ranges = "\n".join(
        f"| {part} / {whole} | {average} | {spread} |" for part, (whole, average, spread) in RATES.items())
    planted = "\n".join(
        f"| {code} | {name} | {sum(n for _, n in groups)} |" for code, (name, groups) in SCENARIOS.items())
    r = ROOFTOP_RANGES
    return f"""# Data dictionary

Every file in this folder is made up by `src/generate_portfolio.py` with seed {config.SEED}. No row describes a real company, person or store. "Today" is {config.AS_OF_DATE}.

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
| monthly_new_units | {r['monthly_new_units'][0]} to {r['monthly_new_units'][1]} |
| monthly_used_units | {r['monthly_used_units'][0]} to {r['monthly_used_units'][1]} |
| monthly_repair_orders | {r['monthly_repair_orders'][0]:,} to {r['monthly_repair_orders'][1]:,} |
| service_base_vehicles | {r['service_base_vehicles'][0]:,} to {r['service_base_vehicles'][1]:,} |

## weekly_metrics.csv (one row per store per week, {config.WEEKS} weeks)

| column | meaning |
|---|---|
| week_start | Monday. The last one is {config.LAST_WEEK_START} |
| rooftop_id, account_id | Store id and its dealer group |
| inbound_calls | {CALL_RANGE[0]} to {CALL_RANGE[1]}. One level per store, with 5% weekly noise |
| missed_calls | 36% of inbound_calls |
| callbacks_1h | Missed calls returned within 1 hour |
| leads_new, leads_worked | 6 x deliveries, and those followed up |
| appts_booked, appts_shown | 1.5 x deliveries, and those who came |
| deliveries | (new + used units) / {WEEKS_PER_MONTH} |
| first_service_booked | Deliveries with a first service appointment booked |
| repair_orders | monthly_repair_orders / {WEEKS_PER_MONTH} |
| service_visits | 0.9 x repair_orders |
| trade_offers | Service visits where a trade-in value was offered |
| parts_waiting_3d | Repair orders waiting more than 3 days for parts |
| recall_seen | {RECALL_SEEN_RANGE[0]} to {RECALL_SEEN_RANGE[1]} vehicles with an open recall |
| recall_contacted_7d | Those contacted within 7 days |
| fi_plans_sold | 0.4 x deliveries |
| fi_plans_loaded_7d | Those loaded in the service system within 7 days |
| agent_actions | ({ACTION_RANGE[0]} to {ACTION_RANGE[1]}) x ladder_steps, with 5% weekly noise |

### Normal rates (row A27)

Each store gets one rate, then weekly noise with a spread of {RATE_NOISE}. Counts are rounded.

| rate | average | spread between stores |
|---|---|---|
{ranges}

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
{planted}

Columns: account_id, scenario, scenario_name. An account has at most one scenario.
"""


def build():
    """Create and check every table."""
    rng = np.random.default_rng(config.SEED)
    accounts, scenarios = make_accounts(rng)
    rooftops = make_rooftops(rng, accounts)
    tables = {
        "accounts": accounts,
        "scenarios": scenarios,
        "rooftops": rooftops,
        "weekly_metrics": make_weekly(rng, accounts, rooftops, scenarios),
        "tickets": make_tickets(rng, accounts, scenarios),
        "initiatives": make_initiatives(),
        "mrr_movements": make_mrr(rng, accounts["mrr_usd"].sum()),
    }
    check_all(tables)
    return tables


def main():
    try:
        tables = build()
    except RuleBroken as error:
        print(f"STOPPED. Rule broken: {error}")
        print("Nothing was written.")
        return 1

    folder = config.SYNTHETIC_DIR
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, table in tables.items():
        paths.append(folder / f"{name}.csv")
        table.to_csv(paths[-1], index=False, lineterminator="\n", encoding="utf-8")
    paths.append(folder / "DATA_DICTIONARY.md")
    paths[-1].write_text(data_dictionary(), encoding="utf-8", newline="\n")

    print("All rules hold.")
    for path in paths:
        print(f"{hashlib.md5(path.read_bytes()).hexdigest()}  {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
