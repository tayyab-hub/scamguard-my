# Score the current Message engine and candidate policies under identical conditions on:
# development data (English train+validation, Malay/Manglish translations, written notices; model
# probabilities out-of-fold), the untouched English test split, and challenge sets v2, v3 and v4.
# Network blocked, AI review and phishing feed off. v3/v4 are diagnostic (their errors were
# studied), so they are reported but never used to choose a parameter.

"""Usage (from backend/experiments, main-checkout venv that has scikit-learn)::

    python evaluate_candidates.py            # all candidates, writes docs/experiments JSON
    python evaluate_candidates.py baseline   # one or more named candidates
"""

from __future__ import annotations

import json
import sys
from collections import Counter

import numpy as np

import candidates as C
import mexp as M
from prepare import components, datasets

F, R = M.F, M.R
OUT = M.ROOT / "docs/experiments"
DEV_SCAM_DROP_FOR_THRESHOLD = 0.005  # pre-stated: model-only band may cost at most 0.5 pt on dev


# --------------------------------------------------------------------------- loading
def load():
    sets = {}
    for name, rows in datasets().items():
        classifications, embedded = components(name, rows)
        sets[name] = (rows, classifications, embedded)
    return sets


def compose(posts):
    posts = [p for p in posts if p is not None]
    if not posts:
        return None

    def post(text, classification, rules, embedded, result):
        for p in posts:
            result = p(text, classification, rules, embedded, result)
        return result

    return post


# --------------------------------------------------------------------------- calibrator fitting
def fit_calibrator(rows, classifications, patches, shrink_k=None):
    """Logistic calibrator on out-of-fold development features, as calibrate_message_fusion_v5."""
    from sklearn.linear_model import LogisticRegression

    prior = F.NO_FEATURE_PRIOR
    x, y = [], []
    with M.patched(list(patches)):
        for row, c in zip(rows, classifications, strict=True):
            p = c.probabilities
            if shrink_k and c.matched_features:
                w = min(1.0, c.matched_features / shrink_k)
                p = {k: w * p[k] + (1 - w) * prior[k] for k in p}
            x.append([F._logit(p["SCAM"]), F._logit(p["SPAM"]), R.assess_rules(row["text"]).score])
            y.append(row["label"] == "SCAM")
    model = LogisticRegression(C=1.0, max_iter=1000).fit(np.array(x), np.array(y))
    return [float(v) for v in model.coef_[0]], float(model.intercept_[0]), np.array(x), np.array(y)


def cv_logloss(x, y):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import log_loss
    from sklearn.model_selection import StratifiedKFold, cross_val_predict

    p = cross_val_predict(
        LogisticRegression(C=1.0, max_iter=1000),
        x,
        y,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=M.SEED),
        method="predict_proba",
    )[:, 1]
    return float(log_loss(y, p))


# --------------------------------------------------------------------------- retrained model
def retrained_sets(sets, class_weight, tag):
    """Model v3 recipe with another class weighting: out-of-fold on dev, full fit for the rest."""
    rows = sets["dev"][0]

    def train(train_rows):
        return M.default_train(train_rows, class_weight=class_weight)

    oof = M.oof_classifications(rows, train, tag=tag)
    vectorizer, model = train(rows)
    out = {"dev": (rows, oof, sets["dev"][2])}
    order = [list(model.classes_).index(name) for name in M.CLASSES]
    for name, (r, _, e) in sets.items():
        if name == "dev":
            continue
        matrix = vectorizer.transform([row["text"] for row in r])
        probabilities = model.predict_proba(matrix)[:, order]
        matched = np.diff(matrix.indptr)
        cls = []
        for p, m in zip(probabilities, matched, strict=True):
            probs = dict(zip(M.CLASSES, (float(v) for v in p), strict=True))
            label = max(probs, key=probs.__getitem__)
            cls.append(M.Classification(label, probs, probs[label], tag, int(m)))
        out[name] = (r, cls, e)
    return out


# --------------------------------------------------------------------------- scoring
def score(sets, patches=(), post=None) -> dict:
    result = {}
    combined_rows, combined_out = [], []
    for name, (rows, classifications, embedded) in sets.items():
        outcomes = M.run_all(rows, classifications, embedded, patches, post)
        summary = M.summary(outcomes, rows)
        genuine_warned = [o for o, r in zip(outcomes, rows, strict=True) if r["label"] == "LEGITIMATE" and o.level in M.WARN]
        summary["genuine_warned_reasons"] = dict(Counter(o.reason for o in genuine_warned).most_common())
        if name == "dev":
            for origin in ("english", "translation", "notice"):
                index = [i for i, r in enumerate(rows) if r["origin"].startswith(origin)]
                summary["origin_" + origin] = M.summary(
                    [outcomes[i] for i in index], [rows[i] for i in index]
                )["all"]
        result[name] = summary
        if name in {"v2", "v3"}:
            combined_rows += rows
            combined_out += outcomes
    result["v2+v3"] = M.summary(combined_out, combined_rows)
    return result


