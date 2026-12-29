"""Checks on the files the public can see. Run build.py first."""

import json
import re

import pytest

from src import config, engine

ROOT = config.ROOT_DIR
SITE = config.SITE_DATA_DIR
PAGE_FILES = ["index.html", "assets/style.css", "assets/app.js"]
JSON_FILES = sorted(path.relative_to(ROOT).as_posix() for path in SITE.rglob("*.json"))

BANNER = "Synthetic portfolio data (seed 42). Recall data and cited benchmarks are real."
FOOTER = "Independent student project. Not affiliated with any company."

# Not published: git ignores these.
NOT_PUBLIC = {".git", ".venv", "venv", "private", "__pycache__", ".pytest_cache"}
# A source citation is the one place where a company name is allowed.
CITATIONS = {"docs/ASSUMPTIONS.md", "docs/SOURCES.md",
             "site_data/html/ASSUMPTIONS.html", "site_data/html/SOURCES.html"}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def no_constant(name):
    raise ValueError(f"{name} is not allowed in JSON")


def load(name):
    return json.loads(read(name), parse_constant=no_constant)


def exists_with_exact_case(name):
    """Windows ignores case in file names. GitHub Pages does not."""
    folder = ROOT
    for part in name.split("/"):
        if not folder.is_dir() or part not in {path.name for path in folder.iterdir()}:
            return False
        folder = folder / part
    return folder.is_file()


def public_files():
    for path in ROOT.rglob("*"):
        name = path.relative_to(ROOT)
        if path.is_file() and not NOT_PUBLIC.intersection(name.parts):
            yield name.as_posix(), path.read_bytes().decode("utf-8", errors="replace")


# ---------- saved data ----------

def test_there_are_json_files():
    assert {"site_data/accounts.json", "site_data/kpis.json", "site_data/meta.json"} <= set(JSON_FILES)


@pytest.mark.parametrize("name", JSON_FILES)
def test_json_loads_without_nan_or_infinity(name):
    load(name)


def test_every_document_path_exists_with_exact_case():
    paths = [path for account in load("site_data/accounts.json")
             for document in account["documents"].values() if document
             for path in document.values()]
    paths += [path for document in load("site_data/reference.json")["documents"].values() if document
              for path in document.values()]
    assert len(paths) > config.N_ACCOUNTS
    assert [path for path in paths if not exists_with_exact_case(path)] == []


def test_scores_equal_the_engine():
    shown = {a["account_id"]: (a["score"], a["tier"]) for a in load("site_data/accounts.json")}
    expected = {}
    for account in engine.load_portfolio().accounts:
        health = engine.health_score(account)
        expected[account.account_id] = (health["score"], health["tier"])
    assert len(shown) == config.N_ACCOUNTS
    assert shown == expected


# ---------- page files ----------

@pytest.mark.parametrize("name", PAGE_FILES)
def test_no_path_starts_with_a_slash(name):
    # A quote or url( followed by a slash and more text, such as "/site_data/x.json" or "//cdn.example"
    found = re.findall(r"""(?:["'`]|url\(\s*)/[^\s"'`)]+""", read(name))
    assert found == []


@pytest.mark.parametrize("name", PAGE_FILES)
def test_no_localhost_and_no_outside_address(name):
    text = read(name)
    assert "localhost" not in text.lower()
    # The SVG namespace is a fixed name, not a download.
    outside = set(re.findall(r"(?:https?:)?//[\w.-]+\.\w+[^\s\"'`)]*", text)) - {"http://www.w3.org/2000/svg"}
    assert outside == set()


def test_page_files_are_linked_with_exact_case():
    linked = re.findall(r'(?:src|href)="((?!#|data:)[^"]+)"', read("index.html"))
    assert set(linked) == {"assets/style.css", "assets/app.js"}
    assert all(exists_with_exact_case(name) for name in linked)


def test_banner_and_footer_are_on_the_page():
    html = read("index.html")
    main = html.index("<main")
    assert html.index(BANNER) < main < html.index(FOOTER)  # outside main, so every view keeps them


def test_nojekyll_exists():
    assert exists_with_exact_case(".nojekyll")


# ---------- private words ----------

def test_blocked_words_are_not_public():
    path = config.PRIVATE_DIR / "blocked_words.txt"
    if not path.is_file():
        pytest.skip("private/blocked_words.txt is missing")
    lines = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()]
    words = [line for line in lines if line and not line.startswith("#")]
    assert words, "private/blocked_words.txt is empty"
    # Whole words only, in any case. File names count too.
    pattern = re.compile("|".join(rf"(?<!\w){re.escape(word)}(?!\w)" for word in words), re.IGNORECASE)
    # The word itself stays out of the message, because test output may be shared.
    found = [name for name, text in public_files()
             if name not in CITATIONS and (pattern.search(text) or pattern.search(name))]
    assert found == []


def test_my_email_is_not_public():
    path = config.PRIVATE_DIR / "contact.txt"
    if not path.is_file():
        pytest.skip("private/contact.txt is missing")
    emails = re.findall(r"[^\s@<>]+@[^\s@<>]+", path.read_text(encoding="utf-8-sig"))
    assert emails, "private/contact.txt has no email address"
    found = [name for name, text in public_files() if any(e.lower() in text.lower() for e in emails)]
    assert found == []
