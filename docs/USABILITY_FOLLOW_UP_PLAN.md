# Usability follow-up study (plan, 29 November 2026)

Status: **not yet run.** No follow-up responses exist. Do not report any follow-up result until
real participants have answered.

## Why a follow-up is needed

The first study (Google Form "SCAMGUARD Usability Study", 8 anonymous responses on 21 and
23 November 2026) used the final interface. The result page already had a risk heading with
guidance, a separate confidence level, a score explanation and compact sections. Even so:

| Question (8 participants) | Correct |
| --- | --- |
| Risk level of the "Hi mum" scam message (High) | 3 of 8 (2 answered Low, 2 could not see a result, 1 Caution) |
| Risk level of the phishing link (High) | 6 of 8 |
| Result for "Ok noted" (Insufficient evidence) | 4 of 8 |
| Does SCAMGUARD open the link? (No) | 3 of 8 (4 not sure, 1 yes) |
| Meaning of Low (no known pattern, still verify) | 4 of 8 (2 "definitely safe") |
| Meaning of Insufficient evidence | 6 of 8 |
| High is a warning, not proof | 5 of 8 |
| Risk versus confidence | 7 of 8 |

Changes made on branch `feat/final-hardening` because of these answers (commit `6eb3203`):

1. Confidence uses its own words (limited, moderate, strong). The old "Confidence: low" sat next to
   a High verdict and was a likely source of the "Low" answers.
2. The first guidance line under the verdict now says that Low does not mean safe, that High is a
   strong warning and not proof, and that Insufficient evidence is not a safe result.
3. URL and QR results state "SCAMGUARD did not open or visit this link" directly under the verdict.
4. External AI review no longer runs without consent, which removes its extra waiting time from
   ordinary checks (a possible reason why 2 participants could not see a result; not proven).

Whether these changes help can only be shown by a new study. They must not be described as having
fixed the problems until then.

## What to collect (minimum)

- **Participants:** at least 8 new volunteers who did not take the first study, aged 16 or over
  (16 to 17 with parent or guardian agreement), ideally at least 3 aged 35 or over and at least
  3 on a phone.
- **Version:** the deployed build that contains commit `6eb3203` or later. Record the date and
  the commit shown in the release notes.
- **Same form, same tasks:** reuse the existing Google Form with the same five tasks and the same
  comprehension questions, so the two studies can be compared. Make one copy of the form and add
  one question at the start: "Have you taken part in a SCAMGUARD study before?" (exclude "Yes").
- **Keep it anonymous:** no names, e-mails or real messages; participants use a test account and
  delete it at the end.
- **Record:** the response timestamps, the device type and whether each task was completed.

## How to analyse

- Report counts (for example 6 of 9), not percentages, because the group is small.
- Compare each comprehension question with the first study in one table (first study n = 8,
  follow-up n = new count).
- Treat any difference as a guide only: the groups are small and not randomised, so a change of one
  or two answers can be chance.
