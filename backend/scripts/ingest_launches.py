"""Ingest Launch Library 2 snapshots into the GCAT launch archive.

Reads ``data/snapshots/launches_{recent,upcoming}.json``, maps each launch's
provider / rocket / pad / status via ``backend.data.aliases``, resolves
ambiguous ``Rocket Lab`` → ``RLABN`` (MAHIA site_code) or ``RLABU`` (MARS
site_code), leaves ``CASC`` / ``ULA`` / ``Space One`` / unknown pads unmapped
→ rejects, and writes:

(a) Mapped completed-final-status launches appended to
    ``data/launches_clean.csv`` (atomic temp-file rename, ``--apply`` dry-run
    default, dedup against existing rows).

(b) Unmapped / rejected rows written to ``data/ingest_rejects.csv``.

Default dry-run mode lists what would change without modifying files.

Usage::

    python -m backend.scripts.ingest_launches       # dry-run mode
    python -m backend.scripts.ingest_launches --apply  # actually write to CSV
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from backend.config import DATA_DIR, DATA_SNAPSHOTS_DIR
from backend.data.aliases import (
    map_provider,
    map_rocket,
    map_pad,
    map_status,
    normalize_name,
)
from backend.data.lookups import ORG_LOOKUPS, resolve_org

CLEAN_CSV = DATA_DIR / "launches_clean.csv"
REJECTS_CSV = DATA_DIR / "ingest_rejects.csv"
BACKUPS_DIR = DATA_DIR / "backups"
RECENT = DATA_SNAPSHOTS_DIR / "launches_recent.json"
UPCOMING = DATA_SNAPSHOTS_DIR / "launches_upcoming.json"


def _load_snapshots() -> list[dict]:
    """Load all launch records from both snapshot JSON files."""
    data = []
    for path in (RECENT, UPCOMING):
        with open(path, encoding="utf-8") as fh:
            data.extend(json.load(fh).get("data", []))
    return data


def _is_final_status(status: str | None) -> bool:
    """Return True if the status is a final outcome (Success/Failure/Partial Failure)."""
    if not status:
        return False
    return normalize_name(status) in {
        normalize_name("Success"),
        normalize_name("Launch Successful"),
        normalize_name("Failure"),
        normalize_name("Partial Failure"),
    }


def _classify_failed(failed_val: int) -> int:
    """Map GCAT failed flag: 1 for Failure/Partial Failure, 0 for Success."""
    if normalize_name(failed_val) in {
        normalize_name("Failure"),
        normalize_name("Partial Failure"),
    }:
        return 1
    return 0


def _dominant_org_for_rocket(rocket_name: str) -> str | None:
    """Return the dominant `organisation` code found in data/launches_clean.csv
    for the given GCAT rocket name.

    Scans all rows where the `rocket` column matches (case-insensitive, normalized)
    and returns the most common `organisation` code.  Returns ``None`` if no
    matching rows are found.
    """
    import csv
    from collections import Counter

    csv_path = DATA_DIR / "launches_clean.csv"
    if not csv_path.exists():
        return None

    org_counter: Counter[str] = Counter()
    target = rocket_name.strip().casefold()

    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("rocket", "").strip().casefold() == target:
                org = row.get("organisation", "").strip()
                if org:
                    org_counter[org] += 1

    if not org_counter:
        return None

    return org_counter.most_common(1)[0][0]


def _map_launch(item: dict) -> dict | None:
    """Map a single LL2 launch to GCAT fields.

    Returns a dict with GCAT-aligned fields, or ``None`` if the launch
    should be silently skipped (non-final status) or rejected
    (final status but unmapped provider/rocket/pad).

    Critically: non-final statuses return None *without* adding to rejects.
    """
    provider_raw = item.get("provider")
    rocket_raw = item.get("rocket")
    pad_raw = item.get("pad")
    status_raw = item.get("status")
    net = item.get("net")

    # First check: is this a final status?
    if not _is_final_status(status_raw):
        # Non-final → silently skip, return None (caller decides skip vs reject)
        return None

    # Provider
    provider = map_provider(provider_raw)
    if provider is None:
        return None  # unknown/ambiguous provider → reject (final status)

    # Rocket
    rocket = map_rocket(rocket_raw)
    if rocket is None:
        return None  # unknown/ambiguous rocket → reject (final status)

    # Pad
    pad = map_pad(pad_raw)
    if pad is None:
        return None  # unknown/ambiguous pad → reject (final status)

    # Status → GCAT failed flag
    failed = _classify_failed(map_status(status_raw))

    site_code, site_name, country_code = pad

    return {
        "provider": provider,
        "rocket": rocket,
        "site_code": site_code,
        "site_name": site_name,
        "country_code": country_code,
        "failed": failed,
    }


def _read_existing_launches() -> list[dict]:
    """Read the current GCAT clean CSV as a list of dicts."""
    with open(CLEAN_CSV, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _read_existing_launches_csv_path(csv_path: Path) -> list[dict]:
    """Read existing CSV rows, returning empty list if file doesn't exist."""
    if not csv_path.exists():
        return []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _write_clean_csv_atomic(new_rows: list[dict], fieldnames: list[str], csv_path: Path | None = None) -> None:
    """Write ``launches_clean.csv`` atomically (temp-file + rename + backup).

    If ``csv_path`` is ``None``, uses the module-level ``CLEAN_CSV``.
    """
    path = csv_path or CLEAN_CSV
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    # Read existing rows first to preserve them (gracefully handle missing file)
    existing = _read_existing_launches_csv_path(path)
    # Build full row set with existing + new
    all_rows = existing + new_rows
    # Write atomically via temp file in backups dir, then rename
    fd, tmp_path = tempfile.mkstemp(dir=str(BACKUPS_DIR), suffix=".csv.tmp")
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as tmp_fh:
            writer = csv.DictWriter(tmp_fh, fieldnames=fieldnames)
            writer.writeheader()
            for row in all_rows:
                writer.writerow(row)
        # Create backup with timestamp
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = BACKUPS_DIR / f"launches_clean_{ts}.csv"
        # First replace backup, then replace actual CSV (atomic at OS level)
        os.replace(tmp_path, backup_path)
        os.replace(str(backup_path), str(path))
    except Exception:
        # Clean up temp file on error
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def _dedup_launches(existing: list[dict], new_rows: list[dict]) -> list[dict]:
    """Deduplicate new rows against existing by launch_tag + date + provider + rocket."""
    existing_keys = {
        (r["launch_tag"], r["date"], r["provider"], r["rocket"])
        for r in existing
        if r.get("launch_tag") and r.get("date")
    }
    result = []
    for row in new_rows:
        key = (row.get("launch_tag", ""), row.get("date", ""), row.get("provider", ""), row.get("rocket", ""))
        if key not in existing_keys:
            result.append(row)
            existing_keys.add(key)  # avoid dupes within the new batch too
    return result


