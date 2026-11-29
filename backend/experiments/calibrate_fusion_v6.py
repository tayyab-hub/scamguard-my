# Fit the message-fusion-v6 calibrator: the calibrate_message_fusion_v5.py recipe unchanged (same
# development rows, same 5-fold grouped out-of-fold model-v3-recipe probabilities, same logistic
# calibrator, same fixed bands) with rule scores from message-rules-v5. Adds the model-only
# Caution edge chosen on development data by evaluate_candidates.py (pre-stated rule: the largest
# grid value whose development scam-warned cost is at most 0.5 point).
#
# Run with MEXP_BACKEND pointing at a backend copy that already contains rules v5, e.g.
#   set MEXP_BACKEND=<copy>\backend
#   python calibrate_fusion_v6.py <copy>\backend\app\ml\artifacts\message_fusion_v6.json

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict

import mexp as M

R, F = M.R, M.F
MODEL_ONLY_CAUTION = 0.07  # chosen on development data, see message_experiments_2026-11-29.json
BANDS = {"HIGH": 0.70, "ELEVATED": 0.35, "CAUTION": 0.05}


def main() -> None:
    if R.RULES_VERSION != "message-rules-v5":
        sys.exit(f"needs rules v5, found {R.RULES_VERSION} in {M.BACKEND}")
    out = Path(sys.argv[1])
    rows = M.development_rows()
    classifications = M.oof_classifications(rows)
    x = np.array(
        [
            [
                F._logit(c.probabilities["SCAM"]),
                F._logit(c.probabilities["SPAM"]),
                R.assess_rules(row["text"]).score,
            ]
            for row, c in zip(rows, classifications, strict=True)
        ]
    )
    y = np.array([row["label"] == "SCAM" for row in rows])
    calibrator = LogisticRegression(C=1.0, max_iter=1000)
    cv = cross_val_predict(
        calibrator, x, y, cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=M.SEED),
        method="predict_proba",
    )[:, 1]
    calibrator.fit(x, y)
    model_sha = hashlib.sha256((M.BACKEND / "app/ml/artifacts/message_tfidf_v3.json").read_bytes())
    artifact = {
        "schema_version": 1,
        "fusion_version": "message-fusion-v6",
        "created_by": "backend/experiments/calibrate_fusion_v6.py",
        "random_seed": M.SEED,
        "model_artifact_sha256": model_sha.hexdigest(),
        "rules_version": R.RULES_VERSION,
        "target": "SCAM",
        "features": ["logit_scam", "logit_spam", "rule_score"],
        "coefficients": [round(float(c), 8) for c in calibrator.coef_[0]],
        "intercept": round(float(calibrator.intercept_[0]), 8),
        "thresholds": dict(BANDS),
        "model_only_caution": MODEL_ONLY_CAUTION,
        "band_meaning": (
            "Calibrated share of similar development messages (English SMS, their Malay/"
            "Manglish translations and written institutional notices) that were scams: "
            "HIGH >= 0.70, ELEVATED >= 0.35, CAUTION >= 0.05. A Caution resting on the model "
            "alone (no weighted rule indicator, no link or phone number) needs >= 0.07."
        ),
        "calibration_rows": len(rows),
    }
    out.write_bytes((json.dumps(artifact, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({k: artifact[k] for k in ("coefficients", "intercept", "rules_version")}))
    print("sha256", hashlib.sha256(out.read_bytes()).hexdigest())
    categories = Counter()
    for row, score in zip(rows, cv, strict=True):
        band = next((b for b in ("HIGH", "ELEVATED", "CAUTION") if score >= BANDS[b]), "LOW")
        categories[(row["label"], band)] += 1
    print("cross-validated development bands", dict(sorted(categories.items())))


if __name__ == "__main__":
    main()
