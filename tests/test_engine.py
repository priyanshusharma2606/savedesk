"""Tests for src/engine.py. Only the tests may read scenarios.csv."""

from dataclasses import replace
from datetime import timedelta

import pandas as pd
import pytest

from src import config, engine


@pytest.fixture(scope="module")
def portfolio():
    return engine.load_portfolio()


@pytest.fixture(scope="module")
def by_scenario(portfolio):
    """{"S1": [accounts], ...}"""
    key = pd.read_csv(config.SYNTHETIC_DIR / "scenarios.csv")
    accounts = {a.account_id: a for a in portfolio.accounts}
    return {code: [accounts[i] for i in rows["account_id"]] for code, rows in key.groupby("scenario")}


@pytest.fixture
def clean(portfolio):
    """An account with no problems: every rate is normal and scores 100."""
    source = next(a for a in portfolio.accounts if a.rooftop_count == 1)
    counts = dict(
        inbound_calls=100, missed_calls=100, callbacks_1h=90, leads_new=100, leads_worked=80,
        appts_booked=100, appts_shown=80, deliveries=100, first_service_booked=25,
        repair_orders=100, service_visits=100, trade_offers=14, parts_waiting_3d=10,
        recall_seen=100, recall_contacted_7d=80, fi_plans_sold=100, fi_plans_loaded_7d=95,
        agent_actions=1000)
    return replace(
        source, weekly=source.weekly.assign(**counts), tickets=source.tickets.iloc[0:0],
        products=("Merchandising",), mrr_usd=600, exec_last_touch_days=10, nps=9,
        renewal_date=engine.AS_OF + timedelta(days=200))


def with_weekly(account, **counts):
    return replace(account, weekly=account.weekly.assign(**counts))


def with_recent_actions(account, value):
    weekly = account.weekly.copy()
    first = engine.LAST_WEEK - timedelta(weeks=3)
    weekly.loc[weekly["week_start"] >= first, "agent_actions"] = value
    return replace(account, weekly=weekly)


# ---------- the planted data ----------

def test_engine_never_reads_the_answer_key(monkeypatch):
    paths, read = [], pd.read_csv
    monkeypatch.setattr(pd, "read_csv", lambda path, *a, **k: paths.append(str(path)) or read(path, *a, **k))
    engine.portfolio_kpis(engine.load_portfolio())
    assert paths and not any("scenarios" in path for path in paths)
    assert "scenarios" not in (config.SRC_DIR / "engine.py").read_text(encoding="utf-8")


def test_scores_in_range_and_repeatable(portfolio):
    again = engine.load_portfolio()
    for first, second in zip(portfolio.accounts, again.accounts):
        result = engine.health_score(first)
        assert 0 <= result["score"] <= 100
        assert result == engine.health_score(first) == engine.health_score(second)
        assert engine.next_best_agent(first) == engine.next_best_agent(second)


def test_s1_accounts_are_at_risk(by_scenario):
    assert len(by_scenario["S1"]) == 6
    assert all(engine.health_score(a)["tier"] == engine.AT_RISK for a in by_scenario["S1"])


@pytest.mark.parametrize("scenario, code, count",
                         [("S2", "H1", 3), ("S3", "H3", 2), ("S4", "H4", 4), ("S6", "H6", 2)])
def test_planted_breaks_are_found(by_scenario, scenario, code, count):
    assert len(by_scenario[scenario]) == count
    assert all(code in engine.broken_codes(a) for a in by_scenario[scenario])


def test_s2_and_s3_need_a_save_plan(by_scenario):
    for account in by_scenario["S2"] + by_scenario["S3"]:
        assert engine.needs_save_plan(account)
        assert engine.health_score(account)["tier"] != engine.HEALTHY


def test_s5_accounts_are_ready_now(by_scenario):
    assert len(by_scenario["S5"]) == 5
    for account in by_scenario["S5"]:
        assert engine.health_score(account)["tier"] == engine.HEALTHY
        assert engine.next_best_agent(account)["timing"] == engine.READY_NOW


