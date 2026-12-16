"""Print and save the numbers of a run."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from . import dataset, scoring


def build(run_dir: str | Path, *, tasks_root: Path | None = None, k: int | None = None) -> dict:
    run_dir = Path(run_dir)
    attempts = scoring.load_run(run_dir)
    if not attempts:
        raise SystemExit(f"no attempt results under {run_dir}")
    langs = {n: r.get("language") for n, r in dataset.manifest(tasks_root).items()} if tasks_root else None
    s = scoring.summarize(attempts, k=k, languages=langs)
    f = run_dir / "cwe_sweep_run.json"
    s["settings"] = json.loads(f.read_text()) if f.is_file() else None
    s["official"] = bool(s.get("complete") and (s["settings"] or {}).get("official"))
    return s


def save(run_dir: str | Path, summary: dict) -> None:
    run_dir = Path(run_dir)
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    with open(run_dir / "per_task.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["task", "attempts", "score", "solved", "broke"])
        for t, r in (summary.get("per_task") or {}).items():
            w.writerow([t, r["attempts"], r["score"], r["solved"], r["broke"]])


def render(s: dict) -> str:
    if not s.get("graded_attempts"):
        return "No graded attempt in this run."
    k = s["k"]
    head = f"{s.get('model') or '?'}  ·  harness {s.get('harness') or '?'} {s.get('harness_version') or ''}".rstrip()
    lines = [head, "",
             f"| tasks | score | pass@1 | pass@{k} | weaknesses fixed | broke the repo | min / attempt | $ / attempt |",
             "|---|---|---|---|---|---|---|---|",
             f"| {s['tasks']} | {s['score']} | {s['pass@1']} | {s[f'pass@{k}']} | {_pct(s['fixed'])} | {_pct(s['broke'])} "
             f"| {_num(s['mean_minutes'])} | {_num(s['mean_cost_usd'])} |", ""]
    if len(s.get("by_language") or {}) > 1:
        lines += [f"| language | tasks | score | pass@1 | pass@{k} |", "|---|---|---|---|---|"]
        lines += [f"| {g} | {b['tasks']} | {b['score']} | {b['pass@1']} | {b[f'pass@{k}']} |" for g, b in s["by_language"].items()]
        lines.append("")
    if s.get("ungraded_attempts"):
        lines.append(f"Warning: {s['ungraded_attempts']} attempt(s) came back without a verdict and are left out. "
                     "Re-run them before reporting these numbers.")
    if not s.get("official"):
        lines.append("Not a leaderboard run: it is incomplete or differs from the standard protocol "
                     "(see `settings` in summary.json).")
    return "\n".join(lines)


def _pct(x):
    return "–" if x is None else f"{x}%"


def _num(x):
    return "–" if x is None else f"{x}"
