# Message engine experiments — 29 November 2026

**Question:** can the Message engine (model `message-tfidf-logreg-v3`, rules `message-rules-v4`,
fusion `message-fusion-v5`) warn on fewer genuine messages without losing scam detection?

**Answer:** a small, general improvement exists. The proposed build (rules `message-rules-v5`,
fusion `message-fusion-v6`, same model) passes the pre-stated acceptance rule. The measured gain
is clear on development data and on challenge set v4 (diagnostic), but on challenge sets v2+v3 it
is one message. It is offered as a patch, not applied:
[`proposed_engine_change.patch`](proposed_engine_change.patch) (engine) and
[`proposed_test_update.patch`](proposed_test_update.patch) (two version pins and new tests).

Results: [`message_experiments_2026-11-29.json`](message_experiments_2026-11-29.json) (all
candidates), [`root_cause_2026-11-29.json`](root_cause_2026-11-29.json) (current engine),
[`root_cause_patched_2026-11-29.json`](root_cause_patched_2026-11-29.json) (proposed engine),
[`url_path_check_2026-11-29.json`](url_path_check_2026-11-29.json). Code: `backend/experiments/`.

## 1. Data roles

| Data | Rows | Role here |
| --- | ---: | --- |
| English train + validation split (Mendeley SMS) | 4,637 | Development. Model probabilities are out-of-fold (5 grouped folds, the v5 calibration recipe), so the model never scores a message it, or its translation, was trained on. |
| Malay/Manglish translations | 1,377 | Development (in the fold group of their English source). |
| Written notices v1 | 600 | Development (own fold group). |
| Challenge v2 | 233 | Development (already used for the 9 November error analysis). |
| Challenge v3 | 237 | **Diagnostic.** Errors studied; never used to choose a parameter. |
| Challenge v4 | 240 | **Diagnostic, not independent.** Errors studied (two of its genuine rows, x157 and x194, show patterns that the rule change also addresses; the same patterns occur in nine development notices). Reported separately. |
| English test split | 1,160 | Final check only. Not tuned on. |
| Sealed v5 | — | Not accessed. |

All runs: network blocked (`socket.connect` and `getaddrinfo` patched), AI reviewer off,
phishing feed off, the same embedded URL and Phone engines as production.

## 2. Method

1. `prepare.py` rebuilds every component per row and checks that the experiment pipeline gives
   exactly the same category as `engine.analyse` (0 mismatches on test, v2, v3 and v4). The
   out-of-fold development features reproduce the shipped v5 calibrator to 8 decimals
   (1.65330876, 0.55685935, 3.0428236; intercept 0.51967051).
2. `root_cause.py` attributes every warning on a genuine message to the fusion reason that set
   it, and runs single-mechanism ablations (no single-cue floor, no likely-spam lift, no embedded
   raise).
3. `evaluate_candidates.py` scores each candidate under identical conditions. Candidates are
   monkeypatches inside the experiment process only. Parameters are chosen on development data.
4. **Acceptance rule (from the task brief, applied unchanged):** on v2+v3 combined **and** on v4,
   scams warned (Caution+) may fall by at most 1 point, scams at Elevated+ may not fall, and
   genuine warned must fall; English test scams warned stays 100%. I added: development scams
   warned may fall by at most 1 point.
5. **Selection rule:** among acceptable candidates, the largest fall in genuine warnings on
   development + v2+v3, excluding changes that remove a warning for a documented playbook that
   the data cannot measure (see C1b). v4 is never used to choose.

## 3. Baseline reproduction

| Set | Scam warned | Scam Elevated+ | Scam missed | Genuine warned | Genuine Elevated+ | Spam warned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development (OOF) | 98.6% | 91.8% | 1.4% | 4.6% | 0.7% | 88.5% |
| English test | **100%** | **90.6%** | 0.0% | **1.1%** | 0.1% | 93.1% |
| v2 | 94.1% | 75.5% | 5.9% | 26.7% | 1.9% | 50.0% |
| v3 | 94.1% | 74.5% | 5.9% | 20.9% | 4.5% | 68.0% |
| v2+v3 | 94.1% | 75.0% | 5.9% | 23.7% | 3.3% | 58.8% |
| v4 (diagnostic) | **93.0%** | **76.0%** | **7.0%** | **32.2%** | **5.2%** | 48.0% |

