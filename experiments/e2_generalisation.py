"""E2 - Does the vocabulary classifier keep its recall on other projects?

(a) Same tests, two training regimes (project-matched dataset):
      within-project-mixed : stratified 10-fold CV, other tests of the same project are in training
      cross-project        : leave-one-project-out, the test's project is never seen in training
    -> per-project recall, and the recall drop.
(b) Strict within-project: train and test inside a single project (5-fold CV) for the projects
    that have >= 30 flaky and >= 30 non-flaky tests.
(c) Completely different projects: train on Pinto's data, test on
      IDoFT (Illinois Dataset of Flaky Tests) and FlakeFlagger (10,000 reruns, realistic ~4% flaky rate),
    keeping only projects that do not occur in the training data.
(d) Mitigation: restrict the vocabulary to words used in >= 3 training projects
    (removes project-specific identifiers) and repeat (a)-cross and (c).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd
from sklearn.model_selection import LeaveOneGroupOut, StratifiedKFold

from flakyvocab import load
from flakyvocab.data import RESULTS
from flakyvocab.evaluate import run_binary_cv, save_json, summarise
from flakyvocab.models import SEED, binary_metrics, cross_project_vocabulary, make_model, scores

MODELS = ["logistic_regression", "random_forest"]
MIN_PROJECTS = 3


def overall(oof: pd.DataFrame) -> dict:
    return binary_metrics(oof.label.values, oof.pred.values, oof.score.values)


def part_a(df):
    within_splits = list(StratifiedKFold(10, shuffle=True, random_state=SEED).split(df, df.label))
    cross_splits = list(LeaveOneGroupOut().split(df, df.label, df.project))
    summary, per_project = [], []
    for name in MODELS:
        regimes = {
            "within_project_mixed": run_binary_cv(df, name, within_splits)[1],
            "cross_project": run_binary_cv(df, name, cross_splits)[1],
            f"cross_project_vocab>={MIN_PROJECTS}proj": run_binary_cv(df, name, cross_splits,
                                                                      vocab_min_projects=MIN_PROJECTS)[1],
        }
        for regime, oof in regimes.items():
            summary.append({"model": name, "regime": regime, **overall(oof)})
            for proj, g in oof.groupby("project"):
                fl = g[g.label == 1]
                per_project.append({"model": name, "regime": regime, "project": proj,
                                    "n_flaky": len(fl), "n_nonflaky": int((g.label == 0).sum()),
                                    "recall": fl.pred.mean() if len(fl) else float("nan"),
                                    "false_positive_rate": g[g.label == 0].pred.mean() if (g.label == 0).any() else float("nan")})
            print("a", name, regime, {k: round(v, 3) for k, v in overall(oof).items() if k in ("precision", "recall", "f1", "mcc")})
    return pd.DataFrame(summary), pd.DataFrame(per_project)


def part_b(df):
    rows = []
    counts = df.groupby("project").label.agg(n_flaky="sum", n="size")
    counts["n_nonflaky"] = counts.n - counts.n_flaky
    eligible = counts[(counts.n_flaky >= 30) & (counts.n_nonflaky >= 30)].index
    for proj in eligible:
        sub = df[df.project == proj].reset_index(drop=True)
        splits = list(StratifiedKFold(5, shuffle=True, random_state=SEED).split(sub, sub.label))
        for name in MODELS:
            folds, oof = run_binary_cv(sub, name, splits)
            rows.append({"project": proj, "model": name, "n_flaky": int(sub.label.sum()),
                         "n_nonflaky": int((sub.label == 0).sum()), **summarise(folds)})
            print("b", proj, name, round(summarise(folds)["recall"], 3), round(summarise(folds)["f1"], 3))
    return pd.DataFrame(rows)


def part_c():
    targets = {"idoft": load("idoft"), "flakeflagger": load("flakeflagger")}
    rows = []
    for train_name in ["pinto_balanced", "pinto_project_matched"]:
        train = load(train_name)
        train_projects = set(train.project)
        if train_name == "pinto_balanced":  # the full Pinto data: also the projects of the non-flaky pool
            train_projects |= set(load("pinto_nonflaky_pool").project)
        for vocab_filter in [None, MIN_PROJECTS]:
            vocab = cross_project_vocabulary(train.code, train.project, vocab_filter) if vocab_filter else None
            for name in MODELS:
                model = make_model(name, vocabulary=vocab).fit(train.code, train.label)
                for tname, target in targets.items():
                    t = target[(target.code.str.len() > 0) & ~target.project.isin(train_projects)]
                    pred = model.predict(t.code)
                    m = binary_metrics(t.label.values, pred, scores(model, t.code))
                    if tname == "idoft":  # recall split by the IDoFT root-cause group of the flaky test
                        for grp in ["implementation-dependent", "order-dependent", "non-deterministic",
                                    "non-idempotent-outcome"]:
                            sel = (t.root_cause_group == grp).values
                            m[f"recall_{grp}"] = float(pred[sel].mean()) if sel.any() else float("nan")
                    m.update({"train": train_name, "test": tname, "model": name,
                              "vocabulary": f">={vocab_filter} projects" if vocab_filter else "all words",
                              "n_test_projects": t.project.nunique(),
                              "flaky_share_in_test": t.label.mean()})
                    rows.append(m)
                    print("c", train_name, tname, name, m["vocabulary"],
                          {k: round(m[k], 3) for k in ("precision", "recall", "f1", "mcc", "roc_auc")})
    return pd.DataFrame(rows)


def main():
    df = load("pinto_project_matched")
    a_sum, a_proj = part_a(df)
    a_sum.to_csv(RESULTS / "e2a_within_vs_cross_summary.csv", index=False, float_format="%.4f")
    a_proj.to_csv(RESULTS / "e2a_per_project_recall.csv", index=False, float_format="%.4f")
    b = part_b(df)
    b.to_csv(RESULTS / "e2b_strict_within_project.csv", index=False, float_format="%.4f")
    c = part_c()
    c.to_csv(RESULTS / "e2c_external_projects.csv", index=False, float_format="%.4f")
    save_json({"a_summary": a_sum.to_dict(orient="records"), "b": b.to_dict(orient="records"),
               "c": c.to_dict(orient="records")}, "e2_generalisation.json")


if __name__ == "__main__":
    main()
