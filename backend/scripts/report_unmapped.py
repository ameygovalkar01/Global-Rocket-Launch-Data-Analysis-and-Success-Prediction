"""Report Launch Library 2 (LL2) names that the alias layer cannot map.

Reads ``data/snapshots/launches_recent.json`` and
``data/snapshots/launches_upcoming.json``, applies the maps in
``backend.data.aliases``, and prints every LL2 provider / rocket / pad / status
that resolves to ``None``, grouped by field, with counts.

Runnable as::

    python -m backend.scripts.report_unmapped
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from backend.config import DATA_SNAPSHOTS_DIR
from backend.data.aliases import (
    map_pad,
    map_provider,
    map_rocket,
    map_status,
    normalize_name,
)

RECENT = DATA_SNAPSHOTS_DIR / "launches_recent.json"
UPCOMING = DATA_SNAPSHOTS_DIR / "launches_upcoming.json"


def _load(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("data", [])


def _collect(snapshots: list[list[dict]]) -> dict[str, Counter]:
    unmapped: dict[str, Counter] = {
        "provider": Counter(),
        "rocket": Counter(),
        "pad": Counter(),
        "status": Counter(),
    }
    for data in snapshots:
        for item in data:
            if map_provider(item.get("provider")) is None:
                unmapped["provider"][item.get("provider", "")] += 1
            if map_rocket(item.get("rocket")) is None:
                unmapped["rocket"][item.get("rocket", "")] += 1
            if map_pad(item.get("pad")) is None:
                unmapped["pad"][item.get("pad", "")] += 1
            if map_status(item.get("status")) is None:
                unmapped["status"][item.get("status", "")] += 1
    return unmapped


def main() -> None:
    recent = _load(RECENT)
    upcoming = _load(UPCOMING)
    unmapped = _collect([recent, upcoming])

    total_launches = len(recent) + len(upcoming)
    print(f"Unmapped LL2 names across {total_launches} snapshot launches")
    print(f"  recent={len(recent)} upcoming={len(upcoming)}\n")

    grand_total = 0
    for field in ("provider", "rocket", "pad", "status"):
        counter = unmapped[field]
        print(f"=== {field.upper()} ({sum(counter.values())} unmapped) ===")
        if not counter:
            print("  (none)\n")
            continue
        for name, count in counter.most_common():
            print(f"  {count:3d}x  {name!r}")
            grand_total += count
        print()

    print(f"Grand total unmapped field-values: {grand_total}")


if __name__ == "__main__":
    main()
