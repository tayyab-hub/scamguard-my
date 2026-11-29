# Message Challenge Set v5 — dataset card

File: `message_challenge_v5.csv` (240 rows; SHA-256
`f327c56f24d7ea26055b828884f5a331420fca0cfdc89473556d9d21b3e7e43a`, recorded on 29 November 2026
before any evaluation).

## Purpose and status

Independent final holdout for the 29 November 2026 development cycle (rules v5, fusion v6). It was
written **before** the improvement experiments started, kept outside the repository, and used
**once** for each of two engines under the pre-registered rule in `DECISION_RULE.md`. It is now
**used**: from this point it is a diagnostic set, not an independent test set.

## How it was written

- Written in a single pass by an AI assistant (a different model from the one that ran the
  experiments) that was told not to open, list or search any file on the computer and used only
  general knowledge; it wrote the file once and validated the counts.
- All content is synthetic (placeholder numbers, invented domains, fictional people).
- Composition: 100 SCAM, 115 LEGITIMATE, 25 SPAM; about half of each label in Malay or Manglish;
  42 scams have no link and no phone number; 5 rows marked ambiguous. Columns as in v4.
- Limitation: like v2–v4 it is AI-written, so its style may resemble the AI-written training
  notices and translations; it is not a sample of real messages.

## Results (AI review and phishing feed off, network blocked)

| Engine | Scam warned | Scam Elevated+ | Genuine warned | Genuine Elevated+ | Spam warned |
| --- | ---: | ---: | ---: | ---: | ---: |
| A: rules v4, fusion v5 (live before 29 Nov) | 88.0% | 62.0% | 37.4% | 12.2% | 44.0% |
| B: rules v5, fusion v6 (adopted) | 88.0% | 62.0% | 34.8% | 12.2% | 44.0% |

Malay/Manglish scams warned: 87.8% (both). Scams with no link or phone at Elevated+: 40.5% → 42.9%.
Raw files: `result_A_rules_v4_fusion_v5.json`, `result_B_rules_v5_fusion_v6.json`.
