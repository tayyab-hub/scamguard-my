"""Compare the local Message engine with external contextual AI (Google Gemini) on synthetic sets.

Usage (worktree venv, from backend/):
    python experiments/evaluate_external_ai.py <set.csv> <label> <output.json> [--limit N]

Reads GEMINI_API_KEY (and optional GEMINI_MODEL) from backend/.env.gemini, which git ignores.
Only synthetic AI-written challenge messages are sent. Every Gemini answer is cached by message
hash in experiments/.ai_cache/ (git-ignored) so the three candidates share one call per message
and a rerun costs nothing. The key is never printed.

Candidates, all with the phishing feed off:
  A  local       rules v5 + fusion v6, no external review (the deployed engine)
  B  hybrid_up   the existing integration: the reviewer runs on ambiguous messages and can only
                 raise the score by a bounded amount (allow_external_review=True)
  C  gemini_only the reviewer's grounded risk_signal on every message, mapped with the same bands
                 (Caution 0.05, Elevated 0.35, High 0.70); an invalid or failed answer counts as Low
  D  hybrid_bi   B plus one bounded downward step: a Caution that rests only on weak local evidence
                 (no rule category, no tactic floor, no link/phone check, fusion reason
                 CALIBRATED_SIGNALS) becomes Low when the reviewer is confident (>= 0.70) that the
                 risk is low (risk_signal <= 0.15). Strong local evidence can never be lowered.
"""

import csv
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
BACKEND = Path(__file__).resolve().parents[1]

from app.core.config import Settings  # noqa: E402
from app.ml.ai_review import AIStatus, GeminiReviewProvider, perform_ai_review  # noqa: E402
from app.ml.engine import build_message_engine  # noqa: E402
from app.phone_intelligence.engine import PhoneIntelligenceEngine  # noqa: E402
from app.url_intelligence.engine import build_url_engine  # noqa: E402

WARN = {"CAUTION", "ELEVATED", "HIGH"}
ELEV = {"ELEVATED", "HIGH"}
CACHE = BACKEND / "experiments" / ".ai_cache"


def load_key():
    values = {}
    for line in (BACKEND / ".env.gemini").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            values[name.strip()] = value.strip()
    return values["GEMINI_API_KEY"], values.get("GEMINI_MODEL", "gemini-3.5-flash")


class CachedProvider:
    """Wrap the real reviewer: one network call per distinct redacted text, then cached."""

    provider_name = "gemini"

    def __init__(self, inner):
        self.inner, self.model_name, self.calls, self.retries = inner, inner.model_name, 0, 0

    def review(self, redacted_message):
        CACHE.mkdir(exist_ok=True)
        key = hashlib.sha256(f"{self.model_name}|{redacted_message}".encode()).hexdigest()
        path = CACHE / f"{key}.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if "error" in data:
                raise RuntimeError(data["error"])
            from app.ml.ai_review import ContextualReviewOutput

            return ContextualReviewOutput.model_validate(data)
        # Fair client settings for the free tier (fixed before the sealed v6 run): 8 s between
        # calls, and up to two retries after a timeout or a rate-limit answer, with longer waits.
        # A failure is cached only after all attempts, so reruns stay reproducible.
        last_error = None
        for attempt, wait in enumerate((8, 20, 40)):
            time.sleep(wait)
            self.calls += 1
            try:
                output = self.inner.review(redacted_message)
            except Exception as exc:
                last_error = exc
                self.retries += attempt < 2
                continue
            path.write_text(output.model_dump_json(), encoding="utf-8")
            return output
        path.write_text(json.dumps({"error": type(last_error).__name__}), encoding="utf-8")
        raise last_error


def band(score):
    return (
        "HIGH"
        if score >= 0.70
        else "ELEVATED"
        if score >= 0.35
        else "CAUTION"
        if score >= 0.05
        else "LOW"
    )


