"""Sanity tests for the tokenizer and the integrity of the processed datasets.

Run:  python -m pytest -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd
import pytest

from flakyvocab import load, tokenize
from flakyvocab.models import cross_project_vocabulary
from flakyvocab.tokenize import split_identifier


def test_split_identifier():
    assert split_identifier("waitForJobToFinish") == ["wait", "for", "job", "to", "finish"]
    assert split_identifier("HTTPServer") == ["http", "server"]
    assert split_identifier("MAX_RETRY_COUNT") == ["max", "retry", "count"]
    assert split_identifier("x") == []          # one-character pieces dropped
    assert split_identifier("test123") == ["test"]  # numbers dropped


def test_tokenize_keeps_keywords_and_comments():
    toks = tokenize("synchronized void f() { Thread.sleep(10); } // async")
    assert {"synchronized", "void", "thread", "sleep", "async"} <= set(toks)


def test_pinto_balanced_matches_paper():
    df = load("pinto_balanced")
    assert len(df) == 2804 and df.label.sum() == 1402        # 1,402 flaky + 1,402 non-flaky
    # Known defect of the published dataset: 9 tests occur in BOTH classes (same name, the code of
    # two revisions). Kept as published for a faithful replication; documented in data/README.md.
    both = df.groupby("test_id").label.nunique()
    assert (both > 1).sum() == 9 and len(df) - df.test_id.nunique() == 9
    assert (df.project != "unknown").all()
    assert df.code.str.len().min() > 0


def test_project_matched_has_no_cross_class_projects_missing():
    pm = load("pinto_project_matched")
    flaky = set(pm[pm.label == 1].test_id)
    assert not flaky & set(pm[pm.label == 0].test_id)        # no test in both classes
    assert pm.label.sum() == 1402


def test_no_label_conflicts_inside_datasets():
    for name in ["pinto_project_matched", "idoft", "flakycat"]:
        df = load(name)
        assert df.test_id.is_unique, name


def test_flakycat_categories():
    fc = load("flakycat")
    assert len(fc) == 451
    assert fc.category_7.value_counts().to_dict() == {
        "Async wait": 125, "Test order dependency": 103, "Unordered collections": 51, "Other": 51,
        "Concurrency": 48, "Time": 42, "Network": 31}


def test_idoft_flaky_rows_have_group():
    df = load("idoft")
    flaky = df[df.label == 1]
    assert (flaky.root_cause_group != "").mean() > 0.98
    assert (df[df.label == 0].root_cause_group == "").all()


def test_cross_project_vocabulary():
    docs = pd.Series(["alpha sleep", "beta sleep", "gamma sleep thread", "thread delta"])
    projs = pd.Series(["p1", "p2", "p3", "p3"])
    assert cross_project_vocabulary(docs, projs, 3) == ["sleep"]
