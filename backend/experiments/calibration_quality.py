"""Test-split ECE (10 equal-width bins) and Brier score of the calibrated SCAM value (before policy
rules) for the fusion version in this checkout. Usage: python calibration_quality.py"""

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
ROOT = Path(__file__).resolve().parents[2]
from app.ml.classifier import MessageClassifier  # noqa: E402
from app.ml.fusion import FUSION_VERSION, calibrated_scam_score  # noqa: E402
from app.ml.rules import assess_rules  # noqa: E402

model = MessageClassifier(ROOT / "backend/app/ml/artifacts/message_tfidf_v3.json")
with (ROOT / "data/raw/mendeley_sms_phishing_v1/source/Dataset_5971.csv").open(
    encoding="utf-8-sig", newline=""
) as handle:
    src = list(csv.DictReader(handle))
with (ROOT / "data/processed/message_split_manifest_v1.csv").open() as handle:
    rows = [r for r in csv.DictReader(handle) if r["split"] == "test"]
pairs = []
for r in rows:
    text = src[int(r["source_row"]) - 2]["TEXT"].strip()
    p = calibrated_scam_score(model.predict(text), assess_rules(text))
    pairs.append((p, 1 if r["label"] == "SCAM" else 0))
bins = [[] for _ in range(10)]
for p, y in pairs:
    bins[min(int(p * 10), 9)].append((p, y))
ece = sum(
    len(b) / len(pairs) * abs(sum(p for p, _ in b) / len(b) - sum(y for _, y in b) / len(b))
    for b in bins
    if b
)
brier = sum((p - y) ** 2 for p, y in pairs) / len(pairs)
print(json.dumps({"fusion": FUSION_VERSION, "n": len(pairs), "ece_10_bins": round(ece, 5),
                  "brier": round(brier, 5)}))