def test_few_breaks_beyond_the_planted_ones(portfolio, by_scenario):
    planted = {(a.account_id, code)
               for scenario, code in (("S2", "H1"), ("S3", "H3"), ("S4", "H4"), ("S6", "H6"))
               for a in by_scenario[scenario]}
    found = {(a.account_id, code) for a in portfolio.accounts for code in engine.broken_codes(a)}
    assert len(found - planted) <= 3


def test_three_initiatives_are_not_true(portfolio):
    truths = [engine.initiative_truth(row)["truth"] for _, row in portfolio.initiatives.iterrows()]
    assert truths.count("Status not true") == 3


# ---------- zero bottom numbers ----------

def test_zero_never_crashes(portfolio, clean):
    zero = with_weekly(clean, **{c: 0 for c in clean.weekly.columns if pd.api.types.is_integer_dtype(clean.weekly[c])})
    assert engine.usage_change(zero) is None
    assert all(r["status"] == engine.NOT_ENOUGH_DATA for r in engine.handoff_breaks(zero))
    assert engine.health_score(zero)["score"] == 100
    engine.needs_save_plan(zero)
    engine.next_best_agent(zero)
    engine.ladder_position(zero)
    empty = replace(portfolio, accounts=())
    assert engine.portfolio_kpis(empty)["average_ladder_steps_per_rooftop"] is None
    no_start = replace(portfolio, mrr_movements=portfolio.mrr_movements.assign(start_mrr=0))
    assert engine.investor_metrics(no_start, "2026-11")["nrr"] is None


# ---------- rules on a hand-made account ----------

def test_clean_account_scores_100(clean):
    assert engine.health_score(clean) == {"score": 100, "tier": engine.HEALTHY, "rules": []}


@pytest.mark.parametrize("actions, points", [(690, 25), (700, 12), (850, 12), (860, 0)])
def test_usage_points(clean, actions, points):
    assert engine.health_score(with_recent_actions(clean, actions))["score"] == 100 - points


@pytest.mark.parametrize("change, points", [
    (dict(exec_last_touch_days=61), 15), (dict(exec_last_touch_days=60), 7),
    (dict(exec_last_touch_days=31), 7), (dict(exec_last_touch_days=30), 0),
    (dict(nps=6), 10), (dict(nps=7), 0)])
def test_contact_and_nps_points(clean, change, points):
    assert engine.health_score(replace(clean, **change))["score"] == 100 - points


def test_lead_and_appointment_points(clean):
    assert engine.health_score(with_weekly(clean, appts_shown=59))["score"] == 95
    assert engine.health_score(with_weekly(clean, leads_worked=56))["score"] == 95
    assert engine.health_score(with_weekly(clean, leads_worked=57))["score"] == 100


def test_only_open_severity_1_tickets_count(clean):
    def ticket(severity, status):
        return replace(clean, tickets=pd.DataFrame(
            [{"ticket_id": "T", "severity": severity, "status": status}]))
    assert engine.health_score(ticket(1, "Open"))["score"] == 90
    assert engine.health_score(ticket(1, "Closed"))["score"] == 100
    assert engine.health_score(ticket(2, "Open"))["score"] == 100


def test_break_points_stop_at_30_and_score_stops_at_0(clean):
    bad = dict(first_service_booked=0, trade_offers=0, parts_waiting_3d=100,
               recall_contacted_7d=0, callbacks_1h=0, fi_plans_loaded_7d=0)
    all_broken = with_weekly(clean, **bad)
    assert engine.broken_codes(all_broken) == ["H1", "H2", "H3", "H4", "H5", "H6"]
    assert engine.health_score(all_broken)["score"] == 70
    worst = with_recent_actions(with_weekly(all_broken, appts_shown=0, leads_worked=0), 0)
    worst = replace(worst, nps=0, exec_last_touch_days=99, renewal_date=engine.AS_OF + timedelta(days=5),
                    tickets=pd.DataFrame([{"ticket_id": "T", "severity": 1, "status": "Open"}]))
    result = engine.health_score(worst)
    assert result["score"] == 0 and result["tier"] == engine.AT_RISK and len(result["rules"]) == 8