def headline(res) -> dict:
    keys = ["scam_warned", "scam_elevated_plus", "scam_missed", "genuine_warned", "genuine_elevated_plus", "spam_warned"]
    return {
        name: {k: res[name]["all"][k][0] for k in keys if res[name]["all"][k]}
        for name in ("dev", "test", "v2", "v3", "v2+v3", "v4")
    }


def acceptable(base, cand) -> dict:
    """Pre-stated rule (task brief, applied unchanged)."""
    checks = {}
    for name in ("v2+v3", "v4"):
        b, c = base[name], cand[name]
        checks[name] = {
            "scam_warned_drop_le_1pt": c["scam_warned"] >= b["scam_warned"] - 0.01 - 1e-9,
            "scam_elevated_not_lower": c["scam_elevated_plus"] >= b["scam_elevated_plus"] - 1e-9,
            "genuine_warned_lower": c["genuine_warned"] < b["genuine_warned"] - 1e-9,
        }
    checks["test_scam_warned_100"] = cand["test"]["scam_warned"] >= 1.0
    checks["dev_scam_warned_drop_le_1pt"] = cand["dev"]["scam_warned"] >= base["dev"]["scam_warned"] - 0.01
    checks["acceptable"] = (
        all(all(v.values()) for k, v in checks.items() if isinstance(v, dict))
        and checks["test_scam_warned_100"]
        and checks["dev_scam_warned_drop_le_1pt"]
    )
    return checks


def choose_model_only_threshold(sets, patches, base_post=None):
    """Largest model-only band (grid) whose dev scam-warned cost is <= 0.5 pt (dev only)."""
    rows, cls, emb = sets["dev"]
    base = M.run_all(rows, cls, emb, patches, base_post)
    base_rate = M.rate(base, rows, "SCAM", M.WARN)[0]
    chosen, trace = 0.05, []
    for t in np.round(np.arange(0.06, 0.205, 0.01), 3):
        out = M.run_all(rows, cls, emb, patches, compose([base_post, C.model_only_threshold(float(t))]))
        scam = M.rate(out, rows, "SCAM", M.WARN)[0]
        genuine = M.rate(out, rows, "LEGITIMATE", M.WARN)[0]
        trace.append({"threshold": float(t), "dev_scam_warned": scam, "dev_genuine_warned": genuine})
        if base_rate - scam <= DEV_SCAM_DROP_FOR_THRESHOLD + 1e-9:
            chosen = float(t)
    return chosen, trace


