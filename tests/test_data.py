"""Checks on the saved data files. They read the files as they are and change nothing."""

import pandas as pd
import pytest

from src import config

SYNTHETIC = ["accounts", "rooftops", "weekly_metrics", "tickets", "initiatives", "mrr_movements", "scenarios"]
VEHICLE = ["make", "model", "model_year"]

# (part, whole) in weekly_metrics.csv
PARTS = [
    ("missed_calls", "inbound_calls"),
    ("callbacks_1h", "missed_calls"),
    ("leads_worked", "leads_new"),
    ("appts_shown", "appts_booked"),
    ("first_service_booked", "deliveries"),
    ("service_visits", "repair_orders"),
    ("trade_offers", "service_visits"),
    ("parts_waiting_3d", "repair_orders"),
    ("recall_contacted_7d", "recall_seen"),
    ("fi_plans_sold", "deliveries"),
    ("fi_plans_loaded_7d", "fi_plans_sold"),
]


def synthetic(name):
    return pd.read_csv(config.SYNTHETIC_DIR / f"{name}.csv")


def processed(name):
    return pd.read_csv(config.PROCESSED_DIR / f"{name}.csv")


def test_the_list_above_covers_every_synthetic_file():
    assert {path.stem for path in config.SYNTHETIC_DIR.glob("*.csv")} == set(SYNTHETIC)


@pytest.mark.parametrize("name", SYNTHETIC)
def test_every_synthetic_row_says_so(name):
    rows = synthetic(name)
    assert len(rows) > 0
    assert (rows["is_synthetic"].astype(str) == "True").all()


@pytest.mark.parametrize("part, whole", PARTS)
def test_no_part_is_larger_than_its_whole(part, whole):
    rows = synthetic("weekly_metrics")
    assert rows[[part, whole]].notna().all().all()
    assert (rows[part] >= 0).all()
    wrong = rows[rows[part] > rows[whole]]
    assert wrong.empty, wrong[["week_start", "rooftop_id", part, whole]].head().to_string()


def test_recall_summary_has_one_row_per_answered_request():
    answered = processed("fetch_log")["status"].isin(["OK", "ZERO"]).sum()
    summary = processed("recall_summary")
    assert len(summary) == answered > 0
    assert not summary.duplicated(VEHICLE).any()


def test_campaign_counts_match_the_recall_rows():
    recalls = processed("recalls")
    assert not recalls.duplicated([*VEHICLE, "campaign"]).any()
    counted = {key: count for key, count in recalls.groupby(VEHICLE).size().items()}
    stated = {(r.make, r.model, r.model_year): r.campaigns for r in processed("recall_summary").itertuples()}
    assert set(counted) <= set(stated)
    assert {key: counted.get(key, 0) for key in stated} == stated


def test_mrr_adds_up_and_ends_at_the_account_total():
    months = synthetic("mrr_movements").sort_values("month")
    total = months["start_mrr"] + months["expansion"] - months["contraction"] - months["churn"]
    assert (total == months["end_mrr"]).all()
    assert months["start_mrr"].tolist()[1:] == months["end_mrr"].tolist()[:-1]
    assert months["end_mrr"].iloc[-1] == synthetic("accounts")["mrr_usd"].sum()
