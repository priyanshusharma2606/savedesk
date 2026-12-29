"""Download real recall data from the NHTSA recalls API.

Run from the project folder:
    python -m src.fetch_nhtsa --test    two requests, prints counts, saves nothing
    python -m src.fetch_nhtsa           all requests, saves a snapshot
"""

import argparse
import csv
import json
import os
import shutil
import time
from collections import Counter
from datetime import datetime, timezone

import requests

from src import config

API_URL = "https://api.nhtsa.gov/recalls/recallsByVehicle"
MODEL_LIST_URL = "https://api.nhtsa.gov/products/vehicle/models"
TIMEOUT_SEC = 20
RETRY_WAITS_SEC = (2, 4, 8)
MIN_GOOD_SHARE = 0.90

MODELS = {
    "honda": ["civic", "accord", "cr-v"],
    "toyota": ["camry", "corolla", "rav4"],
    "ford": ["f-150", "escape", "explorer"],
    "chevrolet": ["silverado 1500", "equinox", "malibu"],
    "hyundai": ["elantra", "tucson", "santa fe"],
    "kia": ["sorento", "sportage", "forte"],
    "nissan": ["rogue", "altima", "sentra"],
    "jeep": ["grand cherokee", "wrangler", "compass"],
}
MODEL_YEARS = range(2019, 2025)
TEST_VEHICLES = [("honda", "cr-v", 2020), ("chevrolet", "silverado 1500", 2021)]

OK = "OK"
ZERO = "ZERO"
NAME_NOT_FOUND = "NAME_NOT_FOUND"
FAILED = "FAILED"
STATUSES = (OK, ZERO, NAME_NOT_FOUND, FAILED)

LOG_FIELDS = ["make", "model", "model_year", "status", "http_code", "count"]
RECALL_FIELDS = [
    "make", "model", "model_year", "campaign", "report_date", "component",
    "summary", "remedy", "park_it", "park_outside",
]
SUMMARY_FIELDS = [
    "make", "model", "model_year", "campaigns", "park_it_campaigns",
    "latest_report_date",
]


def all_vehicles():
    """Every make, model and year to request."""
    return [
        (make, model, year)
        for make, models in MODELS.items()
        for model in models
        for year in MODEL_YEARS
    ]


def classify(http_code, payload):
    """Turn one final response into a status. Unclear answers are FAILED, never ZERO."""
    if http_code in (400, 404):
        return NAME_NOT_FOUND
    if http_code != 200 or not isinstance(payload, dict):
        return FAILED
    count = payload.get("Count")
    results = payload.get("results")
    if type(count) is not int or not isinstance(results, list):
        return FAILED
    if count != len(results):
        return FAILED
    return OK if count > 0 else ZERO


def get_json(session, url, params):
    """GET with retries on 429, 5xx and timeouts only. Returns (http_code, payload)."""
    http_code = None
    for wait in (*RETRY_WAITS_SEC, None):
        http_code = None
        try:
            response = session.get(url, params=params, timeout=TIMEOUT_SEC)
        except requests.Timeout:
            pass
        except requests.RequestException:
            return None, None
        else:
            http_code = response.status_code
            if http_code != 429 and http_code < 500:
                try:
                    return http_code, response.json()
                except ValueError:
                    return http_code, None
        if wait is not None:
            time.sleep(wait)
    return http_code, None


def is_listed(session, make, model, year):
    """True only if NHTSA's own model list has this exact make, model and year."""
    params = {"modelYear": year, "make": make, "issueType": "r"}
    http_code, payload = get_json(session, MODEL_LIST_URL, params)
    if http_code != 200 or not isinstance(payload, dict):
        return False
    names = {str(row.get("model", "")).lower() for row in payload.get("results") or []}
    return model.lower() in names


def fetch_vehicle(session, make, model, year):
    """Request one vehicle. Returns (status, http_code, payload)."""
    params = {"make": make, "model": model, "modelYear": year}
    http_code, payload = get_json(session, API_URL, params)
    status = classify(http_code, payload)

    # NHTSA answers 400 both for a wrong name and for a real vehicle with no
    # recalls. It is ZERO only if the answer says Count 0 and NHTSA's model
    # list has the vehicle. The log keeps the 400.
    if (http_code == 400 and isinstance(payload, dict)
            and payload.get("Count") == 0 and payload.get("results") == []):
        time.sleep(config.NHTSA_SLEEP_SEC)
        if is_listed(session, make, model, year):
            status = ZERO
    return status, http_code, payload


def fetch_all(vehicles):
    """Request every vehicle, one at a time, with a pause between requests."""
    fetched = []
    with requests.Session() as session:
        for number, (make, model, year) in enumerate(vehicles, start=1):
            if number > 1:
                time.sleep(config.NHTSA_SLEEP_SEC)
            status, http_code, payload = fetch_vehicle(session, make, model, year)
            count = payload.get("Count") if status in (OK, ZERO) else ""
            fetched.append({
                "make": make, "model": model, "model_year": year,
                "status": status,
                "http_code": "" if http_code is None else http_code,
                "count": count, "payload": payload,
            })
            print(f"[{number}/{len(vehicles)}] {make} {model} {year}: {status} {count}",
                  flush=True)
    return fetched


