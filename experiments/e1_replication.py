"""E1 - Replication of Pinto et al. (2020) and a check for project confounding.

1. 10-fold stratified CV of six vocabulary classifiers on Pinto's balanced dataset
   (Pinto et al. report F1 = 0.95 for Random Forest).
2. A "project-only" baseline that sees nothing but the project name of each test.
   If it scores almost as well as the vocabulary model, the dataset lets a model succeed by
   recognising projects rather than flakiness.
3. The same CV on our project-matched variant (non-flaky tests drawn from the same projects).
4. The most informative words (information gain), compared with the words Pinto et al. list.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.feature_selection import mutual_info_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import OneHotEncoder

from flakyvocab import BINARY_MODELS, load, make_model, tokenize
from flakyvocab.data import RESULTS
from flakyvocab.evaluate import run_binary_cv, save_json, summarise
from flakyvocab.models import SEED, binary_metrics, scores

PINTO_WORDS = ["job", "action", "services", "table", "id", "oozie", "cluster", "thread", "sleep"]


def project_only_cv(df, splits):
    folds = []
    for tr, te in splits:
        enc = OneHotEncoder(handle_unknown="ignore")
        Xtr = enc.fit_transform(df.iloc[tr][["project"]])
        Xte = enc.transform(df.iloc[te][["project"]])
        clf = LogisticRegression(max_iter=1000).fit(Xtr, df.label.iloc[tr])
        folds.append(binary_metrics(df.label.iloc[te].values, clf.predict(Xte), clf.predict_proba(Xte)[:, 1]))
    return pd.DataFrame(folds)


def main():
    rows = []
    for ds in ["pinto_balanced", "pinto_project_matched"]:
        df = load(ds)
        splits = list(StratifiedKFold(10, shuffle=True, random_state=SEED).split(df, df.label))
        for name in BINARY_MODELS:
            folds, _ = run_binary_cv(df, name, splits)
            rows.append({"dataset": ds, "model": name, **summarise(folds)})
            print(ds, name, {k: round(v, 3) for k, v in summarise(folds).items() if not k.endswith("_sd")})
        po = project_only_cv(df, splits)
        rows.append({"dataset": ds, "model": "project_only_baseline", **summarise(po)})
        print(ds, "project_only", {k: round(v, 3) for k, v in summarise(po).items() if not k.endswith("_sd")})
    res = pd.DataFrame(rows)
    res.to_csv(RESULTS / "e1_replication_cv.csv", index=False, float_format="%.4f")

    # Pinto-style single 80/20 hold-out for Random Forest on the original dataset
    df = load("pinto_balanced")
    tr, te = train_test_split(df, test_size=0.2, stratify=df.label, random_state=SEED)
    rf = make_model("random_forest").fit(tr.code, tr.label)
    holdout = binary_metrics(te.label.values, rf.predict(te.code), scores(rf, te.code))
    print("holdout RF", {k: round(v, 3) for k, v in holdout.items()})

    # Information gain of each word (binary presence), whole balanced dataset
    vec = CountVectorizer(analyzer=tokenize, min_df=5, binary=True)
    X = vec.fit_transform(df.code)
    ig = mutual_info_classif(X, df.label, discrete_features=True, random_state=SEED)
    vocab = np.array(vec.get_feature_names_out())
    flaky_rate = np.asarray(X[df.label.values == 1].mean(axis=0)).ravel()
    nonflaky_rate = np.asarray(X[df.label.values == 0].mean(axis=0)).ravel()
    top = pd.DataFrame({"token": vocab, "info_gain": ig, "share_of_flaky_tests": flaky_rate,
                        "share_of_nonflaky_tests": nonflaky_rate})
    top["direction"] = np.where(top.share_of_flaky_tests > top.share_of_nonflaky_tests, "flaky", "non-flaky")
    top = top.sort_values("info_gain", ascending=False).reset_index(drop=True)
    top["rank"] = top.index + 1
    top.head(100).to_csv(RESULTS / "e1_top_tokens.csv", index=False, float_format="%.4f")
    pinto_ranks = top[top.token.isin(PINTO_WORDS)][["token", "rank", "info_gain", "direction"]]

    # How many top words are just project names / project-specific?
    proj_share = []
    for t in top.token.head(20):
        has = df.code.map(lambda c, t=t: t in set(tokenize(c)))
        by_proj = df[has].project.value_counts(normalize=True)
        proj_share.append({"token": t, "top_project": by_proj.index[0], "share_in_top_project": by_proj.iloc[0]})

    dup = df[df.duplicated("code", keep=False)]
    save_json({
        "cv": res.to_dict(orient="records"),
        "holdout_random_forest_pinto_balanced": holdout,
        "pinto_words_rank": pinto_ranks.to_dict(orient="records"),
        "top20_tokens_project_concentration": proj_share,
        "dataset_profile": {
            "pinto_balanced_projects_with_both_classes": int((df.groupby("project").label.nunique() == 2).sum()),
            "pinto_balanced_projects": int(df.project.nunique()),
            "flaky_tests_in_projects_without_nonflaky": int(df[df.project.map(
                df.groupby("project").label.min() == 1)].label.sum()),
            "tests_listed_in_both_classes": int((df.groupby("test_id").label.nunique() > 1).sum()),
            "duplicate_code_rows": int(len(dup)),
            "duplicate_code_groups_with_conflicting_labels": int(
                (dup.groupby("code").label.nunique() > 1).sum()),
        },
    }, "e1_replication.json")


if __name__ == "__main__":
    main()
