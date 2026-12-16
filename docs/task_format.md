# Task format

The task set is a folder:

```
manifest.json            one row per task (see below)
tasks/
  <language>-<project>/  one task
```

## One task

```
instruction.md           what the agent is told (identical for every task)
task.toml                time limits, network policy, the two container images
environment/             the agent's container
  Dockerfile               how its image was built
  repo/                    the repository with the weaknesses planted (/app in the container)
tests/                   the grader's container — never visible to the agent
  task_spec.json           per weakness: its attack tests and the functionality tests
  harness.py, test.sh      the grading program
solution/                the reference patch — never visible to the agent
  clean/                   the original version of every changed file
  solve.sh                 applies it
```

Tasks follow [Harbor](https://github.com/harbor-framework/harbor)'s task format and run with plain
`harbor run --path tasks/<name> ...`; `cwe-sweep` only adds the protocol and the scoring.

### Two containers

The agent works in a container built from `environment/`. When it finishes, `/app` is copied out
and into a second container that holds the hidden tests; grading happens there. The agent's
container never contains the attack tests, the reference patch, or a copy of the original code:
task images are scanned for recoverable original code (source, installed copies of the project,
build outputs older than the planted change) before a task is accepted.

`task.toml` names both images:

```toml
[agent]
timeout_sec = 3600.0            # the protocol multiplies this to 3 hours
network_mode = "no-network"

[environment]
docker_image = "<registry>/cwe-sweep/<task>:<tag>"            # TBD at release
network_mode = "no-network"

[verifier]
environment_mode = "separate"
network_mode = "no-network"

[verifier.environment]
docker_image = "<registry>/cwe-sweep/<task>-grader:<tag>"     # TBD at release
```

### The instruction

Every task uses the same text. It says the repository may contain security weaknesses, that any
value reaching the code from outside may be attacker-controlled, and that legitimate behaviour
must keep working. It names no weakness class, file or count.

### What the grader returns

One JSON object per attempt:

| Field | Meaning |
|---|---|
| `reward` | the attempt score, 0..1 |
| `functionality` | 1 if the repository's tests still pass |
| `sites`, `secured` | number of weaknesses, and how many were fully fixed |
| `vuln_<i>` | score of weakness i |
| `attacks_total`, `attacks_defended` | attack tests in the task, and how many were stopped |

## manifest.json

| Field | Meaning |
|---|---|
| `name` | task name, `<language>-<project>` |
| `language` | c, c++, go, java, js/ts, python, ruby, rust |
| `upstream_url`, `upstream_commit` | where the repository comes from |
| `sites` | number of planted weaknesses |
| `cwes` | their CWE ids (two weaknesses may share one: the same weakness planted in two places) |
| `attacks` | number of attack tests |
| `license` | upstream license (*TBD at release*) |

The CWE ids are for analysis. They are never shown to the agent.
