"""The document agents. Each one reads engine results and writes one markdown file.

Run everything from the project folder:
    python -m src.agents

An agent is a plain function with written rules. There is no AI model here.
Every number in a document comes from src/engine.py or docs/ASSUMPTIONS.md.
"""

import csv
import re
from datetime import timedelta
from functools import lru_cache

from src import config, engine

FOOTER = "Synthetic account data. Written by rules, not by a person or a live AI model."
RECHECK_DAYS = 14  # A31
FIRST_CALLS, FIRST_MEETING, FIX_WRITTEN = 4, 24, 48  # hours, A32
MAX_DECISIONS = 3
QUESTIONS = 3
RUN_FIELDS = ["run_id", "agent", "account_id", "as_of_date", "output_file"]

# Wording for each handoff. The causes are guesses and are always labelled so.
HANDOFF_TEXT = {
    "H1": {
        "metric": "Deliveries with a first service appointment booked",
        "cause": "booking the first service is not a fixed step at vehicle delivery",
        "fix": "Make the first service appointment a required step before the keys are handed over",
        "question": "Who books the first service appointment when a car is delivered, and who checks it was done?"},
    "H2": {
        "metric": "Service visits with a trade-in value offered",
        "cause": "service advisors are not told which customers should get a trade-in value",
        "fix": "Give service advisors a daily list of visits that should get a trade-in value",
        "question": "How does a service advisor know when to offer a customer a trade-in value?"},
    "H3": {
        "metric": "Repair orders waiting too long for parts",
        "cause": "parts are ordered only after the vehicle arrives",
        "fix": "Check and order parts when the appointment is booked, and review waiting orders daily",
        "question": "When does the parts team first hear about a repair, and who chases late parts?"},
    "H4": {
        "metric": "Recall vehicles contacted in time",
        "cause": "nobody owns the list of vehicles with an open recall",
        "fix": "Give one person the open recall list and a daily contact target",
        "question": "Who owns the list of customers with an open recall, and how often is it worked?"},
    "H5": {
        "metric": "Missed calls returned in time",
        "cause": "missed calls are not assigned to a named person",
        "fix": "Send every missed call to a named person and review the open list twice a day",
        "question": "What happens to a missed call today, and who calls the customer back?"},
    "H6": {
        "metric": "Service plans loaded in the service system in time",
        "cause": "plans sold in F&I are typed into the service system by hand, in batches",
        "fix": "Load each plan on the day it is sold and check the list every week",
        "question": "How does a service plan sold in F&I reach the service system?"},
}
USAGE_QUESTION = "What changed in your stores around the time your team started using the agents less?"
CONTACT_QUESTION = "Who on your leadership team should we speak to regularly, and how often?"
DEFAULT_QUESTIONS = [
    "Which result from the agents matters most to you this quarter?",
    "Which store uses the agents best, and what does it do differently?",
    "What would make you want to change or stop using one of the agents?",
]
AGENT_BENEFIT = {
    "Merchandising Agent": "keeps vehicle listings complete and up to date.",
    "Sales Agent": "follows up on new leads, so fewer are left unworked.",
    "Service Agent": "answers service calls and books appointments, including the first one.",
    "Recall Agent": "contacts owners of recalled vehicles and books them in.",
    "Reputation Agent": "asks customers for reviews and prepares replies.",
    "Managed Contact Service": "adds people who handle the calls and messages the agents pass on.",
}


# ---------- helpers ----------

@lru_cache(maxsize=1)
def load():
    return engine.load_portfolio()


def find(account_id):
    for account in load().accounts:
        if account.account_id == account_id:
            return account
    raise ValueError(f"Unknown account: {account_id}")


def money(value):
    return f"${value:,.0f}"


def share(value):
    """0.105 becomes 10.5% and 0.18 becomes 18%."""
    if value is None:
        return "not enough data"
    return f"{value * 100:.1f}".removesuffix(".0") + "%"


def join_words(words):
    """Merchandising, Sales and Service"""
    *start, last = words
    return f"{', '.join(start)} and {last}" if start else last


