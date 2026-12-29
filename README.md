# SaveDesk

SaveDesk helps the founder of a dealer-AI software company decide which customers need attention this week. It scores each dealer group, finds broken handoffs between departments, and prepares a 48-hour save plan for the accounts that need one.

It is a free static website. The "agents" are written rules in Python, not live AI models, so you can trace every score.

**The account data is synthetic (seed 42). The recall data and the cited benchmarks are real.** This is an independent student project. It is not affiliated with any company.

## What it shows

- **Monday:** the main numbers, the 5 accounts to act on first, and any project reported Green that its own dates do not support
- **Accounts:** a health score for each of 60 dealer groups, with the points lost per rule
- **Handoffs:** six checks between sales, service, F&I, parts, recalls and phones
- **Expansion:** the next product to discuss, and which accounts to fix first
- **Recalls:** 404 real NHTSA campaigns across 144 vehicle and model-year pairs
- **Agent runs:** what each agent wrote, and the estimated manual hours it stands in for
- **Assumptions and sources:** where every threshold and price comes from, plus a playbook

## How it works

1. Python runs on a laptop. It loads the data, applies the rules and writes documents.
2. It saves the results as JSON and HTML files in `site_data/`.
3. The website reads those files. It never works out a score itself.

All scoring lives in `src/engine.py`. There is no database, no paid service and no JavaScript framework.

## Run it

You need Python 3.11 or newer.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python build.py
pytest -q
```

On a Mac or Linux, use `source .venv/bin/activate` for the second line.

To preview the site, name the project folder `savedesk`, go to the folder above it and run:

```
python -m http.server 8000 --bind 127.0.0.1
```

Then open <http://localhost:8000/savedesk/>. Keep `--bind 127.0.0.1`, so other people on your network cannot browse that folder.

The downloads are already saved. `python build.py --refresh-recalls` and `python build.py --refresh-groups` fetch them again.

## What it does not prove

- Most of the problems were planted in the synthetic data. Finding them shows that the rules work as written, not that they would work on real dealers.
- Many thresholds are my own choice. Each one is labelled in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).
- The health score has not been tested against real customer losses.
- Hours covered, expansion revenue and recall value are estimates, not results.

## Where to look

| Path | What it holds |
|---|---|
| `src/engine.py` | Every scoring rule |
| `src/agents.py` | The rule-based agents that write documents |
| `src/export_site.py` | Turns results into website files |
| `data/` | Real recall and company data, and the synthetic portfolio |
| `outputs/` | Reviews, save plans, expansion cases and briefs |
| `docs/` | [Playbook](docs/playbook.md), [assumptions](docs/ASSUMPTIONS.md) and [sources](docs/SOURCES.md) |
| `tests/` | Checks on the rules, the data and the public files |

Code licence: [MIT](LICENSE).
