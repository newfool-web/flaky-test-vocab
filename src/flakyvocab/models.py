"""Model factory and leakage-safe evaluation helpers.

Every model is a scikit-learn Pipeline (vectoriser + classifier), so the vocabulary is learned
only from the training fold of each split.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, f1_score, matthews_corrcoef, precision_score,
                             recall_score, roc_auc_score)
from sklearn.naive_bayes import ComplementNB, MultinomialNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier

from .tokenize import tokenize

SEED = 42

# The five classifier families evaluated by Pinto et al. (2020), plus logistic regression
BINARY_MODELS = ["random_forest", "decision_tree", "naive_bayes", "svm", "knn", "logistic_regression"]
MULTICLASS_MODELS = ["logistic_regression", "svm", "random_forest", "complement_nb"]


def _vectorizer(vocabulary=None) -> CountVectorizer:
    # min_df=2 drops words seen in a single training test; ignored when a vocabulary is fixed
    return CountVectorizer(analyzer=tokenize, min_df=1 if vocabulary is not None else 2,
                           vocabulary=vocabulary, dtype=np.float32)


def make_model(name: str, vocabulary=None, class_weight=None) -> Pipeline:
    vec = _vectorizer(vocabulary)
    if name == "random_forest":
        steps = [("bow", vec), ("clf", RandomForestClassifier(
            n_estimators=300, n_jobs=-1, random_state=SEED, class_weight=class_weight))]
    elif name == "decision_tree":
        steps = [("bow", vec), ("clf", DecisionTreeClassifier(random_state=SEED, class_weight=class_weight))]
    elif name == "naive_bayes":
        steps = [("bow", vec), ("clf", MultinomialNB())]
    elif name == "complement_nb":
        steps = [("bow", vec), ("clf", ComplementNB())]
    elif name == "svm":
        steps = [("bow", vec), ("tfidf", TfidfTransformer(sublinear_tf=True)),
                 ("clf", LinearSVC(C=1.0, class_weight=class_weight, random_state=SEED))]
    elif name == "knn":
        steps = [("bow", vec), ("tfidf", TfidfTransformer(sublinear_tf=True)),
                 ("clf", KNeighborsClassifier(n_neighbors=5, metric="cosine"))]
    elif name == "logistic_regression":
        steps = [("bow", vec), ("tfidf", TfidfTransformer(sublinear_tf=True)),
                 ("clf", LogisticRegression(C=10.0, max_iter=5000, class_weight=class_weight))]
    else:
        raise ValueError(name)
    return Pipeline(steps)


def scores(model: Pipeline, X) -> np.ndarray:
    """Continuous score for the positive class (for ROC-AUC)."""
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)[:, 1]
    return model.decision_function(X)


def binary_metrics(y_true, y_pred, y_score=None) -> dict:
    m = {
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "accuracy": accuracy_score(y_true, y_pred),
        "mcc": matthews_corrcoef(y_true, y_pred) if len(set(y_true)) > 1 else np.nan,
        "n": len(y_true), "n_flaky": int(np.sum(y_true)),
    }
    if y_score is not None and len(set(y_true)) > 1:
        m["roc_auc"] = roc_auc_score(y_true, y_score)
    return m


def cross_project_vocabulary(docs: pd.Series, projects: pd.Series, min_projects: int) -> list[str]:
    """Words that occur in tests of at least `min_projects` different training projects.

    Used to strip project-specific vocabulary (class names, domain terms) that lets a model
    recognise *which project* a test comes from instead of *whether* it is flaky."""
    seen: dict[str, set] = defaultdict(set)
    for code, proj in zip(docs, projects):
        for t in set(tokenize(code)):
            seen[t].add(proj)
    return sorted(t for t, ps in seen.items() if len(ps) >= min_projects)