The brief's numbers are reproduced exactly.

## 4. Root causes

### 4.1 Genuine messages warned (v2 + v3 + v4: 88 of 330)

| Mechanism (final fusion reason) | v2 | v3 | v4 | Total |
| --- | ---: | ---: | ---: | ---: |
| Calibrated score ≥ 0.05 from the **model alone** (rule score 0 would still give Caution) | 17 | 15 | 24 | **56 (64%)** |
| Single-cue Caution floor (`SOCIAL_ENGINEERING_CUE`) | 4 | 3 | 5 | 12 (14%) |
| Rule score lifted a low model score into Caution | 3 | 2 | 3 | 8 |
| Service-notice cap (model score was Elevated+, capped at Caution) | 3 | 1 | 3 | 7 |
| Tactic playbook floor | 0 | 1 | 1 | 2 |
| Protective-notice cap, uncorroborated-model cap, official-channel cap | 1 | 1 | 1 | 3 |
| Likely-spam lift (P_SPAM ≥ 0.5) | 0 | 0 | 0 | **0** |
| Embedded link or phone raise | 0 | 0 | 0 | **0** |

- 28 of the 88 have no rule category at all. The most frequent categories on the rest are
  IMPERSONATION (24, usually weight 0 because a brand name alone adds nothing), FINANCIAL (17),
  IDENTITY_CHANGE (9), PERSONAL_DATA (6) and SUSPICIOUS_ACTION (6).
- Genuine Elevated+ (13): model alone 10, tactic playbook 2 (a Manglish OTP notice whose
  protective advice was not recognised, and a participant-list message where "before I send"
  matched ADVANCE_FEE), uncorroborated model 1.
- The single-cue floor is the only Caution for 12 genuine messages, but also for 14 scams
  (4 + 5 + 5). Ablating it lowers scams warned by 2 to 5 points per set.
- Development data shows the same picture: of 231 out-of-fold genuine warnings, 169 come from
  the model alone and 24 from the single-cue floor.
- Malay/Manglish: in v4, 13 of 34 Malay genuine messages are warned (38%), mostly notices and
  family money messages the model scores 0.05–0.3 with few matched features. Rule-level Malay
  gaps found: Manglish protective advice ("Jangan share dgn sesiapa") was not recognised, and
  "bawa MyKad" / "No. akaun berakhir 5521" counted as requests for personal data.

### 4.2 Missed scams (v2 6, v3 6, v4 7)

- 16 of 19 have no link and no phone number; 7 have no rule category; the rest have only
  FINANCIAL and/or a zero-weight brand name.
- The model is not short of vocabulary on them (median 18–25 matched features). They are
  conversational marketplace, rental, ticket, task-job and "lend me money" scams that read
  like ordinary chat.
- **A rule defect found:** rules-only normalisation treated "RM300" as leetspeak and turned it
  into "rmeoo", so no pattern containing `rm ?\d` could match an amount written without a space,
  the usual Malaysian form. MONEY_REQUEST also required a word boundary straight after "rm" or
  the first digit ("borrow RM300", "lend me 50", "pinjam RM300" never matched).
- 6 to 8 scams per set reach Elevated+ only through an embedded link or phone check.

## 5. Candidates

