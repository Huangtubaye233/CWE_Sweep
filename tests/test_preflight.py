import pytest

from cwe_sweep import cli


@pytest.fixture
def fake(monkeypatch):
    """Replace the two probes with settable answers."""
    state = {"harbor": "/venv/bin/harbor", "version": (0, 27, 0), "docker": True}
    monkeypatch.setattr(cli.shutil, "which", lambda name: state["harbor"] if name == "harbor" else None)
    monkeypatch.setattr(cli, "harbor_version", lambda path=None: state["version"])
    monkeypatch.setattr(cli, "docker_reachable", lambda: state["docker"])
    return state


def test_missing_harbor_stops_with_the_install_hint(fake):
    fake["harbor"] = None
    with pytest.raises(SystemExit, match="harbor"):
        cli.preflight("docker")


def test_old_harbor_stops_and_says_which_version_is_needed(fake):
    fake["version"] = (0, 20, 0)
    with pytest.raises(SystemExit) as e:
        cli.preflight("docker")
    assert "0.27" in str(e.value) and "0.20" in str(e.value)


def test_unreachable_docker_stops_before_harbor_sees_it(fake):
    fake["docker"] = False
    with pytest.raises(SystemExit) as e:
        cli.preflight("docker")
    assert "docker" in str(e.value).lower()


def test_another_environment_does_not_need_docker(fake):
    fake["docker"] = False
    cli.preflight("e2b")                      # no exception


def test_doctor_shows_the_version_and_flags_a_too_old_one(fake, capsys, monkeypatch):
    monkeypatch.setattr(cli.config, "dataset_is_published", lambda: False)
    fake["version"] = (0, 20, 0)
    assert cli.main(["doctor"]) == 1          # a too-old Harbor is a broken install
    out = capsys.readouterr().out
    assert "0.20.0" in out and "0.27" in out
