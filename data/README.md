# Data card

All files are plain CSV (`.csv.gz` = gzip-compressed CSV; `pandas.read_csv` opens both directly).
Every file is produced by `scripts/build_datasets.py` from the pinned upstream repositories listed
in [SOURCES.md](SOURCES.md). Nothing was labelled by us.

Common columns:

| column | meaning |
|---|---|
| `test_id` | fully qualified test name `package.Class.method` (IDoFT: `project:Class.method`) |
| `project` | open-source project the test belongs to (lower-case) |
| `label` | `1` = flaky, `0` = non-flaky, as given by the source dataset |
| `code` | source code of the test method, exactly as distributed by the source dataset |

## 1. `processed/pinto_balanced.csv` — replication dataset (2,804 tests)

Pinto et al. (MSR 2020). **1,402 flaky** tests, taken from the DeFlaker study, and **1,402 non-flaky**
tests that passed **100 reruns**. Extra column `subset` (`flaky` / `nonflaky_sampled`).

* Flaky test code: `msr4flakiness/deflaker/samples_flaky/test_cases/`.
  Non-flaky: `msr4flakiness/deflaker/samples_nonflaky/test_cases_sampled/` (3 of its 1,405 files have
  no token file, i.e. were not in the balanced set, and are left out).
* Project: flaky tests from `historical_rerun_flaky_tests.csv`; non-flaky tests from the per-project
  rerun lists `reruns/<project>-100/nonflaky_list.txt`. "tachyon" is merged into "alluxio" (the
  project's old name), "handlebars" into "handlebars.java".
* **Known issues of the published dataset (kept as published, so the replication is faithful):**
  * 9 tests appear in **both** classes (same name, code from two revisions), e.g.
    `org.apache.hadoop.fs.TestTrash.testTrashEmptier`.
  * The project almost determines the label: only 5 of 22 projects have tests of both classes;
    Oozie alone contributes 856 flaky and 0 non-flaky tests; 1,145 flaky tests come from projects
    without any non-flaky test. A model that sees *only the project name* reaches F1 = 0.90.

## 2. `processed/pinto_project_matched.csv` — our corrected variant (2,195 tests)

Same 1,402 flaky tests. The non-flaky tests are drawn (seed 0) from Pinto's own pool of non-flaky
tests **of the same project**: one per flaky test where the pool allows it (Oozie's pool has only
314 non-flaky tests, Orbit's none), giving 793 non-flaky tests. Tests listed as flaky are never used
as non-flaky. With this design the project name alone is useless (MCC ≈ 0), so the model has to learn
something about the test itself. `subset` = `flaky` / `nonflaky_same_project`.

## 3. `processed/pinto_nonflaky_pool.csv.gz` — all 44,827 non-flaky test methods

Every non-flaky test method Pinto et al. extracted (the pool the balanced sample was drawn from).
`in_balanced_sample` marks the 1,402 used in file 1. Used to build file 2 and for experiment E3.

## 4. `processed/flakeflagger.csv.gz` — FlakeFlagger (21,661 tests, 802 flaky)

Alshammari et al. (ICSE 2021) re-ran the test suites of 23 projects **10,000 times**. Labels from
`FlakeFlagger_filtered_dataset.csv`; code from `Flakify_FlakeFlagger_dataset.csv` (232 tests have no
code and are skipped where code is needed). Many projects overlap with Pinto's, which is what makes
the rare-failure check (E3) possible. The flaky share (3.7%) is realistic, unlike the balanced 50%.

## 5. `processed/idoft_external.csv` — IDoFT (3,794 tests, 3,207 flaky)

Tests with code from the Flakify replication package, joined with the `Category` column of IDoFT's
`pr-data.csv` (on project + class + method). Extra columns:

* `idoft_category`: raw IDoFT category, e.g. `ID`, `OD-Vic`, `NOD`, `NDOD;TD` (several = joined by `;`)
* `root_cause_group`: our grouping, used in E4:

| group | IDoFT categories | meaning |
|---|---|---|
| implementation-dependent | ID | depends on unspecified library behaviour, e.g. HashMap order (found by NonDex) |
| order-dependent | OD, OD-Vic, OD-Brit | outcome depends on which tests ran before it (found by iDFlakies) |
| non-deterministic | NOD, NDOD, NDOI, TD, TZD, UD | fails at random even in a fixed order (async, concurrency, time, ...) |
| non-idempotent-outcome | NIO | passes the first run, fails when re-run in the same JVM (self-polluting state) |
| mixed | several groups | excluded from E4 |

54 flaky tests have no IDoFT category match (empty) and are excluded from E4.

## 6. `processed/flakycat_rootcause.csv` — FlakyCat (451 flaky tests)

Akli et al. (AST 2023). Each flaky test was categorised **by hand** with the Luo et al. (2014)
root-cause taxonomy. Columns `category` (13 original categories) and `category_7`, which keeps the
six categories with ≥ 30 tests and merges the rest into `Other`:

| category_7 | tests | original categories merged |
|---|---|---|
| Async wait | 125 | |
| Test order dependency | 103 | |
| Unordered collections | 51 | |
| Other | 51 | Randomness 17, Test case timeout 14, Resource leak 10, Too restrictive range 3, Floating point 3, Platform dependency 2, I/O 2 |
| Concurrency | 48 | |
| Time | 42 | |
| Network | 31 | |

`project` is the part of the test id before the first dot (used for cross-project splits).

## Reading the data

```python
import pandas as pd
df = pd.read_csv("data/processed/pinto_balanced.csv", keep_default_na=False)
print(df.groupby(["project", "label"]).size().unstack(fill_value=0))
print(df.loc[0, "code"])
```
