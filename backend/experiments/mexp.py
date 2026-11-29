# Shared helpers for the 29 November 2026 Message-engine experiments. Experiment code only: it
# imports the worktree's app package (or, with MEXP_BACKEND, a patched copy of backend/ used only
# to verify the proposed patch), never edits it, blocks network access, keeps the optional AI
# reviewer and the phishing feed off, and caches per-row component outputs (model, embedded
# link/phone checks) so candidate policies can be compared under identical conditions.

from __future__ import annotations

import csv
import hashlib
import os
import pickle
import socket
import sys
from collections import Counter
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from unittest.mock import patch

WORKTREE_BACKEND = Path(__file__).resolve().parents[1]
ROOT = WORKTREE_BACKEND.parent  # data, docs and scripts always come from the worktree
BACKEND = Path(os.environ.get("MEXP_BACKEND", WORKTREE_BACKEND)).resolve()  # app code
sys.path.insert(0, str(BACKEND))

import app  # noqa: E402

if not Path(app.__file__).resolve().is_relative_to(BACKEND):
    raise SystemExit(f"app imported from {app.__file__}, not from {BACKEND}")


def _blocked(*args, **kwargs):
    raise AssertionError("Experiment attempted network access")


_NETWORK = ExitStack()
_NETWORK.enter_context(patch.object(socket.socket, "connect", _blocked))
_NETWORK.enter_context(patch.object(socket, "getaddrinfo", _blocked))

from app.ml import fusion as F  # noqa: E402
from app.ml import rules as R  # noqa: E402
from app.ml.ai_review import AIReview, AIStatus  # noqa: E402
from app.ml.classifier import Classification, MessageClassifier  # noqa: E402
from app.ml.engine import MessageIntelligenceEngine  # noqa: E402

CACHE = Path(os.environ.get("MEXP_CACHE", Path(__file__).resolve().parent / ".cache"))
CLASSES = ["LEGITIMATE", "SPAM", "SCAM"]
LABEL_MAP = {"ham": "LEGITIMATE", "spam": "SPAM", "smishing": "SCAM"}
WARN = {"CAUTION", "ELEVATED", "HIGH"}
STRONG = {"ELEVATED", "HIGH"}
SEED = 20261106
MODEL_V3 = BACKEND / "app/ml/artifacts/message_tfidf_v3.json"


# --------------------------------------------------------------------------- data loading
def _source_rows() -> list[dict]:
    path = ROOT / "data/raw/mendeley_sms_phishing_v1/source/Dataset_5971.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def english_rows() -> list[dict]:
    source = _source_rows()
    with (ROOT / "data/processed/message_split_manifest_v1.csv").open(encoding="utf-8") as h:
        manifest = list(csv.DictReader(h))
    rows = []
    for entry in manifest:
        item = source[int(entry["source_row"]) - 2]
        rows.append(
            {
                "text": item["TEXT"].strip(),
                "label": LABEL_MAP[item["LABEL"].strip().casefold()],
                "split": entry["split"],
                "group": int(entry["near_duplicate_group"]),
                "language": "en",
                "origin": "english_" + entry["split"],
                "source_row": int(entry["source_row"]),
            }
        )
    return rows


def translation_rows(english: list[dict]) -> list[dict]:
    group = {row["source_row"]: row["group"] for row in english}
    path = ROOT / "data/processed/malay_translation/message_train_malay_v1.csv"
    with path.open(encoding="utf-8") as handle:
        return [
            {
                "text": item["text"].strip(),
                "label": item["label"],
                "split": "train",
                "group": group[int(item["source_row"])],
                "language": item["language"],
                "origin": "translation",
            }
            for item in csv.DictReader(handle)
        ]


def notice_rows() -> list[dict]:
    path = ROOT / "data/processed/notices_v1/message_notices_v1.csv"
    with path.open(encoding="utf-8") as handle:
        return [
            {
                "text": item["text"].strip(),
                "label": item["label"],
                "split": "train",
                "group": 10_000_000 + index,
                "language": item["language"],
                "origin": "notice",
                "id": item["id"],
            }
            for index, item in enumerate(csv.DictReader(handle))
        ]


def development_rows() -> list[dict]:
    english = english_rows()
    rows = [row for row in english if row["split"] in {"train", "validation"}]
    return rows + translation_rows(english) + notice_rows()


def test_rows() -> list[dict]:
    return [row for row in english_rows() if row["split"] == "test"]