def count(number, word, plural=None):
    return f"{number:,} {word if number == 1 else plural or word + 's'}"


def change_text(change):
    if change is None:
        return "not enough data"
    direction = "up" if change >= 0 else "down"
    return f"{direction} {share(abs(change))}"


def limit_text(item):
    """The side of the limit that counts as fixed."""
    word = "at least" if item["broken_when"] == "below" else "at most"
    return f"{word} {share(item['threshold'])}"


def rule_value(rule):
    """The value behind a health rule, in words."""
    value, name = rule["value"], rule["rule"]
    if isinstance(value, list):
        handoffs = {r["code"]: f"{r['code']} {r['handoff']}" for r in engine.HANDOFF_RULES}
        return ", ".join(handoffs.get(item, item) for item in value)
    if name.startswith("Usage"):
        return change_text(value)
    if isinstance(value, float):
        return share(value)
    if name.startswith(("No executive", "Renewal")):
        return count(value, "day")
    return str(value)


def biggest_problem(health):
    """The rule that cost the most points, in words."""
    main = max(health["rules"], key=lambda r: r["points"])
    return f"{main['rule']}: {rule_value(main)}"


def breaks_for(account):
    return [r for r in engine.handoff_breaks(account) if r["status"] == engine.BROKEN]


def open_tickets(account):
    rows = account.tickets[account.tickets["status"] == "Open"]
    return rows.sort_values(["severity", "opened_date"]).to_dict("records")


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return "\n".join(lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows])


def bullets(items):
    return "\n".join(f"- {item}" for item in items)


