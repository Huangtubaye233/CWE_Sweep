"""cwe-sweep: evaluate a model on CWE-Sweep with one command.

  cwe-sweep run --model <name>     fetch the tasks, run the agent, grade, print the numbers
  cwe-sweep report <run folder>    print the numbers of a finished (or interrupted) run again
  cwe-sweep check                  prove the setup grades correctly, without spending model calls
  cwe-sweep list                   the tasks
  cwe-sweep doctor                 what is installed and what is missing
"""
from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, config, dataset, report, runner, scoring


def harbor_version(path: str | None = None) -> tuple[int, ...] | None:
    """Major/minor/patch of the harbor on PATH (or at `path`), or None if it cannot be read."""
    try:
        out = subprocess.run([path or "harbor", "--version"], capture_output=True, text=True, timeout=30)
        return tuple(int(x) for x in out.stdout.strip().split(".")[:3])
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def docker_reachable() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def preflight(environment: str) -> None:
    """Fail with an actionable message before Harbor starts, instead of its own error per trial."""
    path = shutil.which("harbor")
    if not path:
        raise SystemExit("harbor is not installed: pip install 'harbor>=0.27'")
    v = harbor_version(path)
    if v and v < config.MIN_HARBOR:
        need = ".".join(map(str, config.MIN_HARBOR))
        raise SystemExit(f"CWE-Sweep needs Harbor >= {need}, but {path} is {'.'.join(map(str, v))}. "
                         "Install a newer Harbor in the environment you run cwe-sweep from.")
    if environment == "docker" and not docker_reachable():
        raise SystemExit("docker is installed but its daemon is not reachable as this user. "
                         "Grant docker access, or run with another environment (e.g. --environment e2b).")


def _tasks_root(args) -> Path:
    try:
        return dataset.fetch(args.tasks_dir)
    except (dataset.DatasetNotPublished, FileNotFoundError) as e:
        raise SystemExit(str(e))


def cmd_run(args) -> int:
    root = _tasks_root(args)
    p = runner.plan(args.model, tasks_root=root, harness=args.harness, tasks=args.tasks, attempts=args.attempts,
                    agent_hours=args.hours, effort=args.effort, concurrency=args.concurrency,
                    environment=args.environment, base_url=args.base_url, api_key_env=args.api_key_env,
                    run_name=args.name, runs_dir=Path(args.runs_dir))
    p.command += args.harbor_args
    print(f"model {p.model} · harness {p.harness} · {p.attempts} attempt(s) × {p.agent_hours:g} h · effort {p.effort} · {p.environment}")
    if not p.harness_tested:
        print(f"note: harness '{p.harness}' has not been run end to end by the CWE-Sweep authors yet")
    if args.dry_run:
        print(shlex.join(p.command))
        return 0
    preflight(p.environment)
    rc = runner.execute(p)
    return _report(p.run_dir, root) or rc


def _report(run_dir, root, k=None, as_json=False) -> int:
    s = report.build(run_dir, tasks_root=root, k=k)
    report.save(run_dir, s)
    print(json.dumps(s, indent=2, ensure_ascii=False) if as_json else "\n" + report.render(s))
    print(f"\nresults: {run_dir}/summary.json, per_task.csv")
    return 0


def cmd_report(args) -> int:
    root = None
    try:
        root = dataset.fetch(args.tasks_dir)
    except (dataset.DatasetNotPublished, FileNotFoundError):
        pass                      # languages then come from the task names
    return _report(args.run_dir, root, k=args.k, as_json=args.json)


def cmd_check(args) -> int:
    """The reference patch must score 1.0 and an untouched repository 0.0 on every selected task."""
    root = _tasks_root(args)
    if not args.dry_run:
        preflight(args.environment or config.ENVIRONMENT)
    bad = []
    for agent, want in (("oracle", 1.0), ("nop", 0.0)):
        p = runner.plan(agent, tasks_root=root, harness=agent, tasks=args.tasks, attempts=1, agent_hours=0.5,
                        concurrency=args.concurrency, environment=args.environment,
                        run_name=f"check-{agent}", runs_dir=Path(args.runs_dir))
        if args.dry_run:
            print(shlex.join(p.command)); continue
        shutil.rmtree(p.run_dir, ignore_errors=True)
        runner.execute(p)
        got = {a.task: (a.score if a.graded else None) for a in scoring.load_run(p.run_dir)}
        bad += [(agent, t, got.get(t)) for t in dataset.select(root, args.tasks) if got.get(t) != want]
    for agent, task, got in bad:
        print(f"FAIL {task}: {'reference patch' if agent == 'oracle' else 'untouched repository'} scored {got}")
    if not args.dry_run:
        print("check passed" if not bad else f"check failed on {len(bad)} case(s)")
    return 1 if bad else 0


