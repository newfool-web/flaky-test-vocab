"""Build the processed datasets in data/processed/ from the pinned upstream repositories.

Upstream repositories are cloned into external/ by scripts/fetch_sources.sh (pinned commits,
see data/SOURCES.md). Every row written here can be traced back to a file or CSV row in one of
those repositories; no label is invented or edited by us.

Outputs
-------
data/processed/pinto_balanced.csv        Pinto et al. (2020) balanced dataset: 1,402 flaky + 1,402 non-flaky
data/processed/pinto_project_matched.csv  our corrected variant: same flaky tests, non-flaky drawn from the same projects
data/processed/pinto_nonflaky_pool.csv.gz all 44,8xx non-flaky test methods Pinto extracted (sampling pool)
data/processed/flakeflagger.csv.gz        FlakeFlagger (10,000 reruns) labels + code, largely the same projects
data/processed/idoft_external.csv        IDoFT tests with source code (via Flakify) + IDoFT category
data/processed/flakycat_rootcause.csv    FlakyCat: 451 flaky tests manually labelled with Luo et al. root causes
"""
from __future__ import annotations

import csv
import io
import re
import subprocess
import sys
import tarfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "external"
OUT = ROOT / "data" / "processed"
GZ = {"method": "gzip", "mtime": 0}  # fixed gzip timestamp -> byte-identical rebuilds
MSR4FLAKINESS_SHA = "7b68ddf3ba3ec7f23c0de77e42d5837e39113345"  # pinned, see data/SOURCES.md


# --------------------------------------------------------------------------------------------
# Pinto et al. (msr4flakiness). The repository contains file names that are invalid on Windows,
# so we read it through `git archive` instead of a checkout.
# --------------------------------------------------------------------------------------------
def read_msr4flakiness() -> dict[str, bytes]:
    repo = EXT / "msr4flakiness"
    raw = subprocess.run(
        ["git", "-c", "core.protectNTFS=false", "archive", MSR4FLAKINESS_SHA, "deflaker"],
        cwd=repo, check=True, capture_output=True,
    ).stdout
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for m in tar.getmembers():
            if m.isfile():
                files[m.name] = tar.extractfile(m).read()
    return files


def decode(b: bytes) -> str:
    return b.decode("utf-8", errors="replace")


# Same project under two names in DeFlaker's lists (Tachyon was renamed Alluxio in 2016).
PROJECT_ALIASES = {"handlebars": "handlebars.java", "tachyon": "alluxio"}