def challenge_rows(version: int) -> list[dict]:
    path = ROOT / f"data/challenge_v{version}/message_challenge_v{version}.csv"
    with path.open(encoding="utf-8") as handle:
        return [
            {
                "id": row["id"],
                "text": row["text"],
                "label": row["label"],
                "category": row["category"],
                "ambiguous": row["ambiguous"].strip().lower() == "true",
                "language": row["language"],
                "contains_link": row["contains_link"] == "true",
                "contains_phone": row["contains_phone"] == "true",
                "origin": f"challenge_v{version}",
            }
            for row in csv.DictReader(handle)
        ]


# --------------------------------------------------------------------------- components
_ENGINES: dict = {}


def engines():
    if not _ENGINES:
        from app.phone_intelligence.engine import build_phone_engine
        from app.url_intelligence.engine import build_url_engine

        class _URLSettings:
            url_model_path = None
            phishing_feed_enabled = False
            app_env = "development"

        _ENGINES["url"] = build_url_engine(_URLSettings())
        _ENGINES["phone"] = build_phone_engine()
        _ENGINES["model"] = MessageClassifier(MODEL_V3)
    return _ENGINES


def _key(name: str, texts: list[str]) -> Path:
    digest = hashlib.sha256("\x00".join(texts).encode()).hexdigest()[:16]
    return CACHE / f"{name}_{digest}.pkl"


def embedded_for(name: str, texts: list[str]) -> list:
    from app.ml.embedded import assess_embedded

    path = _key("embedded_" + name, texts)
    if path.exists():
        return pickle.loads(path.read_bytes())
    e = engines()
    result = [assess_embedded(t, e["url"], e["phone"]) for t in texts]
    CACHE.mkdir(exist_ok=True)
    path.write_bytes(pickle.dumps(result))
    return result


def runtime_classifications(texts: list[str], model: MessageClassifier | None = None) -> list:
    model = model or engines()["model"]
    return [model.predict(t) for t in texts]


def oof_classifications(rows: list[dict], train_fn=None, tag: str = "v3recipe") -> list:
    """Out-of-fold Classification objects for development rows (model v3 recipe by default).

    The shipped model was trained on every development row, so its in-sample probabilities on
    them would be optimistic; five grouped folds (seed as in calibrate_message_fusion_v5.py) give
    each row a prediction from a model that never saw it or its translation.
    """
    texts = [row["text"] for row in rows]
    path = _key("oof_" + tag, texts)
    if path.exists():
        return pickle.loads(path.read_bytes())
    import numpy as np
    from sklearn.model_selection import StratifiedGroupKFold

    labels = [row["label"] for row in rows]
    groups = [row["group"] for row in rows]
    probabilities = np.zeros((len(rows), 3))
    matched = np.zeros(len(rows), dtype=int)
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    for train_index, held_index in folds.split(texts, labels, groups):
        train = [rows[i] for i in train_index]
        vectorizer, model = (train_fn or default_train)(train)
        held = vectorizer.transform([texts[i] for i in held_index])
        p = model.predict_proba(held)
        order = [list(model.classes_).index(name) for name in CLASSES]
        probabilities[held_index] = p[:, order]
        matched[held_index] = np.diff(held.indptr)
    result = []
    for p, m in zip(probabilities, matched, strict=True):
        probs = dict(zip(CLASSES, (float(x) for x in p), strict=True))
        label = max(probs, key=probs.__getitem__)
        result.append(Classification(label, probs, probs[label], "oof-" + tag, int(m)))
    CACHE.mkdir(exist_ok=True)
    path.write_bytes(pickle.dumps(result))
    return result


def recipe_vectorizer():
    sys.path.insert(0, str(WORKTREE_BACKEND / "scripts"))
    from sklearn.feature_extraction.text import TfidfVectorizer
    from train_message_model_v2 import MALAY_FUNCTION_WORDS

    return TfidfVectorizer(
        lowercase=True,
        strip_accents="unicode",
        token_pattern=r"(?u)\b\w\w+\b",
        ngram_range=(1, 2),
        min_df=2,
        max_features=30_000,
        sublinear_tf=True,
        norm="l2",
        stop_words=MALAY_FUNCTION_WORDS,
    )


def default_train(rows: list[dict], class_weight="balanced", sample_weight=None):
    from sklearn.linear_model import LogisticRegression

    vectorizer = recipe_vectorizer()
    matrix = vectorizer.fit_transform([row["text"] for row in rows])
    model = LogisticRegression(
        C=4.0, class_weight=class_weight, max_iter=3000, random_state=20260905
    ).fit(matrix, [row["label"] for row in rows], sample_weight=sample_weight)
    return vectorizer, model


# --------------------------------------------------------------------------- policy run
@dataclass
class Outcome:
    level: str
    score: float | None
    reason: str
    categories: tuple[str, ...]
    rule_score: float
    calibrated: float | None  # calibrated score before floors/caps
    model_only: float | None  # calibrated score with rule_score forced to 0
    floor_reason: str | None
    p_scam: float
    p_spam: float
    matched: int
    link_levels: tuple[str, ...]
    phone_levels: tuple[str, ...]
    extra: dict = field(default_factory=dict)


