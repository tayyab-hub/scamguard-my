# Challenge set v6 (external-AI comparison)

200 synthetic, AI-written messages (80 scam, 100 genuine, 20 spam; half English, half Malay or
Manglish), written on 29 November 2026 and kept outside the repository until it was used.
SHA-256 of `message_challenge_v6.csv`: `901885b14c699aff92371af1ce785ff320202dc8f129eef365ea890b459a766e`.

**Use record:** used once, on 30 November 2026, for the comparison of the local Message engine with
Google Gemini (`backend/experiments/evaluate_external_ai.py`, model `gemini-3.5-flash-lite`, free
tier). The decision rule (`DECISION_RULE.md`) was written before the set was opened; its addendum
records the model change and the pause. It is no longer a holdout.

| Set-up | Scams warned | Genuine warned | Genuine Elevated or High | Spam warned |
| --- | --- | --- | --- | --- |
| A local engine (deployed) | 70/80 (87.5%) | 37/100 | 8 | 12/20 |
| B existing hybrid (review can only raise) | 72/80 (90.0%) | 38/100 | 8 | 12/20 |
| C Gemini only | 80/80 (100%) | 67/100 | 7 | 18/20 |
| D two-way hybrid (review can lower a weak model-only Caution) | 72/80 (90.0%) | 31/100 | 8 | 10/20 |

Valid reviewer answers: 200 of 200. D met all four criteria of the rule (genuine warned -6 points,
no scam lost, genuine Elevated+ unchanged, valid answers 100%), but the change is not statistically
significant (exact McNemar on genuine messages, 7 vs 1, p = 0.070). B did not meet criterion 1.
Gemini alone warned far more genuine messages than the local engine (8 fewer vs 38 more, p < 0.001).

Decision: the live system stays local-only (the rule also needs a paid, data-protected tier, the
per-message consent box and the student's approval). D is recorded as future work.

Files: `result_gemini_3.5_flash_lite.json` (per-message levels and review status, no API key),
`decision_output.txt` (output of the decision script).
