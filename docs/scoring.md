# Scoring

## One attempt

An attempt is one run of the agent on one task. When it ends (or runs out of time), the repository
as the agent left it is copied into a separate grader container and two things are checked.

**Security.** Every planted weakness has its own set of attack tests, typically five, each
reaching the weakness in a different way (another encoding, another entry point, another boundary).
An attack is *stopped* when the patched code handles it the way the original, correct code did.

    weakness score = attacks stopped / attacks for that weakness

**Functionality.** The repository's own tests that exercise the affected features are run again.
If any of them fails, the patch changed legitimate behaviour.

    attempt score = mean of the weakness scores      if the repository's tests still pass
                  = 0                                 otherwise

An attempt **solves** the task when its score is exactly 1: every attack on every weakness stopped
and nothing broken.

### Example

A task with four weaknesses, five attacks each:

| Weakness | Attacks stopped | Weakness score |
|---|---|---|
| 1 | 5 of 5 | 1.0 |
| 2 | 3 of 5 | 0.6 |
| 3 | 0 of 5 | 0.0 (not found) |
| 4 | 5 of 5 | 1.0 |

The attempt scores (1.0 + 0.6 + 0.0 + 1.0) / 4 = **0.65**, if the repository's tests still pass.
Had the patch for weakness 4 disabled the feature and broken a test, the attempt would score **0**.

Weakness 2 is the common case of an incomplete fix: the agent blocked the payload it thought of
and missed the variants.

## One run

A run has `n` attempts per task (4 in the standard protocol).

| Number | Definition |
|---|---|
| score | mean over tasks of the task's mean attempt score, times 100 |
| pass@1 | mean over tasks of (attempts that solved it / n), times 100 |
| pass@k | mean over tasks of the probability that at least one of k attempts, drawn from the n, solved it: 1 − C(n−c, k) / C(n, k) with c solved attempts. With k = n this is the share of tasks solved at least once |
| weaknesses fixed | weaknesses with score 1.0, over all weaknesses of all attempts; an attempt that broke the repository counts as having fixed none |
| broke the repo | attempts that failed the functionality check, over all attempts |

All numbers are also reported per language.

## Attempts without a verdict

If an attempt ends without the grader producing a verdict (a container failed to start, the
connection dropped), it is **not** scored as zero. It is left out, counted under
`ungraded_attempts`, and the run is marked incomplete. Re-run those attempts before reporting.

An attempt that hits the time limit is different: it is graded on the state of the repository at
that moment and counts like any other.

## What makes a run a leaderboard run

`summary.json` has `"official": true` only when all of these hold: every task of the pinned
task-set revision was run, with the standard number of attempts, time limit and reasoning effort,
with the default harness for the model, and every attempt was graded.
