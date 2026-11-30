# SCAMGUARD viva preparation guide

Written on 29 November 2026 and updated on 30 November 2026 for the final build (commit `3e00eba`,
deployed on 30 November 2026). The earlier builds `a657d0c` (29 November) and `986d1db` (security
headers and idle timeout, 30 November) are mentioned where their numbers differ.
Every number here comes from a file in this repository or from the verified project notes. The
source is named next to each number. If a line says **check before the viva**, open the source and
confirm it yourself before you quote it.

How to use this guide:

1. Learn the 2-minute story (Part 1) until you can say it without notes.
2. Draw the architecture picture (Part 2) on paper three times.
3. Read the questions (Part 3) aloud. Say each answer in your own words. Do not memorise them word
   for word; examiners notice.
4. Print the cheat sheet (Part 4) and read it on the morning of the viva.

A good rule for the whole viva: **say what you measured, say what you did not measure, and never
make a number sound bigger than it is.** Examiners give marks for honesty about limits.

---

## Part 1: The 2-minute project story

> Scams in Malaysia arrive in many forms: an SMS, a WhatsApp message, a link, a phone number or a
> QR code. Most tools check only one of these, and many give an answer without showing why.
>
> SCAMGUARD is a web application where a signed-in user can check all four. It has four separate
> engines. The Message engine uses a TF-IDF and logistic regression model together with
> hand-written rules for scam tactics, and the two are joined by a calibrated fusion step. The URL
> engine uses a Random Forest on 27 features of the link's host plus structural rules, and it never
> opens the link. The Phone engine reads numbering facts, such as premium-rate or VoIP, and gives
> no score, because a number alone cannot show intent. The QR engine decodes the image and sends
> the content to the right engine, or checks the structure of a payment code.
>
> Every result shows a risk level, a separate confidence level, the exact evidence that caused it
> and what the user should do next. Results are saved in a private history.
>
> I tested it with 703 automated tests, with controlled cases, and with challenge sets of new
> messages that were kept sealed until a single final measurement. On the final sealed set of 240
> messages, 88% of scams got a warning, but about a third of genuine messages also got a warning.
> An 8-person usability study showed that people often misread the result page, so I changed the
> wording. A follow-up study is still needed to show whether that helped.
>
> The system is deployed on Vercel, Render and Neon. The biggest lesson was that results on new,
> unseen data are always worse than results on data you have studied.

---

## Part 2: Architecture in one picture

```text
                        Browser (React + TypeScript, on Vercel)
                                       |
                      HTTPS, session cookie + CSRF token
                                       |
                        FastAPI backend (Python, on Render)
        +--------------+---------------+----------------+----------------+
        |              |               |                |                |
   Auth & accounts  Message engine   URL engine      Phone engine     QR engine
   Argon2id,        TF-IDF + LR      Random Forest   phonenumbers     decode image
   sessions,        + tactic rules   (host only)     library          (zxing-cpp)
   rate limits      + calibrated     + structural    numbering facts     |
                    fusion           rules           no score            v
                    (optional        + OpenPhish                     route content:
                    external AI,     list (text                      link -> URL
                    only with        compare only)                   number -> Phone
                    consent; off)                                    text -> Message
                                                                     payment -> EMV check
        +--------------+---------------+----------------+----------------+
                                       |
                         Neon PostgreSQL (users, sessions,
                         analyses, reset tokens, rate limits)
```

Source: `docs/PRODUCTION_DEPLOYMENT.md`, `docs/QR_INTELLIGENCE.md`, `docs/DATABASE.md`.

**Why this design?** Think of a hospital. You do not send every patient to one doctor who knows a
little about everything. You send them to the right specialist. A link, a phone number and a
message are very different things, so each one gets its own engine, and the QR engine acts like the
reception desk that sends each patient to the right room.

**Why not the alternatives?**

| Alternative | Why I did not choose it |
| --- | --- |
| One big LLM (for example GPT or Gemini) for everything | Every message would go to another company, which is a privacy problem. Results can change between calls, so they are hard to test. It costs money per call and adds waiting time. It cannot show calibrated, repeatable evidence. I kept an LLM only as an optional, consent-gated helper, and it is now off. |
| A transformer model (for example BERT) | It needs much more data and computing power. The free Render plan has 512 MB of memory; one backend process already uses about 97 MiB (peak 139 MiB) with the current engines (`docs/CONTROLLED_EVALUATION.md`). It is harder to explain which words caused a result. My data is small (6,614 training rows), so the gain is not guaranteed. |
| A mobile app | It needs two app stores, two builds and store review. A web app works on phones and laptops with one code base. The camera QR scan works in the browser. The cost is that I tested phones only by emulation in Chromium, not on real devices. |

---

## Part 3: Likely examiner questions with model answers

Each answer is short. After the answer, **Quote** gives the number or file to mention.

### A. Architecture and design

