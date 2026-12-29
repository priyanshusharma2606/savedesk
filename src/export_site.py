"""Turn saved data, engine results and documents into the files the website reads.

Run from the project folder:
    python -m src.export_site

Everything is built in memory first. If an input is missing or out of date,
the script stops and the old site_data/ folder stays as it was.
"""

import json
import math
import posixpath
import re
import shutil
from datetime import date

import markdown
import numpy as np
import pandas as pd

from src import agents, config, engine

RECALL_COMMAND = "python -m src.fetch_nhtsa"
PORTFOLIO_COMMAND = "python -m src.generate_portfolio"
AGENTS_COMMAND = "python -m src.agents"

RECALL_FILES = ("recalls.csv", "recall_summary.csv", "nhtsa_snapshot_meta.json")
SYNTHETIC_FILES = ("accounts.csv", "rooftops.csv", "weekly_metrics.csv", "tickets.csv",
                   "initiatives.csv", "mrr_movements.csv")
OUTPUT_FILES = ("agent_runs.csv", "monday_brief.md", "investor_update.md")
DOC_FILES = ("ASSUMPTIONS.md", "SOURCES.md")

# Document types in accounts.json, and the agent that writes each one.
ACCOUNT_DOCUMENTS = {"review": "Account Review", "save_plan": "Save Plan",
                     "expansion_case": "Expansion Case"}
VEHICLE_FIELDS = ["make", "model", "model_year"]


class ExportError(Exception):
    """An input is missing or out of date. Nothing was written."""


# ---------- inputs ----------

def require(folder, names, how):
    """Stop unless every file exists and has content."""
    for name in names:
        path = folder / name
        if not path.is_file() or path.stat().st_size == 0:
            raise ExportError(f"Missing or empty: {relative(path)}. {how}")


def require_recalls():
    require(config.PROCESSED_DIR, RECALL_FILES, f"Create it with: {RECALL_COMMAND}")


def require_all():
    require_recalls()
    require(config.SYNTHETIC_DIR, SYNTHETIC_FILES, f"Create it with: {PORTFOLIO_COMMAND}")
    require(config.OUTPUTS_DIR, OUTPUT_FILES, f"Create it with: {AGENTS_COMMAND}")
    require(config.DOCS_DIR, DOC_FILES, "This file is written by hand, so restore your copy.")


def relative(path):
    """Path from the project folder, with forward slashes."""
    return path.relative_to(config.ROOT_DIR).as_posix()


def records(path):
    """CSV rows as dictionaries. Whole numbers stay whole when some are missing."""
    return pd.read_csv(path).convert_dtypes().to_dict("records")


def clean(value):
    """Plain JSON values only: no NaN, no numpy types, dates as YYYY-MM-DD."""
    if isinstance(value, dict):
        return {str(key): clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item) for item in value]
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, date):  # also covers datetime
        return value.strftime("%Y-%m-%d")
    return value


# ---------- documents ----------

def html_path(source):
    """outputs/reviews/ACC-001.md becomes site_data/html/reviews/ACC-001.html"""
    base = config.OUTPUTS_DIR if source.is_relative_to(config.OUTPUTS_DIR) else config.DOCS_DIR
    return config.SITE_DATA_DIR / "html" / source.relative_to(base).with_suffix(".html")


def document_paths(source):
    """Where the website finds a document: the page to view and the file to download."""
    return {"html": relative(html_path(source)), "markdown": relative(source)}


def has_playbook():
    path = config.DOCS_DIR / "playbook.md"
    return path.is_file() and bool(path.read_text(encoding="utf-8").strip())


def to_html(source):
    """An HTML fragment. Relative links are rewritten to work from index.html."""
    html = markdown.markdown(source.read_text(encoding="utf-8"), extensions=["tables"])
    folder = posixpath.dirname(relative(source))

    def from_root(match):
        return f'href="{posixpath.normpath(posixpath.join(folder, match.group(1)))}"'

    return re.sub(r'href="(?![a-z][a-z0-9+.-]*:|[#/])([^"]+)"', from_root, html) + "\n"


def read_runs(portfolio):
    """The run log, checked against the documents and today's engine results."""
    rerun = f"Update it with: {AGENTS_COMMAND}"
    runs = records(config.OUTPUTS_DIR / "agent_runs.csv")
    for run in runs:
        require(config.ROOT_DIR, [run["output_file"]], rerun)
        run["html_file"] = relative(html_path(config.ROOT_DIR / run["output_file"]))

    expected = {
        "Account Review": {a.account_id for a in portfolio.accounts},
        "Save Plan": {a.account_id for a in portfolio.accounts if engine.needs_save_plan(a)},
        "Expansion Case": {a.account_id for a in portfolio.accounts
                           if engine.next_best_agent(a)["timing"] == engine.READY_NOW},
    }
    for agent, wanted in expected.items():
        if {r["account_id"] for r in runs if r["agent"] == agent} != wanted:
            raise ExportError(f"The {agent} documents do not match the engine results. {rerun}")
    if {r["as_of_date"] for r in runs} != {config.AS_OF_DATE}:
        raise ExportError(f"The documents have a different date from {config.AS_OF_DATE}. {rerun}")
    return runs


