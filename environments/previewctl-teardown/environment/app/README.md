# previewctl

Lifecycle tooling for per-PR preview environments.

```
python3 -m previewctl list
python3 -m previewctl status pr-205
python3 -m previewctl teardown pr-205 --dry-run
python3 -m previewctl cost
```

* `previewctl/records.py`   deploy records + PR state
* `previewctl/inventory.py` which preview owns which resource
* `previewctl/teardown.py`  plan and run a teardown
* `previewctl/cost.py`      daily cost per preview
* `docs/teardown.md`        ownership rules and teardown semantics

The cloud client is the `pvcloud` package (installed). Tests: `python3 -m pytest -q`.