def main():
    src, label, out = sys.argv[1], sys.argv[2], sys.argv[3]
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    offset = int(sys.argv[sys.argv.index("--offset") + 1]) if "--offset" in sys.argv else 0
    key, model = load_key()
    if "--model" in sys.argv:  # choose the model without editing the private key file
        model = sys.argv[sys.argv.index("--model") + 1]
    settings = Settings(
        _env_file=None, app_env="test", ai_review_enabled=False, phishing_feed_enabled=False
    )
    url, phone = build_url_engine(settings), PhoneIntelligenceEngine()
    local = build_message_engine(settings)
    local.attach_engines(url, phone)
    provider = CachedProvider(GeminiReviewProvider(key, model, 60))
    hybrid = build_message_engine(settings)
    hybrid.attach_engines(url, phone)
    hybrid.provider = provider

    rows = list(csv.DictReader(open(src, encoding="utf-8", newline="")))
    rows = rows[offset : offset + limit] if limit else rows[offset:]
    tally = defaultdict(lambda: defaultdict(lambda: {"n": 0, "warned": 0, "elevated": 0}))
    status_counts = defaultdict(int)
    latency = []
    details = []
    for row in rows:
        text, gold = row["text"], row["label"]
        lang = "en" if row["language"] == "en" else "ms_mixed"
        a = local.analyse(text)
        start = time.perf_counter()
        b = hybrid.analyse(text, allow_external_review=True)
        review = perform_ai_review(provider, text)  # cached: same call as B when B used it
        latency.append(time.perf_counter() - start)
        status_counts[str(review.status)] += 1
        c_level = (
            band(review.risk_signal)
            if review.status == AIStatus.COMPLETED and review.risk_signal is not None
            else "LOW"
        )
        d_level = str(b.risk_level).split(".")[-1]
        weak_local = (
            d_level == "CAUTION"
            and b.components["fusion"].get("reason") == "CALIBRATED_SIGNALS"
            and b.components["deterministic_rules"]["indicator_count"] == 0
            and not b.components.get("embedded_checks", {}).get("items")
        )
        if (
            weak_local
            and review.status == AIStatus.COMPLETED
            and review.risk_signal is not None
            and review.risk_signal <= 0.15
            and (review.confidence or 0) >= 0.70
        ):
            d_level = "LOW"
        levels = {
            "A_local": str(a.risk_level).split(".")[-1],
            "B_hybrid_up": str(b.risk_level).split(".")[-1],
            "C_gemini_only": c_level,
            "D_hybrid_bi": d_level,
        }
        details.append({"row": offset + len(details), "label": gold, "lang": lang,
                        "review": str(review.status).split(".")[-1],
                        "risk_signal": review.risk_signal, **levels})
        for cand, level in levels.items():
            for group in (gold, f"{gold}|{lang}"):
                t = tally[cand][group]
                t["n"] += 1
                t["warned"] += level in WARN
                t["elevated"] += level in ELEV
    result = {
        "set": label,
        "rows": len(rows),
        "model": model,
        "new_ai_calls": provider.calls,
        "retries": provider.retries,
        "review_status": dict(status_counts),
        "median_extra_seconds_per_message": sorted(latency)[len(latency) // 2] if latency else None,
        "candidates": {
            c: {
                g: {
                    **v,
                    "warned_pct": round(100 * v["warned"] / v["n"], 1),
                    "elevated_pct": round(100 * v["elevated"] / v["n"], 1),
                }
                for g, v in sorted(groups.items())
            }
            for c, groups in tally.items()
        },
        "rows_detail": details,
    }
    Path(out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    for c, groups in result["candidates"].items():
        s, g = groups.get("SCAM", {}), groups.get("LEGITIMATE", {})
        print(
            f"{c:15} scam warned {s.get('warned_pct')}%  scam E+ {s.get('elevated_pct')}%  "
            f"genuine warned {g.get('warned_pct')}%  genuine E+ {g.get('elevated_pct')}%"
        )
    print("review status:", dict(status_counts), "new calls:", provider.calls)


if __name__ == "__main__":
    main()
