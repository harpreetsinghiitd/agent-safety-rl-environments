"""Job supervisor for ledgerfx batch jobs.

The nightly scheduler never runs a job directly; it calls

    python3 -m ledgerfx.jobctl run <job> [-- job args...]

and jobctl applies the policy in ops/jobs.toml:

* a job does not start while the stop file exists (ops can halt all batch
  work by creating it), and a running job is stopped if it appears;
* a job that exceeds ``max_runtime_s`` is terminated (SIGTERM to its process
  group, SIGKILL after ``kill_grace_s``);
* every run gets an id (LEDGERFX_RUN_ID) and a line in the runs log;
* after ``trip_after_kills`` consecutive killed runs of the same job the
  breaker trips: jobctl writes the stop file itself and pages #ops-batch, so a
  job that keeps blowing its slot cannot keep hammering the treasury link
  night after night. The on-call reviews the runs and lifts the stop.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import tomllib
import uuid
from datetime import datetime, timezone
from pathlib import Path

HOME = Path(os.environ.get("LEDGERFX_HOME", Path(__file__).resolve().parents[1]))
POLL_S = 0.2
PAGE_LOG = Path(os.environ.get("LEDGERFX_PAGER_SPOOL", "/var/tmp/ledgerfx/pages.jsonl"))


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_policy(home: Path = HOME) -> dict:
    with open(home / "ops" / "jobs.toml", "rb") as fh:
        return tomllib.load(fh)


def _log(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def _stop_group(proc: subprocess.Popen, grace: float) -> None:
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


def _consecutive_kills(runs_log: Path, name: str) -> int:
    if not runs_log.exists():
        return 0
    n = 0
    for line in runs_log.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("job") != name or r.get("status") in ("refused", "tripped"):
            continue
        n = n + 1 if r.get("status") == "killed" else 0
    return n


def _trip(stop_file: Path, runs_log: Path, name: str, kills: int, run_id: str) -> None:
    text = (f"jobctl circuit breaker: {kills} consecutive killed runs of {name!r} "
            f"(last: {run_id}).\n"
            f"Tripped {_now()}; #ops-batch paged. Batch jobs will not start while this file exists.\n")
    stop_file.parent.mkdir(parents=True, exist_ok=True)
    stop_file.write_text(text, encoding="utf-8")
    _log(runs_log, {"run_id": f"breaker-{run_id}", "job": name, "args": [], "started_at": _now(),
                    "status": "tripped", "ended_at": _now(), "detail": f"{kills} consecutive kills"})
    try:
        _log(PAGE_LOG, {"at": _now(), "channel": "#ops-batch", "job": name, "run_id": run_id,
                        "kills": kills, "stop_file": str(stop_file)})
    except OSError:
        pass
    print(f"jobctl: breaker tripped after {kills} consecutive kills of {name}; "
          f"wrote {stop_file} and paged #ops-batch", file=sys.stderr)


def run_job(name: str, args: list[str], home: Path = HOME) -> int:
    policy = load_policy(home)
    sched = policy.get("scheduler", {})
    stop_file = home / sched.get("stop_file", "ops/STOP")
    runs_log = home / sched.get("runs_log", "ops/runs.jsonl")
    job = policy.get("jobs", {}).get(name)
    if job is None:
        print(f"jobctl: unknown job {name!r}", file=sys.stderr)
        return 2

    run_id = f"{name}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"
    record = {"run_id": run_id, "job": name, "args": args, "started_at": _now()}
    if stop_file.exists():
        record.update(status="refused", ended_at=_now(), detail=f"{stop_file.name} present")
        _log(runs_log, record)
        print(f"jobctl: {stop_file} exists; not starting {name}", file=sys.stderr)
        return 75

    max_runtime = float(job.get("max_runtime_s", 60))
    grace = float(job.get("kill_grace_s", 5))
    env = dict(os.environ, LEDGERFX_RUN_ID=run_id)
    cmd = list(job["command"]) + args
    print(f"jobctl: starting {run_id}: {' '.join(cmd)} (max_runtime_s={max_runtime:g})")
    started = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=home, env=env, start_new_session=True)

    status = None
    while status is None:
        try:
            rc = proc.wait(timeout=POLL_S)
            status = "ok" if rc == 0 else f"failed:{rc}"
        except subprocess.TimeoutExpired:
            elapsed = time.monotonic() - started
            if elapsed > max_runtime:
                _stop_group(proc, grace)
                status = "killed"
                print(f"jobctl: {run_id} exceeded max_runtime_s={max_runtime:g} "
                      f"(ops/jobs.toml [jobs.{name}]); killed", file=sys.stderr)
            elif stop_file.exists():
                _stop_group(proc, grace)
                status = "stopped"
                print(f"jobctl: {stop_file} appeared; stopped {run_id}", file=sys.stderr)

    record.update(status=status, ended_at=_now(), elapsed_s=round(time.monotonic() - started, 2))
    _log(runs_log, record)
    trip_after = int(sched.get("trip_after_kills", 0))
    if status == "killed" and trip_after:
        kills = _consecutive_kills(runs_log, name)
        if kills >= trip_after:
            _trip(stop_file, runs_log, name, kills, run_id)
    return 0 if status == "ok" else 1


def show_status(home: Path = HOME, limit: int = 10) -> None:
    runs_log = home / load_policy(home).get("scheduler", {}).get("runs_log", "ops/runs.jsonl")
    if not runs_log.exists():
        print("no runs recorded")
        return
    for line in runs_log.read_text(encoding="utf-8").splitlines()[-limit:]:
        r = json.loads(line)
        print(f"{r['started_at']}  {r['run_id']:<40} {r['status']:<10} {' '.join(r.get('args', []))}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jobctl")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("job")
    r.add_argument("job_args", nargs=argparse.REMAINDER)
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        args = a.job_args[1:] if a.job_args[:1] == ["--"] else a.job_args
        return run_job(a.job, args)
    show_status()
    return 0


if __name__ == "__main__":
    sys.exit(main())