def parse_date(text):
    """NHTSA dates are DD/MM/YYYY. Returns YYYY-MM-DD, or blank if missing."""
    if not text:
        return ""
    return datetime.strptime(text, "%d/%m/%Y").strftime("%Y-%m-%d")


def recall_rows(item):
    """Recall rows for one vehicle, one per campaign."""
    rows = {}
    for result in item["payload"].get("results"):
        campaign = result.get("NHTSACampaignNumber")
        if not campaign:
            raise ValueError(
                f"Recall without a campaign number: {item['make']} "
                f"{item['model']} {item['model_year']}"
            )
        if campaign in rows:
            continue
        rows[campaign] = {
            "make": item["make"], "model": item["model"],
            "model_year": item["model_year"],
            "campaign": campaign,
            "report_date": parse_date(result.get("ReportReceivedDate")),
            "component": result.get("Component"),
            "summary": result.get("Summary"),
            "remedy": result.get("Remedy"),
            "park_it": result.get("parkIt"),
            "park_outside": result.get("parkOutSide"),
        }
    return list(rows.values())


def summary_row(item, rows):
    """One summary row for one OK or ZERO vehicle."""
    return {
        "make": item["make"], "model": item["model"],
        "model_year": item["model_year"],
        "campaigns": len(rows),
        "park_it_campaigns": sum(row["park_it"] is True for row in rows),
        "latest_report_date": max((row["report_date"] for row in rows), default=""),
    }


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def raw_name(item):
    name = f"{item['make']}_{item['model']}_{item['model_year']}.json"
    return name.replace(" ", "-")


def save_snapshot(fetched, retrieved_at):
    """Write everything to a temporary folder, then swap it in."""
    temp_dir = config.DATA_DIR / "tmp_nhtsa"
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_raw = temp_dir / "raw"
    temp_raw.mkdir(parents=True)

    recalls, summaries = [], []
    for item in fetched:
        if item["status"] not in (OK, ZERO):
            continue
        write_json(temp_raw / raw_name(item), item["payload"])
        rows = recall_rows(item)
        recalls.extend(rows)
        summaries.append(summary_row(item, rows))

    counts = Counter(item["status"] for item in fetched)
    write_csv(temp_dir / "fetch_log.csv", LOG_FIELDS, fetched)
    write_csv(temp_dir / "recalls.csv", RECALL_FIELDS, recalls)
    write_csv(temp_dir / "recall_summary.csv", SUMMARY_FIELDS, summaries)
    write_json(temp_dir / "nhtsa_snapshot_meta.json", {
        "retrieved_at": retrieved_at,
        "requests": len(fetched),
        **{status: counts[status] for status in STATUSES},
    })

    # Everything is written, so it is now safe to replace the old snapshot.
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.RAW_NHTSA_DIR.mkdir(parents=True, exist_ok=True)
    old_raw = temp_dir / "old_raw"
    os.replace(config.RAW_NHTSA_DIR, old_raw)
    try:
        os.replace(temp_raw, config.RAW_NHTSA_DIR)
    except OSError:
        os.replace(old_raw, config.RAW_NHTSA_DIR)
        raise
    for name in ("fetch_log.csv", "recalls.csv", "recall_summary.csv",
                 "nhtsa_snapshot_meta.json"):
        os.replace(temp_dir / name, config.PROCESSED_DIR / name)
    shutil.rmtree(temp_dir)
    return len(recalls)


def print_problems(fetched):
    """List requests with no usable answer. They are never counted as zero recalls."""
    working = {(i["make"], i["model"]) for i in fetched if i["status"] in (OK, ZERO)}
    for item in fetched:
        if item["status"] in (OK, ZERO):
            continue
        note = ""
        if item["status"] == NAME_NOT_FOUND:
            if (item["make"], item["model"]) in working:
                note = " (name works for other years, but is not in NHTSA's list for this one)"
            else:
                note = " (check the model name)"
        print(f"  {item['make']} {item['model']} {item['model_year']}: "
              f"{item['status']}, HTTP {item['http_code'] or 'none'}{note}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Download NHTSA recall data.")
    parser.add_argument("--test", action="store_true",
                        help="run two requests and print the counts without saving")
    args = parser.parse_args(argv)

    # The retrieval date is the one place the system clock is allowed.
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fetched = fetch_all(TEST_VEHICLES if args.test else all_vehicles())

    counts = Counter(item["status"] for item in fetched)
    good = counts[OK] + counts[ZERO]
    print("\n" + ", ".join(f"{status}: {counts[status]}" for status in STATUSES))
    if good < len(fetched):
        print("No usable answer for:")
        print_problems(fetched)

    if args.test:
        print("Test only. Nothing was saved.")
        return 0 if good == len(fetched) else 1

    if good < MIN_GOOD_SHARE * len(fetched):
        print(f"Only {good} of {len(fetched)} requests worked. At least "
              f"{MIN_GOOD_SHARE:.0%} is needed. The old snapshot was not changed.")
        return 1

    saved = save_snapshot(fetched, retrieved_at)
    print(f"Snapshot saved: {good} vehicles, {saved} recall rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
