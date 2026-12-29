"""Rebuild everything the website needs, in order.

Run from the project folder:
    python build.py
    python build.py --refresh-recalls    download NHTSA recalls first
    python build.py --refresh-groups     download SEC filings first
"""

import argparse
import contextlib
import io

from src import agents, export_site, fetch_nhtsa, fetch_sec, generate_portfolio


class StepFailed(Exception):
    """A step said it did not work."""


def check(exit_code):
    if exit_code:
        raise StepFailed("the step reported a problem")


def refresh_recalls():
    check(fetch_nhtsa.main([]))
    return "recall data downloaded"


def refresh_groups():
    # Without a contact email fetch_sec skips the download and still reports success.
    if fetch_sec.read_contact() is None:
        raise StepFailed(fetch_sec.CONTACT_HELP)
    check(fetch_sec.main())
    return "public group data downloaded"


def make_portfolio():
    check(generate_portfolio.main())
    return "synthetic data written"


def run_agents():
    export_site.require_recalls()  # the engine needs them, so name the command early
    log = agents.run_all()
    documents = len(log.read_text(encoding="utf-8").splitlines()) - 1
    return f"{documents} documents written"


def export():
    json_count, html_count, notes = export_site.export()
    return " ".join([f"{json_count} JSON and {html_count} HTML files written.", *notes])


def run_step(name, step):
    """Run one step on one line. Its own messages are shown only if it fails."""
    print(f"{name}: ", end="", flush=True)
    messages = io.StringIO()
    try:
        with contextlib.redirect_stdout(messages):
            result = step()
    except Exception as error:
        print(f"FAILED. {type(error).__name__}: {error}")
        if messages.getvalue():
            print(messages.getvalue().rstrip())
        return False
    print(result)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Rebuild the data, documents and site files.")
    parser.add_argument("--refresh-recalls", action="store_true",
                        help="download NHTSA recalls first (takes a few minutes)")
    parser.add_argument("--refresh-groups", action="store_true",
                        help="download SEC filings first")
    args = parser.parse_args(argv)

    steps = [("generate_portfolio", make_portfolio), ("agents", run_agents), ("export_site", export)]
    if args.refresh_groups:
        steps.insert(0, ("fetch_sec", refresh_groups))
    if args.refresh_recalls:
        steps.insert(0, ("fetch_nhtsa", refresh_recalls))

    for name, step in steps:
        if not run_step(name, step):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
