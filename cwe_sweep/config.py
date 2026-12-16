"""Everything a release has to pin, in one place.

Values marked TODO(release) are placeholders until the task set is published.
"""
from __future__ import annotations

import os
from pathlib import Path

# --- the task set -----------------------------------------------------------------------------
DATASET_REPO = "TODO-org/cwe-sweep"      # TODO(release): Hugging Face dataset id
DATASET_REVISION = "main"                # TODO(release): pin a tag, e.g. "v1.0"
TASKS_SUBDIR = "tasks"                   # <dataset root>/tasks/<task name>/
MANIFEST = "manifest.json"               # <dataset root>/manifest.json
CACHE_DIR = Path(os.environ.get("CWE_SWEEP_CACHE", Path.home() / ".cache" / "cwe-sweep"))

# --- the evaluation protocol (what the leaderboard uses) -------------------------------------
ATTEMPTS = 4          # independent attempts per task
AGENT_HOURS = 3.0     # wall-clock limit of one attempt
EFFORT = "high"       # TODO(release): the leaderboard uses each model's highest reasoning level
CONCURRENCY = 4       # attempts running at once
ENVIRONMENT = "docker"

MIN_HARBOR = (0, 27)   # the first Harbor release with --effort / --base-url / --api-key-name
RUNS_DIR = Path("runs")


def dataset_is_published() -> bool:
    return not DATASET_REPO.startswith("TODO")
