# Pre-registered decision rule for the single v5 evaluation (written 2026-11-29 before running v5)

Compare A = current engine (model v3, rules v4, fusion v5, HEAD 13ce064 code with AI review off)
with B = candidate (rules v5 + fusion v6 from docs/experiments/proposed_engine_change.patch, plus
the extra DATA_REQUEST verbs tell/inform/read out/maklumkan/beritahu/bagitahu/bacakan), on
sealed challenge v5 (sha256 f327c56f...e43a), AI review and phishing feed off, network blocked.

Adopt B only if ALL hold on v5:
1. scam warned (Caution+) of B >= A - 1 point
2. scam Elevated-or-High of B >= A - 1 point
3. genuine warned of B <= A
4. genuine Elevated-or-High of B <= A
Otherwise keep A (current engine) and report B as a rejected candidate.
v5 is run once for A and once for B. No change to either engine after seeing v5.
2026-11-29T03:55:17Z