@contextmanager
def patched(patches: list):
    with ExitStack() as stack:
        for target, attribute, value in patches:
            stack.enter_context(patch.object(target, attribute, value))
        yield


def run_one(text: str, classification, embedded, post=None) -> Outcome:
    """Replicates MessageIntelligenceEngine.analyse with AI disabled (no presentation)."""
    trusted = tuple(f.source for f in embedded if f.kind == "LINK" and f.trusted and f.source)
    rules = R.assess_rules(text, trusted)
    ai = AIReview(status=AIStatus.DISABLED)
    result = F.fuse(text, classification, rules, ai)
    result = MessageIntelligenceEngine._apply_embedded(result, embedded)
    result = MessageIntelligenceEngine._official_channel(result, rules, embedded)
    if hasattr(F, "model_only_band"):  # present only in the patched (fusion v6) code
        result = F.model_only_band(result, rules, bool(embedded))
    if post is not None:
        result = post(text, classification, rules, embedded, result)
    categories = tuple(sorted({i.category for i in rules.indicators}))
    calibrated = model_only = None
    if result.risk_level != F.RiskLevel.INSUFFICIENT_EVIDENCE:
        calibrated = F.calibrated_scam_score(classification, rules)
        model_only = F.calibrated_scam_score(
            classification, R.RuleAssessment(0.0, [], 0)
        )
    _, floor_reason = F._tactic_floor(
        set(categories), rules, bool(R.SAFETY_CONTEXT.search(text))
    )
    return Outcome(
        level=str(result.risk_level),
        score=result.risk_score,
        reason=result.reason,
        categories=categories,
        rule_score=round(rules.score, 4),
        calibrated=calibrated,
        model_only=model_only,
        floor_reason=floor_reason,
        p_scam=classification.probabilities["SCAM"],
        p_spam=classification.probabilities["SPAM"],
        matched=classification.matched_features,
        link_levels=tuple(str(f.risk_level) for f in embedded if f.kind == "LINK"),
        phone_levels=tuple(str(f.risk_level) for f in embedded if f.kind == "PHONE"),
    )


def run_all(rows, classifications, embedded, patches=(), post=None) -> list[Outcome]:
    with patched(list(patches)):
        return [
            run_one(row["text"], c, e, post)
            for row, c, e in zip(rows, classifications, embedded, strict=True)
        ]


# --------------------------------------------------------------------------- summaries
def rate(outcomes, rows, label, levels, test=lambda r: True):
    chosen = [o for o, r in zip(outcomes, rows, strict=True) if r["label"] == label and test(r)]
    if not chosen:
        return None
    return round(sum(o.level in levels for o in chosen) / len(chosen), 4), len(chosen)


def has_link(row, outcome=None) -> bool:
    if "contains_link" in row:
        return row["contains_link"]
    return bool(row.get("_links"))


def summary(outcomes, rows) -> dict:
    missed = {"LOW", "INSUFFICIENT_EVIDENCE"}

    def block(test=lambda r: True):
        return {
            "scam_warned": rate(outcomes, rows, "SCAM", WARN, test),
            "scam_elevated_plus": rate(outcomes, rows, "SCAM", STRONG, test),
            "scam_missed": rate(outcomes, rows, "SCAM", missed, test),
            "genuine_warned": rate(outcomes, rows, "LEGITIMATE", WARN, test),
            "genuine_elevated_plus": rate(outcomes, rows, "LEGITIMATE", STRONG, test),
            "spam_warned": rate(outcomes, rows, "SPAM", WARN, test),
        }

    levels: dict[str, Counter] = {}
    for o, r in zip(outcomes, rows, strict=True):
        levels.setdefault(r["label"], Counter())[o.level] += 1
    out = {
        "rows": len(rows),
        "levels_by_label": {k: dict(v) for k, v in levels.items()},
        "all": block(),
        "en": block(lambda r: r.get("language", "en") == "en"),
        "ms": block(lambda r: r.get("language") == "ms"),
        "mixed": block(lambda r: r.get("language") == "mixed"),
        "with_link": block(lambda r: r["_link"]),
        "no_link": block(lambda r: not r["_link"]),
        "no_link_no_phone": block(lambda r: not r["_link"] and not r["_phone"]),
    }
    return out


def annotate_links(rows, embedded) -> None:
    for row, e in zip(rows, embedded, strict=True):
        row["_link"] = row.get("contains_link", any(f.kind == "LINK" for f in e))
        row["_phone"] = row.get("contains_phone", any(f.kind == "PHONE" for f in e))