| Candidate | What changes | Parameter source |
| --- | --- | --- |
| C1a | Every single tactic cue needs a second signal (another weighted rule, second cue, link or phone) | none |
| C1b | Only a lone new-number claim (no request, link or phone) loses the Caution floor | none |
| C2a | Benign references: credential word next to the code it delivers; masked account/card ("****8823", "berakhir"); in-person document ("bawa MyKad", "ready for collection"); Malay "password changed"; Manglish protective advice ("jangan share", but not "jangan beritahu", which stays secrecy) | patterns from development notices and the v2 analysis |
| C2b | Keep digits in amounts and times ("RM300", "USD1500", "10pm") during leetspeak normalisation; MONEY_REQUEST boundary fix | bug fix |
| C2 | C2a + C2b (rules v5) | — |
| C3 | A Caution resting on the model alone (rule score 0, no link or phone) needs calibrated ≥ T | T = largest grid value (0.06–0.20) costing ≤ 0.5 pt dev scams warned → **0.07** |
| C2+C3 | Both | T re-chosen with rules v5 → 0.07 |
| **C2+C3_refit** | Both, calibrator refitted on rules-v5 scores (same recipe) | coefficients 1.6493, 0.5538, 3.1561; intercept 0.5112; T → 0.07 |
| C4 | Calibrator with low-coverage shrinkage to the prior | k by 5-fold CV log loss → k = none (no shrinkage wins), so identical to baseline |
| C5 | Retrain model v3 recipe with class_weight none or {1, 2, 2}, recalibrate | — |

| Candidate | Dev scam W / E+ | Dev gen W | v2+v3 scam W / E+ / miss | v2+v3 gen W / E+ | v4 scam W / E+ / miss | v4 gen W / E+ | Test scam W | Test gen W | Accept |
| --- | --- | ---: | --- | --- | --- | --- | ---: | ---: | --- |
| baseline | 98.6 / 91.8 | 4.6 | 94.1 / 75.0 / 5.9 | 23.7 / 3.3 | 93.0 / 76.0 / 7.0 | 32.2 / 5.2 | 100 | 1.1 | — |
| C1a | 98.6 / 91.8 | 4.2 | **91.2** / 75.0 / 8.8 | 20.5 / 3.3 | 92.0 / 76.0 / 8.0 | 29.6 / 5.2 | 100 | 1.1 | no |
| C1b | 98.6 / 91.8 | 4.5 | 94.1 / 75.0 / 5.9 | 20.9 / 3.3 | 93.0 / 76.0 / 7.0 | 31.3 / 5.2 | 100 | 1.1 | yes* |
| C2a | 98.6 / 91.8 | 4.4 | 94.1 / 75.0 / 5.9 | 23.7 / 3.3 | 93.0 / 76.0 / 7.0 | 30.4 / 4.3 | 100 | 1.1 | no |
| C2b | 98.6 / 91.8 | 4.6 | 94.6 / 75.5 / 5.4 | 23.7 / 3.3 | 93.0 / 76.0 / 7.0 | 32.2 / 5.2 | 100 | 1.1 | no |
| C2 | 98.6 / 91.8 | 4.4 | 94.6 / 75.5 / 5.4 | 23.7 / 3.3 | 93.0 / 76.0 / 7.0 | 30.4 / 4.3 | 100 | 1.1 | no |
| C3 | 98.3 / 91.8 | 3.9 | 94.1 / 75.0 / 5.9 | 22.8 / 3.3 | 93.0 / 76.0 / 7.0 | 28.7 / 5.2 | 100 | 0.8 | yes |
| C2+C3 | 98.3 / 91.8 | 3.7 | 94.6 / 75.5 / 5.4 | 22.8 / 3.3 | 93.0 / 76.0 / 7.0 | 26.1 / 4.3 | 100 | 0.8 | yes |
| C2+C1b+C3 | 98.3 / 91.8 | 3.6 | 94.6 / 75.5 / 5.4 | 20.0 / 3.3 | 93.0 / 76.0 / 7.0 | 25.2 / 4.3 | 100 | 0.8 | yes* |
| **C2+C3_refit** | 98.2 / 91.8 | 3.7 | 94.6 / 75.5 / 5.4 | 23.3 / 3.3 | 93.0 / 77.0 / 7.0 | 26.1 / 4.3 | 100 | 0.8 | **yes** |
| C4 | = baseline | | | | | | | | no |
| C5 none | 98.3 / 91.6 | 4.3 | 94.1 / **72.5** / 5.9 | 23.7 / 3.3 | 91.0 / 74.0 / 9.0 | 31.3 / 4.3 | 100 | 0.8 | no |
| C5 {1,2,2} | 98.4 / 91.5 | 4.3 | 94.1 / **72.5** / 5.9 | 22.8 / 3.3 | 92.0 / 75.0 / 8.0 | 31.3 / 4.3 | 100 | 0.8 | no |

