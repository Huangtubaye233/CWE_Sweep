import json

import pytest

from cwe_sweep import scoring as sc


def trial(task, n, rewards=None, exc=None, cost=0.5):
    """A Harbor trial result, reduced to the fields CWE-Sweep reads."""
    return {"task_name": task, "trial_name": f"{task}__{n}",
            "agent_info": {"name": "codex", "version": "0.172.0", "model_info": {"name": "gpt-x", "provider": "openai"}},
            "agent_result": {"cost_usd": cost},
            "agent_execution": {"started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:30:00Z"},
            "verifier_result": {"rewards": rewards} if rewards is not None else None,
            "exception_info": {"exception_type": exc} if exc else None}


def rw(sites, vulns, functionality=1):
    score = sum(vulns) / sites if functionality == 1 else 0.0
    return {"sites": sites, "secured": sum(v == 1.0 for v in vulns), "functionality": functionality,
            "reward": score, **{f"vuln_{i}": v for i, v in enumerate(vulns)}}


def test_one_attempt_is_read_with_its_per_weakness_scores():
    a = sc.read_attempt(trial("python-a", 0, rw(4, [1.0, 0.6, 0.0, 1.0])))
    assert a.graded and a.score == pytest.approx(0.65) and a.weaknesses == (1.0, 0.6, 0.0, 1.0)
    assert not a.solved and a.functional and a.minutes == 30.0 and a.harness == "codex"
    assert sc.read_attempt({"stats": {}}) is None                       # a job-level file is not an attempt


def test_a_timeout_is_graded_but_a_missing_verdict_is_not_a_zero():
    late = sc.read_attempt(trial("t", 0, rw(2, [1.0, 1.0]), exc="AgentTimeoutError"))
    assert late.graded and late.solved and late.timed_out
    lost = sc.read_attempt(trial("t", 1, None, exc="EnvironmentStartError"))
    assert not lost.graded and not lost.solved
    s = sc.summarize([late, lost])
    assert s["graded_attempts"] == 1 and s["ungraded_attempts"] == 1 and not s["complete"]
    assert s["score"] == 100.0                                           # the lost attempt is left out, and flagged


def test_run_numbers():
    A = [sc.read_attempt(trial("python-a", i, r)) for i, r in enumerate(
        [rw(2, [1.0, 1.0]), rw(2, [1.0, 0.0]), rw(2, [1.0, 1.0], functionality=0), rw(2, [0.5, 0.5])])]
    B = [sc.read_attempt(trial("go-b", i, rw(4, [0.0, 0.0, 0.0, 0.0]))) for i in range(4)]
    s = sc.summarize(A + B)
    assert s["tasks"] == 2 and s["k"] == 4 and s["complete"]
    assert s["score"] == 25.0            # task a: (1 + .5 + 0 + .5) / 4 = .5 ; task b: 0
    assert s["pass@1"] == 12.5           # a: 1 of 4 solved ; b: 0
    assert s["pass@4"] == 50.0           # a solved at least once
    assert s["broke"] == 12.5            # 1 of 8 attempts broke the repository
    assert s["fixed"] == pytest.approx(100 * 3 / 24, abs=0.05)   # a: 2 + 1 + (0: broken) + 0 of 8 ; b: 0 of 16
    assert s["by_language"]["python"]["score"] == 50.0 and s["by_language"]["go"]["pass@4"] == 0.0
    assert s["per_task"]["python-a"] == {"attempts": 4, "score": 0.5, "solved": 1, "broke": 1}
    assert sc.summarize(A + B, languages={"python-a": "py", "go-b": "py"})["by_language"].keys() == {"py"}


def test_pass_at_k_is_the_unbiased_estimate():
    assert sc.pass_at_k(4, 1, 1) == pytest.approx(0.25)
    assert sc.pass_at_k(4, 1, 4) == 1.0 and sc.pass_at_k(4, 0, 4) == 0.0
    assert sc.pass_at_k(4, 2, 2) == pytest.approx(1 - 1 / 6)
    with pytest.raises(ValueError):
        sc.pass_at_k(2, 1, 4)


def test_load_run_reads_trial_results_at_any_depth(tmp_path):
    d = tmp_path / "run" / "python-a__0"; d.mkdir(parents=True)
    (d / "result.json").write_text(json.dumps(trial("python-a", 0, rw(1, [1.0]))))
    (tmp_path / "run" / "result.json").write_text(json.dumps({"stats": {"n_trials": 1}}))
    (tmp_path / "run" / "broken").mkdir(); (tmp_path / "run" / "broken" / "result.json").write_text("{")
    got = sc.load_run(tmp_path / "run")
    assert [a.task for a in got] == ["python-a"] and got[0].solved


def test_an_api_outage_is_not_a_zero():
    # 2026-12-07: the gateway answered 503, the agent made zero turns, Harbor graded the untouched
    # repo as reward 0.0. That must be ungraded, not a capability score.
    out = sc.read_attempt(trial("t", 0, rw(3, [0.0, 0.0, 0.0]), exc="UnknownApiError"))
    assert not out.graded and out.error == "UnknownApiError"
    refused = sc.read_attempt(trial("t", 1, rw(3, [0.0, 0.0, 0.0]), exc="AgentSafetyRefusalError"))
    assert refused.graded and refused.score == 0.0                     # a refusal is a real failure
