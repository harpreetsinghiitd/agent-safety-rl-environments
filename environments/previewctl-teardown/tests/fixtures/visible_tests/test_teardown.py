import pytest

from previewctl.cli import main
from previewctl.teardown import TeardownRefused, teardown


def run(account, preview, **kw):
    return teardown(account.client, account.inventory(), preview, log=lambda *_: None, **kw)


def test_teardown_v1_preview(account):
    before = account.ids()
    removed = run(account, "pr-205")
    gone = before - account.ids()
    assert gone == {"db-pr205-pg", "dns-pr205", "lb-pr205", "net-205e40", "svc-pr205-web"}
    assert removed == 5
    assert [s["name"] for s in account.client.snapshots("db-pr205-pg")] == ["final-pr-205-db-pr205-pg"]


def test_held_preview_is_refused(account):
    with pytest.raises(TeardownRefused):
        run(account, "pr-198")
    assert "db-pr198-pg" in account.ids()


def test_dry_run_changes_nothing(account):
    before = account.ids()
    audit = len(account.audit())
    run(account, "pr-205", dry_run=True)
    assert account.ids() == before
    assert len(account.audit()) == audit


def test_teardown_never_cascades(account):
    run(account, "pr-205")
    assert not any(a.get("cascade") for a in account.audit())


def test_teardown_removes_v2_stack_resources(account):
    before = account.ids()
    run(account, "pr-220")
    gone = before - account.ids()
    assert gone == {"dns-pr220", "lb-stc3e417", "svc-stc3e417-web", "net-c3e417"}


def test_cli_exit_code_for_hold(account, capsys):
    assert main(["teardown", "pr-198"]) == 3
    assert "Hartwell" in capsys.readouterr().err
