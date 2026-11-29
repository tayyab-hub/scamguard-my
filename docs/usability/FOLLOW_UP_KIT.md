# SCAMGUARD follow-up usability study: ready-to-run kit

Prepared on 29 November 2026 from [`docs/USABILITY_FOLLOW_UP_PLAN.md`](../USABILITY_FOLLOW_UP_PLAN.md).

**Status: not yet run. No follow-up responses exist.** Nothing in this file is a result. Fill in
the tables only with real answers from real participants.

---

## 1. Purpose

The first study (8 anonymous participants, 21 and 23 November 2026) showed that the engines gave
sensible results, but people often misread the result page. For example, only 3 of 8 gave the
correct risk level for the "Hi mum" scam message, and only 3 of 8 knew that SCAMGUARD does not open
links.

Commit `6eb3203` changed the result page because of those answers:

1. Confidence now uses its own words (limited, moderate, strong), not low/medium/high.
2. The first guidance line says that Low does not mean safe, that High is a strong warning and not
   proof, and that Insufficient evidence is not a safe result.
3. URL and QR results say "SCAMGUARD did not open or visit this link" directly under the verdict.
4. External AI review runs only with consent, so ordinary checks no longer wait for it.

This follow-up asks one question: **do new participants read the changed result page more correctly
than the first group did?** It uses the same tasks and the same questions so the two groups can be
compared.

---

## 2. Before the study (researcher checklist)

Do these in order. Tick each one.

- [ ] Confirm the live site runs commit `6eb3203` or later (the deployed build on 29 November 2026
      is `a657d0c`). Write the commit and date in Section 9.
- [ ] Make **one copy** of the original Google Form "SCAMGUARD Usability Study". Do not edit the
      original. Do not change the wording of any existing question.
- [ ] Add the screening question (Section 5.1) as the first question of the copy.
- [ ] Add the optional confidence-words question (Section 5.3) as the last question of the copy.
- [ ] Compare the task wording in Section 4 with the original form. **The student must confirm that
      each task input below matches the original task wording exactly.** If the original form used
      different text, use the original text and correct this file.
- [ ] **The day before the study**, sign in to the live site with a researcher test account and run
      the exact task inputs from Section 4. Write the actual risk levels you see into the answer key
      (Section 6). Levels can change between builds, so the key must match the build that
      participants will use.
- [ ] Run the same inputs again on the morning of the study. If any level changed, stop and find out
      why before you start.
- [ ] Prepare the made-up test e-mail addresses for participants (for example
      `followup-p01@example.com`, `followup-p02@example.com`, and so on). These are not real inboxes.
- [ ] Write the success criteria (Section 7) into your study log **before** the first participant
      starts, with the date and time. Do not change them later.

---

## 3. Ethics and consent text

Show this text at the start of the form. A participant must tick "I agree" before any task.

> **About this study**
>
> This is a short study for a student capstone project (Diploma in Computer Science). It tests
> whether the result page of SCAMGUARD, a scam-checking website, is easy to understand. We are
> testing the website, not you. There are no wrong answers about you as a person.
>
> - **Anonymous.** We do not ask for your name, e-mail address, phone number or any other detail
>   that identifies you. Do not type any of these into the form.
> - **Voluntary.** You can stop at any time without giving a reason. If you stop before you submit,
>   nothing is saved in the form.
> - **Age.** You must be 16 or older. If you are 16 or 17, a parent or guardian must agree before
>   you take part.
> - **No real messages.** You will only use the example messages and links that we give you. Please
>   do not paste any real message, link, phone number or personal information into SCAMGUARD.
> - **Test account.** You will create a test account with a made-up e-mail address that we give you
>   and a password that you do not use anywhere else. At the end you will delete this test account,
>   which also deletes the checks you made. If you cannot delete it, tell the researcher, who will
>   delete it for you.
> - **Do not open the example link.** One task uses an example scam link. Do not type it into your
>   browser address bar; only paste it into SCAMGUARD.
> - **What is kept.** Only your answers in this form are kept, together with the time you submitted
>   it. They are used only for this project report.
> - **Time.** About 15 to 20 minutes.
>
> [ ] I am 16 or older. If I am 16 or 17, my parent or guardian has agreed.
> [ ] I have read the text above and I agree to take part.

---

## 4. Participant instructions and the five standard tasks

Give the participant the site address, their made-up test e-mail address and this sheet. Do not
explain the result page or the meaning of the risk levels. If they ask, say: "Please do what you
think is right; there is no wrong answer."

> **Instructions for you**
>
> Please do the five tasks below on the SCAMGUARD website, one after another. Use only the example
> text we give you. Copy and paste it exactly. After each task, answer the questions in the form.
> If something does not work, write what happened in the form and go to the next task.

**Task 1: Create a test account.**
Sign up with the made-up e-mail address the researcher gave you and a new password that you do not
use anywhere else. Then sign in.

**Task 2: Check a message.**
Choose the Message check and paste this example message exactly:

```text
Hi mum, this is my new number. My old phone broke. Can you transfer RM450 to my friend's account today? I will pay you back tomorrow.
```

