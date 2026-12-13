"""Draw the figures used in the report/slides from the CSVs in results/ (run after e1-e4)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from flakyvocab.data import FIGURES, RESULTS

BLUE, ORANGE, GRAY, INK, MUTED = "#2E5C9A", "#D9731F", "#9AA3AE", "#1F2933", "#5B6670"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": "#C9CED4",
    "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK, "axes.titlesize": 13,
    "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": False, "legend.frameon": False,
})
NICE = {"random_forest": "Random Forest", "decision_tree": "Decision Tree", "naive_bayes": "Naive Bayes",
        "svm": "Linear SVM", "knn": "k-NN", "logistic_regression": "Logistic Regression",
        "project_only_baseline": "Project name only\n(no code)"}


def save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def fig_replication():
    d = pd.read_csv(RESULTS / "e1_replication_cv.csv")
    order = ["random_forest", "svm", "logistic_regression", "knn", "decision_tree", "naive_bayes",
             "project_only_baseline"]
    a = d[d.dataset == "pinto_balanced"].set_index("model").loc[order]
    b = d[d.dataset == "pinto_project_matched"].set_index("model").loc[order]
    y = np.arange(len(order))[::-1]
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    h = 0.36
    ax.barh(y + h / 2, a.mcc, h - 0.04, color=BLUE, label="Pinto et al. balanced dataset")
    ax.barh(y - h / 2, b.mcc, h - 0.04, color=ORANGE, label="Project-matched dataset (ours)")
    for yy, v in zip(y + h / 2, a.mcc):
        ax.text(max(v, 0) + 0.01, yy, f"{v:.2f}", va="center", fontsize=9, color=INK)
    for yy, v in zip(y - h / 2, b.mcc):
        ax.text(max(v, 0) + 0.01, yy, f"{v:.2f}", va="center", fontsize=9, color=INK)
    ax.set_yticks(y, [NICE[m] for m in order])
    ax.set_xlim(-0.05, 1.05)
    ax.axvline(0, color="#C9CED4", lw=1)
    ax.set_xlabel("Matthews correlation (10-fold CV; 0 = chance, 1 = perfect)")
    ax.set_title("Vocabulary models vs. a model that only sees the project name")
    ax.legend(loc="upper center", fontsize=9, bbox_to_anchor=(0.45, -0.13), ncol=2)
    save(fig, "fig1_replication_mcc.png")


def fig_within_cross():
    d = pd.read_csv(RESULTS / "e2a_per_project_recall.csv")
    d = d[(d.model == "logistic_regression") & (d.n_flaky >= 10)]
    p = d.pivot(index="project", columns="regime", values="recall")
    n = d.groupby("project").n_flaky.first()
    p = p.loc[p["within_project_mixed"].sub(p["cross_project"]).sort_values().index]
    y = np.arange(len(p))
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    for yy, (w, c) in zip(y, zip(p["within_project_mixed"], p["cross_project"])):
        ax.plot([c, w], [yy, yy], color="#C9CED4", lw=2, zorder=1)
    ax.scatter(p["within_project_mixed"], y, s=70, color=BLUE, zorder=2, label="Within-project (project seen in training)")
    ax.scatter(p["cross_project"], y, s=70, color=ORANGE, zorder=2, label="Cross-project (project held out)")
    ax.set_yticks(y, [f"{proj}  (n={n[proj]})" for proj in p.index])
    ax.set_xlim(-0.02, 1.05)
    ax.set_xlabel("Recall on the project's flaky tests (logistic regression)")
    ax.set_title("Same tests, two training regimes: recall per project")
    ax.legend(loc="lower left", fontsize=9, bbox_to_anchor=(0, -0.2), ncol=2)
    save(fig, "fig2_within_vs_cross_recall.png")


def fig_external():
    a = pd.read_csv(RESULTS / "e2a_within_vs_cross_summary.csv")
    a = a[a.model == "logistic_regression"].set_index("regime")
    c = pd.read_csv(RESULTS / "e2c_external_projects.csv")
    c = c[(c.model == "logistic_regression") & (c.train == "pinto_project_matched") & (c.vocabulary == "all words")].set_index("test")
    labels = ["Within-project\n(10-fold CV)", "Cross-project\n(leave-one-project-out)",
              "New projects:\nIDoFT", "New projects:\nFlakeFlagger"]
    auc = [a.loc["within_project_mixed", "roc_auc"], a.loc["cross_project", "roc_auc"],
           c.loc["idoft", "roc_auc"], c.loc["flakeflagger", "roc_auc"]]
    rec = [a.loc["within_project_mixed", "recall"], a.loc["cross_project", "recall"],
           c.loc["idoft", "recall"], c.loc["flakeflagger", "recall"]]
    x = np.arange(4)
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    w = 0.36
    ax.bar(x - w / 2, rec, w - 0.04, color=BLUE, label="Recall (flaky tests found)")
    ax.bar(x + w / 2, auc, w - 0.04, color=ORANGE, label="ROC-AUC")
    for xx, v in zip(x - w / 2, rec):
        ax.text(xx, v + 0.015, f"{v:.2f}", ha="center", fontsize=9, color=INK)
    for xx, v in zip(x + w / 2, auc):
        ax.text(xx, v + 0.015, f"{v:.2f}", ha="center", fontsize=9, color=INK)
    ax.axhline(0.5, color=MUTED, lw=1, ls="--", label="ROC-AUC 0.5 = chance")
    ax.set_xticks(x, labels, fontsize=9.5)
    ax.set_ylim(0, 1.1)
    ax.set_xlim(-0.6, 3.6)
    ax.set_title("Binary classifier (logistic regression) as the test projects get less familiar")
    ax.text(-0.6, -0.2, "Trained on the project-matched Pinto data. IDoFT: 287 projects, 83% flaky; "
            "FlakeFlagger: 8 projects, 1% flaky.", fontsize=8, color=MUTED, transform=ax.transData)
    ax.legend(loc="upper right", fontsize=9)
    save(fig, "fig3_generalisation.png")


def fig_confusion():
    cm = pd.read_csv(RESULTS / "e4_flakycat_confusion.csv", index_col=0)
    norm = cm.div(cm.sum(axis=1), axis=0)
    fig, ax = plt.subplots(figsize=(6.8, 5.6))
    ax.imshow(norm.values, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(cm)):
        for j in range(len(cm)):
            v = norm.values[i, j]
            ax.text(j, i, f"{cm.values[i, j]}", ha="center", va="center", fontsize=9,
                    color="white" if v > 0.55 else INK)
    short = {"Async wait": "Async wait", "Test order dependency": "Test order", "Other": "Other",
             "Unordered collections": "Unordered coll.", "Concurrency": "Concurrency",
             "Time": "Time", "Network": "Network"}
    ax.set_xticks(range(len(cm)), [short[c] for c in cm.columns], rotation=35, ha="right", fontsize=9)
    ax.set_yticks(range(len(cm)), [short[c] for c in cm.index], fontsize=9)
    ax.set_xlabel("Predicted category"); ax.set_ylabel("True category")
    ax.set_title("FlakyCat root causes: confusion matrix (counts, 5-fold CV)")
    for s in ax.spines.values():
        s.set_visible(False)
    save(fig, "fig4_rootcause_confusion.png")


def fig_perclass():
    d = pd.read_csv(RESULTS / "e4_flakycat_per_class.csv").sort_values("f1")
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    h = 0.36
    ax.barh(y + h / 2, d.precision, h - 0.04, color=BLUE, label="Precision")
    ax.barh(y - h / 2, d.recall, h - 0.04, color=ORANGE, label="Recall")
    for yy, v in zip(y + h / 2, d.precision):
        ax.text(v + 0.01, yy, f"{v:.2f}", va="center", fontsize=8.5, color=INK)
    for yy, v in zip(y - h / 2, d.recall):
        ax.text(v + 0.01, yy, f"{v:.2f}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y, [f"{c} (n={s})" for c, s in zip(d["class"], d.support)])
    ax.set_xlim(0, 1.05)
    ax.set_title("Per-class precision and recall (FlakyCat, logistic regression)")
    ax.legend(loc="lower right", fontsize=9)
    save(fig, "fig5_rootcause_per_class.png")


if __name__ == "__main__":
    fig_replication(); fig_within_cross(); fig_external(); fig_confusion(); fig_perclass()
    print("figures written to", FIGURES)
