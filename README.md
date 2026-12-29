# SaveDesk

SaveDesk shows the founder of a dealer-AI software company which dealer groups need attention this week, why, and what to do in the next 48 hours.

**Live site:** [priyanshusharma2606.github.io/savedesk](https://priyanshusharma2606.github.io/savedesk/)

Independent student project. Not affiliated with any company.

## Screenshots

**Monday dashboard:** the main numbers and the accounts to act on first

![Monday dashboard with five headline numbers and a ranked list of accounts](assets/screenshots/monday.png)

**Account page:** the health score, the points lost and the documents

![Account page with a health score and the points lost per rule](assets/screenshots/account.png)

**Handoffs:** where work gets lost between departments

![Grid of accounts by handoff, showing OK or Break](assets/screenshots/handoffs.png)

## What is real and what is synthetic

| Part | Real or synthetic | Where it comes from |
|---|---|---|
| 60 dealer groups, their stores, usage, tickets and revenue | Synthetic | Made by `src/generate_portfolio.py` with seed 42 |
| Internal projects and their status | Synthetic | Same script. Some statuses are wrong on purpose |
| Problems in the accounts | Synthetic | Most were planted, to test whether the rules find them |
| 404 recall campaigns | Real | NHTSA, for 144 vehicle and model-year pairs |
| Public dealer group revenue | Real | SEC company filings |
| Cited benchmarks | Real, some secondhand | [docs/SOURCES.md](docs/SOURCES.md) |
| Prices and most thresholds | My own assumptions | [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) |
| Hours covered, expansion revenue and recall value | Estimates | Calculated from the assumptions |

## How it works

1. Written rules run in Python on my laptop. They score each account, find broken handoffs and write the documents.
2. The results are saved as files in `site_data/`.
3. The website shows those saved results. It never works out a score itself, and nothing runs on a server.

The "agents" are rule-based Python functions, not live AI models. All scoring is in `src/engine.py`.

## Run it yourself

You need Python 3.11 or newer. Open a terminal in the project folder.

Set up once, on Windows:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On a Mac or Linux, use `python3` in the first line and `source .venv/bin/activate` for the second.

Rebuild everything:

```
python build.py
```

Run the tests:

```
pytest -q
```

Preview the site. The project folder must be named `savedesk`. Go to the folder above it first:

```
cd ..
python -m http.server 8000 --bind 127.0.0.1
```

Then open <http://localhost:8000/savedesk/>. Keep `--bind 127.0.0.1`, so other people on your network cannot browse that folder. Press Ctrl+C to stop.

## Refresh the recall data

```
python build.py --refresh-recalls
```

This downloads the latest recalls from NHTSA, then rebuilds the site. It makes at least 144 requests with a pause between them, so it takes a few minutes. If too many requests fail, the old data stays in place.

## Limitations

- No real account has used it. No real dealer or customer data is in it.
- The rules find problems that I planted. That shows the code works as written, not that the rules would work on real dealers.
- Many thresholds are my own choice. They need resetting with real accounts.
- The health score has not been tested against real customer losses.
- Some benchmarks are quoted secondhand. They are marked in the assumptions table.
- Recall data is a snapshot. The site shows the date it was downloaded.
- The site does not update itself. Someone must run the build and publish again.

## Licence

[MIT](LICENSE)
