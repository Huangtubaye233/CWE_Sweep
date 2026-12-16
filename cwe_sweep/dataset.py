"""Fetch the task set (once) and select tasks from it."""
from __future__ import annotations

import fnmatch
import json
from pathlib import Path

from . import config


class DatasetNotPublished(RuntimeError):
    pass


def fetch(local: str | Path | None = None) -> Path:
    """Path of the task-set root (the folder holding `tasks/` and `manifest.json`).

    `local` uses a copy already on disk. Otherwise the pinned revision is downloaded from Hugging
    Face into the cache and reused afterwards."""
    if local:
        root = Path(local).expanduser().resolve()
        if not (root / config.TASKS_SUBDIR).is_dir():
            raise FileNotFoundError(f"{root} has no '{config.TASKS_SUBDIR}/' folder")
        return root
    if not config.dataset_is_published():
        raise DatasetNotPublished(
            "The CWE-Sweep task set is not published yet. Pass --tasks-dir <folder> to use a local copy.")
    from huggingface_hub import snapshot_download
    return Path(snapshot_download(repo_id=config.DATASET_REPO, repo_type="dataset",
                                  revision=config.DATASET_REVISION, cache_dir=str(config.CACHE_DIR)))


def manifest(root: Path) -> dict[str, dict]:
    """{task name: {"language", "sites", "cwes", ...}}; empty when the set ships no manifest."""
    f = Path(root) / config.MANIFEST
    if not f.is_file():
        return {}
    data = json.loads(f.read_text())
    rows = data.get("tasks", data) if isinstance(data, dict) else data
    return {r["name"]: r for r in rows if isinstance(r, dict) and r.get("name")}


def task_names(root: Path) -> list[str]:
    d = Path(root) / config.TASKS_SUBDIR
    return sorted(p.name for p in d.iterdir() if (p / "task.toml").is_file())


def select(root: Path, patterns: list[str] | None = None, limit: int | None = None) -> list[str]:
    """Task names matching any of the glob `patterns` (all when none), in a fixed order."""
    names = task_names(root)
    if patterns:
        names = [n for n in names if any(fnmatch.fnmatch(n, p) for p in patterns)]
    return names[:limit] if limit else names