def build_pinto(files: dict[str, bytes]) -> pd.DataFrame:
    # --- project of every test --------------------------------------------------------------
    # Flaky tests: deflaker/historical_rerun_flaky_tests.csv (Project, sha, Test class, Test method)
    hist = pd.read_csv(io.BytesIO(files["deflaker/historical_rerun_flaky_tests.csv"]), encoding="utf-8-sig")
    test2proj: dict[str, str] = {}
    for r in hist.itertuples(index=False):
        test2proj.setdefault(f"{r[2]}.{r[3]}", str(r[0]).lower())
    # Non-flaky tests: deflaker/reruns/<project>-100/nonflaky_list.txt (tests that passed all 100 runs)
    rerun_proj: dict[str, str] = {}
    for name, blob in files.items():
        m = re.match(r"deflaker/reruns/(.+)-100/nonflaky_list\.txt$", name)
        if m:
            for line in decode(blob).splitlines():
                line = line.strip()
                if line:
                    rerun_proj.setdefault(line, m.group(1).lower())

    # class-prefix fallback: map a test class to the project that owns other tests of that class
    cls2proj: dict[str, str] = {}
    for t, p in {**rerun_proj, **test2proj}.items():
        cls2proj.setdefault(t.rsplit(".", 1)[0], p)

    # fallback: the longest package prefix (4, 3, 2 or 1 segments) that belongs to exactly one project
    pkg2proj: dict[str, set[str]] = {}
    for t, p in {**rerun_proj, **test2proj}.items():
        segs = t.split(".")
        for k in (1, 2, 3, 4):
            pkg2proj.setdefault(".".join(segs[:k]), set()).add(PROJECT_ALIASES.get(p, p))
    # last resort: top-level package equals a project name in DeFlaker's project list (e.g. alluxio.*)
    plist = pd.read_csv(io.BytesIO(files["deflaker/historical_projects.csv"]))
    known_projects = {str(n).lower() for n in plist["Project Name"]}

    def project_of(test_id: str) -> str:
        base = re.sub(r"\[.*\]$", "", test_id)  # parameterised tests: name[params]
        segs = base.split(".")
        if base in test2proj:
            p = test2proj[base]
        elif base in rerun_proj:
            p = rerun_proj[base]
        elif base.rsplit(".", 1)[0] in cls2proj:
            p = cls2proj[base.rsplit(".", 1)[0]]
        else:
            p = "unknown"
            for k in (4, 3, 2, 1):
                cands = pkg2proj.get(".".join(segs[:k]), set())
                if len(cands) == 1:
                    p = next(iter(cands))
                    break
            if p == "unknown" and segs[0].lower() in known_projects:
                p = segs[0].lower()
        return PROJECT_ALIASES.get(p, p)

    rows = []
    flaky_dir = "deflaker/samples_flaky/test_cases/"
    for name, blob in files.items():
        if name.startswith(flaky_dir):
            tid = name[len(flaky_dir):]
            rows.append((tid, project_of(tid), 1, "flaky", decode(blob)))
    # Balanced non-flaky sample used by Pinto et al.: test_cases_sampled/ (top level)
    samp_dir = "deflaker/samples_nonflaky/test_cases_sampled/"
    sampled = {n[len(samp_dir):]: b for n, b in files.items()
               if n.startswith(samp_dir) and "/" not in n[len(samp_dir):]}
    tokdir = samp_dir + "tokens/"
    tok_names = {n[len(tokdir):] for n in files if n.startswith(tokdir)}
    for tid, blob in sampled.items():
        # 3 files in the folder have no token file, i.e. were not part of the balanced dataset
        if tid in tok_names:
            rows.append((tid, project_of(tid), 0, "nonflaky_sampled", decode(blob)))
    bal = pd.DataFrame(rows, columns=["test_id", "project", "label", "subset", "code"])
    bal = bal.sort_values(["label", "project", "test_id"], ascending=[False, True, True]).reset_index(drop=True)

    pool_dir = "deflaker/samples_nonflaky/test_cases/"
    pool = pd.DataFrame(
        [(n[len(pool_dir):], project_of(n[len(pool_dir):]), 0, decode(b))
         for n, b in files.items() if n.startswith(pool_dir)],
        columns=["test_id", "project", "label", "code"],
    ).sort_values(["project", "test_id"]).reset_index(drop=True)
    pool["in_balanced_sample"] = pool["test_id"].isin(set(bal.loc[bal.label == 0, "test_id"]))
    return bal, pool


