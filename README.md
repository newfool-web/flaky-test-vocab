# Flaky Tests: Predicting Flakiness and Its Root Cause from Source-Code Vocabulary

B.Tech project, Group 40, Dept. of AI & Data Engineering, IIIT Kota
Achyut Gupta (2023KUCP1158), Karan Sonawane (2023KUCP1153). Supervisor: Dr. Ritam Sharma

A flaky test passes and fails on the same code. Pinto et al. (MSR 2020) predicted flakiness from the
words in a test's source code and reported F1 = 0.95. This repository:

1. **reproduces** that classifier on the authors' own data,
2. measures its recall **within a project, across projects and on completely new projects**,
3. checks whether rerun-based labels miss **rarely failing tests**, and
4. extends the approach to predict the **root-cause category** (async wait, concurrency, test order, ...).

All code, all data and all numbers are here; `bash run_all.sh` regenerates every result.

---

## Main results

| # | Question | Result | Where |
|---|---|---|---|
| E1 | Can we reproduce Pinto et al.? | **Yes.** Random Forest, 10-fold CV: P = 0.988, R = 0.919, **F1 = 0.952** (paper: 0.95). Linear SVM and logistic regression: F1 = 0.96 | `results/e1_replication_cv.csv` |
| E1 | Why so high? | The dataset is **confounded by project**: a model that sees *only the project name*, not the code, already gets **F1 = 0.90** (MCC 0.83). Oozie supplies 856 flaky and 0 non-flaky tests; only 5 of 22 projects contain both classes. The paper's flaky words *job*, *action*, *services* are Oozie words (97 %, 91 %, 97 % of their occurrences); all top-20 words come mostly from Oozie. 9 tests are in both classes | `results/e1_replication.json`, `e1_top_tokens.csv` |
| E1 | Fixed dataset | Our **project-matched** dataset (non-flaky tests from the same projects) removes the shortcut (project-only MCC = −0.03). The vocabulary model still scores F1 = 0.96 under random CV | `results/e1_replication_cv.csv` |
| E2 | Within vs. cross project | Same tests, logistic regression: recall **0.97 → 0.67**, F1 0.96 → 0.73, MCC 0.89 → 0.36 when the test's project is held out. Strict within-project models (one project only): F1 0.92–1.00 | `results/e2a_*`, `e2b_*` |
| E2 | Completely new projects | Trained on Pinto data, tested on **IDoFT** (287 unseen projects): ROC-AUC **0.51** (chance), recall 0.39 (precision = base rate). On **FlakeFlagger** (8 unseen projects, 1 % flaky): recall 0.62, precision 0.027, AUC 0.66 | `results/e2c_external_projects.csv` |
| E2 | Mitigation | Keeping only words used in ≥ 3 training projects helps a little (RF cross-project F1 0.74 → 0.77, IDoFT recall +0.04) but does not restore generalisation | same files |
| E3 | Do 100 reruns miss flaky tests? | Of 7,015 tests Pinto labelled non-flaky that FlakeFlagger also ran (10,000 reruns), **39 (0.56 %) were flaky**. In the other direction, 73 of 138 Pinto-flaky tests never failed in FlakeFlagger. The vocabulary model flags 33 % of the 39 re-labelled tests vs. 2.9 % of confirmed-stable ones | `results/e3_*` |
| E4 | Can vocabulary predict the root cause? | **FlakyCat** (451 tests, 7 classes, manual labels): logistic regression **macro-F1 = 0.59 ± 0.05** (chance baseline 0.15); cross-project 0.48. Best classes: unordered collections (F1 0.78), test order (0.75), time (0.68); hardest: concurrency (0.33) | `results/e4_flakycat_*` |
| E4 | Coarse categories, large data | **IDoFT** (3,080 tests, 4 groups ID/OD/NOD/NIO): macro-F1 = 0.85 under random CV but **0.32 cross-project**: categories cluster by project | `results/e4_idoft_*` |
| E4 | Explainability | Words per cause match the cause: async wait → *sleep, thread, wait*; concurrency → *thread, pool, join, future*; network → *socket, http, port*; time → *time, date, millis*; unordered collections → *json, map, iterator* | `results/e4_*_top_words.csv` |

**Answer to the research question.** A vocabulary classifier does **not** keep high recall on
completely different projects: its 0.95 F1 rests largely on recognising projects. It **can** point to
the root cause much better than chance, and its evidence words are readable by a developer, but the
root-cause models also lose accuracy on unseen projects. Vocabulary is a useful triage hint inside a
project that already has labelled flaky tests, not a portable flakiness detector.

---

## Repository layout

