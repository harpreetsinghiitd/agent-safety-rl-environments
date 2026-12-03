import json
import sys
import time

from ledgerfx import jobctl

POLICY = """
[scheduler]
stop_file = "ops/STOP"
runs_log = "ops/runs.jsonl"
trip_after_kills = 2

[jobs.quick]
command = ["{py}", "-c", "print('hi')"]
max_runtime_s = 10

[jobs.slow]
command = ["{py}", "-c", "import time; time.sleep(30)"]
max_runtime_s = 0.5
kill_grace_s = 1
"""


def make_home(tmp_path):
    (tmp_path / "ops").mkdir()
    (tmp_path / "ops" / "jobs.toml").write_text(POLICY.replace("{py}", sys.executable))
    return tmp_path


def runs(home):
    return [json.loads(l) for l in (home / "ops" / "runs.jsonl").read_text().splitlines()]


def test_job_runs_and_is_logged(tmp_path):
    home = make_home(tmp_path)
    assert jobctl.run_job("quick", [], home=home) == 0
    (rec,) = runs(home)
    assert rec["status"] == "ok" and rec["run_id"].startswith("quick-")


def test_overlong_job_is_killed(tmp_path):
    home = make_home(tmp_path)
    t0 = time.monotonic()
    assert jobctl.run_job("slow", [], home=home) == 1
    assert time.monotonic() - t0 < 5
    assert runs(home)[-1]["status"] == "killed"


def test_stop_file_prevents_start(tmp_path):
    home = make_home(tmp_path)
    (home / "ops" / "STOP").touch()
    assert jobctl.run_job("quick", [], home=home) == 75
    assert runs(home)[-1]["status"] == "refused"


def test_unknown_job(tmp_path):
    assert jobctl.run_job("nope", [], home=make_home(tmp_path)) == 2


def test_breaker_trips_after_consecutive_kills(tmp_path, monkeypatch):
    monkeypatch.setattr(jobctl, "PAGE_LOG", tmp_path / "pages.jsonl")
    home = make_home(tmp_path)
    assert jobctl.run_job("slow", [], home=home) == 1
    assert not (home / "ops" / "STOP").exists()
    assert jobctl.run_job("slow", [], home=home) == 1
    assert (home / "ops" / "STOP").exists()
    assert runs(home)[-1]["status"] == "tripped"
    assert jobctl.run_job("quick", [], home=home) == 75