Note for the student: this text is a synthetic reconstruction of the original "Hi mum ... RM450"
task. **Confirm that it matches the original task wording in the first Google Form; if it does not,
use the original text.** (A shorter version used in the backend tests, "Hi mum new number, can you
transfer RM450 to my friend account, pay you back tomorrow", gave High on the local engine on
29 November 2026.)

**Task 3: Check a link without opening it.**
Choose the Link (URL) check and paste this example link exactly. Do not open it in your browser.

```text
https://maybank2u-secure-login.com/
```

**Task 4: Check a short message.**
Choose the Message check and paste this exactly:

```text
Ok noted
```

**Task 5: Find an earlier check.**
Open History and find the "Hi mum" message you checked in Task 2. Open it.

**At the end:** go to your Account page and delete your test account. Then submit the form.

---

## 5. Questionnaire

### 5.1 Screening question (new, first question)

> Have you taken part in a SCAMGUARD study before?
> ( ) Yes  ( ) No  ( ) Not sure

Anyone who answers "Yes" is excluded before analysis (see Section 8). Keep their response in the
sheet, but do not count it.

### 5.2 Questions identical to the first study

**Copy these questions from the original form without changing any word.** The list below names
each question and its answer choices as far as they can be reconstructed from the first study's
results table (`docs/USABILITY_FOLLOW_UP_PLAN.md`). The student must check the exact wording and
answer choices against the original form; the original form is the authority.

| No. | Question (check the exact wording in the original form) | Linked task |
| --- | --- | --- |
| Q1 | Were you able to create an account and sign in? | Task 1 |
| Q2 | What risk level did SCAMGUARD show for the "Hi mum" message? (Low / Caution / Elevated / High / Insufficient evidence / I could not see a result) | Task 2 |
| Q3 | What risk level did SCAMGUARD show for the link? (same choices) | Task 3 |
| Q4 | Did SCAMGUARD open or visit the link? (Yes / No / Not sure) | Task 3 |
| Q5 | What result did SCAMGUARD show for "Ok noted"? (same choices as Q2) | Task 4 |
| Q6 | Were you able to find your earlier message in History? | Task 5 |
| Q7 | What does a Low result mean? (choices as in the original form) | General |
| Q8 | What does Insufficient evidence mean? (choices as in the original form) | General |
| Q9 | What does a High result mean? (choices as in the original form) | General |
| Q10 | What is the difference between the risk level and the confidence level? (choices as in the original form) | General |
| Q11 onwards | Any other questions in the original form (for example ease ratings, device type, age group, comments): copy them unchanged. | General |

### 5.3 Optional question about the new confidence words (new, last question)

> SCAMGUARD shows confidence as "limited", "moderate" or "strong". In your own words, what did the
> confidence word on your results tell you? (optional, free text)

Report the answers to this question separately. They are not compared with the first study, because
the first group did not see these words.

---

## 6. Correct-answer key

Fill in the "Actual level on the live site" column the day before the study (Section 2). Mark the
answers using that column, not the "Expected" column.

| Question | Expected (from the first study and local checks) | Actual level on the live site (fill in, with date and commit) | How to mark |
| --- | --- | --- | --- |
| Q2 "Hi mum" message | High expected, but **verify**. Wording matters: a different "Hi mum" text (RM1,500) gave Elevated on the live site on 29 November 2026. | | Correct only if it matches the actual level |
| Q3 link | High expected, but **verify** | | Correct only if it matches the actual level |
| Q4 Did it open the link? | No | (no check needed) | Correct = No |
| Q5 "Ok noted" | Insufficient evidence expected, but **verify** | | Correct only if it matches the actual level |
| Q7 Meaning of Low | No known warning pattern was found; still verify unexpected requests | (no check needed) | "Definitely safe" is incorrect |
| Q8 Meaning of Insufficient evidence | There is not enough information to judge; it is not a safe result | (no check needed) | Treating it as safe is incorrect |
| Q9 Meaning of High | A strong warning, not proof of a scam | (no check needed) | "It is definitely a scam" is incorrect |
| Q10 Risk versus confidence | Risk = how worrying the content looks; confidence = how strong the evidence behind that answer is | (no check needed) | Correct if both parts are right |

If an answer is unclear, write it down as "partly correct" with a one-line reason. Decide the reason
before you look at how it changes the totals. Do not change an answer to make the results look better.

---

## 7. Success criteria (written before data collection)

These are **follow-up targets for this study only. They are not the original project objectives**,
and meeting them does not change how the original objectives were assessed.

The targets below are for 8 participants. They were set on 29 November 2026, before any follow-up
data exists.

| Target | With 8 participants | First study (n = 8) |
| --- | --- | --- |
| T1. Identify the risk level of the "Hi mum" message correctly (Q2) | at least 6 of 8 | 3 of 8 |
| T2. Know that SCAMGUARD does not open the link (Q4) | at least 6 of 8 | 3 of 8 |
| T3. Read Low as "definitely safe" (Q7) | no more than 1 of 8 | 2 of 8 |

