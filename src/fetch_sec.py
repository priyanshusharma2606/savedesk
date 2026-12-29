"""Download annual revenue for public dealer groups from SEC EDGAR (optional context).

Run from the project folder:
    python -m src.fetch_sec
"""

import csv
import os
import time
from datetime import date

import requests

from src import config

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
TIMEOUT_SEC = 20
SLEEP_SEC = 0.2
MIN_YEAR_DAYS = 350
MAX_YEAR_DAYS = 380

TICKERS = ["AN", "LAD", "GPI", "PAG", "SAH", "ABG"]

# Row A11 in docs/ASSUMPTIONS.md. Groups that are not in A11 stay blank.
STORE_COUNTS = {"LAD": 447, "PAG": 357, "GPI": 254, "ABG": 172}

# If both tags report the same latest period, the first one is used.
REVENUE_TAGS = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"]

FIELDS = ["ticker", "company", "period_end", "revenue_usd", "tag_used",
          "store_count", "error"]

CONTACT_FILE = config.PRIVATE_DIR / "contact.txt"
CONTACT_HELP = f"""No usable contact email found, so nothing was downloaded.
The SEC asks automated tools to give a contact email.
Create {CONTACT_FILE} with your email on one line. In PowerShell:
    Set-Content private\\contact.txt "you@example.com" -Encoding ascii
The private folder is never committed. Then run this script again."""


def read_contact():
    """Return the contact email, or None if the file is missing or unusable."""
    try:
        email = CONTACT_FILE.read_text(encoding="utf-8-sig").strip()
    except (FileNotFoundError, UnicodeDecodeError):
        return None
    if "@" not in email or not email.isascii() or len(email.split()) != 1:
        return None
    return email


def get_json(session, url):
    response = session.get(url, timeout=TIMEOUT_SEC)
    response.raise_for_status()
    return response.json()


def find_ciks(tickers_json):
    """Map each ticker to its 10-digit CIK number."""
    return {
        row.get("ticker"): str(row.get("cik_str")).zfill(10)
        for row in tickers_json.values()
        if row.get("ticker") in TICKERS
    }


def latest_annual_revenue(facts):
    """Latest full-year 10-K revenue across both tags, or None."""
    us_gaap = facts.get("facts", {}).get("us-gaap", {})
    found = []
    for tag in REVENUE_TAGS:
        for value in us_gaap.get(tag, {}).get("units", {}).get("USD", []):
            start, end = value.get("start"), value.get("end")
            if value.get("form") != "10-K" or not start or not end:
                continue
            days = (date.fromisoformat(end) - date.fromisoformat(start)).days
            if not MIN_YEAR_DAYS <= days <= MAX_YEAR_DAYS:
                continue
            # Latest period first, then tag order, then the newest filing.
            rank = (end, -REVENUE_TAGS.index(tag), value.get("filed", ""))
            found.append((rank, value.get("val"), tag))
    if not found:
        return None
    rank, revenue, tag = max(found, key=lambda item: item[0])
    return {"period_end": rank[0], "revenue_usd": revenue, "tag_used": tag}


def fetch_group(session, ticker, cik):
    """One output row. Problems go in the error column, never as made-up values."""
    row = dict.fromkeys(FIELDS, "")
    row["ticker"] = ticker
    row["store_count"] = STORE_COUNTS.get(ticker, "")
    if cik is None:
        row["error"] = "CIK not found"
        return row
    time.sleep(SLEEP_SEC)
    try:
        facts = get_json(session, FACTS_URL.format(cik=cik))
    except (requests.RequestException, ValueError) as error:
        row["error"] = f"Download failed: {error}"
        return row
    row["company"] = facts.get("entityName", "")
    revenue = latest_annual_revenue(facts)
    if revenue is None:
        row["error"] = "No full-year 10-K revenue found"
    else:
        row.update(revenue)
    return row


def main():
    email = read_contact()
    if email is None:
        print(CONTACT_HELP)
        return 0

    with requests.Session() as session:
        session.headers["User-Agent"] = f"SaveDesk student project {email}"
        try:
            ciks = find_ciks(get_json(session, TICKERS_URL))
        except (requests.RequestException, ValueError) as error:
            print(f"Could not download the ticker list: {error}")
            print("The old file was not changed.")
            return 1
        rows = [fetch_group(session, ticker, ciks.get(ticker)) for ticker in TICKERS]

    for row in rows:
        print(f"{row['ticker']}: {row['error'] or row['period_end']} "
              f"{row['revenue_usd']} {row['tag_used']}")
    if all(row["error"] for row in rows):
        print("Every company failed. The old file was not changed.")
        return 1

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    path = config.PROCESSED_DIR / "public_groups.csv"
    temp_path = path.with_suffix(".tmp")
    with open(temp_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp_path, path)
    print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
