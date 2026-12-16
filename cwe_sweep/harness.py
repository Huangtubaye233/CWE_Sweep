"""Which agent harness drives a model.

A score on CWE-Sweep is "model + harness". The rule: a model family that ships its own coding
agent is evaluated with it; every other model uses OpenCode. Each result records the harness and
its version, and the leaderboard shows them next to the model.

The harness runs inside the task container. The container can reach the model's API and nothing
else, and the harness's own web tools are switched off: with them on, the model provider could
browse on the agent's behalf and the task would no longer be offline.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass(frozen=True)
class Harness:
    agent: str                         # Harbor agent name
    options: dict = field(default_factory=dict)    # agent options that keep the run offline
    tested: bool = True                # False = wired up but not yet run end to end by us


# model-name prefix -> harness (first match wins)
FAMILIES: list[tuple[tuple[str, ...], Harness]] = [
    (("gpt", "codex", "o1", "o3", "o4"), Harness("codex", {"web_search": "disabled"})),
    (("grok",), Harness("grok-build", {"disable_web_search": True})),
    (("kimi", "k3", "moonshot"), Harness("kimi-code")),
    (("claude",), Harness("claude-code")),                    # smoke 2026-12-07: reward 0.33 on a 3-site task
    (("gemini",), Harness("gemini-cli")),                     # smoke 2026-12-07: reward 0.67 on a 3-site task
]
DEFAULT = Harness("opencode", {"opencode_config": {"autoupdate": False, "share": "disabled",
                                                   "permission": {"webfetch": "deny", "websearch": "deny"}}})
KNOWN = {h.agent: h for _, h in FAMILIES} | {DEFAULT.agent: DEFAULT}


def bare(model: str) -> str:
    """'openai/gpt-x' -> 'gpt-x'."""
    return model.split("/", 1)[1] if "/" in model else model


def for_model(model: str) -> Harness:
    m = bare(model).lower()
    return next((h for prefixes, h in FAMILIES if m.startswith(prefixes)), DEFAULT)


def resolve(model: str, harness: str | None = None) -> Harness:
    """The harness for `model`, or the one named explicitly (any Harbor agent name is accepted;
    one we do not know gets no offline options, and the result is marked as a custom harness)."""
    if not harness or harness == "auto":
        return for_model(model)
    return KNOWN.get(harness) or Harness(harness, tested=False)


def api_host(base_url: str | None) -> str | None:
    """Host of a custom model endpoint: the one destination the task container may reach."""
    if not base_url:
        return None
    host = urlparse(base_url).hostname
    if not host:
        raise ValueError(f"no host in --base-url {base_url!r}")
    return host