def build_project_matched(bal: pd.DataFrame, pool: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Our corrected variant of Pinto's dataset: keep all 1,402 flaky tests, but draw the non-flaky
    tests from the SAME projects (up to one non-flaky per flaky test, as many as the pool allows).
    In the original sample the project alone almost determines the label (see results/)."""
    flaky = bal[bal.label == 1]
    flaky_ids = set(flaky.test_id)
    cand = pool[~pool.test_id.isin(flaky_ids)]
    parts = [flaky.drop(columns="subset").assign(subset="flaky")]
    for proj, n in flaky.project.value_counts().sort_index().items():
        c = cand[cand.project == proj]
        k = min(n, len(c))
        if k:
            parts.append(c.sample(n=k, random_state=seed)[["test_id", "project", "label", "code"]]
                         .assign(subset="nonflaky_same_project"))
    return pd.concat(parts, ignore_index=True)


# --------------------------------------------------------------------------------------------
# FlakeFlagger (Alshammari et al., ICSE 2021): labels from 10,000 reruns, distributed by Flakify
# --------------------------------------------------------------------------------------------
def build_flakeflagger() -> pd.DataFrame:
    ff = pd.read_csv(EXT / "Flakify/dataset/FlakeFlagger/FlakeFlagger_filtered_dataset.csv")
    out = pd.DataFrame({
        "test_id": ff["class_name"].astype(str) + "." + ff["method_name"].astype(str),
        "project": ff["project"].astype(str).str.lower(),
        "label": ff["flaky"].astype(int),
        "_cls": ff["class_name"].astype(str).str.rsplit(".", n=1).str[-1],
        "_m": ff["method_name"].astype(str),
    })
    # test source code (extracted by the Flakify authors), joined on project + simple class + method
    code = pd.read_csv(EXT / "Flakify/dataset/FlakeFlagger/Flakify_FlakeFlagger_dataset.csv",
                       usecols=["project", "class_name", "test_name", "full_code"])
    code["project"] = code["project"].astype(str).str.lower()
    code = code.dropna(subset=["full_code"]).drop_duplicates(["project", "class_name", "test_name"])
    out = out.merge(code, how="left", left_on=["project", "_cls", "_m"],
                    right_on=["project", "class_name", "test_name"])
    out = out.rename(columns={"full_code": "code"})[["test_id", "project", "label", "code"]]
    out["code"] = out["code"].fillna("")
    return out.drop_duplicates("test_id").sort_values(["project", "test_id"]).reset_index(drop=True)


# --------------------------------------------------------------------------------------------
# IDoFT (Illinois Dataset of Flaky Tests): source code from Flakify, category from idoft/pr-data.csv
# --------------------------------------------------------------------------------------------
IDOFT_GROUP = {  # IDoFT category -> coarse root-cause group (see data/README.md)
    "OD": "order-dependent", "OD-Vic": "order-dependent", "OD-Brit": "order-dependent",
    "ID": "implementation-dependent",
    "NOD": "non-deterministic", "NDOD": "non-deterministic", "NDOI": "non-deterministic",
    "TD": "non-deterministic", "TZD": "non-deterministic", "UD": "non-deterministic",
    "NIO": "non-idempotent-outcome",
}


def build_idoft() -> pd.DataFrame:
    fk = pd.read_csv(EXT / "Flakify/dataset/IDoFT/Flakify_IDoFT_dataset.csv")
    pr = pd.read_csv(EXT / "idoft/pr-data.csv")
    pr["project"] = pr["Project URL"].str.rstrip("/").str.split("/").str[-1]
    fq = pr["Fully-Qualified Test Name (packageName.ClassName.methodName)"].astype(str)
    fq = fq.str.replace(r"\[.*\]$", "", regex=True)
    pr["method"] = fq.str.rsplit(".", n=1).str[-1]
    pr["cls"] = fq.str.rsplit(".", n=1).str[0].str.rsplit(".", n=1).str[-1]
    pr["fq_class"] = fq.str.rsplit(".", n=1).str[0]
    cats = (pr.groupby(["project", "cls", "method"])
              .agg(category=("Category", lambda s: ";".join(sorted(set(";".join(s.astype(str)).split(";"))))),
                   fq_class=("fq_class", "first"))
              .reset_index())
    df = fk.merge(cats, how="left", left_on=["project", "class_name", "test_name"],
                  right_on=["project", "cls", "method"])

    def group(cat):
        if not isinstance(cat, str):
            return ""
        gs = {IDOFT_GROUP.get(c, "other") for c in cat.split(";")}
        return gs.pop() if len(gs) == 1 else "mixed"

    out = pd.DataFrame({
        "test_id": df["project"] + ":" + df["class_name"] + "." + df["test_name"],
        "project": df["project"].str.lower(),
        "label": df["flaky"].astype(int),
        "idoft_category": df["category"].fillna(""),
        "root_cause_group": df["category"].map(group),
        "code": df["full_code"].astype(str),
    })
    out.loc[out.label == 0, ["idoft_category", "root_cause_group"]] = ""
    return out.drop_duplicates("test_id").reset_index(drop=True)


# --------------------------------------------------------------------------------------------
# FlakyCat (Akli et al., AST 2023): manually categorised flaky tests, file name = <id>@<category>.txt
# --------------------------------------------------------------------------------------------
LUO_CANON = {
    "async wait": "Async wait", "test order dependency": "Test order dependency",
    "unordered collections": "Unordered collections", "concurrency": "Concurrency",
    "time": "Time", "network": "Network", "randomness": "Randomness",
    "test case timeout": "Test case timeout", "resource leak": "Resource leak",
    "too restrictive range": "Too restrictive range",
    "floating point operations": "Floating point operations",
    "platform dependency": "Platform dependency", "i_o": "I/O",
}
MAIN_CLASSES = ["Async wait", "Test order dependency", "Unordered collections", "Concurrency", "Time", "Network"]


def build_flakycat() -> pd.DataFrame:
    rows = []
    for f in sorted((EXT / "FlakyCat/data/test_files_v0").glob("*.txt")):
        tid, cat = f.stem.rsplit("@", 1)
        cat = LUO_CANON[cat.strip().lower()]
        rows.append({
            "test_id": tid,
            "project": tid.split(".", 1)[0].lower(),
            "category": cat,
            "category_7": cat if cat in MAIN_CLASSES else "Other",
            "code": f.read_text(encoding="utf-8", errors="replace"),
        })
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = read_msr4flakiness()
    bal, pool = build_pinto(files)
    bal.to_csv(OUT / "pinto_balanced.csv", index=False, quoting=csv.QUOTE_NONNUMERIC)
    pool.to_csv(OUT / "pinto_nonflaky_pool.csv.gz", index=False, quoting=csv.QUOTE_NONNUMERIC, compression=GZ)
    pm = build_project_matched(bal, pool)
    pm.to_csv(OUT / "pinto_project_matched.csv", index=False, quoting=csv.QUOTE_NONNUMERIC)
    print(f"pinto_project_matched {len(pm):>4} rows  flaky={pm.label.sum()}  non-flaky={int((pm.label==0).sum())}")
    ff = build_flakeflagger()
    ff.to_csv(OUT / "flakeflagger.csv.gz", index=False, quoting=csv.QUOTE_NONNUMERIC, compression=GZ)
    idoft = build_idoft()
    idoft.to_csv(OUT / "idoft_external.csv", index=False, quoting=csv.QUOTE_NONNUMERIC)
    fc = build_flakycat()
    fc.to_csv(OUT / "flakycat_rootcause.csv", index=False, quoting=csv.QUOTE_NONNUMERIC)

    print(f"pinto_balanced      {len(bal):>6} rows  flaky={bal.label.sum()}  unknown project={(bal.project=='unknown').sum()}")
    print(f"pinto_nonflaky_pool {len(pool):>6} rows  unknown project={(pool.project=='unknown').sum()}")
    print(f"flakeflagger         {len(ff):>6} rows  flaky={ff.label.sum()}  with code={(ff.code!='').sum()}")
    print(f"idoft_external      {len(idoft):>6} rows  flaky={idoft.label.sum()}  "
          f"flaky w/o category={((idoft.label==1)&(idoft.idoft_category=='')).sum()}")
    print(f"flakycat_rootcause  {len(fc):>6} rows")
    print(idoft.loc[idoft.label == 1, "root_cause_group"].value_counts().to_string())
    print(fc["category_7"].value_counts().to_string())


if __name__ == "__main__":
    sys.exit(main())
