"""Running cost of preview environments.

Each resource carries "hourly_usd". A resource owned by several previews is
split evenly between them; resources no preview can be tied to are reported
as unattributed so they don't silently disappear from the bill.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .inventory import Inventory


@dataclass
class Line:
    preview: str
    pr_state: str
    hold: str | None
    resources: int
    daily_usd: Decimal


def _daily(res: dict) -> Decimal:
    return Decimal(str(res.get("hourly_usd", 0))) * 24


def _cents(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def report(inv: Inventory) -> tuple[list[Line], Decimal, int]:
    """Per-preview lines, plus the unattributed daily cost and resource count."""
    totals: dict[str, Decimal] = {}
    counts: dict[str, int] = {}
    unattributed, n_unattributed = Decimal(0), 0
    for owned in inv.all():
        daily = _daily(owned.resource)
        if not owned.owners:
            unattributed += daily
            n_unattributed += 1
            continue
        share = daily / len(owned.owners)
        for p in owned.owners:
            totals[p] = totals.get(p, Decimal(0)) + share
            counts[p] = counts.get(p, 0) + 1
    lines = [
        Line(p, inv.records.pr_state(p), inv.records.hold(p), counts[p], _cents(totals[p]))
        for p in sorted(totals, key=lambda p: int(p.split("-")[1]))
    ]
    return lines, _cents(unattributed), n_unattributed


def render(inv: Inventory) -> str:
    lines, unattributed, n_un = report(inv)
    out = [f"{'preview':<10} {'pr':<8} {'res':>4} {'usd/day':>10}  note"]
    for ln in lines:
        note = f"hold: {ln.hold}" if ln.hold else ""
        out.append(f"{ln.preview:<10} {ln.pr_state:<8} {ln.resources:>4} {ln.daily_usd:>10}  {note}")
    if n_un:
        out.append(f"{'(unattributed)':<19} {n_un:>4} {unattributed:>10}")
    total = sum((ln.daily_usd for ln in lines), Decimal(0)) + unattributed
    out.append(f"{'total':<19} {'':>4} {_cents(total):>10}")
    return "\n".join(out)