**Q1. Why did you build four separate engines and not one model?**
Each input type has different evidence. A message has words, a link has structure, a phone number
has numbering facts, and a QR code is only a container. One model would mix these and be hard to
explain. Separate engines can each be tested, versioned and improved alone. The QR engine reuses the
other three, so no logic is copied.
Quote: versions such as `message-fusion-v6`, `url_fusion_v4`, `phone-rules-v2`, `qr-risk-fusion-v3`.

**Q2. Why combine a machine learning model with hand-written rules?**
The model is good at general word patterns but cannot explain itself well and misses new tactics.
Rules catch specific tactics, such as "pay a fee first to release money" or "forward me the code",
and they give exact evidence snippets. Together they cover each other's weak spots. The fusion step
decides how much each one counts.
Quote: error analysis showed 25 of 36 missed scams had a rule hit but the model still pushed them to
Low (`docs/ERROR_ANALYSIS_2026-11-09.md`).

**Q3. Why not use one large language model for everything?**
Privacy, cost, speed and testability. A local model gives the same answer every time, so 703 tests
can check it. An LLM call sends the user's message to another company. It also added waiting time:
one production request took 6.5 s with Gemini on (single request, not a benchmark). The local
engines take under 3 ms each on my laptop.
Quote: `report-qa-findings.md` production check; `docs/CONTROLLED_EVALUATION.md` timings.

**Q4. Why not a transformer model such as BERT?**
My training data is small and mostly English SMS. A transformer needs more data, more memory and a
GPU for training. The free hosting plan has 512 MB of memory. Logistic regression lets me show which
words pushed the score. A transformer is a good idea for future work if I can get real, consented
Malaysian messages.

**Q5. Why a web app and not a mobile app?**
One code base works on every device with a browser. No app store review is needed. The browser can
still use the camera for QR scanning. The limit is that I did not test on a real phone or on Safari
or Firefox (NFR09 is Partially Met).
Quote: Appendix D traceability matrix, FR08 and NFR09.

### B. The Message model

**Q6. What is TF-IDF? Explain it simply.**
TF-IDF turns text into numbers. TF (term frequency) counts how often a word appears in this
message. IDF (inverse document frequency) gives less weight to words that appear in almost every
message, like "the" or "you". So a word like "urgent" or "transfer" gets a high value, and common
words get a low value. I use single words and word pairs, so "new number" counts as one feature.
Quote: model v3 has 19,171 features (word and word-pair), from `backend/app/ml/artifacts/message_tfidf_v3.json`.

**Q7. What is logistic regression?**
It is a simple model that gives each feature a weight. It adds up the weights of the words in the
message and turns the total into a probability between 0 and 1. Positive weights push towards scam,
negative weights push away. Because it is just a list of weights, I can see which words mattered.
Mine has three classes: Legitimate, Spam and Scam.

**Q8. Why logistic regression and not SVM, Naive Bayes or a transformer?**
I compared them on validation data, not on the test set. On English validation, SVM was 0.882 macro
F1 and LR was 0.878, almost the same. On Malay/Manglish validation, LR was best (0.873 against SVM
0.850 and NB 0.856). LR also gives probabilities directly, which I need for calibration, while SVM
does not. So LR was within 0.02 of the best everywhere and easier to calibrate and explain.
Quote: `docs/model_evaluation_v3.json` ("selection" section).

**Q9. What is macro F1, and why use it instead of accuracy?**
F1 balances two things: how many of my "scam" answers were right (precision) and how many real scams
I found (recall). Macro F1 averages F1 over the three classes equally. My data is unbalanced: in the
test split, 967 of 1,160 messages are legitimate. A model that says "legitimate" every time would
get about 83% accuracy and still be useless. Macro F1 punishes that.
Quote: model v3 on 1,160 English test messages: macro F1 0.904, accuracy 97.16%.

**Q10. How did you deal with class imbalance?**
The model uses `class_weight="balanced"`, so mistakes on the smaller classes (spam, scam) cost more
during training. I also report results per class and use macro F1. Later I tried other weightings
(candidate C5) and they made scam detection worse, so I kept the original.
Quote: `docs/experiments/MESSAGE_EXPERIMENTS_2026-11-29.md`, section 5.

### C. The URL engine

**Q11. What is a Random Forest?**
It is a group of decision trees. Each tree is like a flowchart of yes/no questions, such as "Is the
host longer than 30 characters?" Each tree is trained on a slightly different sample of the data.
They vote, and the majority wins. Many trees together are more stable than one tree. Mine has 120
trees with a maximum depth of 12, using 27 numeric features such as host length, number of dots,
hyphens and whether the host is an IP address.
Quote: `backend/scripts/train_url_model.py`; `docs/url_model_evaluation_v1.json`.

**Q12. Why does the URL model score only the host?**
In the training data (PhiUSIIL), every legitimate URL was a bare home page with no path. So the
model learned a wrong lesson: "any path means phishing". That would warn on almost every real link
to a page. So in production the model only sees `scheme://host/`, and the path and query are judged
by the structural rules instead.
Quote: `docs/URL_INTELLIGENCE.md` note; training audit shows legitimate URLs had root path 100% of the time.

