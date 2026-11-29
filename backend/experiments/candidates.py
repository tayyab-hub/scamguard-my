# Candidate engine policies for the 29 November 2026 experiments. Each candidate is a set of
# monkeypatches applied only inside the experiment process (the app package is never edited);
# the chosen candidate is ported to backend/app/ml as a patch file afterwards.

from __future__ import annotations

import math
import re
from dataclasses import replace

import mexp as M

F, R = M.F, M.R
ORIGINAL_TACTIC_FLOOR = F._tactic_floor
ORIGINAL_ASSESS_RULES = R.assess_rules
ORIGINAL_DEFINITIONS = R.DEFINITIONS


# --------------------------------------------------------------------------- C1: cue floor
def cue_second_signal(lone_categories: frozenset[str] | None):
    """Single-cue Caution floor needs a second signal.

    A second signal is: a second tactic cue, another rule category with weight, or a link or
    phone number written in the message. lone_categories=None applies this to every cue;
    otherwise only the listed cues lose the floor when they stand alone. Without the floor the
    message falls back to its calibrated score (and the likely-spam lift, as in fusion).
    """

    def post(text, classification, rules, embedded, result):
        if result.reason != "SOCIAL_ENGINEERING_CUE" or embedded:
            return result
        categories = {i.category for i in rules.indicators}
        cues = categories & R.TACTIC_CATEGORIES
        others = {i.category for i in rules.indicators if i.weight > 0} - cues
        if len(cues) >= 2 or others:
            return result
        if lone_categories is not None and not cues <= lone_categories:
            return result
        score = F.calibrated_scam_score(classification, rules)
        risk = F._category(score)
        reason = "CALIBRATED_SIGNALS"
        if risk == F.RiskLevel.LOW and classification.probabilities["SPAM"] >= F.SPAM_FLOOR_PROBABILITY:
            score, risk, reason = F.thresholds()["CAUTION"], F.RiskLevel.CAUTION, "LIKELY_SPAM"
        return replace(result, risk_level=risk, risk_score=round(score, 4), reason=reason)

    return post


# --------------------------------------------------------------------------- C2: rule context
# A masked reference to an existing account or card ("account no. ****8823", "No. akaun
# berakhir 5521", "card ending 4821") names something the sender already holds; it is not a
# request for the number.
MASKED_REFERENCE = re.compile(
    r"^[\s.:#(]{0,4}(?:ending|ends? (?:in|with)|berakhir|[*x•]{2,})",
    re.IGNORECASE,
)
# Instructions to bring, show or collect a document in person, or a statement that a document
# is ready or credited, are not requests to send it in a message.
DOCUMENT_IN_PERSON = re.compile(
    r"\b(?:bring|bawa|carry|present|show|tunjuk(?:kan)?|collect(?:ion)?|ambil|diambil|"
    r"sedia untuk diambil|ready for collection|siap|dimasukkan ke|credited to|kaunter|counter)\b",
    re.IGNORECASE,
)
# Phrases that ask for data to be sent/typed; if any is in the clause the context is not benign.
DATA_REQUEST = re.compile(
    r"\b(?:reply|send|provide|share|give|submit|update|confirm|verify|fill|key in|enter|upload|"
    r"register|balas|hantar|beri(?:kan)?|kongsi|isi|kemas ?kini|sahkan|masukkan|muat naik|"
    r"sediakan|pass|forward|whatsapp|call|hubungi|telefon|video|camera|kamera|selfie|gambar|"
    r"photo|snap)\b",
    re.IGNORECASE,
)
MALAY_PASSWORD_CHANGED = re.compile(
    r"kata laluan[\w\s]{0,40}\b(?:telah|sudah|dah)\s+(?:berjaya\s+)?(?:ditukar|dikemas ?kini|"
    r"diset semula)\b",
    re.IGNORECASE,
)
# Manglish protective advice: a Malay negator followed by an English or colloquial verb.
MANGLISH_SAFETY = re.compile(
    r"\b(?:jangan|jgn|tak|tidak|x)\s+(?:share|send|give|bagi|forward|click|klik|reply|"
    r"dedahkan|kongsikan)\b",
    re.IGNORECASE,
)


def _clause(text: str, start: int, end: int) -> tuple[str, str, str]:
    left, right = 0, len(text)
    for separator in R.CLAUSE_BREAK.finditer(text):
        if separator.end() <= start:
            left = separator.end()
        elif separator.start() >= end:
            right = separator.start()
            break
    return text[left:start], text[start:end], text[end:right]


