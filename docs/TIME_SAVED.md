# Time-Saved Report

## The task

Turn raw customer conversations into (1) a written, honestly graded evidence log and (2) a weekly investor-style traction update. Customer discovery and fundraising are the two areas where early-stage founders report losing the most time, and this task sits between them.

## Before vs. after (per founder, per week, assuming 8 customer conversations)

| Step | Before (manual) | After (Proofline) |
|---|---|---|
| Write up each conversation | 10–15 min × 8 | 1–2 min voice note × 8 (recorded walking out of the meeting) |
| Re-read and judge how strong the evidence really is | 5–10 min × 8 (usually skipped, which is the real cost) | ~30 s rating tap + reading the reveal × 8 |
| Spot your own interview mistakes (leading questions, pitching too early) | Rarely done | Automatic, with the quote |
| Draft the weekly update from scattered notes | 45–60 min | `/week` then ~5–10 min of editing |
| **Total** | **~2.75–4.3 h/week** | **~25–40 min/week** |
| **Saved** | | **≈ 2–3.5 h per founder per week (~80–85%)** |

Estimate formula: before = 8 × (10–15 + 5–10) + 45–60 min = 165–260 min. After = 8 × (1.5–2 + 0.5–1) + 5–10 min ≈ 25–40 min.

## Method

1. **Manual baseline:** a team member takes 4 synthetic conversation scripts from `demo/SCRIPTS.md`, writes structured notes, grades each against the same rubric, and drafts a weekly update, timing each step with a stopwatch.
2. **Proofline run:** the same person records the same 4 scripts as voice notes, rates each, decides, and runs `/week`, timed the same way.
3. **Model latency** (machine time, not founder time) comes from `make eval` (`avg_latency_s`) and is stored per item in the DB.

> **Team: replace the ranges above with your stopwatch numbers before submitting.** For example: "Manual: 4 notes + update took 1 h 52 min. Proofline: 14 min." State honestly that this is a measured test with synthetic conversations, not a field study.

## Beyond minutes

The bigger saving is avoiding **weeks spent building on false validation**. A founder who logs "she loved it!" as proof of demand can spend a month on the wrong product. Proofline grades that note 1/5 and says why, the same day.