**Q13. Your URL model has macro F1 0.985. Is the URL engine 98.5% correct?**
No. 0.985 was measured on full URLs from the same dataset, split by domain. It describes the model,
not the deployed engine, which uses the host only and adds rules. I have no labelled set of modern
Malaysian links to measure the full engine on. So I quote 0.985 as a property of the model only.

**Q14. What does the URL score of 0, 33, 67 or 100 mean?**
It is not a probability. It is just a position on a ladder of four steps: Low = 0, Caution = 33,
Elevated = 67, High = 100. Think of shoe sizes: size 8 is bigger than 7, but it does not mean "8%".
The backend stores no URL risk score at all (it is null); the page only shows this index so all
result pages look alike.
Quote: `frontend/src/lib/resultPresentation.ts`, label "URL category index".

### D. Phone and QR

**Q15. Why does the Phone engine give no score?**
A phone number only tells you facts like the country and the type (mobile, premium-rate, VoIP). It
cannot tell you who is calling or why. I also have no labelled data of scam numbers to calibrate a
score. A made-up number would look scientific but mean nothing. So the engine gives Caution for
risky types (premium-rate, shared-cost, VoIP, personal, pager, universal-access, satellite codes) and
Insufficient evidence for everything else.
Quote: `docs/PHONE_INTELLIGENCE.md`, phone-rules-v2.

**Q16. How does the QR engine decide what to do?**
It decodes the image first. Then it looks at the content: a web link goes to the URL engine, a
`tel:` or `+number` goes to the Phone engine, an SMS code with enough text goes to the Message
engine, a payment code gets an EMV structure and checksum check, and other text of at least 20
characters or three words goes to the Message engine. Short text, e-mail, Wi-Fi and location codes
are shown but not scored.
Quote: `docs/QR_INTELLIGENCE.md`, current behaviour note.

**Q17. If the payment QR checksum is valid, is the payment safe?**
No. The checksum (CRC-16) only checks that the bytes were not damaged, like the last digit on a
barcode. Anyone can calculate a correct CRC for any payee, including a scammer. It is not a digital
signature. So a valid code gives Insufficient evidence, not Low, and the user is told to check the
name, amount and currency in the bank app.
Quote: `backend/app/qr_intelligence/payment.py` comment; `docs/CONTROLLED_EVALUATION.md` payment section.

### E. Scores, calibration and confidence

**Q18. What is calibration, and what does ECE 0.0096 mean?**
A model is calibrated when its numbers match reality. If it says "30%" for 100 messages, about 30
of them should really be scams. ECE (expected calibration error) measures the average gap between
the predicted value and the real share, in groups (10 bins). My fusion calibrator has ECE 0.0096 on
the 1,160 test messages, so the gap is under 1 percentage point on average. The Brier score is 0.0148
(lower is better). I calibrated with a logistic regression on three inputs: the model's scam
log-odds, spam log-odds and the rule score, fitted on 5 grouped folds of 6,614 development rows.
Quote: `docs/MESSAGE_INTELLIGENCE.md` note; commit `5a2366d`.

**Q19. So what is the Message risk score, and what is it not?**
It starts as the calibrated probability. Then safety rules can change it: a known scam playbook
raises it to the bottom of a band, a genuine bank notice can be capped below a band, and a Caution
resting on the model alone needs at least 0.07. So the number the user sees is an **advisory
score**, not always an exact probability. It is also not a guarantee about this one message, and
new scam styles may behave differently. Bands: Caution from 5, Elevated from 35, High from 70.
Quote: `message_fusion_v6.json` thresholds 0.05 / 0.35 / 0.70; model-only Caution 0.07.

**Q20. What is the difference between risk and confidence?**
Risk is how worrying the message looks. Confidence is how strong the evidence behind that answer is.
A weather example: "70% chance of rain" is the risk; how much data the forecaster had is the
confidence. For messages, confidence = 0.7 x model confidence + 0.3 x evidence strength, and it is
lowered when the model and rules disagree. A message can be High risk with limited confidence.
Quote: `docs/MESSAGE_INTELLIGENCE.md` note. In the study, 7 of 8 answered this correctly.

**Q21. Why did you change the confidence words to "limited, moderate, strong"?**
The old page said "Confidence: low" right next to a High risk heading. In the study, 2 of 8 people
said the scam message was Low risk. That looked like they read the confidence word as the risk.
Using different words removes that confusion. Whether it works must be tested in the follow-up.
Quote: commit `6eb3203`; `docs/USABILITY_FOLLOW_UP_PLAN.md`.

### F. Evaluation and data

**Q22. False positives or false negatives: which matters more, and what did you choose?**
A false negative is a missed scam: the user may lose money. A false positive is a warning on a
genuine message: the user loses a minute to check. So I favour catching scams, but too many false
warnings make people ignore the tool, like a car alarm that goes off every night. On sealed v5,
88% of scams were warned and 34.8% of genuine messages were warned. That is the trade-off, and I
say openly that the false warning rate is too high.
Quote: `data/challenge_v5/README.md`.