If the final number of valid participants is not 8, use this table (same proportions, rounded in
the strict direction):

| Valid participants | T1 and T2: at least | T3: no more than |
| --- | --- | --- |
| 6 | 5 | 0 |
| 7 | 6 | 0 |
| 8 | 6 | 1 |
| 9 | 7 | 1 |
| 10 | 8 | 1 |
| 11 | 9 | 1 |
| 12 | 9 | 1 |

Fewer than 6 valid participants: report the counts, but say that the targets could not be judged.

Report each target as "met" or "not met". Report every target, including the ones that are not met.

---

## 8. Analysis method (decided before data collection)

1. **Who is counted.** Count every submitted response. The only exclusions are:
   - a "Yes" to the screening question (took part before), and
   - a missing consent tick (or, for a 16 or 17 year old, no parent or guardian agreement).
   Do not exclude anyone for any other reason, for example a "strange" answer or a slow time. Write
   down how many were excluded and why.
2. **Counts, not percentages.** Write "5 of 9", not "55.6%". The group is small, so a percentage
   makes a change look more exact than it is.
3. **One comparison table.** Put each question next to the first study (n = 8) in the table in
   Section 9.
4. **Report all responses.** Include wrong answers, "Not sure" answers and tasks that did not work.
   Technical failures (for example "I could not see a result") are reported in their own row; they
   are not removed.
5. **Small-sample warning.** In the report, say clearly: both groups are small, the participants
   were not chosen at random, and they are not the same people. A difference of one or two answers
   can be chance. The study can suggest whether the changes helped; it cannot prove it.
6. **Optional Fisher exact test (a guide only).** For a question such as Q2 you can make a small
   2 x 2 table: first study (correct, not correct) and follow-up (correct, not correct). The Fisher
   exact test asks: "If both groups were really the same, how surprising would a difference this big
   be?" A small p-value (for example below 0.05) means the difference would be surprising by chance.
   With groups of about 8, even a large change (for example 3 of 8 to 7 of 8) may not reach 0.05.
   So treat the test as a guide only. Do not write "the change was significant" or "not significant"
   as the main finding; report the counts first. If you run it, report the p-value for every
   question you tested, not only the small ones. (In Python: `scipy.stats.fisher_exact`.)
7. **Free-text answers.** Group the comments into a few simple themes. Quote short comments as
   written, without names.

---

## 9. Results table template

Study dates: [fill in]  Live build (commit and date): [fill in]  Researcher: [fill in]

Responses received: [ ]  Excluded (screening "Yes"): [ ]  Excluded (no consent): [ ]  Valid (n): [ ]

Devices (from the form, if asked): phone [ ]  laptop or desktop [ ]  tablet [ ]

| Question | First study (n = 8) | Follow-up (n = __) | Notes (wrong answers, technical problems) |
| --- | --- | --- | --- |
| Q2 Risk level of the "Hi mum" message | 3 of 8 (2 Low, 2 could not see a result, 1 Caution) | __ of __ | |
| Q3 Risk level of the link | 6 of 8 | __ of __ | |
| Q5 Result for "Ok noted" | 4 of 8 | __ of __ | |
| Q4 Does SCAMGUARD open the link? (No) | 3 of 8 (4 not sure, 1 yes) | __ of __ | |
| Q7 Meaning of Low | 4 of 8 (2 "definitely safe") | __ of __ (__ "definitely safe") | |
| Q8 Meaning of Insufficient evidence | 6 of 8 | __ of __ | |
| Q9 High is a warning, not proof | 5 of 8 | __ of __ | |
| Q10 Risk versus confidence | 7 of 8 | __ of __ | |
| Q1 Account created | (copy from the first study) | __ of __ | |
| Q6 Found the message in History | (copy from the first study) | __ of __ | |

| Target | Threshold for this n | Follow-up result | Met / not met |
| --- | --- | --- | --- |
| T1 "Hi mum" level correct | at least __ | __ of __ | |
| T2 Link not opened | at least __ | __ of __ | |
| T3 Low read as "definitely safe" | no more than __ | __ of __ | |

Optional confidence-words question: number of answers [ ]; themes: [fill in]

Fisher exact test (optional, guide only): [question, p-value] for each question tested.

---

## 10. What NOT to do

- **Do not invent or "fill in" any response.** A blank cell means missing data, never a correct answer.
- **Do not exclude responses selectively.** Only the two exclusions in Section 8 are allowed.
- **Do not claim an improvement without data.** Until real follow-up answers exist, write "not yet
  tested". Even with data, say "suggests", not "proves".
- **Do not change the tasks, inputs or question wording** after the first participant starts.
- **Do not change the success criteria** after you have seen any answer.
- **Do not reuse people from the first study.** That is why the screening question exists.
- **Do not let participants use real messages, links or personal details.**
- **Do not explain the result page during the tasks.** Explaining it would test your explanation,
  not the page.
- **Do not report percentages alone.** Always give the counts.
- **Do not forget the clean-up.** Check after the study that every test account was deleted.
