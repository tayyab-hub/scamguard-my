# Root-cause analysis of the current engine's errors: which mechanism produced each warning on a
# genuine message, and which signals are absent on missed scams. Mechanisms are measured both by
# the final fusion reason and by single-mechanism ablations (switch one mechanism off, see whether
# the message would have dropped below Caution / Elevated).

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import mexp as M
from prepare import components, datasets

F = M.F
OUT = M.ROOT / "docs/experiments"


def no_cue_floor():
    original = F._tactic_floor

    def wrapped(categories, rules, protective=False):
        value, reason = original(categories, rules, protective)
        return (0.0, None) if reason == "SOCIAL_ENGINEERING_CUE" else (value, reason)

    return [(F, "_tactic_floor", wrapped)]


ABLATIONS = {
    "no_cue_floor": lambda: no_cue_floor(),
    "no_spam_lift": lambda: [(F, "SPAM_FLOOR_PROBABILITY", 2.0)],
    "no_embedded_raise": lambda: [
        (M.MessageIntelligenceEngine, "_apply_embedded", staticmethod(lambda r, e: r))
    ],
}


def mechanism(o: M.Outcome) -> str:
    """Primary mechanism for a warning, from the final fusion reason."""
    if o.reason == "CALIBRATED_SIGNALS":
        if o.model_only is not None and o.model_only >= 0.05:
            return "CALIBRATED: model alone >= Caution"
        return "CALIBRATED: rule score lifted model"
    return o.reason


def analyse(name, rows, classifications, embedded) -> dict:
    base = M.run_all(rows, classifications, embedded)
    ablated = {
        key: M.run_all(rows, classifications, embedded, make()) for key, make in ABLATIONS.items()
    }
    genuine = [i for i, r in enumerate(rows) if r["label"] == "LEGITIMATE"]
    warned = [i for i in genuine if base[i].level in M.WARN]
    strong = [i for i in genuine if base[i].level in M.STRONG]
    report = {
        "genuine": len(genuine),
        "genuine_warned": len(warned),
        "genuine_elevated_plus": len(strong),
        "warned_by_mechanism": dict(Counter(mechanism(base[i]) for i in warned).most_common()),
        "elevated_by_mechanism": dict(Counter(mechanism(base[i]) for i in strong).most_common()),
        "warned_rule_categories": dict(
            Counter(c for i in warned for c in base[i].categories).most_common()
        ),
        "warned_with_no_rule_category": sum(not base[i].categories for i in warned),
        "warned_model_only_ge_caution": sum(
            (base[i].model_only or 0) >= 0.05 for i in warned
        ),
        "warned_by_language": dict(Counter(rows[i].get("language", "en") for i in warned)),
        "genuine_by_language": dict(Counter(rows[i].get("language", "en") for i in genuine)),
        "would_drop_below_caution_if": {
            key: sum(ablated[key][i].level not in M.WARN for i in warned) for key in ABLATIONS
        },
        "would_drop_below_elevated_if": {
            key: sum(ablated[key][i].level not in M.STRONG for i in strong) for key in ABLATIONS
        },
    }
    scams = [i for i, r in enumerate(rows) if r["label"] == "SCAM"]
    missed = [i for i in scams if base[i].level not in M.WARN]
    caution_only = [i for i in scams if base[i].level == "CAUTION"]
    report["scams"] = len(scams)
    report["scams_missed"] = len(missed)
    report["missed_detail"] = {
        "no_rule_category": sum(not base[i].categories for i in missed),
        "no_link_no_phone": sum(not rows[i]["_link"] and not rows[i]["_phone"] for i in missed),
        "median_matched_features": sorted(base[i].matched for i in missed)[len(missed) // 2]
        if missed
        else None,
        "categories": dict(Counter(c for i in missed for c in base[i].categories)),
        "by_language": dict(Counter(rows[i].get("language", "en") for i in missed)),
    }
    report["scam_caution_only_by_mechanism"] = dict(
        Counter(mechanism(base[i]) for i in caution_only).most_common()
    )
    # Scams that depend on each mechanism to be warned at all (guardrail for candidates).
    report["scams_relying_on"] = {
        key: sum(base[i].level in M.WARN and ablated[key][i].level not in M.WARN for i in scams)
        for key in ABLATIONS
    }
    report["scams_elevated_relying_on"] = {
        key: sum(
            base[i].level in M.STRONG and ablated[key][i].level not in M.STRONG for i in scams
        )
        for key in ABLATIONS
    }
    detail = []
    for i in warned + missed:
        o, r = base[i], rows[i]
        detail.append(
            {
                "id": r.get("id", r.get("origin")),
                "label": r["label"],
                "lang": r.get("language"),
                "level": o.level,
                "reason": o.reason,
                "cats": o.categories,
                "rule": o.rule_score,
                "cal": round(o.calibrated, 3) if o.calibrated is not None else None,
                "model_only": round(o.model_only, 3) if o.model_only is not None else None,
                "p_scam": round(o.p_scam, 3),
                "p_spam": round(o.p_spam, 3),
                "matched": o.matched,
                "links": o.link_levels,
                "phones": o.phone_levels,
                "text": r["text"][:220],
            }
        )
    return report, detail


def main() -> None:
    sets = datasets()
    results, details = {}, {}
    for name, rows in sets.items():
        classifications, embedded = components(name, rows)
        if name == "dev":
            for origin in ("english", "translation", "notice"):
                index = [i for i, r in enumerate(rows) if r["origin"].startswith(origin)]
                rep, det = analyse(
                    f"dev_{origin}",
                    [rows[i] for i in index],
                    [classifications[i] for i in index],
                    [embedded[i] for i in index],
                )
                results[f"dev_{origin}"] = rep
                details[f"dev_{origin}"] = det
            continue
        results[name], details[name] = analyse(name, rows, classifications, embedded)
    OUT.mkdir(parents=True, exist_ok=True)
    # With MEXP_BACKEND (the patched copy) the same analysis describes the proposed engine.
    name = "root_cause_patched_2026-11-29.json" if M.BACKEND != M.WORKTREE_BACKEND else (
        "root_cause_2026-11-29.json"
    )
    (OUT / name).write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    if "--details" in sys.argv:
        Path(sys.argv[-1]).write_text(
            json.dumps(details, indent=1, ensure_ascii=False), encoding="utf-8"
        )
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