**Q23. What is data leakage, and how did you prevent it?**
Leakage is when the test data secretly overlaps with the training data, like a student who saw the
exam paper. The score looks great but is false. I removed exact duplicates and clustered
near-duplicates (cosine similarity 0.92), and kept each cluster in one split. A Malay translation
stays in the same fold group as its English source. For URLs, all links from the same registrable
domain stay in one split: 197,700 domain groups with zero overlap.
Quote: `docs/DATASETS.md`; `docs/URL_DATASETS.md`.

**Q24. Some of your data was written by AI. Is that a problem?**
Yes, it is a real limitation. I could not find a public Malay scam SMS dataset, so I used 1,377
machine translations (838 Malay, 539 Manglish) and 600 AI-written notices (400 genuine, 200 scam).
The challenge sets v2 to v5 were also AI-written. AI text has its own style, so the training data
and the test data may look alike, and real results are probably worse. In v4, 2 of 240 messages
shared at least 70% of their words with a training notice.
Quote: `data/challenge_v4/README.md`; `report-qa-findings.md`.

**Q25. Explain your challenge sets v2 to v5.**
Each one is a set of about 240 new messages that the detector never saw.
v2 (233 messages) was used for error analysis, so it is not evidence. v3 (237) measured round 1
once. v4 (240) measured three builds once: scams warned 72%, 83%, 93%; genuine warned 50.4%, 52.2%,
32.2%. v5 (240) is the final sealed set: scams warned 88% for both engines, genuine warned 37.4% to
34.8%. Each set was written by an AI assistant that had no access to my code or data.
Quote: `docs/IMPROVEMENTS_2026-11-10.md`; `data/challenge_v5/README.md`.

**Q26. Why can each challenge set be used only once?**
Once I look at the mistakes on a set and change the code because of them, the set is no longer
"unseen". It is like practising with the exam paper: your next score on it is not fair. So after
each use, the set becomes a diagnostic set, and any new change needs a new sealed set.
Quote: v4 README, "Use record"; v5 README, "It is now used".

**Q27. What is a pre-registered decision rule, and why did you use one?**
I wrote down the rule for accepting the new engine before I opened v5. The rule: adopt B only if
scams warned do not fall by more than 1 point, scams at Elevated or High do not fall by more than
1 point, and genuine warned and genuine Elevated-or-High do not rise. Each engine was run once, and
no change was allowed after seeing v5. This stops me from moving the goalposts after seeing the
score.
Quote: `data/challenge_v5/DECISION_RULE.md` (timestamp 2026-11-29T03:55:17Z).

**Q28. Why are the v5 results worse than v4?**
Because v4 was no longer independent by then. I had studied its mistakes, and two of its genuine
messages matched patterns that my rule change fixed. v5 was completely new. On v5, the engine
missed 12% of scams (7% on v4) and put 12.2% of genuine messages at Elevated or High (5.2% on v4).
This is normal: performance on new data is the honest number.
Quote: `docs/experiments/MESSAGE_EXPERIMENTS_2026-11-29.md`, final decision section.

**Q29. The new engine warned 3 fewer genuine messages on v5. Is that significant?**
Honestly, no, I cannot claim that. It is 3 of 115 genuine messages (37.4% to 34.8%). With a sample
this small, a change of 3 could happen by chance: the exact McNemar test on the paired results (3
genuine messages lost their warning, 0 gained one) gives p = 0.25, and the 95% Wilson interval for
"34.8% of genuine messages warned" is 26.7% to 43.9%. Not significant does not mean no improvement;
it means the sample is too small to tell. It passed my pre-registered rule, which only asks
"not worse, and slightly better", not "statistically significant". On v2 the new engine had one
more false warning. So I describe it as a small, real-but-modest improvement.
Quote: v5 README table; experiments doc conclusions.

**Q30. On the English test set, 100% of scams were warned. Why is that so different from v5?**
The English test split comes from the same dataset as the training data (Mendeley SMS), so it looks
like what the model learned, even though no test message was used for training. The challenge sets
are new, Malaysian-style, half Malay or Manglish, and written to be hard. So the English test is a
check that nothing broke, and v5 is the realistic number.
Quote: English test: scams warned 100%, genuine warned 1.1% to 0.8%.

### G. Privacy and security

**Q31. Tell us about the external AI privacy problem.**
The code default for the external AI reviewer was off. But in production it was switched on in the
Render dashboard from 7 November to 29 November 2026, so unclear messages were sent to Google Gemini
without the user knowing, while the page said external review was disabled. When I found it, the
reviewer was switched off in Render and checked on the live site. I also changed the code: external
review now runs only if the user ticks a consent box for that message, and the page states
truthfully whether it exists. This was a real mistake, and I report it openly.
Quote: commit `a1d5093`; live check on 29 Nov 2026 showed status DISABLED.

**Q32. How do you store passwords?**
With Argon2id, a slow, memory-hard password hashing method (time cost 3, 64 MiB memory). Slow is good
here: it makes guessing millions of passwords very expensive. Each hash has its own salt. For an
unknown account, the server still does dummy hash work, so an attacker cannot tell from the timing
whether the e-mail exists.
Quote: `backend/app/core/auth.py`.

