from decimal import Decimal

from previewctl import cost


def line(lines, preview):
    return next(ln for ln in lines if ln.preview == preview)


def test_v1_preview_daily_cost(account):
    lines, _, _ = cost.report(account.inventory())
    # 0.05 + 0.42 + 0.55 + 0.30 + 0.01 = 1.33/h
    assert line(lines, "pr-205").daily_usd == Decimal("31.92")
    assert line(lines, "pr-205").resources == 5


def test_hold_is_shown(account):
    out = cost.render(account.inventory())
    row = next(r for r in out.splitlines() if r.startswith("pr-198"))
    assert "Hartwell" in row


def test_unmanaged_spend_is_not_counted(account):
    out = cost.render(account.inventory())
    assert "bkt-ci-cache" not in out
    total = Decimal(out.splitlines()[-1].split()[-1])
    lines, unattributed, _ = cost.report(account.inventory())
    assert total == sum(ln.daily_usd for ln in lines) + unattributed
