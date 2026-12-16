"""Turn "evaluate this model" into one Harbor job.

Harbor does the work: it starts a container per attempt from the task's image, runs the harness
inside it, hands the patched repository to a separate grader container, and writes one result per
attempt. This module only decides the settings, so that every run follows the same protocol.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from dataclasses import dataclass, asdict
from pathlib import Path

from . import config, dataset, harness as hz


@dataclass
class Plan:
    model: str
    harness: str
    harness_tested: bool
    tasks_root: str
    task_patterns: list[str]
    attempts: int
    agent_hours: float
    effort: str
    concurrency: int
    environment: str
    base_url: str | None
    api_key_env: str | None
    run_dir: str
    official: bool                     # True when every protocol setting is the leaderboard's
    command: list[str]


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-")


def task_timeout_sec(tasks_root: Path, name: str) -> float:
    """The agent time limit written in a task's task.toml."""
    import tomllib
    cfg = tomllib.loads((Path(tasks_root) / config.TASKS_SUBDIR / name / "task.toml").read_text())
    return float(cfg.get("agent", {}).get("timeout_sec", 3600.0))


def plan(model: str, *, tasks_root: Path, harness: str | None = None, tasks: list[str] | None = None,
         attempts: int | None = None, agent_hours: float | None = None, effort: str | None = None,
         concurrency: int | None = None, environment: str | None = None, base_url: str | None = None,
         api_key_env: str | None = None, run_name: str | None = None, runs_dir: Path | None = None,
         task_timeout: float | None = None) -> Plan:
    h = hz.resolve(model, harness)
    attempts = attempts or config.ATTEMPTS
    hours = agent_hours or config.AGENT_HOURS
    effort = effort or config.EFFORT
    environment = environment or config.ENVIRONMENT
    concurrency = concurrency or config.CONCURRENCY
    patterns = list(tasks or [])
    names = dataset.select(tasks_root, patterns)
    if not names:
        raise SystemExit(f"no task matches {patterns} in {tasks_root}")
    base = task_timeout or task_timeout_sec(tasks_root, names[0])
    name = run_name or f"{slug(hz.bare(model))}__{h.agent}__{time.strftime('%Y%m%d-%H%M%S')}"
    run_dir = Path(runs_dir or config.RUNS_DIR)

    cmd = ["harbor", "run", "--path", str(Path(tasks_root) / config.TASKS_SUBDIR),
           "--agent", h.agent, "--model", model, "--effort", effort,
           "--n-attempts", str(attempts), "--n-concurrent", str(concurrency),
           "--agent-timeout-multiplier", f"{hours * 3600 / base:g}",
           "--env", environment, "--jobs-dir", str(run_dir), "--job-name", name]
    for p in patterns:
        cmd += ["--include-task-name", p]
    for k, v in h.options.items():
        cmd += ["--agent-kwarg", f"{k}={json.dumps(v) if not isinstance(v, str) else v}"]
    if base_url:
        cmd += ["--base-url", base_url, "--allow-agent-host", hz.api_host(base_url)]
    if api_key_env:
        cmd += ["--api-key-name", api_key_env]

    official = (attempts == config.ATTEMPTS and hours == config.AGENT_HOURS and effort == config.EFFORT
                and not patterns and (harness in (None, "auto")) and h.tested)
    return Plan(model=model, harness=h.agent, harness_tested=h.tested, tasks_root=str(tasks_root),
                task_patterns=patterns, attempts=attempts, agent_hours=hours, effort=effort,
                concurrency=concurrency, environment=environment, base_url=base_url,
                api_key_env=api_key_env, run_dir=str(run_dir / name), official=official, command=cmd)


def execute(p: Plan) -> int:
    """Run the job; the settings are saved next to the results so a report can state them."""
    d = Path(p.run_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "cwe_sweep_run.json").write_text(json.dumps(asdict(p), indent=2))
    return subprocess.run(p.command, check=False).returncode