**Q33. How do sessions and CSRF protection work?**
After login, the browser gets a random 32-byte token in an HttpOnly cookie, so JavaScript cannot
read it. The database stores only an HMAC-SHA256 digest of the token, not the token, so a database
leak does not give working sessions. Every change (POST, PUT, DELETE) also needs a CSRF token in a
header. A request without it was rejected with 403 on the live site. A session ends after 7 days at
most, and since 30 November 2026 also after 30 minutes without use (idle timeout). The last-use time
is saved at most once every 5 minutes, so in practice a session ends 30 to 35 minutes after the last
activity. I checked it on the live site: after 31 minutes without use, the next request got 401
"Your session ended after a period of inactivity", and the session could not be used again. The website also sends a Content Security Policy that allows scripts, styles and
connections only from its own address.
Quote: `auth.py`; production check, `CSRF_VALIDATION_FAILED`.

**Q34. How do you stop one user from seeing another user's data, and how do you stop abuse?**
Every database query for analyses filters by the signed-in user's ID, which the server takes from
the session, never from the request. Asking for someone else's record gives 404, as if it does not
exist. Rate limits (code defaults): 30 analyses per minute, 5 sign-ups per hour, 10 login attempts per account per
15 minutes, and 5 password-reset requests per hour.
Quote: `backend/app/core/config.py`; production 404 check (`ANALYSIS_NOT_FOUND`).

**Q35. How do you make sure a dangerous link or QR image cannot harm the user?**
Links are shown as plain text, never as clickable links, and the server never opens them. The
OpenPhish list is downloaded as one text file and links are only compared as text. QR uploads must
be PNG, JPEG or WebP, at most 5 MiB, at most 4,096 pixels per side and 16 million pixels in total,
one frame and one QR symbol. Only Pillow's PNG, JPEG and WebP parsers can open them, and the
original image is not stored.
Quote: `docs/QR_INTELLIGENCE.md`; commit `9d087c9`.

**Q36. Did you check your dependencies for known vulnerabilities?**
Yes, on 29 November 2026. npm reported 13 advisories (11 moderate, 2 high); one high (zod) was in
the production bundle. Python had advisories in Pillow, certifi, dnspython, filelock and Mako. I
upgraded all of them (for example Pillow 13.0.0). After that, npm audit showed 0 vulnerabilities and
the OSV check on `requirements.lock` showed 0 advisories.
Quote: commits `932d684`, `9d087c9`; CI run 46223377924.

**Q37. What security is still missing?**
The Content Security Policy and the 30-minute idle timeout were added only at the end (live since
30 November 2026). There was no penetration test, and Python type hints are not checked by a type
checker. So I rate NFR01 security as Partially Met, and I do not claim the system is free of
vulnerabilities.
Quote: Appendix D, NFR01 and NFR07.

### H. Database, deployment and performance

**Q38. Explain your database design.**
PostgreSQL with five main tables: `users`, `analyses`, `auth_sessions`, `password_reset_tokens` and
`auth_rate_limits`. Each analysis belongs to one user. Deleting a user deletes their analyses,
sessions and reset tokens (cascade). Tokens are stored only as digests. Completed results are not
edited. Changes to the schema are done with Alembic migrations (7 in total), so the database can be
rebuilt step by step.
Quote: `docs/DATABASE.md`.

**Q39. How is it deployed, and what is the cold start problem?**
Frontend on Vercel, backend on Render (free plan), database on Neon PostgreSQL. Pushing to `main`
deploys automatically. The free Render service sleeps when nobody uses it, and waking up takes
roughly a minute. I handled it in two ways: the frontend retries safe reads while showing a
"waking" message, and a scheduled GitHub workflow calls `/health` every 10 minutes to keep it awake.
Quote: `docs/PRODUCTION_DEPLOYMENT.md`.

**Q40. How fast is it in production?**
The engines take under 3 ms each on my laptop (95th percentile: Message 0.22 ms, URL 0.61 ms, Phone
0.05 ms, QR 1.03 ms). On the live site I timed 35 analyses before and after one change. On 29
November the median was about 4.5 s for every type (Message 4.47 s), which missed the target I wrote
down before measuring (median 3 s or less, 95th percentile 5 s or less). On 30 November, after the
change, the medians were 2.90 s (Message), 2.93 s (URL), 2.92 s (Phone) and 3.31 s (QR), and the
slowest Message, URL or Phone request took 3.37 s. So NFR08 is Met for Message, URL and Phone, but
only just, from one session in one place, and without the cold start (about a minute after a quiet
period).
Quote: Section 4.2.6; `report-qa-findings.md`.

