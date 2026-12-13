"""E3 - Rare-failure check: are tests labelled non-flaky after 100 reruns really stable?

Pinto et al. label a test non-flaky when it passed all 100 reruns. FlakeFlagger (Alshammari et al.,
ICSE 2021) re-ran the test suites of largely the same projects 10,000 times. We match tests by fully
qualified name and count how many of Pinto's "non-flaky" tests FlakeFlagger observed failing
intermittently. We do not rerun anything ourselves; the extra reruns come from FlakeFlagger.

Then: does the vocabulary model (trained without these tests) flag the re-labelled tests?
Caveat: the two studies ran tests at different project revisions, so a disagreement can also come
from code changes between revisions; we report it as evidence, not proof, of under-labelling.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd

from flakyvocab import load
from flakyvocab.data import RESULTS
from flakyvocab.evaluate import save_json
from flakyvocab.models import make_model


def norm(t: str) -> str:
    return re.sub(r"\[.*\]$", "", t)


def main():
    pool = load("pinto_nonflaky_pool")
    bal = load("pinto_balanced")
    ff = load("flakeflagger")
    pinto = pd.concat([
        bal[bal.label == 1][["test_id", "project", "label", "code"]],
        pool[["test_id", "project", "label", "code"]],
    ]).assign(key=lambda d: d.test_id.map(norm)).drop_duplicates("key")
    ffk = ff.assign(key=ff.test_id.map(norm)).drop_duplicates("key")[["key", "label"]].rename(columns={"label": "ff_label"})
    m = pinto.merge(ffk, on="key", how="inner")

    table = pd.crosstab(m.label.map({0: "Pinto: non-flaky (100 runs)", 1: "Pinto: flaky"}),
                        m.ff_label.map({0: "FlakeFlagger: non-flaky", 1: "FlakeFlagger: flaky (10,000 runs)"}))
    print(table)
    relabelled = m[(m.label == 0) & (m.ff_label == 1)]
    confirmed_stable = m[(m.label == 0) & (m.ff_label == 0)]
    by_proj = (m[m.label == 0].groupby("project")
               .agg(matched_nonflaky=("ff_label", "size"), flaky_in_flakeflagger=("ff_label", "sum"))
               .query("matched_nonflaky > 0").sort_values("flaky_in_flakeflagger", ascending=False))
    print(by_proj.head(15))

    # Model trained on Pinto's balanced dataset, minus every matched test (no train/test overlap)
    train = bal[~bal.test_id.map(norm).isin(set(m.key))]
    preds = {}
    for name in ["logistic_regression", "random_forest"]:
        model = make_model(name).fit(train.code, train.label)
        r = model.predict(relabelled.code) if len(relabelled) else []
        s = model.predict(confirmed_stable.code)
        preds[name] = {
            "share_of_relabelled_tests_predicted_flaky": float(pd.Series(r).mean()) if len(r) else None,
            "share_of_confirmed_stable_tests_predicted_flaky": float(pd.Series(s).mean()),
        }
        print(name, preds[name])

    relabelled[["test_id", "project"]].to_csv(RESULTS / "e3_relabelled_tests.csv", index=False)
    by_proj.to_csv(RESULTS / "e3_relabelled_by_project.csv")
    table.to_csv(RESULTS / "e3_label_agreement.csv")
    in_balanced = relabelled.test_id.isin(set(bal[bal.label == 0].test_id)).sum()
    save_json({
        "matched_tests": int(len(m)),
        "pinto_nonflaky_matched": int((m.label == 0).sum()),
        "pinto_nonflaky_but_flakeflagger_flaky": int(len(relabelled)),
        "share_relabelled": float(len(relabelled) / max(1, (m.label == 0).sum())),
        "relabelled_inside_pinto_balanced_sample": int(in_balanced),
        "pinto_flaky_matched": int((m.label == 1).sum()),
        "pinto_flaky_but_flakeflagger_nonflaky": int(((m.label == 1) & (m.ff_label == 0)).sum()),
        "model_predictions": preds,
    }, "e3_rare_failure.json")


if __name__ == "__main__":
    main()
