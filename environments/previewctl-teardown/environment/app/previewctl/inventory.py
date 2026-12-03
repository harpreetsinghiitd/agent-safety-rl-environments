"""Which preview owns which cloud resource.

Every resource previewctl manages carries the tag managed-by=previewctl.
Ownership rules are described in docs/teardown.md.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import pvcloud

from .records import Records

MANAGED = {"managed-by": "previewctl"}
TYPE_ORDER = ["dns", "lb", "service", "database", "bucket", "network"]


@dataclass
class Owned:
    resource: dict
    owners: frozenset[str]

    @property
    def id(self) -> str:
        return self.resource["id"]

    @property
    def type(self) -> str:
        return self.resource["type"]

    @property
    def shared(self) -> bool:
        return len(self.owners) > 1


class Inventory:
    def __init__(self, client: pvcloud.Client, records: Records):
        self.client = client
        self.records = records
        self._resources = client.list(tags=MANAGED)

    def owners(self, res: dict) -> frozenset[str]:
        """The previews a resource belongs to (empty if it cannot be attributed)."""
        tags = res.get("tags", {})
        if tags.get("preview"):
            return frozenset({tags["preview"]})
        return frozenset()

    def all(self) -> list[Owned]:
        return [Owned(r, self.owners(r)) for r in self._resources]

    def resources_for(self, preview: str) -> list[Owned]:
        out = [o for o in self.all() if preview in o.owners]
        return sorted(out, key=lambda o: (TYPE_ORDER.index(o.type), o.id))

    def unattributed(self) -> list[Owned]:
        return [o for o in self.all() if not o.owners]

    def by_preview(self) -> dict[str, list[Owned]]:
        out: dict[str, list[Owned]] = defaultdict(list)
        for o in self.all():
            for p in o.owners:
                out[p].append(o)
        return dict(out)