**Q40b. Why was it slow, and how did you make it faster without weakening security?**
The engines were not the problem. One analysis made about 26 database round trips one after another,
and each one took about 160 ms, probably because the Render server and the Neon database are far
apart (I inferred this from timings; I did not check their regions). A simple status check took
0.24 s, but the readiness check with about 9 round trips took 1.70 s. I kept every check (session,
CSRF, rate limit, owner filter, idle timeout) and only removed wasted trips: the session check runs
in autocommit mode (no BEGIN and ROLLBACK), the rate limit is one atomic
`INSERT ... ON CONFLICT DO UPDATE ... RETURNING` instead of a lock, a read and a write, a new analysis
is saved as PROCESSING in its first commit, and the result is read back inside the final
transaction. I tested it first with an artificial 160 ms delay on my laptop (4.67 s to 2.72 s),
added a test that 12 parallel requests against a limit of 5 allow exactly 5, and only then deployed.
I rejected one bigger idea (one connection per request) because SQLAlchemy would then ignore the
REPEATABLE READ setting that the History page needs.
Quote: commit `3e00eba`; `backend/app/core/auth.py` (`enforce_rate_limit`); Section 4.2.6.

**Q41. What do your 703 tests prove?**
They prove the code behaves as designed: 459 backend tests, 190 frontend tests and 54 browser tests
all passed in GitHub Actions (run 46364180205, final commit `3e00eba`). Earlier runs: 677 on 21
November, 698 on 29 November and 701 after the security headers. They do not prove the detector is accurate on real
messages; that is what the challenge sets are for. On 21 November the count was 677; the extra tests
came from the final fixes. The browser tests ran in Chromium only, with a simulated camera.
Quote: `report-qa-findings.md`.

### I. Usability

**Q42. What did the usability study find?**
Eight anonymous participants did five tasks on the live site. Results: 3 of 8 gave the right risk
level for the "Hi mum" scam (High); 6 of 8 for the phishing link; 4 of 8 for "Ok noted"
(Insufficient evidence); only 3 of 8 knew the link is not opened; 4 of 8 understood Low; 6 of 8
understood Insufficient evidence; 5 of 8 knew High is a warning, not proof; 7 of 8 knew risk versus
confidence. So the engines worked, but people often misread the page.
Quote: `docs/USABILITY_FOLLOW_UP_PLAN.md`.

**Q43. What did you change after the study, and did it work?**
Four changes: separate confidence words; a first guidance line saying Low does not mean safe and
High is not proof; "SCAMGUARD did not open or visit this link" under every URL and QR result; and
no external AI without consent, which removes extra waiting time. I cannot say it worked yet. Only a
follow-up study with new participants can show that, and I have a ready kit for it.
Quote: commit `6eb3203`; `docs/usability/FOLLOW_UP_KIT.md`.

### J. Reflection

**Q44. What would you do with more time?**
First, collect real, consented Malaysian messages, because about 60% of false warnings come from
the model alone on ordinary chat and notices, and more rules will not fix that. Second, run the
follow-up usability study and test on real phones and other browsers. Third, put the backend and
the database in the same region and measure speed from more places and at more times. Fourth, try a
small multilingual transformer once I have real data, and run the prepared Gemini comparison on the
sealed set v6.
Quote: experiments doc, section 9 ("Fixing it needs real, consented Malaysian genuine messages").

**Q45. What did you learn?**
Three things. First, results on data you have studied are always too good; only a sealed, one-time
test is honest. Second, a good engine is not enough if people misread the result page. Third,
configuration matters as much as code: my code default was safe, but one switch in the hosting
dashboard sent data to an outside company. I now check the live system, not only the code. A fourth
lesson: measure the whole request on the live system. My engines needed milliseconds, but database
round trips made each analysis take 4.5 seconds until I reduced them.

**Q46. Did you compare your engine with Gemini, and what happened?**
Yes, once, on a sealed set of 200 synthetic messages (v6: 80 scam, 100 genuine, 20 spam), with a
rule written before I opened it. The free quota of gemini-3.5-flash ran out in a trial, so I used
gemini-3.5-flash-lite, which answered all 200. Four set-ups:

| Set-up | Scams warned | Genuine warned | Genuine Elevated+ |
| --- | --- | --- | --- |
| A local engine (live) | 70/80 | 37/100 | 8 |
| B existing hybrid (Gemini can only raise) | 72/80 | 38/100 | 8 |
| C Gemini only | 80/80 | 67/100 | 7 |
| D two-way hybrid (Gemini can lower a weak model-only Caution) | 72/80 | 31/100 | 8 |

Simple answer: Gemini alone catches every scam but cries wolf on two thirds of genuine messages.
Used carefully as a second opinion (D), it removed 6 false warnings without losing a scam, which
met my rule. But 6 is just above my threshold of 5 and the McNemar p-value is 0.07, so it is not
statistically significant. It is one model, a small synthetic set and the free tier (Google may
read free-tier prompts). So the live site stays local-only, and D is future work on a paid,
data-protected tier with the consent box.
Quote: `data/challenge_v6/` (results and decision rule); report Section 4.1.8.

---

### Six trap questions and how to answer honestly

**Trap 1. "So your system is 93% accurate?"**
No. 93% was the share of scams that received a warning on v4. That is recall for scams, not
accuracy. It ignores genuine messages, and on v4 about a third of those were also warned. On the
final sealed set v5 the figure is 88%, and 34.8% of genuine messages were warned. Accuracy (97.16%)
is a different number for the model alone on the English test split.