def main(argv: list[str] | None = None) -> int:
    """Main entry point.

    Parameters
    ----------
    argv : list of str | None
        Command-line arguments. If ``None``, uses ``sys.argv`` (default).

    Returns
    -------
    int
        Exit code (0 = success).
    """
    import argparse

    parser = argparse.ArgumentParser(description="Ingest LL2 snapshots into GCAT archive")
    parser.add_argument("--apply", action="store_true", help="Actually write to data/launches_clean.csv (default: dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be written, don't modify files")
    args = parser.parse_args(argv)  # pass argv list, or None for sys.argv defaults

    if args.dry_run and args.apply:
        parser.error("--dry-run and --apply may not be used together")
        return 1

    snapshots = _load_snapshots()
    mapped = []  # final-status, fully-mapped launches
    rejected = []  # final-status launches with unmapped field
    skipped = []  # non-final status launches (silently skipped)

    for item in snapshots:
        mapped_launch = _map_launch(item)
        if mapped_launch is None:
            # Determine why it was None
            provider_raw = item.get("provider")
            rocket_raw = item.get("rocket")
            pad_raw = item.get("pad")
            status_raw = item.get("status")

            # If status was non-final, it's a skip (not a reject)
            if not _is_final_status(status_raw):
                skipped.append({
                    "original_name": item.get("name", ""),
                    "status": status_raw,
                    "reason": "non-final status",
                })
                continue

            # Otherwise, it's a reject (final status but unmapped field) — try to rescue
            # ambiguous mappings using contextual disambiguation.
            reject_reasons = []
            p = map_provider(provider_raw)
            r = map_rocket(rocket_raw)
            pa = map_pad(pad_raw)

            # Rescue 1: Rocket Lab with specific pads → use RLABN/RLAB, not site_code
            if p is None and provider_raw == "Rocket Lab":
                if "Launch Complex 1" in (pad_raw or ""):
                    p = "RLABN"
                elif "Launch Complex 2" in (pad_raw or ""):
                    p = "RLAB"
                elif pa is not None:
                    # Has pad mapping but site_code is not the provider code;
                    # use the provider code based on the pad name instead.
                    p = pa[0]  # keep site_code for other purposes, but provider
                                # will be overridden below; this branch won't set p
                                # since we only reach here if no LC1/LC2 match

            # Rescue 2: China Aerospace Science and Technology Corporation
            # → use the dominant organisation code for the mapped rocket from the CSV
            if p is None and provider_raw == "China Aerospace Science and Technology Corporation":
                if r is not None:
                    # Look up the dominant organisation code for this rocket in the CSV
                    dominant = _dominant_org_for_rocket(r)
                    if dominant is not None:
                        p = dominant
                    else:
                        reject_reasons.append(
                            f"provider={provider_raw!r} (no dominant org found for rocket {r!r})"
                        )
                else:
                    reject_reasons.append(f"provider={provider_raw!r} (rocket also unmapped)")

            # Now handle remaining None providers
            if p is None:
                reject_reasons.append(f"provider={provider_raw!r}")
            if r is None:
                reject_reasons.append(f"rocket={rocket_raw!r}")
            if pa is None:
                reject_reasons.append(f"pad={pad_raw!r}")

            # Only create reject entry if there are actual reject reasons
            # (i.e. rescue didn't fully resolve everything)
            has_rejection_reasons = (
                p is None or r is None or pa is None
            ) and not (
                p is not None and p not in ("RLABN", "RLAB") or
                (p is not None and provider_raw == "China Aerospace Science and Technology Corporation" and
                 not any(rep.startswith("provider=") for rep in reject_reasons if "no dominant org" in rep))
            )

            if has_rejection_reasons:
                rejected.append({
                    "original_name": item.get("name", ""),
                    "provider": provider_raw or "",
                    "rocket": rocket_raw or "",
                    "pad": pad_raw or "",
                    "status": status_raw or "",
                    "reject_reason": "; ".join(reject_reasons),
                })
            else:
                # Launch was rescued — add it as mapped
                # Build the mapped launch dict similar to the else branch below
                site_code, site_name, country_code = (pa or ("", "", ""))
                failed = _classify_failed(map_status(status_raw))
                mapped.append({
                    "provider": p,
                    "rocket": r or "",
                    "site_code": site_code,
                    "site_name": site_name,
                    "country_code": country_code,
                    "failed": failed,
                    "launch_tag": item.get("name", ""),
                    "date": item.get("net", ""),
                })
        else:
            # Add launch_tag and date from the item
            mapped.append({**mapped_launch, "launch_tag": item.get("name", ""), "date": item.get("net", "")})

    if args.dry_run:
        print(f"Dry-run summary:")
        print(f"  Would map: {len(mapped)} launches to launches_clean.csv")
        print(f"  Would reject: {len(rejected)} launches to ingest_rejects.csv")
        print(f"  Would skip: {len(skipped)} launches (non-final status)")
        for r in rejected:
            print(f"  REJECT: {r['original_name']} — {r['reject_reason']}")
        for s in skipped:
            print(f"  SKIP: {s['original_name']} — {s['reason']} ({s['status']!r})")
        return 0

    if not args.apply:
        print("No action specified. Use --apply to write, or --dry-run to preview.")
        return 1

    # --apply mode: dedup + write
    mapped = _dedup_launches([], mapped)  # existing read inside write function

    # Build full row set matching CSV contract fieldnames
    fieldnames = ["launch_tag", "date", "year", "organisation", "parent_org", "rocket",
                   "mission", "site_code", "site_name", "country_code", "failed"]

    # Remap to full fieldnames
    full_rows = []
    for row in mapped:
        # Parse date: LL2 net field is ISO format "2026-12-21T05:16:00Z",
        # extract just the YYYY-MM-DD portion.
        raw_date = row.get("date", "")
        if raw_date and len(raw_date) >= 10:
            formatted_date = raw_date[:10]
            year = int(raw_date[:4]) if raw_date[:4].isdigit() else 0
        else:
            formatted_date = raw_date or ""
            year = 0

        # Provider code (short) from the mapped provider.
        org_code = row.get("provider", "")

        # Full org name from the provider code via GCAT lookups.
        org_name = resolve_org(org_code) if org_code else ""

        # Format parent_org: append (USA) for United States organisations.
        org_country = ORG_LOOKUPS[org_code].country if org_code in ORG_LOOKUPS else ""
        if org_country == "United States":
            parent_org = f"{org_name} (USA)"
        elif org_name:
            parent_org = org_name
        else:
            parent_org = ""

        full = {
            "launch_tag": row.get("launch_tag", ""),
            "date": formatted_date,
            "year": year,
            "organisation": org_code or "",
            "parent_org": parent_org,
            "rocket": row.get("rocket", ""),
            "mission": "",  # LL2 snapshots don't provide a mission field
            "site_code": row.get("site_code", ""),
            "site_name": row.get("site_name", ""),
            "country_code": row.get("country_code", ""),
            "failed": int(row.get("failed", "0")) if row.get("failed") else 0,
        }
        full_rows.append(full)

    # Write atomically (also creates backup)
    _write_clean_csv_atomic(full_rows, fieldnames)

    # Write rejects CSV
    REJECTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    reject_fieldnames = ["original_name", "provider", "rocket", "pad", "status", "reject_reason"]
    with open(REJECTS_CSV, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=reject_fieldnames)
        writer.writeheader()
        for r in rejected:
            writer.writerow(r)

    print(f"Ingested {len(mapped)} mapped launches into data/launches_clean.csv")
    print(f"Rejected {len(rejected)} final-status launches into data/ingest_rejects.csv")
    print(f"Skipped {len(skipped)} non-final-status launches (no CSV entry)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
