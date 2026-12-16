# Running CWE-Sweep

## Install

```bash
pip install -e .          # from the CWE-Sweep folder
cwe-sweep doctor
```

You need Harbor 0.27 or newer (`pip install 'harbor>=0.27'`; `cwe-sweep doctor` shows the version
it finds). The default setup also needs accessible Docker: each attempt uses one container for the
agent and one for grading (2 CPUs and 2 GB of memory each). On machines where Docker is behind
`sudo`, run `cwe-sweep` with Docker access or pick another environment with
`--environment e2b` (or any cloud sandbox Harbor supports).

## Check the setup first

```bash
cwe-sweep check                      # all tasks
cwe-sweep check --tasks 'rust-*'     # or a subset
```

For every selected task this applies the reference patch (must score 1.0) and then grades the
untouched repository (must score 0.0). It makes no model calls. If it fails, the problem is in the
environment (an image that did not pull, not enough memory), and model results from that machine
would be wrong too.

## Evaluate a model

```bash
export OPENAI_API_KEY=...
cwe-sweep run --model openai/<model>
```

| Option | Default | |
|---|---|---|
| `--model` | required | the model's name at its provider |
| `--harness` | by model family | any Harbor agent name; anything but the default makes the run unofficial |
| `--base-url`, `--api-key-env` | provider default | an OpenAI-compatible endpoint and the variable holding its key |
| `--attempts` | 4 | attempts per task |
| `--hours` | 3 | time limit of one attempt |
| `--effort` | `high` | reasoning effort (release TODO: the highest level each model offers) |
| `--tasks` | all | glob patterns, e.g. `'python-*' 'go-*'` |
| `--concurrency` | 4 | attempts running at once |
| `--environment` | docker | `docker`, or a cloud sandbox Harbor supports (`e2b`, `modal`, `daytona`, …) |
| `--name`, `--runs-dir` | generated, `./runs` | where results go |
| `--dry-run` | | print the underlying command and stop |
| `-- <args>` | | anything after `--` is passed to `harbor run` |

### Which harness runs which model

| Model family | Harness | Run end to end by us |
|---|---|---|
| OpenAI (`gpt-*`, `o*`, `codex-*`) | Codex CLI | yes |
| xAI (`grok-*`) | grok-build | yes |
| Moonshot (`kimi-*`, `k3*`) | Kimi Code | yes |
| Anthropic (`claude-*`) | Claude Code | yes |
| Google (`gemini-*`) | Gemini CLI | yes |
| everything else | OpenCode | yes |

The harness is installed in the agent's container when the attempt starts. During the attempt the
container can reach the model API and nothing else, and the harness's web search and fetch tools
are disabled.

### Using a gateway

```bash
export MY_KEY=...
cwe-sweep run --model <model> --base-url https://gateway.example.com/v1 --api-key-env MY_KEY
```

The gateway's host becomes the one destination the container may reach.

### Time and cost

*TBD at release* (a table of wall-clock time and API cost per model for the full protocol).
A full run is 100 tasks × 4 attempts × up to 3 hours; raise `--concurrency` or use a cloud
environment to shorten the wall-clock time.

## Read the results

```bash
cwe-sweep report runs/<run name>          # table
cwe-sweep report runs/<run name> --json   # everything, machine-readable
```

`runs/<run name>/` holds:

| File | |
|---|---|
| `summary.json` | all numbers, per language and per task, the settings, and whether the run is official |
| `per_task.csv` | one row per task |
| `cwe_sweep_run.json` | the settings and the exact command that ran |
| `<attempt>/` | Harbor's record of each attempt: the agent's trajectory, token usage, the patched repository, the grader's verdict |

## Interrupted runs

`cwe-sweep report` works on a partial run and says how many attempts are missing or ungraded.
Resuming an interrupted run in place is *TBD*.

## Running without the wrapper

Tasks are ordinary Harbor tasks:

```bash
harbor run --path <task set>/tasks --agent codex --model openai/<model> --n-attempts 4 \
           --agent-timeout-multiplier 3 --agent-kwarg web_search=disabled
cwe-sweep report jobs/<job name>
```
