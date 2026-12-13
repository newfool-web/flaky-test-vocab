"""Demo: predict whether a Java test method is flaky and, if so, its most likely root cause.

    python predict.py examples/AsyncWaitExample.java
    python predict.py --code "public void testX() { Thread.sleep(500); assertTrue(done); }"

Both models are logistic regressions on the test's vocabulary, trained on the fly (a few seconds):
  flakiness  : Pinto et al. data, project-matched variant (data/processed/pinto_project_matched.csv)
  root cause : FlakyCat manual categories (data/processed/flakycat_rootcause.csv)
The words that pushed each decision are printed, so the prediction can be checked by a person.
Remember the evaluation (results/): on projects never seen in training, the flaky/non-flaky
score is close to chance; treat the output as a hint, not a verdict.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np

from flakyvocab import load, make_model, tokenize


def explain(model, code: str, class_index: int, k: int = 6) -> list[str]:
    vec, tfidf, clf = model.named_steps["bow"], model.named_steps["tfidf"], model.named_steps["clf"]
    x = tfidf.transform(vec.transform([code])).toarray()[0]
    coef = clf.coef_[class_index] if clf.coef_.shape[0] > 1 else clf.coef_[0]
    contrib = x * coef
    names = vec.get_feature_names_out()
    idx = [i for i in np.argsort(contrib)[::-1][:k] if contrib[i] > 0]
    return [names[i] for i in idx]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="file containing one Java test method")
    ap.add_argument("--code", help="test source code given inline")
    a = ap.parse_args()
    if not (a.file or a.code):
        ap.error("give a file or --code")
    code = a.code or Path(a.file).read_text(encoding="utf-8", errors="replace")
    if not tokenize(code):
        sys.exit("no identifiers found in the input")

    pm = load("pinto_project_matched")
    flaky_model = make_model("logistic_regression").fit(pm.code, pm.label)
    p = flaky_model.predict_proba([code])[0, 1]
    print(f"P(flaky) = {p:.2f}  ->  {'FLAKY' if p >= 0.5 else 'not flaky'}")
    print("  words pushing towards flaky:", ", ".join(explain(flaky_model, code, 0)) or "-")

    fc = load("flakycat")
    rc_model = make_model("logistic_regression", class_weight="balanced").fit(fc.code, fc.category_7)
    probs = rc_model.predict_proba([code])[0]
    classes = rc_model.named_steps["clf"].classes_
    print("Most likely root cause, if flaky:")
    for i in np.argsort(probs)[::-1][:3]:
        print(f"  {classes[i]:<24} {probs[i]:.2f}   evidence: {', '.join(explain(rc_model, code, i, 5)) or '-'}")


if __name__ == "__main__":
    main()