W = warned (Caution+), E+ = Elevated or High, miss = Low or insufficient evidence, all in %.
*Meets the numeric rule but excluded by policy (below).

Why the others were not chosen:

- **C1a** loses lone-cue scams (wrong-number openers, gift-card or crypto requests with no
  second category): 3 points of scams warned on v2+v3.
- **C1b** removes Caution from new-number announcements. That is also the first message of the
  documented "Hi Mum, new number" playbook, where the money request usually follows later. No
  development or challenge scam is an opener-only message, so the data cannot measure what C1b
  would miss. The verification advice costs a reader little. This is a product decision for the
  owner; it is not in the patch.
- **C2 alone** does not lower v2+v3 genuine warnings, so it fails the rule on its own, though it
  improves scams and changes no genuine message for the worse.
- **C4:** low-coverage shrinkage made cross-validated log loss worse at every k (0.0833 → 0.0834
  to 0.1015), so the shipped calibrator is already the best of this family.
- **C5:** reweighting classes lowers scam Elevated+ by 2.5 points on v2+v3. Recalibration cannot
  recover it.
- **C2+C3 versus C2+C3_refit:** the two differ by one v2 message (a delivery-rider note warned
  after the refit) and one v4 scam (Elevated after the refit). I chose the refit for consistency:
  the calibrator should be fitted on the rule version it is used with, as every earlier fusion
  version was. This tie-break was decided after seeing both results.

## 6. Recommended candidate: C2+C3_refit (rules v5, fusion v6)

What changes (all in `backend/app/ml`, model unchanged):

1. `rules.py` (message-rules-v5): amount-safe normalisation (`NOT_LEET`), MONEY_REQUEST
   boundary fix, Manglish protective advice in `SAFETY_CONTEXT`, `benign_reference()` for
   CREDENTIAL and PERSONAL_DATA matches. A match is discounted only when no data-request verb
   (reply, send, isi, hantar, sahkan, call, photo …) is in the same clause.
2. `artifacts/message_fusion_v6.json`: same recipe, rules-v5 rule scores, plus
   `model_only_caution: 0.07`. SHA-256 `44244297…eb681` is pinned in `fusion.py`.
3. `fusion.py` (message-fusion-v6): `model_only_band()`. A `CALIBRATED_SIGNALS` Caution with
   rule score 0 and no link or phone in the message, and a calibrated score below 0.07, becomes
   Low (reason `MODEL_ONLY_WEAK`, score shown just below the Caution band, as the other caps do).
   Tactic floors, embedded checks and any rule evidence are unaffected.
4. `engine.py`: calls `model_only_band` after the official-channel step and explains the new
   reason.

The patched code was run end to end (`MEXP_BACKEND=<patched copy> prepare.py`): 0 mismatches
against its own `engine.analyse`, and exactly the C2+C3_refit numbers.

