"""E4 - Predicting the root-cause category of a flaky test from its vocabulary.

Dataset 1 (fine-grained, manual labels): FlakyCat, 451 flaky tests labelled with the Luo et al.
  (2014) categories. Classes: Async wait, Test order dependency, Unordered collections,
  Concurrency, Time, Network, Other (7 small categories merged, 51 tests).
Dataset 2 (coarse, large): IDoFT flaky tests (via Flakify) with the category assigned by the
  IDoFT detection tools, grouped into implementation-dependent (ID), order-dependent (OD),
  non-deterministic (NOD/NDOD/NDOI/TD/TZD/UD) and non-idempotent-outcome (NIO).

For both: repeated stratified 5-fold CV (5 repeats) for four classifiers and two dummy baselines,
then a cross-project check (GroupKFold by project), per-class precision/recall/F1 and confusion
matrix for the best model, and the words most indicative of each class (explainability).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold, RepeatedStratifiedKFold, StratifiedKFold

from flakyvocab import MULTICLASS_MODELS, load, make_model
from flakyvocab.data import RESULTS
from flakyvocab.evaluate import save_json
from flakyvocab.models import SEED


def get_model(name):
    if name.startswith("dummy_"):
        return DummyClassifier(strategy=name[6:], random_state=SEED)
    cw = None if name == "complement_nb" else "balanced"
    return make_model(name, class_weight=cw)


def cv(df, ycol, name, splits):
    f1m, f1w, acc, y_true, y_pred = [], [], [], [], []
    for tr, te in splits:
        model = get_model(name).fit(df.code.iloc[tr], df[ycol].iloc[tr])
        p = model.predict(df.code.iloc[te])
        t = df[ycol].iloc[te].values
        f1m.append(f1_score(t, p, average="macro", zero_division=0))
        f1w.append(f1_score(t, p, average="weighted", zero_division=0))
        acc.append(accuracy_score(t, p))
        y_true.extend(t); y_pred.extend(p)
    return {"macro_f1": np.mean(f1m), "macro_f1_sd": np.std(f1m), "weighted_f1": np.mean(f1w),
            "accuracy": np.mean(acc)}, y_true, y_pred


def top_words(df, ycol, k=12):
    model = make_model("logistic_regression", class_weight="balanced").fit(df.code, df[ycol])
    vocab = np.array(model.named_steps["bow"].get_feature_names_out())
    clf = model.named_steps["clf"]
    rows = []
    for ci, cls in enumerate(clf.classes_):
        for rank, j in enumerate(np.argsort(clf.coef_[ci])[::-1][:k], 1):
            rows.append({"class": cls, "rank": rank, "token": vocab[j], "weight": clf.coef_[ci][j]})
    return pd.DataFrame(rows)


def run(tag, df, ycol):
    df = df.reset_index(drop=True)
    names = MULTICLASS_MODELS + ["dummy_most_frequent", "dummy_stratified"]
    rep = list(RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEED).split(df, df[ycol]))
    n_groups = df.project.nunique()
    grp = list(GroupKFold(n_splits=min(5, n_groups)).split(df, df[ycol], df.project))
    rows = []
    for name in names:
        s, _, _ = cv(df, ycol, name, rep)
        g, _, _ = cv(df, ycol, name, grp)
        rows.append({"dataset": tag, "model": name, **s,
                     "cross_project_macro_f1": g["macro_f1"], "cross_project_accuracy": g["accuracy"]})
        print(tag, name, round(s["macro_f1"], 3), "+-", round(s["macro_f1_sd"], 3),
              "| cross-project", round(g["macro_f1"], 3))
    res = pd.DataFrame(rows)
    best = res[~res.model.str.startswith("dummy")].sort_values("macro_f1", ascending=False).model.iloc[0]

    one = list(StratifiedKFold(5, shuffle=True, random_state=SEED).split(df, df[ycol]))
    _, yt, yp = cv(df, ycol, best, one)
    labels = df[ycol].value_counts().index.tolist()
    report = classification_report(yt, yp, labels=labels, output_dict=True, zero_division=0)
    per_class = pd.DataFrame([{"class": c, "precision": report[c]["precision"], "recall": report[c]["recall"],
                               "f1": report[c]["f1-score"], "support": int(report[c]["support"])} for c in labels])
    cm = pd.DataFrame(confusion_matrix(yt, yp, labels=labels), index=labels, columns=labels)
    words = top_words(df, ycol)

    res.to_csv(RESULTS / f"e4_{tag}_models.csv", index=False, float_format="%.4f")
    per_class.to_csv(RESULTS / f"e4_{tag}_per_class.csv", index=False, float_format="%.4f")
    cm.to_csv(RESULTS / f"e4_{tag}_confusion.csv")
    words.to_csv(RESULTS / f"e4_{tag}_top_words.csv", index=False, float_format="%.4f")
    print(per_class.round(3).to_string(index=False))
    return {"models": res.to_dict(orient="records"), "best_model": best,
            "per_class": per_class.to_dict(orient="records"), "n": len(df),
            "class_counts": df[ycol].value_counts().to_dict(), "n_projects": n_groups}


def main():
    out = {}
    fc = load("flakycat")
    out["flakycat"] = run("flakycat", fc, "category_7")
    idoft = load("idoft")
    idoft = idoft[(idoft.label == 1) & idoft.root_cause_group.isin(
        ["implementation-dependent", "order-dependent", "non-deterministic", "non-idempotent-outcome"])]
    out["idoft"] = run("idoft", idoft, "root_cause_group")
    save_json(out, "e4_root_cause.json")


if __name__ == "__main__":
    main()
