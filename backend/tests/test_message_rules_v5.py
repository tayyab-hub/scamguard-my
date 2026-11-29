# message-rules-v5 / message-fusion-v6 regressions (see
# docs/experiments/MESSAGE_EXPERIMENTS_2026-11-29.md): ringgit amounts survive rules-only
# normalisation, references to a code or document the reader already holds are not requests,
# Manglish protective advice is recognised without weakening Malay secrecy demands, and a weak
# model-only Caution is reported as Low. Messages are authored examples, not challenge-set rows.

import pytest

from app.core.config import Settings
from app.ml.engine import build_message_engine
from app.ml.rules import assess_rules, rule_text


@pytest.fixture(scope="module")
def engine():
    return build_message_engine(Settings(persistence_enabled=False, ai_review_enabled=False))


def categories(text):
    return {indicator.category for indicator in assess_rules(text).indicators}


def test_ringgit_amounts_keep_their_digits():
    assert rule_text("Pinjam RM300 dulu")[0] == "pinjam rm300 dulu"
    # Letter/digit spellings are still normalised.
    assert rule_text("v3rify your 0TP")[0] == "verify your otp"


@pytest.mark.parametrize(
    "text",
    [
        "Boleh tolong pinjam RM300 dulu? Nanti saya bayar balik",
        "Can you lend me RM250 until Friday?",
        "Bro can I borrow RM80 for the deposit",
    ],
)
def test_money_requests_with_unspaced_amounts_are_found(text):
    assert "MONEY_REQUEST" in categories(text)


@pytest.mark.parametrize(
    ("text", "category"),
    [
        (
            "Your OTP is 730156 for a purchase of RM50.00. Valid for 3 minutes.",
            "CREDENTIAL",
        ),
        ("Kod pengesahan anda ialah 291643. Sah selama 5 minit.", "CREDENTIAL"),
        ("Bill for Oct is RM28.60. Account no. ****8823.", "PERSONAL_DATA"),
        (
            "Temujanji anda pada 19/11 jam 8 pagi. Sila bawa kad temujanji dan MyKad.",
            "PERSONAL_DATA",
        ),
    ],
)
def test_references_to_what_the_reader_holds_are_not_requests(text, category):
    assert category not in categories(text)


@pytest.mark.parametrize(
    ("text", "category"),
    [
        (
            "Your OTP is 730156. Reply with the OTP to cancel the transfer.",
            "CREDENTIAL",
        ),
        (
            "Please reply with your IC number and account no. to receive the refund",
            "PERSONAL_DATA",
        ),
        (
            "Bawa MyKad anda dan hantar gambar MyKad kepada pegawai kami",
            "PERSONAL_DATA",
        ),
        ("Sila maklumkan kod pengesahan 482913 kepada pegawai kami", "CREDENTIAL"),
        ("Please read out the OTP 730156 to our officer now", "CREDENTIAL"),
    ],
)
def test_requests_for_codes_or_details_are_still_found(text, category):
    assert category in categories(text)


def test_manglish_protective_advice_and_malay_secrecy(engine):
    otp = engine.analyse("Shopee: OTP you 604418 utk login. Jangan share dgn sesiapa.")
    assert otp.risk_level in {"LOW", "CAUTION"}
    secrecy = categories("Saya pegawai polis. Jangan beritahu sesiapa, ini siasatan sulit.")
    assert "SECRECY" in secrecy


def test_model_only_band_reason_is_explained(engine):
    from app.ml.fusion import calibrator

    assert calibrator()["model_only_caution"] > calibrator()["thresholds"]["CAUTION"]
    result = engine.analyse("Hi tenants, the lift at Block A will be serviced on Tuesday.")
    assert result.risk_level in {"LOW", "CAUTION"}
    reason = result.components["fusion"]["reason"]
    assert result.components["assessment_basis"]["decision"]
    if reason == "MODEL_ONLY_WEAK":
        assert result.risk_level == "LOW"