def benign_reference(category: str, text: str, start: int, end: int) -> bool:
    before, matched, after = _clause(text, start, end)
    clause = before + matched + after
    if category == "CREDENTIAL":
        if MALAY_PASSWORD_CHANGED.search(clause):
            return True
        # Code delivered next to the credential word, and nothing in the clause asks for it.
        near = before[-30:] + " " + after[:25]
        delivered = bool(re.search(r"\b\d{4,8}\b", near))
        return delivered and not DATA_REQUEST.search(clause)
    if category == "PERSONAL_DATA":
        if MASKED_REFERENCE.search(text[end : end + 12]):
            return True
        return bool(DOCUMENT_IN_PERSON.search(clause)) and not DATA_REQUEST.search(clause)
    return False


SAFETY_V5 = re.compile(R.SAFETY_CONTEXT.pattern + "|" + MANGLISH_SAFETY.pattern, re.IGNORECASE)


# Regex boundary fixes in MONEY_REQUEST: "borrow RM300", "lend me RM50", "pinjam RM300" failed
# because the trailing \b after "rm"/a single digit needs a non-word character next.
def money_request_fixed():
    out = []
    for d in ORIGINAL_DEFINITIONS:
        if d.category == "MONEY_REQUEST":
            pattern = d.pattern.pattern
            pattern = pattern.replace(
                r"lend me (?:some )?(?:money|cash|rm|\$|\d)",
                r"lend me (?:some )?(?:money|cash|(?:rm|\$) ?\d[\d,.]*|\d[\d,.]*)",
            )
            pattern = pattern.replace(
                r"can i borrow (?:some )?(?:money|cash|rm|\$|\d)",
                r"can i borrow (?:some )?(?:money|cash|(?:rm|\$) ?\d[\d,.]*|\d[\d,.]*)",
            )
            pattern = pattern.replace(
                r"borrow (?:some|rm|\$)", r"borrow (?:some|(?:rm|\$) ?\d[\d,.]*)"
            )
            pattern = pattern.replace(
                r"pinjam (?:duit|wang|rm)", r"pinjam (?:duit|wang|(?:rm|\$) ?\d[\d,.]*)"
            )
            assert pattern != d.pattern.pattern
            d = R.IndicatorDefinition(d.category, d.label, re.compile(pattern, re.IGNORECASE), d.weight)
        out.append(d)
    return tuple(out)


def rules_v5(text: str, trusted_links: tuple[str, ...] = ()):
    """assess_rules with category-specific benign-reference checks (copy of rules v4 loop)."""
    indicators = []
    suppressed = 0
    for link in trusted_links:
        start = text.lower().find(link.lower())
        if start >= 0:
            text = text[:start] + ("x" * len(link)) + text[start + len(link) :]
    normalized, offsets = R.rule_text(text)
    for definition in R.DEFINITIONS:
        for match in definition.pattern.finditer(normalized):
            if R.protective_context(normalized, match.start(), match.end()) or benign_reference(
                definition.category, normalized, match.start(), match.end()
            ):
                suppressed += 1
                continue
            indicators.append(
                R.Indicator(
                    definition.category,
                    definition.label,
                    R._snippet(text, offsets[match.start()], offsets[match.end() - 1] + 1),
                    definition.weight,
                )
            )
            break
    return _score(indicators, suppressed, normalized != text.casefold())


def _score(indicators, suppressed, normalization_applied):
    # Identical to the combination section of rules v4 assess_rules.
    categories = {i.category for i in indicators}
    if "IMPERSONATION" in categories and not categories & R.AUTHORITY_PARTNERS:
        indicators = [
            R.Indicator(i.category, i.label, i.snippet, 0.0) if i.category == "IMPERSONATION" else i
            for i in indicators
        ]
    score = sum(i.weight for i in indicators)
    if "URGENCY" in categories and categories & {"CREDENTIAL", "FINANCIAL", "REDIRECTION"}:
        score += R.URGENCY_COMBINATION_WEIGHT
    authority_pressure = categories & {
        "THREAT", "CREDENTIAL", "PERSONAL_DATA", "MONEY_REQUEST", "SAFE_ACCOUNT", "CODE_REQUEST",
    } or ("FINANCIAL" in categories and categories & {"URGENCY", "REDIRECTION", "SUSPICIOUS_ACTION"})
    if "IMPERSONATION" in categories and authority_pressure:
        score += R.AUTHORITY_COMBINATION_WEIGHT
    if "PRIZE" in categories and categories & {"FINANCIAL", "REDIRECTION", "SUSPICIOUS_ACTION"}:
        score += R.PRIZE_COMBINATION_WEIGHT
    payment = {"MONEY_REQUEST", "IRREVERSIBLE_PAYMENT", "PERSONAL_DATA", "CREDENTIAL"}
    if "IDENTITY_CHANGE" in categories and categories & payment:
        score += R.IDENTITY_MONEY_COMBINATION_WEIGHT
    if "SECRECY" in categories and categories & (payment | {"FINANCIAL"}):
        score += R.DISCREET_PAYMENT_COMBINATION_WEIGHT
    if "ADVANCE_FEE" in categories and categories & (payment | {"FINANCIAL", "IMPERSONATION"}):
        score += R.OFFER_PAYMENT_COMBINATION_WEIGHT
    if "DISCREET_REQUEST" in categories and categories & payment:
        score += R.DISCREET_PAYMENT_COMBINATION_WEIGHT
    if "UNSOLICITED_CONTACT" in categories and categories & {
        "PLATFORM_SHIFT", "UNSOLICITED_OFFER", "IRREVERSIBLE_PAYMENT",
    }:
        score += R.CONTACT_SHIFT_COMBINATION_WEIGHT
    if "UNSOLICITED_OFFER" in categories and categories & {
        "PLATFORM_SHIFT", "IRREVERSIBLE_PAYMENT", "FINANCIAL", "MONEY_REQUEST",
    }:
        score += R.OFFER_PAYMENT_COMBINATION_WEIGHT
    return R.RuleAssessment(min(score, 1.0), indicators, suppressed, normalization_applied=normalization_applied)


