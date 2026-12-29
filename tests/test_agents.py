"""Tests for src/agents.py. They write to a temporary folder, never to outputs/."""

import ast
import csv
import re

import pytest

from src import agents, config, engine


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    """Run everything twice. Returns (folder, first files, second files)."""
    outputs = tmp_path_factory.mktemp("site") / "outputs"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(config, "OUTPUTS_DIR", outputs)
        for name, folder in (("REVIEWS_DIR", "reviews"), ("SAVE_PLANS_DIR", "save_plans"),
                             ("EXPANSION_DIR", "expansion")):
            patch.setattr(config, name, outputs / folder)
        (outputs / "save_plans").mkdir(parents=True)
        (outputs / "gm_deck_outline.md").write_text("mine")
        (outputs / "save_plans" / "my_notes.md").write_text("mine")
        (outputs / "save_plans" / "ACC-999.md").write_text("left over from an old run")

        def snapshot():
            agents.run_all()
            return {p.relative_to(outputs).as_posix(): p.read_bytes()
                    for p in sorted(outputs.rglob("*")) if p.is_file()}
        yield outputs, snapshot(), snapshot()


@pytest.fixture(scope="module")
def accounts():
    return engine.load_portfolio().accounts


def ids(files, folder):
    return {name.split("/")[1][:-3] for name in files if re.fullmatch(folder + r"/ACC-\d{3}\.md", name)}


def documents(files):
    return {n: b.decode("utf-8") for n, b in files.items()
            if n.endswith(".md") and b != b"mine"}


def test_two_runs_are_identical(runs):
    assert runs[1] == runs[2]


def test_other_files_are_left_alone(runs):
    assert runs[2]["gm_deck_outline.md"] == b"mine"
    assert runs[2]["save_plans/my_notes.md"] == b"mine"
    assert "save_plans/ACC-999.md" not in runs[2]


def test_every_account_has_a_short_review(runs, accounts):
    assert ids(runs[1], "reviews") == {a.account_id for a in accounts}
    for name, text in documents(runs[1]).items():
        if name.startswith("reviews/"):
            assert len(text.split()) <= 350, name


def test_save_plans_only_for_flagged_accounts(runs, accounts):
    assert ids(runs[1], "save_plans") == {a.account_id for a in accounts if engine.needs_save_plan(a)}


def test_expansion_cases_only_for_ready_accounts(runs, accounts):
    ready = {a.account_id for a in accounts
             if engine.next_best_agent(a)["timing"] == engine.READY_NOW}
    assert ready and ids(runs[1], "expansion") == ready


def test_every_document_has_the_footer(runs):
    for name, text in documents(runs[1]).items():
        assert text.endswith("\n\n" + agents.FOOTER + "\n"), name
        assert not re.search(r"\b(None|nan|inf)\b(?!\.)", text), name


def test_run_log_matches_the_files(runs):
    rows = list(csv.DictReader(runs[1]["agent_runs.csv"].decode("utf-8").splitlines()))
    assert [r["run_id"] for r in rows] == [f"RUN-{n:04d}" for n in range(1, len(rows) + 1)]
    assert {r["output_file"] for r in rows} == {"outputs/" + n for n in documents(runs[1])}
    assert {r["as_of_date"] for r in rows} == {config.AS_OF_DATE}


def test_investor_update_says_what_it_leaves_out(runs):
    text = documents(runs[1])["investor_update.md"]
    assert "All numbers here are synthetic" in text
    assert "New-customer sales are outside this model" in text


def test_no_figures_typed_into_the_text():
    """Text in agents.py may name an assumption row, but must not contain a figure."""
    tree = ast.parse((config.SRC_DIR / "agents.py").read_text(encoding="utf-8"))
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef)) and ast.get_docstring(node):
            skip.add(id(node.body[0].value))
        if isinstance(node, ast.FormattedValue) and node.format_spec:
            skip.update(id(part) for part in ast.walk(node.format_spec))
        if isinstance(node, ast.FunctionDef) and node.name in ("run_all", "clear_old_files", "share"):
            skip.update(id(part) for part in ast.walk(node))
    text = [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip and n.value != "utf-8"]
    typed = [t for t in text if re.search(r"\d", re.sub(r"\b[AH]\d+\b", "", t))]
    assert typed == []
