#!/usr/bin/env bash
# Clone the four upstream research repositories into external/ at the exact commits we used.
# msr4flakiness contains file names that are invalid on Windows, so it is cloned without a
# working tree; build_datasets.py reads the pinned commit through `git archive`.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p external
if [ ! -d external/msr4flakiness/.git ]; then
  git clone --no-checkout https://github.com/damorimRG/msr4flakiness.git external/msr4flakiness
fi
git -C external/msr4flakiness cat-file -e 7b68ddf3ba3ec7f23c0de77e42d5837e39113345^{commit}
pinned() {  # url dir sha
  [ -d "external/$2/.git" ] || git clone -q "$1" "external/$2"
  git -C "external/$2" checkout -q "$3"
  echo "$2 @ $(git -C "external/$2" rev-parse HEAD)"
}
# Flakify also has paths longer than Windows allows; we need only three CSV files from it.
[ -d external/Flakify/.git ] || git clone -q --no-checkout https://github.com/uOttawa-Nanda-Lab/Flakify.git external/Flakify
git -C external/Flakify checkout -q 3b726f44d5ce5dffc9b190327bc0b95d557c5c6a -- \
  dataset/FlakeFlagger/FlakeFlagger_filtered_dataset.csv \
  dataset/FlakeFlagger/Flakify_FlakeFlagger_dataset.csv \
  dataset/IDoFT/Flakify_IDoFT_dataset.csv
echo "Flakify @ 3b726f44d5ce5dffc9b190327bc0b95d557c5c6a (3 CSV files)"
pinned https://github.com/TestingResearchIllinois/idoft.git idoft   4903dc9233eead4e4191c66f9ed0b14eea091052
pinned https://github.com/serval-uni-lu/FlakyCat.git        FlakyCat 43a99748ada4552ea28ba0b657c41c58004bf0a4
echo "msr4flakiness @ 7b68ddf3ba3ec7f23c0de77e42d5837e39113345 (read via git archive)"