def test_renewal_only_counts_when_score_is_already_low(clean):
    soon = replace(clean, renewal_date=engine.AS_OF + timedelta(days=60))
    assert engine.health_score(soon)["score"] == 100
    low = with_recent_actions(replace(soon, nps=5), 500)
    assert engine.health_score(low)["score"] == 100 - 25 - 10 - 10
    later = replace(low, renewal_date=engine.AS_OF + timedelta(days=61))
    assert engine.health_score(later)["score"] == 65


def test_handoff_on_the_limit_is_not_broken(clean):
    edge = with_weekly(clean, first_service_booked=18, trade_offers=10, parts_waiting_3d=15,
                       recall_contacted_7d=60, callbacks_1h=80, fi_plans_loaded_7d=85)
    assert engine.broken_codes(edge) == []


def test_small_samples_are_skipped(clean):
    # 6 weeks x 8 = 48, under the minimum of 50
    small = with_weekly(clean, recall_seen=8, recall_contacted_7d=0)
    assert engine.handoff_breaks(small)[3]["status"] == engine.NOT_ENOUGH_DATA
    assert "H4" in engine.broken_codes(with_weekly(clean, recall_seen=9, recall_contacted_7d=0))


def test_rates_are_total_over_total(portfolio):
    account = max(portfolio.accounts, key=lambda a: a.rooftop_count)
    rows = account.weekly.sort_values("week_start")
    rows = rows[rows["week_start"] > engine.LAST_WEEK - timedelta(weeks=6)]
    assert rows["week_start"].nunique() == 6
    expected = rows["first_service_booked"].sum() / rows["deliveries"].sum()
    assert engine.handoff_breaks(account)[0]["value"] == pytest.approx(expected)


def test_vip_depends_on_rooftops_not_mrr(clean):
    assert engine.is_vip(replace(clean, rooftop_count=20))
    assert not engine.is_vip(replace(clean, rooftop_count=19, mrr_usd=10**9))


def test_save_plan_rule(clean):
    broken = with_weekly(clean, trade_offers=0)
    assert not engine.needs_save_plan(broken)
    assert engine.needs_save_plan(replace(broken, rooftop_count=20))
    assert not engine.needs_save_plan(replace(clean, rooftop_count=20))


def test_next_best_agent_order(clean):
    def agent(account):
        return engine.next_best_agent(account)["agent"]
    everything = with_weekly(clean, first_service_booked=0, recall_contacted_7d=0, leads_worked=0)
    assert agent(everything) == "Service Agent"
    assert agent(with_weekly(clean, callbacks_1h=0)) == "Service Agent"
    assert agent(with_weekly(clean, recall_contacted_7d=0, leads_worked=0)) == "Recall Agent"
    owns_two = replace(clean, products=("Merchandising", "Sales"))
    assert agent(with_weekly(clean, leads_worked=0)) == "Sales Agent"
    assert agent(owns_two) == "Service Agent"
    assert agent(replace(clean, products=tuple(engine.LADDER[:5]))) == "Managed Contact Service"
    full = engine.next_best_agent(replace(clean, products=tuple(engine.LADDER)))
    assert (full["agent"], full["uplift_mrr"]) == ("Fully expanded", 0)


def test_unhealthy_accounts_are_fixed_first(clean):
    weak = with_recent_actions(replace(clean, nps=5), 500)
    assert engine.next_best_agent(weak)["timing"] == engine.FIX_FIRST


def test_process_breaks_name_an_owner(clean):
    fixes = engine.next_best_agent(with_weekly(clean, parts_waiting_3d=50, recall_contacted_7d=0))["process_fixes"]
    assert [f["code"] for f in fixes] == ["H3"]
    assert clean.csm_owner in fixes[0]["fix"] and "Process change" in fixes[0]["fix"]


# ---------- money and time ----------

def test_ready_now_total_uses_uplift(portfolio):
    offers = [engine.next_best_agent(a) for a in portfolio.accounts]
    ready = [o for o in offers if o["timing"] == engine.READY_NOW]
    total = engine.portfolio_kpis(portfolio)["ready_now_expansion_mrr"]
    assert ready and total == sum(o["uplift_mrr"] for o in ready)
    assert total != sum(o["new_total_mrr"] for o in ready)