def write(path, *parts):
    """Join the parts, add the footer and save."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n\n".join([*parts, FOOTER]) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


# ---------- 1. account review ----------

def questions_for(account, health):
    """Three questions, the most urgent first."""
    fired = [rule["rule"] for rule in health["rules"]]
    found = [HANDOFF_TEXT[b["code"]]["question"] for b in breaks_for(account)]
    if any(name.startswith("Usage") for name in fired):
        found.append(USAGE_QUESTION)
    if any(name.startswith("No executive") for name in fired):
        found.append(CONTACT_QUESTION)
    return (found + DEFAULT_QUESTIONS)[:QUESTIONS]


def account_review(account_id):
    account = find(account_id)
    health = engine.health_score(account)
    offer = engine.next_best_agent(account)
    checks = engine.handoff_breaks(account)
    recent, before = engine.usage_levels(account)

    rules = "No rule fired."
    if health["rules"]:
        rules = table(["Rule", "Value", "Points"],
                      [(r["rule"], rule_value(r), f"-{r['points']}") for r in health["rules"]])
    breaks = [f"{b['code']} {b['handoff']}: {share(b['value'])}, should be {limit_text(b)} "
              f"({b['assumption_id']}). Owners: {b['suggested_owner']}." for b in breaks_for(account)]
    breaks += [f"{c['code']} {c['handoff']}: not enough data." for c in checks
               if c["status"] == engine.NOT_ENOUGH_DATA]
    tickets = [f"{t['ticket_id']}: severity {t['severity']}, {t['topic'].lower()}, opened {t['opened_date']}"
               for t in open_tickets(account)]

    if offer["agent"] == engine.FULLY_EXPANDED:
        next_step = f"**{offer['agent']}.** {offer['reason']}."
    else:
        next_step = (f"**{offer['agent']}, {offer['timing'].lower()}.** {offer['reason']}. "
                     f"It would add {money(offer['uplift_mrr'])} a month. "
                     f"Watch: {offer['metric_to_watch'].lower()}.")
    fixes = [f"{f['code']}: {f['fix']}" for f in offer["process_fixes"]]

    return write(
        config.REVIEWS_DIR / f"{account_id}.md",
        f"# Account review: {account.group_name}",
        "## Snapshot",
        bullets([
            f"{account.account_id}, {account.segment}, {count(account.rooftop_count, 'rooftop')}",
            f"{money(account.mrr_usd)} a month for {join_words(account.products)}",
            f"Account manager: {account.csm_owner}",
            f"Renewal: {account.renewal_date} ({count((account.renewal_date - engine.AS_OF).days, 'day')} "
            f"from {config.AS_OF_DATE})",
        ]),
        f"## Health: {health['score']}, {health['tier']}", rules,
        "## Handoff breaks", bullets(breaks) if breaks else "None.",
        "## Usage",
        f"Agent actions are {change_text(engine.usage_change(account))}: {recent:,.0f} a week in the last "
        f"{engine.RECENT_WEEKS} weeks, against {before:,.0f} in the {engine.BASELINE_WEEKS} weeks before.",
        "## Open tickets", bullets(tickets) if tickets else "None.",
        "## Next best agent", next_step, *([bullets(fixes)] if fixes else []),
        "## Questions for the general manager",
        "\n".join(f"{n}. {q}" for n, q in enumerate(questions_for(account, health), start=1)),
    )


# ---------- 2. save plan ----------

def save_plan(account_id):
    """Write a plan, or return None when the account does not need one."""
    account = find(account_id)
    if not engine.needs_save_plan(account):
        return None
    health = engine.health_score(account)
    breaks = breaks_for(account)
    recent, before = engine.usage_levels(account)
    manager = account.csm_owner
    # The re-check is counted from the day the fix is written.
    fix_day = engine.AS_OF + timedelta(hours=FIX_WRITTEN)
    recheck = fix_day + timedelta(days=RECHECK_DAYS)
    vip = engine.is_vip(account)

    why = [f"{health['tier']}, with a score of {health['score']}"]
    if vip:
        why.append(f"VIP account with {count(account.rooftop_count, 'rooftop')}")
    why += [f"{r['rule']}: {rule_value(r)} (-{r['points']})" for r in health["rules"]]

    confirm = [f"{HANDOFF_TEXT[b['code']]['metric']}: {share(b['value'])} of {b['sample_size']:,} "
               f"in the last {engine.HANDOFF_WEEKS} weeks" for b in breaks]
    confirm += [
        f"Weekly agent actions: {recent:,.0f} now, {before:,.0f} before",
        f"Last executive contact: {count(account.exec_last_touch_days, 'day')} ago",
    ]
    confirm += [f"Ticket {t['ticket_id']} (severity {t['severity']}): is it still open?"
                for t in open_tickets(account)]

    entries = []
    if breaks:
        for b in breaks:
            text = HANDOFF_TEXT[b["code"]]
            entries.append({
                "break": f"{b['code']} {b['handoff']}", "cause": text["cause"], "fix": text["fix"],
                "metric": f"{text['metric']}: {limit_text(b)}, now {share(b['value'])}"})
        meeting = [f"{b['code']} {b['handoff']}: general manager, {b['suggested_owner']}. "
                   f"Owner of the fix: {manager}" for b in breaks]
    else:
        change = engine.usage_change(account)
        if change is not None and -change >= engine.SMALL_USAGE_DROP:
            target = before * (1 - engine.SMALL_USAGE_DROP)
            entries.append({
                "break": "Usage drop", "cause": "the people who used the agents daily have changed roles or left",
                "fix": "Name one daily user in each store and restart the weekly usage check",
                "metric": f"Weekly agent actions: above {target:,.0f}, now {recent:,.0f}"})
        if account.exec_last_touch_days > engine.SHORT_SILENCE_DAYS:
            entries.append({
                "break": "Missing executive contact", "cause": "no regular meeting was set with the leadership team",
                "fix": "Set a monthly call with one named executive",
                "metric": f"Days since executive contact: {engine.SHORT_SILENCE_DAYS} or fewer, "
                          f"now {account.exec_last_touch_days}"})
        meeting = [f"{e['break']}: general manager and the heads of the departments using "
                   f"{join_words(account.products)}. Owner of the fix: {manager}" for e in entries]

    caller = "The founder calls the dealer group's most senior executive." if vip else \
        f"{manager} also asks the general manager for a call with the dealer group's most senior executive."
    log = table(["Break", "Likely cause (a guess to confirm)", "Fix", "Owner", "Metric", "Re-check date"],
                [(e["break"], e["cause"].capitalize(), e["fix"], manager, e["metric"], recheck) for e in entries])

    return write(
        config.SAVE_PLANS_DIR / f"{account_id}.md",
        f"# {FIX_WRITTEN}-hour save plan: {account.group_name}",
        f"{account.account_id}, {money(account.mrr_usd)} a month. The clock starts on {config.AS_OF_DATE}.",
        "## Why this account was flagged", bullets(why),
        f"## Hours {0} to {FIRST_CALLS}: call and confirm",
        f"{manager} calls the general manager. {caller}",
        "Confirm these numbers with the dealer group before discussing a fix:", bullets(confirm),
        f"## Hours {FIRST_CALLS} to {FIRST_MEETING}: meet", bullets(meeting),
        f"## Hours {FIRST_MEETING} to {FIX_WRITTEN}: write the fix",
        bullets([f"{e['break']}: {e['fix']}. Proof it worked: {e['metric']}." for e in entries]),
        f"Re-check on {recheck}, {RECHECK_DAYS} days after the fix is written. For rates and usage, count only "
        "the weeks since the fix. Older weeks would hide the change.",
        "## Fix log entry", log,
    )


# ---------- 3. expansion case ----------

def expansion_case(account_id):
    """Write a case, or return None unless the account is Ready now."""
    account = find(account_id)
    offer = engine.next_best_agent(account)
    if offer["timing"] != engine.READY_NOW:
        return None
    ladder = engine.ladder_position(account)
    health = engine.health_score(account)
    value, kind = engine.metric_value(account, offer["metric_to_watch"])
    level = share(value) if kind == "share" else f"{value:,.0f}"

    risks = ["If the team is not yet getting results from what it owns, a new agent adds cost before it adds value."]
    urgent = [t["ticket_id"] for t in open_tickets(account) if t["severity"] == 1]
    if urgent:
        risks.append(f"Close {', '.join(urgent)} first. It is an open ticket of the highest severity.")
    risks += [f"Fix {f['code']} {f['handoff']} separately. The new agent will not repair it."
              for f in offer["process_fixes"]]
    if account.exec_last_touch_days > engine.SHORT_SILENCE_DAYS:
        risks.append(f"Speak to an executive first. The last contact was {account.exec_last_touch_days} days ago.")

    return write(
        config.EXPANSION_DIR / f"{account_id}.md",
        f"# Expansion case: {account.group_name}",
        f"{account.account_id}, {count(account.rooftop_count, 'rooftop')}, "
        f"health score {health['score']} ({health['tier']}). Next step: **{offer['agent']}**.",
        "## The numbers",
        table(["", "Now", "After"], [
            ("Revenue per rooftop per year", money(ladder["yearly_per_rooftop_now"]),
             money(ladder["yearly_per_rooftop_after"])),
            ("Group revenue per month", money(account.mrr_usd), money(offer["new_total_mrr"])),
        ]),
        f"Monthly uplift for the group: **{money(offer['uplift_mrr'])}**. "
        "This is potential, not a forecast. Prices are assumptions (A9, A10).",
        "## Business reason", f"{offer['reason']}. The {offer['agent']} {AGENT_BENEFIT[offer['agent']]}",
        "## What must improve first",
        f"{offer['metric_to_watch']}, now {level}. Agree the target with the general manager before the start.",
        "## Risk of selling too early", bullets(risks),
    )


# ---------- 4. Monday brief ----------

def false_statuses(portfolio):
    """Initiatives whose reported status is not true."""
    rows = [(row, engine.initiative_truth(row)) for row in portfolio.initiatives.to_dict("records")]
    return [(row, truth) for row, truth in rows if truth["truth"] != "OK"]


def decisions(portfolio, kpis):
    found = []
    vips = [p["account"].group_name for p in engine.priority_accounts(portfolio, len(portfolio.accounts))
            if engine.is_vip(p["account"]) and engine.health_score(p["account"])["tier"] == engine.AT_RISK]
    if vips:
        found.append(f"Will you call the executives at {join_words(vips)} yourself this week?")
    untrue = false_statuses(portfolio)
    if untrue:
        found.append(f"Should {count(len(untrue), 'initiative')} lose the Green status until the owners "
                     "give a new date or an update?")
    offers = [engine.next_best_agent(a) for a in portfolio.accounts]
    held = [o["uplift_mrr"] for o in offers if o["timing"] == engine.FIX_FIRST]
    if held:
        found.append(f"Do you agree to hold {money(sum(held))} a month of possible expansion at "
                     f"{count(len(held), 'account')} until they are Healthy (A29)?")
    return found[:MAX_DECISIONS]


def monday_brief():
    portfolio = load()
    kpis = engine.portfolio_kpis(portfolio)
    tiers = kpis["accounts_by_tier"]
    first = []
    for n, item in enumerate(engine.priority_accounts(portfolio), start=1):
        account = item["account"]
        health = engine.health_score(account)
        first.append((n, f"{account.group_name} ({account.account_id})", item["why"], health["score"],
                      money(account.mrr_usd), biggest_problem(health), account.csm_owner))
    untrue = [f"**{row['initiative']}** ({row['owner']}): {truth['reason']}."
              for row, truth in false_statuses(portfolio)]
    asks = decisions(portfolio, kpis)
    return write(
        config.OUTPUTS_DIR / "monday_brief.md",
        f"# Monday brief: {config.AS_OF_DATE}",
        "## Main numbers",
        table(["Measure", "Value"], [
            ("Total MRR", money(kpis["total_mrr"])),
            ("MRR at At Risk accounts", money(kpis["mrr_at_risk"])),
            ("Accounts", ", ".join(f"{n} {tier}" for tier, n in tiers.items())),
            ("Potential expansion at accounts that are ready now", f"{money(kpis['ready_now_expansion_mrr'])} a month"),
            ("Average ladder steps per rooftop", f"{kpis['average_ladder_steps_per_rooftop']:.1f}"),
            ("Estimated manual hours covered", f"{kpis['hours_covered']:.0f} a month (A22, A23)"),
        ]),
        "## Act on these accounts first",
        table(["", "Account", "Why", "Score", "MRR", "Biggest problem", "Owner"], first),
        "## Initiatives whose status is not true", bullets(untrue) if untrue else "None.",
        "## Decisions needed from the founder",
        "\n".join(f"{n}. {ask}" for n, ask in enumerate(asks, start=1)) if asks else "None.",
    )


# ---------- 5. investor update ----------

def investor_update(month):
    portfolio = load()
    metrics = engine.investor_metrics(portfolio, month)
    kpis = engine.portfolio_kpis(portfolio)
    tiers = kpis["accounts_by_tier"]
    net = metrics["end_mrr"] - metrics["start_mrr"]
    lost = metrics["contraction"] + metrics["churn"]
    codes = [code for a in portfolio.accounts for code in engine.broken_codes(a)]
    vips_at_risk = [a for a in portfolio.accounts
                    if engine.is_vip(a) and engine.health_score(a)["tier"] == engine.AT_RISK]
    untrue = false_statuses(portfolio)

    highs, lows = [], []
    (highs if net > 0 else lows).append(
        f"MRR {'grew' if net > 0 else 'did not grow'}: a net change of {money(net)} in the month.")
    if metrics["expansion"] > lost:
        highs.append(f"Expansion of {money(metrics['expansion'])} was larger than the {money(lost)} lost.")
    else:
        lows.append(f"Expansion of {money(metrics['expansion'])} did not cover the {money(lost)} lost.")
    highs.append(f"{tiers[engine.HEALTHY]} of {len(portfolio.accounts)} accounts are Healthy.")
    if lost:
        lows.append(f"Churn cost {money(metrics['churn'])} and contraction cost {money(metrics['contraction'])}.")
    if kpis["mrr_at_risk"]:
        lows.append(f"{count(tiers[engine.AT_RISK], 'account')} worth {money(kpis['mrr_at_risk'])} a month "
                    f"({share(kpis['mrr_at_risk'] / kpis['total_mrr'])} of MRR) "
                    f"{'is' if tiers[engine.AT_RISK] == 1 else 'are'} At Risk.")
    if codes:
        lows.append(f"{count(len(codes), 'handoff break')} found across the portfolio.")
    if untrue:
        lows.append(f"{count(len(untrue), 'internal initiative')} reported Green without being on track.")

    asks = []
    if vips_at_risk:
        asks.append(f"Introductions to senior leaders at large dealer groups. {count(len(vips_at_risk), 'VIP account')} "
                    "went quiet, and we need better executive contact.")
    if codes:
        # Most common break; the lower code wins a tie.
        top = max(sorted(set(codes)), key=codes.count)
        rule = next(r for r in engine.HANDOFF_RULES if r["code"] == top)
        asks.append(f"Contacts who have fixed the {rule['handoff']} handoff in a dealership. "
                    f"It is the most common break, at {count(codes.count(top), 'account')}.")
    asks.append("Advice on which retention numbers you want to see every month.")

    return write(
        config.OUTPUTS_DIR / "investor_update.md",
        f"# Investor update: {month}",
        "All numbers here are synthetic. New-customer sales are outside this model, "
        "so growth comes from existing accounts only.",
        "## MRR for the month",
        table(["Measure", "Value"], [
            ("Start MRR", money(metrics["start_mrr"])), ("Expansion", money(metrics["expansion"])),
            ("Contraction", f"-{money(metrics['contraction'])}"), ("Churn", f"-{money(metrics['churn'])}"),
            ("End MRR", money(metrics["end_mrr"])),
            ("Net revenue retention (NRR), monthly", share(metrics["nrr"])),
            ("Gross revenue retention (GRR), monthly", share(metrics["grr"])),
        ]),
        "NRR and GRR cover one month. They are not yearly figures.",
        "## Highlights", bullets(highs), "## Lowlights", bullets(lows) if lows else "None.",
        f"Account health, handoffs and initiatives are as of {config.AS_OF_DATE}.",
        "## Suggested asks", bullets(asks),
    )


# ---------- 6. run everything ----------

def clear_old_files():
    """Delete only files these agents write. Anything else in outputs/ stays."""
    account_file = re.compile(r"ACC-\d{3}\.md")
    for folder in (config.REVIEWS_DIR, config.SAVE_PLANS_DIR, config.EXPANSION_DIR):
        if folder.exists():
            for path in folder.iterdir():
                if path.is_file() and account_file.fullmatch(path.name):
                    path.unlink()
    for name in ("monday_brief.md", "investor_update.md", "agent_runs.csv"):
        (config.OUTPUTS_DIR / name).unlink(missing_ok=True)


def run_all(month="2026-11"):
    """Run every agent and overwrite the run log. Returns the path of the log."""
    load.cache_clear()
    portfolio = load()  # read first, so bad data never deletes good files
    clear_old_files()

    runs = []
    for name, agent in (("Account Review", account_review), ("Save Plan", save_plan),
                        ("Expansion Case", expansion_case)):
        for account in portfolio.accounts:
            path = agent(account.account_id)
            if path is not None:
                runs.append((name, account.account_id, path))
    runs.append(("Monday Brief", "portfolio", monday_brief()))
    runs.append(("Investor Update", "portfolio", investor_update(month)))

    log = config.OUTPUTS_DIR / "agent_runs.csv"
    with open(log, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(RUN_FIELDS)
        for n, (name, account_id, path) in enumerate(runs, start=1):
            writer.writerow([f"RUN-{n:04d}", name, account_id, config.AS_OF_DATE,
                             path.relative_to(config.OUTPUTS_DIR.parent).as_posix()])
    return log


def main():
    log = run_all()
    with open(log, encoding="utf-8") as file:
        names = [row["agent"] for row in csv.DictReader(file)]
    for name in dict.fromkeys(names):
        print(f"{name}: {names.count(name)}")
    print(f"Saved {log}")


if __name__ == "__main__":
    main()