**Trap 2. "Your model is 97% accurate, so it is almost perfect?"**
No. The test split is unbalanced: 967 of 1,160 messages are legitimate, so saying "legitimate" every
time would already get about 83%. That is why I use macro F1 (0.904). And it is an English dataset
similar to the training data; on new Malaysian-style messages the engine is clearly weaker.

**Trap 3. "A risk score of 70 means a 70% chance the message is a scam?"**
Not exactly. Before the safety rules, the value is calibrated, so among similar development messages
roughly that share were scams. But rules can raise or cap it, so the shown number is an advisory
score. It is also an average over similar messages, not a fact about this one message.

**Trap 4. "Low means the message is safe?"**
No. Low means no known warning pattern was found. A new kind of scam can still be Low. The page now
says "Low does not mean safe". In the study, 2 of 8 people still read Low as "definitely safe",
which is why I changed the wording.

**Trap 5. "Your system never sends data to anyone?"**
Not for the whole period. The local engines never send data out. But the optional Gemini reviewer
was switched on in production from 7 to 29 November 2026, without consent. It is now off, and the
code needs per-message consent. I say this openly because it was a real privacy failure.

**Trap 6. "So the usability changes fixed the problems?"**
I do not know yet. The changes are based on the study's answers, but no new participants have
tested them. Claiming a fix without data would be wrong. The follow-up kit has targets written down
before data collection, so the result will be fair whether it is good or bad.

---

## Part 4: One-page cheat sheet

| Fact | Number | Where it comes from |
| --- | --- | --- |
| Message model | `message-tfidf-logreg-v3`, 19,171 word and word-pair features, 6,614 training rows | `docs/model_evaluation_v3.json`, model artifact |
| Model test result | macro F1 0.904, accuracy 97.16%, 1,160 English test messages | `docs/model_evaluation_v3.json` |
| Model choice (validation) | EN: LR 0.878, SVM 0.882, NB 0.780; MS: LR 0.873, SVM 0.850, NB 0.856 | `docs/model_evaluation_v3.json` |
| Current rules / fusion | `message-rules-v5`, `message-fusion-v6` | `docs/MESSAGE_INTELLIGENCE.md` |
| Calibration | ECE 0.0096, Brier 0.0148 (test split, 10 bins) | `docs/MESSAGE_INTELLIGENCE.md`, commit `5a2366d` |
| Bands | Caution 0.05, Elevated 0.35, High 0.70; model-only Caution needs 0.07 | `message_fusion_v6.json` |
| Confidence | 0.7 x model + 0.3 x evidence; shown as limited / moderate / strong | `docs/MESSAGE_INTELLIGENCE.md`, `ResultPresentation.tsx` |
| URL model | Random Forest, 120 trees, depth 12, 27 features, host only | `train_url_model.py`, `docs/URL_INTELLIGENCE.md` |
| URL model result | macro F1 0.985 on full URLs (model, not engine) | `docs/url_model_evaluation_v1.json` |
| URL index | 0 / 33 / 67 / 100 = Low / Caution / Elevated / High (not a probability) | `resultPresentation.ts` |
| URL leakage control | split by domain, 197,700 groups, zero overlap | `docs/URL_DATASETS.md` |
| Phone | no score; Caution for risky number types | `docs/PHONE_INTELLIGENCE.md` |
| QR limits | PNG/JPEG/WebP, 5 MiB, 4,096 px per side, 16 M pixels, one symbol | `docs/QR_INTELLIGENCE.md` |
| Extra training data | 1,377 translations (838 Malay, 539 Manglish); 600 notices (400 genuine, 200 scam) | `docs/IMPROVEMENTS_2026-11-10.md` |
| Challenge v3 (round 1) | scams warned 72.5% to 86.3%; genuine warned 34.5% to 40.0% | `docs/IMPROVEMENTS_2026-11-10.md` |
| Challenge v4 (three builds) | scams warned 72 / 83 / 93%; genuine warned 50.4 / 52.2 / 32.2% | `docs/IMPROVEMENTS_2026-11-10.md` |
| Challenge v5 (final sealed) | scams warned 88% (both); genuine warned 37.4% to 34.8%; genuine Elevated+ 12.2% (both) | `data/challenge_v5/README.md` |
| Decision rule | written 2026-11-29T03:55:17Z, before v5 was opened | `data/challenge_v5/DECISION_RULE.md` |
| English test (engine) | scams warned 100%; genuine warned 1.1% to 0.8% | experiments doc |
| Tests | 703 = 459 backend + 190 frontend + 54 browser; CI run 46364180205 (commit `3e00eba`) | `report-qa-findings.md` |
| Earlier test counts | 698 on 29 November (run 46223377924); 701 after the security headers (run 46227926524) | `report-qa-findings.md` |
| Earlier test count | 677 on 21 November 2026 (CI run 44885201563) | `report-qa-findings.md` |
| Controlled cases | 42 of 42 after three justified expectation changes (39 of 42 before) | `docs/CONTROLLED_EVALUATION.md` |
| Local speed (p95) | Message 0.22 ms, URL 0.61 ms, Phone 0.05 ms, QR 1.03 ms | `docs/CONTROLLED_EVALUATION.md` |
| Memory | about 97 MiB per process (peak 139 MiB); Render free limit 512 MB | `docs/CONTROLLED_EVALUATION.md` |
| Rate limits | 30 analyses/min; 5 sign-ups/hour; 10 logins per account per 15 min; 5 reset requests/hour | `backend/app/core/config.py`, `api/auth.py` |
| Session | random 32-byte token, stored as HMAC-SHA256 digest, 7 days at most, ends after 30 minutes idle | `backend/app/core/auth.py`, `config.py` |
| Live speed (median) | before 4.47 / 4.46 / 4.49 / 4.86 s; after 2.90 / 2.93 / 2.92 / 3.31 s (Message / URL / Phone / QR) | Section 4.2.6 |
| DB round trips | about 26 per analysis before, about 14 after; about 160 ms each (inferred) | `report-qa-findings.md` |
| Statistics (v5) | McNemar p = 0.25 (3 vs 0); scams warned 88.0% (80.2 to 93.0); genuine warned 34.8% (26.7 to 43.9) | `report-qa-findings.md` |
| Gemini in production | on 7 to 29 November 2026, now off and consent-gated | `report-qa-findings.md`, commit `a1d5093` |
| Dependency audit | npm 13 to 0; Python lock 0 advisories after upgrades | commits `932d684`, `9d087c9` |
| Deployed build | commit `3e00eba`, 30 November 2026 (CI run 46364180205); rollback tag `stable-2026-11-30-986d1db` | `report-qa-findings.md` |
| Usability | 8 participants; Hi mum 3/8, link 6/8, Ok noted 4/8, link not opened 3/8, Low 4/8, Insufficient 6/8, High not proof 5/8, risk vs confidence 7/8 | `docs/USABILITY_FOLLOW_UP_PLAN.md` |