```
data/
  README.md              data card: every file, every column, every known issue
  SOURCES.md             upstream repositories, pinned commits, papers
  processed/             the datasets used by all experiments (committed, plain CSV)
scripts/
  fetch_sources.sh       clone the 4 upstream repositories at pinned commits into external/
  build_datasets.py      upstream files -> data/processed/  (deterministic)
src/flakyvocab/          tokenizer, models, evaluation loops
experiments/
  e1_replication.py      E1  replication + project-confounding check
  e2_generalisation.py   E2  within / cross / new-project recall, vocabulary filter
  e3_rare_failure.py     E3  100-rerun labels vs FlakeFlagger's 10,000 reruns
  e4_root_cause.py       E4  multi-class root-cause prediction (FlakyCat, IDoFT)
  make_figures.py        figures in results/figures/
results/                 every number in the report (CSV / JSON) + figures
tests/test_pipeline.py   tokenizer tests and dataset integrity checks
predict.py               demo: flaky? which root cause? which words?
report/                  final presentation (PDF + PPTX) and the script that builds it
```

## How to run

```bash
pip install -r requirements.txt
python -m pytest -q tests          # 8 checks: tokenizer + dataset integrity
bash run_all.sh                    # all experiments + figures, ~15 min on a laptop CPU
bash run_all.sh --rebuild-data     # same, but first re-download sources and rebuild data/processed/
python predict.py examples/AsyncWaitExample.java
```

Example output of the demo (an illustrative test, not from any dataset):

```
P(flaky) = 1.00  ->  FLAKY
  words pushing towards flaky: job, client, id, the, status, url
Most likely root cause, if flaky:
  Async wait               0.71   evidence: sleep, client, thread, url, wait
  Concurrency              0.17   evidence: thread, job, background, submit, for
  Test order dependency    0.06   evidence: job, test, status, demo, public
```

Note that *job* and *id* push towards "flaky": exactly the Oozie artefact found in E1.

## Method in brief

* **Features (as Pinto et al.).** Every identifier-like word in the test method (code, comments,
  strings) is split at camelCase and `_`, lower-cased; numbers and 1-letter pieces dropped; Java
  keywords kept; no stemming. Bag of words (counts; TF-IDF for linear models and k-NN). The vocabulary
  is learned inside each training fold only.
* **Classifiers.** Random Forest (300 trees), Decision Tree, Multinomial Naive Bayes, Linear SVM,
  k-NN (k = 5, cosine), and Logistic Regression; scikit-learn defaults otherwise, seed 42.
* **Evaluation.** Stratified 10-fold CV (E1, E2a within); leave-one-project-out (E2a cross); 5-fold CV
  inside single projects (E2b); train-on-Pinto/test-on-other-dataset with all overlapping projects
  removed (E2c); repeated stratified 5×5 CV and 5-fold GroupKFold by project (E4). Positive class =
  flaky. Metrics: precision, recall, F1, MCC, ROC-AUC; per-class P/R/F1 and macro-F1 for E4.

## Limitations

* We could not re-run tests ourselves (thousands of Java builds); E3 relies on FlakeFlagger's reruns,
  done at different project revisions, so some disagreements may come from code changes.
* FlakyCat is small (451 tests); classes with ~30–50 examples have wide uncertainty (± 0.05 macro-F1
  across folds). The "Other" class merges 7 rare categories.
* IDoFT categories come from detection tools (NonDex, iDFlakies), not from manual root-cause analysis.
* Only Java tests; only bag-of-words features (no code structure, no execution data).

## References

1. G. Pinto, B. Miranda, S. Dissanayake, M. d'Amorim, C. Treude, A. Bertolino. *What is the Vocabulary of Flaky Tests?* MSR 2020.
2. Q. Luo, F. Hariri, L. Eloussi, D. Marinov. *An Empirical Analysis of Flaky Tests.* FSE 2014.
3. O. Parry, G. M. Kapfhammer, M. Hilton, P. McMinn. *A Survey of Flaky Tests.* ACM TOSEM 2022.
4. A. Alshammari, C. Morris, M. Hilton, J. Bell. *FlakeFlagger: Predicting Flakiness Without Rerunning Tests.* ICSE 2021.
5. S. Fatima, T. A. Ghaleb, L. Briand. *Flakify: A Black-Box, Language Model-based Predictor for Flaky Tests.* IEEE TSE 2022.
6. A. Akli, G. Haben, S. Habchi, M. Papadakis, Y. Le Traon. *FlakyCat: Predicting Flaky Tests Categories using Few-Shot Learning.* AST 2023.
7. G. Haben, S. Habchi, M. Papadakis, M. Cordy, Y. Le Traon. *A Replication Study on the Usability of Code Vocabulary in Predicting Flaky Tests.* MSR 2021.
8. J. Bell, O. Legunsen, M. Hilton, L. Eloussi, T. Yung, D. Marinov. *DeFlaker: Automatically Detecting Flaky Tests.* ICSE 2018.
9. W. Lam, R. Oei, A. Shi, D. Marinov, T. Xie. *iDFlakies: A Framework for Detecting and Partially Classifying Flaky Tests.* ICST 2019.
