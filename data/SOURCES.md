# Data sources and provenance

Everything in `data/processed/` is derived by `scripts/build_datasets.py` from four public research
repositories, cloned at the commits below by `scripts/fetch_sources.sh`. We did not add, edit or
re-label anything by hand. Every row can be traced back to a file or CSV row in one of them.

| Repository | Commit | What we take from it | Paper |
|---|---|---|---|
| [damorimRG/msr4flakiness](https://github.com/damorimRG/msr4flakiness) | `7b68ddf3ba3ec7f23c0de77e42d5837e39113345` | `deflaker/samples_flaky/test_cases/` (1,402 flaky test methods), `deflaker/samples_nonflaky/test_cases_sampled/` (the 1,402 non-flaky tests of the balanced dataset), `deflaker/samples_nonflaky/test_cases/` (44,827 non-flaky test methods), `deflaker/historical_rerun_flaky_tests.csv` and `deflaker/reruns/*-100/nonflaky_list.txt` (project of each test) | Pinto, Miranda, Dissanayake, d'Amorim, Treude, Bertolino. *What is the Vocabulary of Flaky Tests?* MSR 2020 |
| [uOttawa-Nanda-Lab/Flakify](https://github.com/uOttawa-Nanda-Lab/Flakify) | `3b726f44d5ce5dffc9b190327bc0b95d557c5c6a` | `dataset/FlakeFlagger/FlakeFlagger_filtered_dataset.csv` (labels from 10,000 reruns) and `Flakify_FlakeFlagger_dataset.csv` (test code); `dataset/IDoFT/Flakify_IDoFT_dataset.csv` (IDoFT tests with code) | Fatima, Ghaleb, Briand. *Flakify*, IEEE TSE 2022; Alshammari, Morris, Hilton, Bell. *FlakeFlagger*, ICSE 2021 |
| [TestingResearchIllinois/idoft](https://github.com/TestingResearchIllinois/idoft) | `4903dc9233eead4e4191c66f9ed0b14eea091052` | `pr-data.csv`, column `Category` (ID, OD, NOD, NIO, ...) | Illinois Dataset of Flaky Tests (Lam et al., iDFlakies, ICST 2019; Gyori et al., NonDex) |
| [serval-uni-lu/FlakyCat](https://github.com/serval-uni-lu/FlakyCat) | `43a99748ada4552ea28ba0b657c41c58004bf0a4` | `data/test_files_v0/*.txt`: 451 flaky test methods; the category is in the file name (`<test>@<category>.txt`) | Akli, Haben, Habchi, Papadakis, Le Traon. *FlakyCat: Predicting Flaky Tests Categories using Few-Shot Learning*, AST 2023 |

The category scheme in FlakyCat follows Luo, Hariri, Eloussi, Marinov. *An Empirical Analysis of
Flaky Tests*, FSE 2014. FlakyCat's labels were assigned by hand by its authors from fixing commits
and issue reports (see FlakyCat's `data/Dataset_informations.xlsx`).

The upstream repositories are kept in `external/` (git-ignored) and can be fetched again at any time:

```bash
bash scripts/fetch_sources.sh      # ~450 MB, pinned commits
python scripts/build_datasets.py   # rebuilds data/processed/ byte-for-byte
```
