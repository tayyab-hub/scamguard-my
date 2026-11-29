"""Single-use evaluation of the current Message engine on a sealed challenge CSV.

Usage: python evaluate_sealed_v5.py <csv> <label> <output.json>
Builds the engines as app.main does (URL and Phone attached), AI review and the phishing feed
off, network blocked. Prints and saves aggregate rates only (no message text).
"""

import csv
import json
import socket
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def blocked(*_args, **_kwargs):
    raise AssertionError("network access attempted")


socket.socket.connect = blocked
socket.getaddrinfo = blocked

import app  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.ml.engine import build_message_engine  # noqa: E402
from app.ml.fusion import FUSION_VERSION  # noqa: E402
from app.ml.rules import RULES_VERSION  # noqa: E402
from app.phone_intelligence.engine import PhoneIntelligenceEngine  # noqa: E402
from app.url_intelligence.engine import build_url_engine  # noqa: E402

assert "worktrees" in app.__file__, app.__file__
settings = Settings(
    _env_file=None, app_env="test", ai_review_enabled=False, phishing_feed_enabled=False
)
message = build_message_engine(settings)
message.attach_engines(build_url_engine(settings), PhoneIntelligenceEngine())

WARN = {"CAUTION", "ELEVATED", "HIGH"}
ELEV = {"ELEVATED", "HIGH"}
groups = defaultdict(lambda: {"n": 0, "warned": 0, "elevated": 0})
with open(sys.argv[1], encoding="utf-8", newline="") as handle:
    rows = list(csv.DictReader(handle))
for row in rows:
    level = str(message.analyse(row["text"]).risk_level).split(".")[-1]
    keys = [row["label"], f"{row['label']}|{row['language']}"]
    keys.append(f"{row['label']}|{'ms_mixed' if row['language'] != 'en' else 'en'}")
    plain = row["contains_link"] != "true" and row["contains_phone"] != "true"
    keys.append(f"{row['label']}|{'no_link_no_phone' if plain else 'link_or_phone'}")
    for key in keys:
        groups[key]["n"] += 1
        groups[key]["warned"] += level in WARN
        groups[key]["elevated"] += level in ELEV
result = {
    "label": sys.argv[2],
    "rules_version": RULES_VERSION,
    "fusion_version": FUSION_VERSION,
    "rows": len(rows),
    "groups": {
        k: {**v, "warned_pct": round(100 * v["warned"] / v["n"], 1),
            "elevated_pct": round(100 * v["elevated"] / v["n"], 1)}
        for k, v in sorted(groups.items())
    },
}
Path(sys.argv[3]).write_text(json.dumps(result, indent=2), encoding="utf-8")
for key in ["SCAM", "LEGITIMATE", "SPAM", "SCAM|ms_mixed", "SCAM|no_link_no_phone",
            "LEGITIMATE|ms_mixed"]:
    g = result["groups"][key]
    print(f"{key:24} n={g['n']:3} warned={g['warned_pct']:5}% elevated+={g['elevated_pct']:5}%")
