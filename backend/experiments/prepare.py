# Build and cache the per-row components for every evaluation set (runtime model v3 for the test
# split and challenge sets, out-of-fold v3-recipe model for development rows, embedded link/phone
# checks for all), and verify that the experiment pipeline reproduces engine.analyse exactly.

from __future__ import annotations

import sys
import time
from collections import Counter

import mexp as M


def datasets():
    return {
        "dev": M.development_rows(),
        "test": M.test_rows(),
        "v2": M.challenge_rows(2),
        "v3": M.challenge_rows(3),
        "v4": M.challenge_rows(4),
    }


def components(name: str, rows: list[dict]):
    texts = [r["text"] for r in rows]
    embedded = M.embedded_for(name, texts)
    if name == "dev":
        classifications = M.oof_classifications(rows)
    else:
        classifications = M.runtime_classifications(texts)
    M.annotate_links(rows, embedded)
    return classifications, embedded


def main() -> None:
    from app.core.config import Settings
    from app.ml.engine import build_message_engine

    engine = build_message_engine(Settings(persistence_enabled=False, ai_review_enabled=False))
    e = M.engines()
    engine.attach_engines(e["url"], e["phone"])
    for name, rows in datasets().items():
        start = time.time()
        classifications, embedded = components(name, rows)
        outcomes = M.run_all(rows, classifications, embedded)
        if name != "dev":
            live = [str(engine.analyse(r["text"]).risk_level) for r in rows]
            mismatch = sum(a != o.level for a, o in zip(live, outcomes, strict=True))
            print(f"{name}: {len(rows)} rows, mismatches vs engine.analyse = {mismatch}")
            if mismatch:
                sys.exit("pipeline does not reproduce the live engine")
        print(name, dict(Counter(r["origin"] for r in rows)), f"{time.time() - start:.1f}s")
        print(" ", M.summary(outcomes, rows)["all"])


if __name__ == "__main__":
    main()
