"""Cross-validation loops shared by the experiments."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .data import RESULTS
from .models import binary_metrics, cross_project_vocabulary, make_model, scores


def run_binary_cv(df: pd.DataFrame, model_name: str, splits, vocab_min_projects: int | None = None,
                  class_weight=None):
    """Fit/evaluate one model over pre-computed (train_idx, test_idx) splits.

    Returns (per-fold metrics DataFrame, out-of-fold predictions DataFrame).
    With vocab_min_projects, the vocabulary is restricted (per fold, from training data only)
    to words used in >= that many training projects."""
    folds, oof = [], []
    for k, (tr, te) in enumerate(splits):
        train, test = df.iloc[tr], df.iloc[te]
        vocab = None
        if vocab_min_projects:
            vocab = cross_project_vocabulary(train.code, train.project, vocab_min_projects)
        model = make_model(model_name, vocabulary=vocab, class_weight=class_weight)
        model.fit(train.code, train.label)
        pred = model.predict(test.code)
        sc = scores(model, test.code)
        m = binary_metrics(test.label.values, pred, sc)
        m["fold"] = k
        folds.append(m)
        oof.append(pd.DataFrame({"test_id": test.test_id.values, "project": test.project.values,
                                 "label": test.label.values, "pred": pred, "score": sc, "fold": k}))
    return pd.DataFrame(folds), pd.concat(oof, ignore_index=True)


def summarise(folds: pd.DataFrame, cols=("precision", "recall", "f1", "mcc", "roc_auc")) -> dict:
    out = {}
    for c in cols:
        if c in folds:
            out[c] = float(np.nanmean(folds[c]))
            out[c + "_sd"] = float(np.nanstd(folds[c]))
    return out


def save_json(obj, name: str) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    with open(RESULTS / name, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))