| Slice | Baseline | Proposed |
| --- | ---: | ---: |
| v2+v3 English genuine warned | 28.2% | 26.4% |
| v2+v3 Malay genuine warned | 15.9% | 17.5% (+1 message) |
| v2+v3 no-link-no-phone scams warned / Elevated+ | 92.5% / 64.2% | 93.3% / 65.0% |
| v4 Malay genuine warned (diagnostic) | 38.2% | 23.5% |
| v4 Manglish genuine warned (diagnostic) | 16.7% | 8.3% |
| v4 no-link-no-phone scams Elevated+ (diagnostic) | 58.7% | 60.9% |
| Dev Malay genuine warned | 12.6% | 9.3% |
| Dev notices genuine warned | 23.3% | 19.3% |
| Spam warned, dev / test / v2+v3 / v4 | 88.5 / 93.1 / 58.8 / 48.0% | 82.8 / 86.2 / 52.9 / 48.0% |

Rows whose category changed (full list from `diff_candidates.py C2+C3_refit`):

- v2: scams v043 Elevated→High and v073 Caution→High (amount fix); genuine v172 Low→Caution
  (refit); 1 spam Caution→Low.
- v3: scam w055 Low→Caution ("lend me RM300"); genuine w174 and w218 Caution→Low; 2 spam
  Caution→Low.
- v4 (diagnostic): scam x050 Caution→Elevated; genuine x157 Elevated→Low and x165, x179, x189,
  x194, x200, x233 Caution→Low.
- English test: 3 genuine and 6 spam Caution→Low; no scam changed.
- Development: 43 genuine down (41 Caution→Low, 1 Elevated→Low, 1 High→Low); 4 scams
  Caution→Low (three UK marketing-style "smishing" rows and one translation); 1 scam
  Elevated→High.

## 7. URL engine: genuine links with a path (task 6)

`url_path_check.py` reproduces the 2,000-row robustness slice exactly (22.15% warned) and
attributes it:

- 433 of 443 warnings come from one weak signal, SUSPICIOUS_KEYWORDS. It fires on the two
  synthetic paths `/login` and `/account/settings` (100% warned). The other six paths are warned
  0.4–0.8% of the time. The 22% is therefore a property of the slice (2 of 8 paths are login or
  account pages), not a general path problem.
- A login or account page on a host the engine does not recognise is the core phishing pattern.
  Caution ("verify the destination") is the intended output. Removing keyword-only Caution would
  cost only about 25 PhiUSIIL phishing URLs, but PhiUSIIL has no genuine URLs with paths. Its
  benefit can't be measured and its cost on modern login-page phishing can't either.
- In the Message sets the URL engine causes **no** genuine warning: every genuine link in v2–v4
  was rated Low. The v4 "genuine with link warned 17.9%" (5 of 28) comes from message text and
  model scores.

**No URL change is proposed.**

## 8. Tests

The tests were run with the worktree venv on temporary copies of HEAD `13ce064`. The worktree
was not modified.

| Build | Result |
| --- | --- |
| HEAD | 325 passed, 117 skipped (PostgreSQL/live-provider tests) |
| HEAD + engine patch | 323 passed, **2 failed**, 117 skipped. Both failures only pin the version strings (`message-fusion-v5`, `message-rules-v4`). |
| HEAD + engine patch + test patch | **338 passed**, 117 skipped (13 new tests in `test_message_rules_v5.py`) |

`ruff check` and `ruff format --check` pass on the patched files. Both patches pass
`git apply --check` on HEAD. Apply them inside the repository so `.gitattributes` keeps the
artifact LF; with CRLF the checksum fails at startup, by design.

## 9. Limitations and risks

- **Small effect where it is independent.** On v2+v3 genuine warnings fall by one message
  (51 → 50 of 215). Most of the measured gain is on development data (231 → 188 of 5,067
  genuine warned) and on v4. v4 is diagnostic: I studied its errors, and two of the seven
  genuine improvements there match patterns I had seen. Expect a smaller gain on sealed v5.
- **Spam warnings fall 5–7 points**, because the model-only band also applies to marketing with
  weak spam probability. Spam is not fraud, but some readers may want those messages flagged.
- **Four development scams lose their Caution** (marketing-like smishing rows). Dev scams warned
  98.6% → 98.2%, within the pre-stated 0.5-point budget for the band.