def documents_html(runs):
    """HTML for every document in the run log and in docs/. Returns (files, notes)."""
    sources = [config.ROOT_DIR / run["output_file"] for run in runs]
    sources += [config.DOCS_DIR / name for name in DOC_FILES]
    notes = []
    if has_playbook():
        sources.append(config.DOCS_DIR / "playbook.md")
    else:
        notes.append("Skipped docs/playbook.md: it is still empty.")
    return {html_path(source): to_html(source) for source in sources}, notes


# ---------- JSON files ----------

def meta(portfolio):
    snapshot = json.loads((config.PROCESSED_DIR / "nhtsa_snapshot_meta.json").read_text(encoding="utf-8"))
    return {
        "as_of_date": config.AS_OF_DATE,
        "recall_retrieval_date": snapshot["retrieved_at"][:10],
        "seed": config.SEED,
        "account_count": len(portfolio.accounts),
        "rooftop_count": sum(a.rooftop_count for a in portfolio.accounts),
    }


def kpis(portfolio):
    return {**engine.portfolio_kpis(portfolio),
            "hours_covered_tasks": engine.hours_covered(portfolio)["tasks"]}


def priority(portfolio):
    """The accounts to act on first, in the same order as the Monday brief."""
    rows = []
    for item in engine.priority_accounts(portfolio):
        account = item["account"]
        health = engine.health_score(account)
        rows.append({"account_id": account.account_id, "group_name": account.group_name,
                     "why": item["why"], "score": health["score"], "tier": health["tier"],
                     "mrr_usd": account.mrr_usd, "biggest_problem": agents.biggest_problem(health),
                     "csm_owner": account.csm_owner})
    return rows


