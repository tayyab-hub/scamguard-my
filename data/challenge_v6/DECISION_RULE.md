# Pre-registered rule for the external-AI comparison on sealed set v6 (written before any AI call)

Set: message_challenge_v6.csv (200 synthetic messages: 80 scam, 100 genuine, 20 spam), sha256 901885b1…766e.
Development/diagnostic data allowed for checking the harness: challenge v4 (already used).
Candidates (backend/experiments/evaluate_external_ai.py): A local (deployed rules v5 + fusion v6),
B hybrid up-only (existing integration), C Gemini-only (reviewer risk_signal with the same bands),
D bidirectional bounded hybrid (B + one downward step for weak model-only Caution).
Each candidate is run once on v6; the harness and thresholds are frozen before that run.

A hybrid (B or D) is "meaningfully better" than A only if, on v6:
1. genuine messages warned fall by at least 5 percentage points (>= 5 of 100), and
2. scam messages warned do not fall at all, and scams at Elevated or High do not fall by more than 2 points, and
3. genuine messages at Elevated or High do not rise, and
4. the reviewer answered validly (COMPLETED) for at least 90% of the messages it was asked about.
Paired exact McNemar tests are reported for the genuine-warned and scam-warned changes; with this sample a
difference is only called statistically significant if p < 0.05.
Even if a hybrid passes, production stays local-only unless (a) a paid or data-protected API tier is used
(unpaid Gemini prompts may be used by Google), (b) the per-message consent box remains, and (c) the student
approves. Otherwise the result is reported as an experiment and the local engine is kept.
2026-11-29T05:04:43Z

Addendum (written before any call on v6, 2026-11-30T07:16:53Z): the free quota of gemini-3.5-flash was used up in
the v4 trials (21 of 35 valid answers). The v6 run uses gemini-3.5-flash-lite instead (same
generation, own free quota; Gemini 2.5 models return HTTP 404 for this key). Client settings: 60 s
timeout, 8 s between calls, up to 2 retries after a timeout or 429. Decision rule, thresholds and
candidates A-D are unchanged. Results apply to gemini-3.5-flash-lite only.

Run log: v6 run with gemini-3.5-flash-lite started about 07:20Z; paused at the student's request at 2026-11-30T07:41:00Z after about 125-139 cached answers (0 errors). No results were computed or viewed. Resuming reuses the cached answers (same model, same settings) and completes the single run.
