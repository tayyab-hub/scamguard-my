# Task 6 (bounded check): why does the URL engine warn on genuine links with an ordinary path?
# Reproduces the 2,000-row robustness slice of backend/scripts/evaluate_url_upgrade.py (same seed
# and paths) and attributes each Caution+ to its cause: weak structural evidence (by category) or
# the host-only model leaning to phishing. Also lists the genuine links in the message sets.

from __future__ import annotations

import json
import random
import sys
from collections import Counter

import mexp as M

sys.path.insert(0, str(M.WORKTREE_BACKEND / "scripts"))
from evaluate_url_upgrade import PATHS, test_rows  # noqa: E402

from app.url_intelligence.engine import host_only_url  # noqa: E402
from app.url_intelligence.fusion import HOST_MODEL_LEANING, phishing_strength  # noqa: E402
from app.url_intelligence.parsing import parse_url  # noqa: E402
from app.url_intelligence.rules import assess_rules  # noqa: E402


def cause(engine, link: str) -> tuple[str, str, list[str]]:
    result = engine.analyse(link)
    url = parse_url(link)
    evidence = assess_rules(url)
    weak = sorted({e.category for e in evidence if e.severity == "WEAK"})
    meaningful = sorted({e.category for e in evidence if e.severity == "MEANINGFUL"})
    strength = phishing_strength(engine.classifier.predict(host_only_url(url)))
    if result.risk_level == "LOW":
        return result.risk_level, "-", weak
    if meaningful:
        return result.risk_level, "meaningful:" + "+".join(meaningful), weak
    if weak and strength is not None and strength >= HOST_MODEL_LEANING:
        return result.risk_level, "weak+host_model", weak
    if weak:
        return result.risk_level, "weak_only:" + "+".join(weak), weak
    return result.risk_level, "host_model_only", weak


def main() -> None:
    engine = M.engines()["url"]
    rows = test_rows()
    generator = random.Random(20261106)
    legitimate = [url for url, label in rows if label == "LEGITIMATE"]
    sample = generator.sample(legitimate, 2000)
    levels, causes, bare_levels = Counter(), Counter(), Counter()
    per_path: dict[str, Counter] = {}
    for url in sample:
        path = generator.choice(PATHS)
        level, why, _ = cause(engine, url.rstrip("/") + path)
        levels[level] += 1
        bare_levels[engine.analyse(url).risk_level] += 1
        per_path.setdefault(path, Counter())[level in M.WARN] += 1
        if level in M.WARN:
            causes[why] += 1
    phishing = [url for url, label in rows if label == "PHISHING"]
    phish_levels, phish_causes = Counter(), Counter()
    for u in phishing:
        level, why, _ = cause(engine, u)
        phish_levels[level] += 1
        if level == "CAUTION":
            phish_causes[why.split(":")[0] if not why.startswith("weak_only") else why] += 1
    report = {
        "legitimate_with_path_levels": dict(levels),
        "legitimate_with_path_warned": round(sum(levels[k] for k in M.WARN) / 2000, 4),
        "same_hosts_bare_levels": dict(bare_levels),
        "warned_causes": dict(causes.most_common()),
        "warned_share_by_path": {
            p: round(c[True] / (c[True] + c[False]), 3) for p, c in sorted(per_path.items())
        },
        "phishing_test_levels": dict(phish_levels),
        "phishing_caution_causes": dict(phish_causes.most_common(12)),
    }
    print(json.dumps(report, indent=1))
    (M.ROOT / "docs/experiments/url_path_check_2026-11-29.json").write_text(
        json.dumps(report, indent=1) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