def build_candidates(sets):
    """Return {name: (sets, patches, post, notes)}; parameters chosen on dev only."""
    cands = {}
    cands["baseline"] = (sets, [], None, "current engine: model v3, rules v4, fusion v5")
    cands["C1a_cue_second_signal_all"] = (
        sets, [], C.cue_second_signal(None),
        "every single tactic cue needs a second signal (another weighted rule, second cue, link or phone)",
    )
    cands["C1b_cue_second_signal_identity"] = (
        sets, [], C.cue_second_signal(frozenset({"IDENTITY_CHANGE"})),
        "only a lone new-number claim (no request, link or phone) loses the Caution floor",
    )
    rules_benign = C.rules_patches(benign=True, safety=True, money=False)
    cands["C2a_benign_reference_rules"] = (
        sets, rules_benign, None,
        "code-delivery, masked account/card, in-person document and Manglish protective wording",
    )
    rules_amounts = C.rules_patches(benign=False, safety=False, money=True, currency=True)
    cands["C2b_amount_normalisation_fix"] = (
        sets, rules_amounts, None,
        "keep digits in RM300/USD1,500/10pm during leetspeak normalisation and fix the "
        "MONEY_REQUEST word boundaries (borrow/lend/pinjam RM300)",
    )
    rules_full = C.rules_patches(benign=True, safety=True, money=True, currency=True)
    cands["C2_rules_v5"] = (sets, rules_full, None, "C2a + C2b (proposed message-rules-v5)")
    t_plain, trace_plain = choose_model_only_threshold(sets, [])
    cands["C3_model_only_band"] = (
        sets, [], C.model_only_threshold(t_plain),
        f"model-only Caution needs calibrated >= {t_plain} (chosen on dev)",
    )
    t_rules, trace_rules = choose_model_only_threshold(sets, rules_full)
    cands["C2+C3"] = (
        sets, rules_full, C.model_only_threshold(t_rules),
        f"rules v5 plus model-only band {t_rules} (chosen on dev with rules v5)",
    )
    cands["C2+C1b"] = (
        sets, rules_full, C.cue_second_signal(frozenset({"IDENTITY_CHANGE"})), "rules v5 plus C1b"
    )
    cands["C2+C1b+C3"] = (
        sets, rules_full,
        compose([C.cue_second_signal(frozenset({"IDENTITY_CHANGE"})), C.model_only_threshold(t_rules)]),
        f"rules v5 plus C1b plus model-only band {t_rules}",
    )
    # The calibrator's rule-score input was fitted with rules v4; with rules v5 it is refitted on
    # the same out-of-fold development features (same recipe), then the band is re-chosen on dev.
    rows, cls, _ = sets["dev"]
    v5_coef, v5_intercept, _, _ = fit_calibrator(rows, cls, rules_full, None)
    refit_patches = rules_full + C.calibrator_patch(v5_coef, v5_intercept, None)
    t_refit, trace_refit = choose_model_only_threshold(sets, refit_patches)
    cands["C2+C3_refit"] = (
        sets, refit_patches, C.model_only_threshold(t_refit),
        f"rules v5, calibrator refitted with rules v5 ({[round(c, 4) for c in v5_coef]}, "
        f"{round(v5_intercept, 4)}), model-only band {t_refit} (chosen on dev)",
    )
    cands["C2_refit"] = (sets, refit_patches, None, "rules v5 with refitted calibrator, no band change")
    # C4: coverage-aware recalibration; k chosen by 5-fold CV log loss on dev.
    losses = {}
    for k in (None, 10, 15, 20, 30, 40):
        _, _, x, y = fit_calibrator(rows, cls, [], k)
        losses[str(k)] = cv_logloss(x, y)
    best_k = min(losses, key=losses.get)
    k_value = None if best_k == "None" else float(best_k)
    coef, intercept, _, _ = fit_calibrator(rows, cls, [], k_value)
    cands["C4_coverage_recalibration"] = (
        sets, C.calibrator_patch(coef, intercept, k_value), None,
        f"calibrator refit with low-coverage shrinkage k={best_k} (CV log loss {losses})",
    )
    refit = fit_calibrator(rows, cls, [], None)[:2]
    # C5: retrain with different class weights, recalibrate on new out-of-fold probabilities.
    for weight, tag in ((None, "cw_none"), ({"LEGITIMATE": 1.0, "SPAM": 2.0, "SCAM": 2.0}, "cw_2x")):
        rs = retrained_sets(sets, weight, tag)
        coef, intercept, _, _ = fit_calibrator(rs["dev"][0], rs["dev"][1], [], None)
        cands[f"C5_retrain_{tag}"] = (
            rs, C.calibrator_patch(coef, intercept, None), None,
            f"model recipe v3 with class_weight={weight}, calibrator refit on its out-of-fold output",
        )
    meta = {
        "model_only_threshold_trace_plain": trace_plain,
        "model_only_threshold_trace_with_rules_v5": trace_rules,
        "model_only_threshold_trace_with_rules_v5_refit": trace_refit,
        "refitted_calibrator_rules_v5": {"coefficients": v5_coef, "intercept": v5_intercept},
        "chosen_thresholds": {"plain": t_plain, "rules_v5": t_rules, "rules_v5_refit": t_refit},
        "coverage_cv_logloss": losses,
        "reproduced_v5_calibrator_from_oof": {"coefficients": refit[0], "intercept": refit[1]},
        "live_v5_calibrator": {
            "coefficients": F.calibrator()["coefficients"],
            "intercept": F.calibrator()["intercept"],
        },
    }
    return cands, meta


def main() -> None:
    sets = load()
    cands, meta = build_candidates(sets)
    wanted = sys.argv[1:] or list(cands)
    results = {"meta": meta, "candidates": {}}
    base = None
    for name in ["baseline"] + [n for n in wanted if n != "baseline"]:
        s, patches, post, notes = cands[name]
        res = score(s, patches, post)
        head = headline(res)
        if name == "baseline":
            base = head
        results["candidates"][name] = {
            "notes": notes,
            "headline": head,
            "acceptance": acceptable(base, head),
            "detail": res,
        }
        print(f"\n### {name}: {notes}")
        for set_name, values in head.items():
            print(f"  {set_name:6s}", {k: round(v * 100, 1) for k, v in values.items()})
        print("  acceptable:", results["candidates"][name]["acceptance"]["acceptable"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "message_experiments_2026-11-29.json").write_text(
        json.dumps(results, indent=1, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(meta, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
