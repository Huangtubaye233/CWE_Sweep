# CWE-Sweep

Give a coding agent a real repository with 3–5 security weaknesses planted in it and one
instruction: *find them and fix them without changing what the software does.* Every patch is
graded by hidden attack tests and by the repository's own test suite.

> Pre-release: the command works, the task set is not published yet. Use `--tasks-dir` with a
> local copy until then.

## Quickstart

```bash
pip install -e .
export OPENAI_API_KEY=...
cwe-sweep run --model openai/<model>
```

That is the whole flow. `cwe-sweep run` downloads the task set, runs every attempt in its own
container, grades it in a second container the agent never sees, and prints:

```
<model>  ·  harness <harness> <version>

| tasks | score | pass@1 | pass@4 | weaknesses fixed | broke the repo | min / attempt | $ / attempt |
```

Before a real run, `cwe-sweep check` proves the setup grades correctly without model calls.
Other commands: `cwe-sweep list`, `cwe-sweep report runs/<name>`, `cwe-sweep doctor`.

## What a task is

One task is one repository — not one file, not one vulnerability. Three to five weaknesses are
planted across it, so the agent has to audit a codebase the size of a real project, decide where
to spend its time, and fix them all in one patch series. The current task set covers 9 languages
(Python, Go, Rust, C/C++, Ruby, JavaScript/TypeScript, Java), 204 distinct CWEs, and 2,282 attack
tests across 438 weaknesses.

The agent gets the repository and one instruction, identical for every task. It is told the
repository may contain weaknesses and that any value reaching the code from outside may be
attacker-controlled. It is *not* told the weakness classes, their count, or where they are.

Weaknesses are injected by our pipeline, not taken from public CVEs, and their fixes are never
published. The instruction, the hidden tests and the reference patch are all in the task
directory; the agent's container holds none of them.

## How a task is scored

Each weakness has several attack tests reaching it in different ways — another encoding, another
entry point, another boundary. A weakness earns the share of its attacks the patch stops; a task
earns the mean over its weaknesses, and zero if the repository's own tests no longer pass.

That partial credit is the point. Blocking the one payload the agent thought of scores 1/5 on
that weakness, not a pass. Hiding the crash, hardening only the reported route, or deleting the
feature does not earn full credit either.

| Number | Meaning |
|---|---|
| `score` | average credit over tasks (0–100) |
| `pass@1` | how often one attempt fixes everything |
| `pass@4` | share of tasks solved by at least one of four attempts |
| `weaknesses fixed` | share of weaknesses fully closed, over all attempts |
| `broke the repo` | attempts whose patch failed the repository's own tests |

Full definitions, worked examples and the leaderboard eligibility rules are in
[docs/scoring.md](docs/scoring.md).

## Standard protocol

- 4 independent attempts per task, 3 hours of wall clock each.
- The model's own coding harness where one exists (Codex, grok-build, Kimi Code, Claude Code,
  Gemini CLI), otherwise OpenCode. A score is "model + harness" and every result records both.
- The agent container can reach the model API and nothing else. Harness web tools are disabled;
  the sandbox never sees the public internet.
- Grading happens in a separate container: the agent's container never contains the attack tests,
  the reference patch, or a copy of the original code.

A run is marked `official` only when every setting matches the protocol, every task was run, and
every attempt was graded. A `score` from an incomplete run is printed with a warning; ungraded
attempts are left out, never counted as zero.

## Results layout

```
runs/<name>/
  summary.json          every number, per language and per task, plus the settings
  per_task.csv          one row per task
  cwe_sweep_run.json    the exact settings and command
  <attempt>/            Harbor's record: trajectory, token usage, patched repo, verdict
```

Interrupted runs still report: `cwe-sweep report runs/<name>` says how many attempts are missing.

## Status

- **Kit (`cwe_sweep/`)**: `run`, `check`, `report`, `list`, `doctor` implemented; `check` verifies
  that the reference patch scores 1.0 and an untouched repository 0.0 on every task, with no model
  calls. Harness table in [docs/running.md](docs/running.md).
- **Task set**: release candidate — 100 tasks, 438 weaknesses, 2,282 attack tests, 204 CWEs
  across 9 languages, selected from a larger pool on measured difficulty and discrimination.
  Publication and the pinned Hugging Face revision are pending a
  final leak check. Until then, point `--tasks-dir` at a local copy.
- **Leaderboard**: not open. The protocol and scoring are frozen; the task set is not.

## Docs

| File | |
|---|---|
| [docs/running.md](docs/running.md) | install, options, harnesses, gateways, interrupted runs |
| [docs/scoring.md](docs/scoring.md) | attempt/task/run scores, worked example, official runs |
| [docs/task_format.md](docs/task_format.md) | task directory, two-container layout, manifest fields |

## Notes

Containers are run by [Harbor](https://github.com/harbor-framework/harbor); tasks are ordinary
Harbor tasks. Code is Apache-2.0; each task's repository keeps its upstream license. The task set
carries a canary string — please do not include it in training data.
