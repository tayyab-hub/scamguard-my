"""Measure the Message engine in this checkout on the English test split and challenge v2-v5.

Usage: python evaluate_all_sets.py <output.json> [v5.csv]
AI review and phishing feed off, network blocked. Aggregate rates only.
"""

import csv
import json
import re
import socket
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
ROOT = Path(__file__).resolve().parents[2]


def blocked(*_args, **_kwargs):
    raise AssertionError("network access attempted")


socket.socket.connect = blocked
socket.getaddrinfo = blocked

from app.core.config import Settings  # noqa: E402
from app.ml.engine import build_message_engine  # noqa: E402
from app.ml.fusion import FUSION_VERSION  # noqa: E402
from app.ml.rules import RULES_VERSION  # noqa: E402
from app.phone_intelligence.engine import PhoneIntelligenceEngine  # noqa: E402
from app.url_intelligence.engine import build_url_engine  # noqa: E402

settings = Settings(
    _env_file=None, app_env="test", ai_review_enabled=False, phishing_feed_enabled=False
)
engine = build_message_engine(settings)
engine.attach_engines(build_url_engine(settings), PhoneIntelligenceEngine())
WARN, ELEV = {"CAUTION", "ELEVATED", "HIGH"}, {"ELEVATED", "HIGH"}


def score(rows):
    out = {}
    for label in ("SCAM", "LEGITIMATE", "SPAM"):
        texts = [t for t, lab, _ in rows if lab == label]
        levels = [str(engine.analyse(t).risk_level).split(".")[-1] for t in texts]
        out[label] = dict(
            n=len(texts),
            warned_pct=round(100 * sum(v in WARN for v in levels) / len(texts), 1),
            elevated_pct=round(100 * sum(v in ELEV for v in levels) / len(texts), 1),
        )
    return out


def english_test():
    source = ROOT / "data/raw/mendeley_sms_phishing_v1/source/Dataset_5971.csv"
    with source.open(encoding="utf-8-sig", newline="") as handle:
        src = list(csv.DictReader(handle))
    with (ROOT / "data/processed/message_split_manifest_v1.csv").open() as handle:
        manifest = [r for r in csv.DictReader(handle) if r["split"] == "test"]
    return [(src[int(r["source_row"]) - 2]["TEXT"].strip(), r["label"], "en") for r in manifest]


def challenge(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return [(r["text"], r["label"], r["language"]) for r in csv.DictReader(handle)]


sets = {"english_test": english_test()}
for name in ("v2", "v3", "v4"):
    folder = ROOT / f"data/challenge_{name}"
    sets[name] = challenge(next(folder.glob("*.csv")))
if len(sys.argv) > 2:
    sets["v5"] = challenge(sys.argv[2])
result = {"rules": RULES_VERSION, "fusion": FUSION_VERSION}
result.update({name: score(rows) for name, rows in sets.items()})
Path(sys.argv[1]).write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result))