def assumption_rows():
    """The table in docs/ASSUMPTIONS.md, keyed by row id."""
    names = ("parameter", "value", "type", "source", "note")
    rows = {}
    for line in (config.DOCS_DIR / "ASSUMPTIONS.md").read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if re.fullmatch(r"A\d+", cells[0]):
            # Links become plain text: [engine.py](../src/engine.py) becomes engine.py
            cells = [re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", cell) for cell in cells]
            rows[cells[0]] = dict(zip(names, cells[1:] + [""] * len(names)))
    return rows


def handoff_assumptions():
    """The rows behind the six handoff rules, and the benchmark each one names.

    The other rows stay out, because they name outside companies. Those names belong
    only on the Assumptions and Sources view.
    """
    rows = assumption_rows()
    wanted = [rule["assumption"] for rule in engine.HANDOFF_RULES]
    wanted += [row_id for rule_id in wanted for row_id in re.findall(r"A\d+", rows[rule_id]["note"])]
    return {row_id: rows[row_id] for row_id in wanted}


def reference():
    """The rules, prices and document paths the website shows but never works out."""
    ladder, yearly = [], 0
    for product, price in config.AGENT_PRICES.items():
        yearly += 12 * price
        ladder.append({"agent": engine.agent_name(product), "monthly_price": price,
                       "yearly_per_rooftop": yearly})
    documents = {"monday_brief": config.OUTPUTS_DIR / "monday_brief.md",
                 "investor_update": config.OUTPUTS_DIR / "investor_update.md",
                 "assumptions": config.DOCS_DIR / "ASSUMPTIONS.md",
                 "sources": config.DOCS_DIR / "SOURCES.md",
                 "playbook": config.DOCS_DIR / "playbook.md" if has_playbook() else None}
    return {
        "healthy_from": engine.HEALTHY_FROM, "watch_from": engine.WATCH_FROM,
        "recent_weeks": engine.RECENT_WEEKS, "handoff_weeks": engine.HANDOFF_WEEKS,
        "min_sample": engine.MIN_SAMPLE,
        "ladder": ladder,
        "handoff_rules": [{key: rule[key] for key in ("code", "handoff", "broken_when", "limit", "assumption")}
                          for rule in engine.HANDOFF_RULES],
        "recall": {"base_share": engine.RECALL_BASE_SHARE, "repaired_share": engine.RECALL_REPAIRED,
                   "labour_hours": engine.RECALL_LABOUR_HOURS, "labour_rate": engine.LABOUR_RATE,
                   "addon_share": engine.RECALL_ADDON_SHARE, "repair_spend": engine.REPAIR_SPEND},
        "assumptions": handoff_assumptions(),
        "documents": {name: document_paths(path) if path else None for name, path in documents.items()},
    }


def initiatives(portfolio):
    return [{**row, **engine.initiative_truth(row)} for row in portfolio.initiatives.to_dict("records")]


def investor(portfolio):
    months = sorted(portfolio.mrr_movements["month"])
    return {"latest_month": months[-1],
            "months": [engine.investor_metrics(portfolio, month) for month in months]}


def account_rows(portfolio, runs):
    fields = {row["account_id"]: row for row in records(config.SYNTHETIC_DIR / "accounts.csv")}
    paths = {(run["agent"], run["account_id"]): {"html": run["html_file"], "markdown": run["output_file"]}
             for run in runs}
    rows = []
    for account in portfolio.accounts:
        health = engine.health_score(account)
        offer = engine.next_best_agent(account)
        ladder = engine.ladder_position(account)
        usage = account.weekly.groupby("week_start")["agent_actions"].sum().sort_index()
        rows.append({
            **fields[account.account_id],
            "products": account.products,
            "score": health["score"],
            "tier": health["tier"],
            "is_vip": engine.is_vip(account),
            "rules": [{**rule, "value_text": agents.rule_value(rule)} for rule in health["rules"]],
            "handoffs": engine.handoff_breaks(account),
            "next_agent": offer["agent"],
            "next_agent_reason": offer["reason"],
            "metric_to_watch": offer["metric_to_watch"],
            "process_fixes": offer["process_fixes"],
            "uplift_mrr": offer["uplift_mrr"],
            "new_total_mrr": offer["new_total_mrr"],
            "timing": offer["timing"],
            "yearly_per_rooftop_now": ladder["yearly_per_rooftop_now"],
            "yearly_per_rooftop_next": ladder["yearly_per_rooftop_after"],
            "weekly_usage": [{"week_start": week, "agent_actions": total} for week, total in usage.items()],
            "documents": {kind: paths.get((agent, account.account_id))
                          for kind, agent in ACCOUNT_DOCUMENTS.items()},
        })
    return rows


def recall_campaigns():
    """One entry per campaign, newest first, with the vehicles it covers."""
    campaigns = {}
    for row in records(config.PROCESSED_DIR / "recalls.csv"):
        vehicle = {field: row.pop(field) for field in VEHICLE_FIELDS}
        entry = campaigns.setdefault(row["campaign"], {**row, "vehicles": []})
        entry["vehicles"].append(vehicle)
    rows = sorted(campaigns.values(), key=lambda c: c["campaign"])
    return sorted(rows, key=lambda c: c["report_date"], reverse=True)


def recall_value(portfolio):
    accounts = [{"account_id": a.account_id, "group_name": a.group_name,
                 **engine.recall_opportunity(a, portfolio.recall_summary)} for a in portfolio.accounts]
    label, note = accounts[0]["label"], accounts[0]["note"]
    for row in accounts:
        del row["label"], row["note"]
    totals = {key: sum(row[key] for row in accounts)
              for key in ("open_vehicles", "labour_value", "addon_value", "total_value")}
    return {"label": label, "note": note, **totals, "accounts": accounts}


def public_groups():
    path = config.PROCESSED_DIR / "public_groups.csv"
    return records(path) if path.is_file() else []


# ---------- run ----------

def build_files():
    """Every file as text, keyed by path. Writes nothing. Returns (files, notes)."""
    require_all()
    portfolio = engine.load_portfolio()
    runs = read_runs(portfolio)
    data = {
        "meta": meta(portfolio),
        "reference": reference(),
        "kpis": kpis(portfolio),
        "priority": priority(portfolio),
        "initiatives": initiatives(portfolio),
        "investor": investor(portfolio),
        "accounts": account_rows(portfolio, runs),
        "recalls": recall_campaigns(),
        "recall_summary": records(config.PROCESSED_DIR / "recall_summary.csv"),
        "recall_value": recall_value(portfolio),
        "agent_runs": runs,
        "public_groups": public_groups(),
    }
    files = {config.SITE_DATA_DIR / f"{name}.json":
             json.dumps(clean(content), indent=1, ensure_ascii=False, allow_nan=False) + "\n"
             for name, content in data.items()}
    html, notes = documents_html(runs)
    return {**files, **html}, notes


def clear_site_data():
    """Empty site_data/. Every file in it is made by this script."""
    if config.SITE_DATA_DIR.exists():
        for path in config.SITE_DATA_DIR.iterdir():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()


def export():
    """Write site_data/. Returns (number of JSON files, number of HTML files, notes)."""
    files, notes = build_files()
    clear_site_data()
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    json_count = sum(path.suffix == ".json" for path in files)
    return json_count, len(files) - json_count, notes


def main():
    try:
        json_count, html_count, notes = export()
    except ExportError as error:
        print(f"STOPPED. {error}")
        print("site_data/ was not changed.")
        return 1
    for note in notes:
        print(note)
    print(f"Saved {json_count} JSON files and {html_count} HTML files in {config.SITE_DATA_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
