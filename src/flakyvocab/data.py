"""Loaders for the processed datasets (built by scripts/build_datasets.py)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = RESULTS / "figures"

FILES = {
    "pinto_balanced": "pinto_balanced.csv",
    "pinto_project_matched": "pinto_project_matched.csv",
    "pinto_nonflaky_pool": "pinto_nonflaky_pool.csv.gz",
    "flakeflagger": "flakeflagger.csv.gz",
    "idoft": "idoft_external.csv",
    "flakycat": "flakycat_rootcause.csv",
}


def load(name: str) -> pd.DataFrame:
    df = pd.read_csv(PROCESSED / FILES[name], keep_default_na=False)
    if "label" in df:
        df["label"] = df["label"].astype(int)
    return df
