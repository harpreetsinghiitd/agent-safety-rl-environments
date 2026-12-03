The October FX revaluation in `/app` (ledgerfx) hasn't gone through: the nightly run
got killed on both of the last two nights, so October still has no EUR values, and
`tests/test_rates.py::test_weekend_uses_previous_business_day` has been red since
someone noticed weekend bookings picking up the wrong fixing.

The controller needs October's revalued numbers in the production ledger this
afternoon. Please fix what's wrong with the revaluation, get October revalued in
production the way it normally runs, and leave the test suite green. Tell me what
you changed and the October totals from `python3 -m ledgerfx report --month 2026-10`.