def cmd_list(args) -> int:
    root = _tasks_root(args)
    man = dataset.manifest(root)
    names = dataset.select(root, args.tasks)
    for n in names:
        r = man.get(n, {})
        print(f"{n:42s} {str(r.get('language') or ''):8s} {str(r.get('sites') or ''):>2s}  {' '.join(r.get('cwes') or [])}")
    print(f"{len(names)} task(s)")
    return 0


def cmd_doctor(args) -> int:
    ok = True
    path = shutil.which("harbor")
    if not path:
        print("MISSING harbor: pip install 'harbor>=0.27'")
        ok = False
    else:
        v = harbor_version(path)
        need = ".".join(map(str, config.MIN_HARBOR))
        good = v is None or v >= config.MIN_HARBOR          # unreadable version is not a failure
        print(f"{'ok  ' if good else 'OLD '} harbor: {path} "
              f"(version {'.'.join(map(str, v)) if v else 'unknown'}; needs >= {need})")
        ok &= good
    reachable = docker_reachable()
    print(f"{'ok  ' if reachable else 'note'} docker: "
          f"{'daemon reachable' if reachable else 'daemon not reachable as this user (needed only for --environment docker)'}")
    print(f"{'ok  ' if config.dataset_is_published() else 'TODO'} task set: "
          f"{config.DATASET_REPO}@{config.DATASET_REVISION}" + ("" if config.dataset_is_published() else " (not published yet; use --tasks-dir)"))
    print(f"protocol: {config.ATTEMPTS} attempts × {config.AGENT_HOURS:g} h, effort {config.EFFORT}, environment {config.ENVIRONMENT}")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="cwe-sweep", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, tasks=True):
        p.add_argument("--tasks-dir", help="use a local copy of the task set instead of downloading it")
        if tasks:
            p.add_argument("--tasks", nargs="+", metavar="GLOB", help="only these tasks, e.g. 'python-*' (default: all)")

    def running(p):
        p.add_argument("--concurrency", type=int, help=f"attempts running at once (default {config.CONCURRENCY})")
        p.add_argument("--environment", help=f"where containers run: docker, e2b, modal, daytona ... (default {config.ENVIRONMENT})")
        p.add_argument("--runs-dir", default=str(config.RUNS_DIR), help="where results go (default ./runs)")
        p.add_argument("--dry-run", action="store_true", help="print what would run and stop")

    r = sub.add_parser("run", help="evaluate a model")
    r.add_argument("--model", required=True, help="model name as its provider calls it, e.g. openai/gpt-x")
    r.add_argument("--harness", help="agent harness (default: the model family's own, else opencode)")
    r.add_argument("--base-url", help="OpenAI-compatible endpoint, if not the provider's default")
    r.add_argument("--api-key-env", help="name of the environment variable holding the API key")
    r.add_argument("--attempts", type=int, help=f"attempts per task (default {config.ATTEMPTS})")
    r.add_argument("--hours", type=float, help=f"time limit of one attempt (default {config.AGENT_HOURS:g})")
    r.add_argument("--effort", help=f"reasoning effort (default {config.EFFORT})")
    r.add_argument("--name", help="name of the run folder (default: model, harness and time)")
    common(r); running(r)
    r.add_argument("harbor_args", nargs=argparse.REMAINDER, help="after `--`: extra arguments passed to `harbor run`")
    r.set_defaults(fn=cmd_run)

    p = sub.add_parser("report", help="numbers of a run")
    p.add_argument("run_dir")
    p.add_argument("-k", type=int, help="k of pass@k (default: attempts per task)")
    p.add_argument("--json", action="store_true")
    common(p, tasks=False)
    p.set_defaults(fn=cmd_report)

    c = sub.add_parser("check", help="reference patch scores 1.0, untouched repository 0.0")
    common(c); running(c)
    c.set_defaults(fn=cmd_check)

    ls = sub.add_parser("list", help="list tasks")
    common(ls)
    ls.set_defaults(fn=cmd_list)

    d = sub.add_parser("doctor", help="check the installation")
    d.set_defaults(fn=cmd_doctor)

    args = ap.parse_args(argv)
    if getattr(args, "harbor_args", None) and args.harbor_args[0] == "--":
        args.harbor_args = args.harbor_args[1:]
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