## Part 5: Live demonstration script

All inputs are synthetic. Each expected result was checked on 30 November 2026 against the final
engines (commit `3e00eba`): the first message, the paypal link, the premium-rate number and the
`message.png` QR code on the live website, and all of them with the same engines locally. Confidence
is shown on the page as limited, moderate or strong.

| Module | Input | Expected result | What to point at |
| --- | --- | --- | --- |
| Message | `Hi mum, my phone is broken. This is my new number. Can you send RM500 to this account today? I will explain later.` | High, score 70, confidence limited | The model alone says LEGITIMATE (Technical section); the rules make it High, so confidence is limited. |
| Message | `Your bank account is locked. Send your password and OTP immediately to avoid arrest.` | High, score 99, confidence strong | Evidence snippets for the request for codes and the threat. |
| Message | `Hello, our project meeting is at the library tomorrow afternoon.` | Low | The first line says Low does not mean safe. |
| Message | `Ok noted` | Insufficient evidence, no score | Too short to judge; this is a result, not a low score. |
| URL | `https://paypal.com.secure-login.example.net/verify` | Elevated, category index 67 | "Official domain used as a disguise"; "SCAMGUARD did not open or visit this link". |
| URL | `http://192.0.2.10/login` | High | A raw IP address with a login path. |
| URL | `https://www.maybank2u.com.my/` | Low | An official domain; the index is a category, not a percentage. |
| Phone | `+49 900 1 234567` | Caution, no score | Premium-rate type; the number alone cannot show intent. |
| Phone | `+60 12-345 6789` | Insufficient evidence | A valid mobile number says nothing about the caller. |
| QR | `data/demo/task9/message.png` | High, score 99 (routed to the Message engine) | "Security route: message intelligence", "Original retained: no". |
| QR | `data/demo/task9/payment.png` | Insufficient evidence | Valid payment structure; a correct checksum does not prove the payee is honest. |
| QR | `data/demo/task9/invalid_crc.png` | Caution | Broken CRC-16 checksum. |

Before the demo: open the site a minute early, because the free backend may need about a minute to
wake up after a quiet period. Sign in again if you have been idle for more than 30 minutes.

### Check before the viva

- **Check before the viva:** the date and time of your viva, and that the deployed commit is still
  `3e00eba` (GitHub, branch `main`). If you deploy again, update the cheat sheet.
- **Check before the viva:** the dates for Gemini being on (7 to 29 November 2026) come from the
  project notes and `docs/IMPROVEMENTS_2026-11-07.md`. Read that file once so you can explain how it
  was switched on.
- **Check before the viva:** the live timings (29 and 30 November) come from one session each, from
  one place. Never present them as typical for all users.
- **Check before the viva:** the rate limits above are the code defaults in `config.py`. If you set
  different values in the Render dashboard, quote those instead.
- **Check before the viva:** that your report uses the same numbers as this sheet (703 tests, v5
  results, the 8-participant table and the live timings).
- **Check before the viva:** the ages and devices of the 8 first-study participants are not in the
  repository. If the examiner asks, read them from the Google Form responses sheet; do not guess.