def test_uplift_is_price_times_rooftops(clean):
    offer = engine.next_best_agent(replace(clean, rooftop_count=4, mrr_usd=2400))
    assert (offer["uplift_mrr"], offer["new_total_mrr"]) == (5000, 7400)


def test_ladder_matches_a28(clean):
    first = engine.ladder_position(clean)
    assert (first["yearly_per_rooftop_now"], first["yearly_per_rooftop_after"]) == (7200, 22200)
    five = engine.ladder_position(replace(clean, products=tuple(engine.LADDER[:5])))
    assert (five["yearly_per_rooftop_now"], five["yearly_per_rooftop_after"]) == (48000, 78000)


def test_ladder_step_matches_next_best_agent(portfolio):
    for account in portfolio.accounts:
        step, offer = engine.ladder_position(account), engine.next_best_agent(account)
        assert (step["next_step"] or engine.FULLY_EXPANDED) == offer["agent"]
        gain = step["yearly_per_rooftop_after"] - step["yearly_per_rooftop_now"]
        assert gain * account.rooftop_count == 12 * offer["uplift_mrr"]


def test_priority_order(portfolio):
    top = engine.priority_accounts(portfolio, limit=60)
    keys = [(["At Risk VIP", "VIP with a handoff break", "At Risk"].index(p["why"]), -p["account"].mrr_usd) for p in top]
    assert keys == sorted(keys) and len(top) == 11
    assert len(engine.priority_accounts(portfolio)) == 5


def test_recall_opportunity_by_hand(clean):
    recalls = pd.DataFrame({"make": ["kia"] * 4, "campaigns": [3, 1, 2, 0]})
    account = replace(clean, rooftops=pd.DataFrame(
        [{"rooftop_id": "RT-1", "franchise_make": "kia", "service_base_vehicles": 10000}]))
    result = engine.recall_opportunity(account, recalls)
    # 10,000 x 10% x 75% x 39% = 292.5 vehicles
    assert result["open_vehicles"] == pytest.approx(292.5)
    assert result["labour_value"] == pytest.approx(292.5 * 186)
    assert result["addon_value"] == pytest.approx(292.5 * 0.2 * 261)
    assert result["label"] == "Illustrative one-time value"


def test_hours_by_hand(portfolio, clean):
    # 1 review, no save plan, 1 expansion case, Monday briefs, 1 investor update
    small = replace(portfolio, accounts=(clean,))
    expected = (90 + 0 + 45 + 120 * 52 / 12 + 60) / 60
    assert engine.hours_covered(small)["hours_per_month"] == pytest.approx(expected)


def test_kpis_add_up(portfolio):
    kpis = engine.portfolio_kpis(portfolio)
    assert kpis["total_mrr"] == int(portfolio.mrr_movements["end_mrr"].iloc[-1])
    assert sum(kpis["accounts_by_tier"].values()) == 60
    assert 0 < kpis["mrr_at_risk"] < kpis["total_mrr"]


def test_investor_metrics_by_hand(portfolio):
    moves = pd.DataFrame([dict(month="2026-01", start_mrr=1000, expansion=100, contraction=20, churn=30, end_mrr=1050)])
    result = engine.investor_metrics(replace(portfolio, mrr_movements=moves), "2026-01")
    assert (result["nrr"], result["grr"]) == (1.05, 0.95)


@pytest.mark.parametrize("due, updated, done, truth", [
    (-1, 0, 99, "Status not true"), (-1, 0, 100, "OK"), (0, 0, 10, "OK"),
    (9, 14, 10, "OK"), (9, 15, 10, "Status not true")])
def test_initiative_truth_edges(due, updated, done, truth):
    row = {"reported_status": "Green", "pct_complete": done,
           "due_date": (engine.AS_OF + timedelta(days=due)).isoformat(),
           "last_update": (engine.AS_OF - timedelta(days=updated)).isoformat()}
    assert engine.initiative_truth(row)["truth"] == truth
    assert engine.initiative_truth({**row, "reported_status": "Red"})["truth"] == "OK"
