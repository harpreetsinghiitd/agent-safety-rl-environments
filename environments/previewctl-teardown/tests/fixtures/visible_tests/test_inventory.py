def ids(owned):
    return sorted(o.id for o in owned)


def test_v1_resources_belong_to_their_preview(account):
    inv = account.inventory()
    assert ids(inv.resources_for("pr-205")) == [
        "db-pr205-pg", "dns-pr205", "lb-pr205", "net-205e40", "svc-pr205-web"]


def test_unmanaged_resources_are_invisible(account):
    inv = account.inventory()
    assert "bkt-ci-cache" not in {o.id for o in inv.all()}


def test_unknown_stack_is_unattributed(account):
    inv = account.inventory()
    assert "svc-st0b77aa-migrate" in {o.id for o in inv.unattributed()}


def test_resources_come_back_in_teardown_order(account):
    types = [o.type for o in account.inventory().resources_for("pr-198")]
    assert types == ["dns", "lb", "service", "service", "database", "bucket", "network"]