# Currency amounts and times written without a space ("RM300", "USD1,500", "2k", "10pm") are not
# leetspeak. Rules v4 turned "RM300" into "rmeoo", so no pattern containing "rm ?\d" could match
# the most common Malaysian way of writing an amount.
NOT_LEET = re.compile(
    r"(?:rm|usd|sgd|myr|us)\d+|\d+(?:k|mil|am|pm|st|nd|rd|th|h|hrs?|mins?|jam|minit|gb|mb|g)",
    re.IGNORECASE,
)


def rule_text_v5(text: str) -> tuple[str, list[int]]:
    """rules v4 rule_text, except that NOT_LEET tokens keep their digits."""
    characters: list[str] = []
    offsets: list[int] = []
    for index, character in enumerate(text):
        if character in "​‌‍⁠﻿":
            continue
        normalized = R.unicodedata.normalize("NFKC", character).casefold().replace("’", "'")
        characters.extend(normalized)
        offsets.extend([index] * len(normalized))
    normalized = "".join(characters)
    for token in re.finditer(r"\b[a-z0-9]+\b", normalized):
        value = token.group()
        if NOT_LEET.fullmatch(value):
            continue
        if any(c.isalpha() for c in value) and any(c.isdigit() for c in value):
            characters[token.start() : token.end()] = value.translate(R.LEET)
    normalized = "".join(characters)
    removed = {
        index
        for match in R.SPACED_WORD.finditer(normalized)
        for index in range(match.start(), match.end())
        if not normalized[index].isalpha()
    }
    return (
        "".join(c for i, c in enumerate(normalized) if i not in removed),
        [offset for i, offset in enumerate(offsets) if i not in removed],
    )


def rules_patches(benign=True, safety=True, money=False, currency=False):
    patches = []
    if currency:
        patches.append((R, "rule_text", rule_text_v5))
    if benign:
        patches.append((R, "assess_rules", rules_v5))
    if safety:
        patches += [(R, "SAFETY_CONTEXT", SAFETY_V5), (F, "SAFETY_CONTEXT", SAFETY_V5)]
    if money:
        patches.append((R, "DEFINITIONS", money_request_fixed()))
    return patches


# --------------------------------------------------------------------------- C3: model-only band
def model_only_threshold(threshold: float):
    """A Caution that rests on the model alone (no weighted rule indicator, no link or phone in
    the message) needs a calibrated score of at least `threshold` instead of 0.05."""

    def post(text, classification, rules, embedded, result):
        if (
            result.reason == "CALIBRATED_SIGNALS"
            and str(result.risk_level) == "CAUTION"
            and rules.score == 0
            and not embedded
            and result.risk_score < threshold
        ):
            return replace(result, risk_level=F.RiskLevel.LOW, reason="MODEL_ONLY_BELOW_BAND")
        return result

    return post


# --------------------------------------------------------------------------- C4/C5: calibrators
def calibrator_patch(coefficients, intercept, shrink_k: float | None):
    """Replace the calibrator; optionally shrink low-coverage model probabilities to the prior."""
    prior = F.NO_FEATURE_PRIOR

    def score(classification, rules):
        p = classification.probabilities
        if not classification.matched_features:
            p = prior
        elif shrink_k:
            w = min(1.0, classification.matched_features / shrink_k)
            p = {k: w * p[k] + (1 - w) * prior[k] for k in p}
        features = (F._logit(p["SCAM"]), F._logit(p["SPAM"]), rules.score)
        total = intercept + sum(c * v for c, v in zip(coefficients, features, strict=True))
        return 1 / (1 + math.exp(-total))

    return [(F, "calibrated_scam_score", score)]
