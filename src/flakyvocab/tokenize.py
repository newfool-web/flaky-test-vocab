"""Vocabulary extraction from Java test code, following Pinto et al. (2020).

Steps (applied to the raw text of one test method):
  1. take every identifier-like word  [A-Za-z_$][A-Za-z0-9_$]*  (identifiers, Java keywords,
     words in comments and string literals: Pinto et al. used the whole test text);
  2. split identifiers on '_' / '$' and at camelCase boundaries
     (waitForJobToFinish -> wait for job to finish, HTTPServer -> http server);
  3. lower-case, drop pure numbers and one-character pieces.
No stemming and no stop-word list: Java keywords (e.g. 'synchronized', 'new', 'throws') are
deliberately kept because Pinto et al. found keywords among the informative features.
"""
from __future__ import annotations

import re

_WORD = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")


def split_identifier(word: str) -> list[str]:
    parts: list[str] = []
    for chunk in re.split(r"[_$]+", word):
        parts.extend(_CAMEL.findall(chunk))
    return [p.lower() for p in parts if len(p) > 1 and not p.isdigit()]


def tokenize(code: str) -> list[str]:
    tokens: list[str] = []
    for word in _WORD.findall(code or ""):
        tokens.extend(split_identifier(word))
    return tokens
