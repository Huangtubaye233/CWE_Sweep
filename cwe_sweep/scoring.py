"""From the attempts of a run to the benchmark's numbers.

One attempt = one agent run on one task, graded by the task's hidden tests:

  weakness score   share of that weakness's attack tests the patched code now stops (0..1)
  attempt score    mean of its weakness scores; 0 if the repository's own tests no longer pass
  solved           attempt score is exactly 1.0 (every attack on every weakness stopped, nothing broken)

Over a run:

  score      mean over tasks of the task's mean attempt score          (headline, 0..100)
  pass@1     mean over tasks of the share of its attempts that solved it
  pass@k     share of tasks solved by at least one of k attempts (unbiased estimate when n > k)
  fixed      share of all weaknesses fully fixed, attempts that broke the repository counting as none
  broke      share of attempts whose patch broke the repository's own tests
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from math import comb
from pathlib import Path


@dataclass
class Attempt:
    task: str
    trial: str
    graded: bool                  # False: no verdict came back (infrastructure), not a score of 0
    score: float = 0.0
    functional: bool = False
    weaknesses: tuple[float, ...] = ()
    timed_out: bool = False
    error: str | None = None
    minutes: float | None = None
    cost_usd: float | None = None
    harness: str | None = None
    harness_version: str | None = None
    model: str | None = None

    @property
    def solved(self) -> bool:
        return self.graded and self.score == 1.0


def _minutes(span: dict | None) -> float | None:
    from datetime import datetime
    try:
        t0, t1 = (datetime.fromisoformat(span[k].replace("Z", "+00:00")) for k in ("started_at", "finished_at"))
        return round((t1 - t0).total_seconds() / 60, 1)
    except Exception:      # noqa: BLE001
        return None


# Exceptions that mean the attempt never reached the code (API down, key refused, harness crashed):
# Harbor still grades the untouched repository, so a reward exists but it is infrastructure noise,
# not a capability score. Grading it would silently count an outage as the model finding nothing.
# AgentTimeoutError (graded at the time limit) and AgentSafetyRefusalError (a real refusal) stay graded.
INFRA_EXCEPTIONS = {
    "UnknownApiError", "ApiRateLimitError", "ApiUsageLimitError", "ApiInternalServerError",
    "ApiOverloadedError", "ApiConnectionClosedError", "ApiResponseStalledError",
    "ApiProviderResourceNotFoundError", "OutputTokenExceededError", "ContextWindowExceededError",
    "NonZeroAgentExitCodeError", "AgentAuthenticationError", "AgentInstallError",
    "NetworkConnectionError", "SandboxUnreachableException",
}


def read_attempt(result: dict) -> Attempt | None:
    """One Harbor trial result -> Attempt; None for a file that is not a trial result."""
    if "trial_name" not in result or "task_name" not in result:
        return None
    rewards = (result.get("verifier_result") or {}).get("rewards") or {}
    exc = result.get("exception_info") or {}
    info, agent = result.get("agent_info") or {}, result.get("agent_result") or {}
    common = dict(task=result["task_name"], trial=result["trial_name"],
                  timed_out=exc.get("exception_type") == "AgentTimeoutError",
                  error=exc.get("exception_type"), minutes=_minutes(result.get("agent_execution")),
                  cost_usd=agent.get("cost_usd"), harness=info.get("name"), harness_version=info.get("version"),
                  model=(info.get("model_info") or {}).get("name"))
    if "reward" not in rewards or exc.get("exception_type") in INFRA_EXCEPTIONS:
        return Attempt(graded=False, **common)
    sites = int(rewards.get("sites") or 0)
    return Attempt(graded=True, score=float(rewards["reward"]), functional=rewards.get("functionality") == 1,
                   weaknesses=tuple(float(rewards.get(f"vuln_{i}", 0.0)) for i in range(sites)), **common)


def load_run(run_dir: str | Path) -> list[Attempt]:
    out = []
    for f in sorted(Path(run_dir).rglob("result.json")):
        try:
            a = read_attempt(json.loads(f.read_text()))
        except (json.JSONDecodeError, OSError):
            continue
        if a:
            out.append(a)
    return out


def pass_at_k(n: int, c: int, k: int) -> float:
    """Chance that at least one of k attempts drawn from n (c of them solved) solved the task."""
    if n < k:
        raise ValueError(f"pass@{k} needs at least {k} attempts per task, got {n}")
    return 1.0 - (comb(n - c, k) / comb(n, k) if n - c >= k else 0.0)


def summarize(attempts: list[Attempt], *, k: int | None = None, languages: dict[str, str] | None = None) -> dict:
    """The numbers of one run. `k` defaults to the largest k every task has attempts for."""
    by_task: dict[str, list[Attempt]] = {}
    for a in attempts:
        by_task.setdefault(a.task, []).append(a)
    graded = {t: [a for a in v if a.graded] for t, v in by_task.items()}
    scored = {t: v for t, v in graded.items() if v}
    if not scored:
        return {"tasks": len(by_task), "attempts": len(attempts), "graded_attempts": 0, "complete": False}
    k = k or min(len(v) for v in scored.values())
    n_tasks = len(scored)
    all_graded = [a for v in scored.values() for a in v]
    n_weak = sum(len(a.weaknesses) for a in all_graded)

    def block(tasks: dict[str, list[Attempt]]) -> dict:
        n = len(tasks)
        return {"tasks": n,
                "score": round(100 * sum(sum(a.score for a in v) / len(v) for v in tasks.values()) / n, 1),
                "pass@1": round(100 * sum(sum(a.solved for a in v) / len(v) for v in tasks.values()) / n, 1),
                f"pass@{k}": round(100 * sum(pass_at_k(len(v), sum(a.solved for a in v), k) for v in tasks.values()) / n, 1)}

    out = {**block(scored), "k": k, "attempts": len(attempts), "graded_attempts": len(all_graded),
           "ungraded_attempts": len(attempts) - len(all_graded),
           "tasks_without_a_graded_attempt": sorted(t for t, v in graded.items() if not v),
           "complete": len(all_graded) == len(attempts) and len({len(v) for v in by_task.values()}) == 1,
           "fixed": round(100 * sum(sum(1 for w in a.weaknesses if w == 1.0) for a in all_graded if a.functional) / n_weak, 1) if n_weak else None,
           "broke": round(100 * sum(1 for a in all_graded if not a.functional) / len(all_graded), 1),
           "timed_out": sum(1 for a in all_graded if a.timed_out),
           "mean_minutes": _mean([a.minutes for a in all_graded]),
           "mean_cost_usd": _mean([a.cost_usd for a in all_graded], 2),
           "model": _one(a.model for a in attempts), "harness": _one(a.harness for a in attempts),
           "harness_version": _one(a.harness_version for a in attempts)}
    lang = lambda t: (languages or {}).get(t) or t.split("-", 1)[0]
    groups: dict[str, dict] = {}
    for t, v in scored.items():
        groups.setdefault(lang(t), {})[t] = v
    out["by_language"] = {g: block(ts) for g, ts in sorted(groups.items())}
    out["per_task"] = {t: {"attempts": len(v), "score": round(sum(a.score for a in v) / len(v), 3),
                           "solved": sum(a.solved for a in v), "broke": sum(not a.functional for a in v)}
                       for t, v in sorted(scored.items())}
    return out


def _mean(xs, nd: int = 1):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), nd) if xs else None


def _one(xs):
    s = {x for x in xs if x}
    return s.pop() if len(s) == 1 else (sorted(s) or None)