- **Benign-reference patterns could be imitated.** A scam that only says "bring your MyKad to
  the counter", or quotes a code without asking for it, loses a PERSONAL_DATA or CREDENTIAL
  match. Any request verb in the clause restores it, and links, numbers and tactic floors are
  unaffected.
- **The amount fix makes money patterns match more often.** On the evaluated sets it changed no
  genuine message, but genuine "can you lend me RM50" messages from friends will now get the
  single-cue Caution, as intended by the existing MONEY_REQUEST policy.
- All challenge sets, notices and translations are synthetic or AI-written. The 0.07 band edge
  is a policy choice chosen on development data; it is not a measured rate.
- The remaining main cause is unchanged: about 60% of genuine warnings still come from the
  model alone (Malay family and institutional notices at 0.07–0.35). Fixing it needs real,
  consented Malaysian genuine messages, not more rules.

## 10. Reproduce

From `backend/experiments`, using the main-checkout venv (it has scikit-learn). Set `MEXP_CACHE`
to a scratch folder to keep the cache out of the tree.

```
python prepare.py                       # components, reproduction check
python root_cause.py                    # docs/experiments/root_cause_2026-11-29.json
python evaluate_candidates.py           # docs/experiments/message_experiments_2026-11-29.json
python diff_candidates.py C2+C3_refit   # rows whose category changes
python url_path_check.py                # docs/experiments/url_path_check_2026-11-29.json
set MEXP_BACKEND=<copy with rules v5>\backend
python calibrate_fusion_v6.py <copy>\backend\app\ml\artifacts\message_fusion_v6.json
```

## Final decision on the sealed holdout (added 29 November 2026)

Before v5 was opened, the decision rule in `data/challenge_v5/DECISION_RULE.md` was written down,
and one safety change was added to the candidate: the benign-reference discount is also cancelled
by "tell / inform / read out / maklumkan / beritahu / bagitahu / bacakan" in the same clause, so a
request to read out a code is never discounted (two tests added). The adopted engine is therefore
the patch above plus that change.

Single run on v5 (240 new messages, AI review and phishing feed off), measured through the real
engine code:

| v5 | Scam warned | Scam Elevated+ | Genuine warned | Genuine Elevated+ |
| --- | ---: | ---: | ---: | ---: |
| Current engine (rules v4, fusion v5) | 88.0% | 62.0% | 37.4% | 12.2% |
| Adopted (rules v5, fusion v6) | 88.0% | 62.0% | 34.8% | 12.2% |

All four rule conditions hold, so the candidate is adopted. The same engines re-measured through
the real code on the other sets (`final_A_all_sets.json`, `final_B_all_sets.json`):

| Set | Scam warned A → B | Scam Elevated+ A → B | Genuine warned A → B | Genuine Elevated+ A → B | Spam warned A → B |
| --- | --- | --- | --- | --- | --- |
| English test (1,160) | 100 → 100 | 90.6 → 90.6 | 1.1 → 0.8 | 0.1 → 0.1 | 93.1 → 86.2 |
| v2 | 94.1 → 94.1 | 75.5 → 76.5 | 26.7 → 27.6 | 1.9 → 1.9 | 50.0 → 46.2 |
| v3 | 94.1 → 95.1 | 74.5 → 74.5 | 20.9 → 19.1 | 4.5 → 4.5 | 68.0 → 60.0 |
| v4 (diagnostic) | 93.0 → 93.0 | 76.0 → 77.0 | 32.2 → 26.1 | 5.2 → 4.3 | 48.0 → 48.0 |

Conclusions: the gain is real but modest on independent data (3 fewer warned genuine messages of
115 on v5; v2 has one more). v5 also shows that the v4 results were optimistic: on new messages the
engine misses 12% of scams (7% on v4) and puts 12.2% of genuine messages at Elevated or High (5.2%
on v4). The largest remaining cause is the model itself on ordinary Malay and English chat, which
needs real, consented Malaysian messages rather than more rules.
