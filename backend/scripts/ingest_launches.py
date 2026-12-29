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
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

from backend.config import DATA_DIR, DATA_SNAPSHOTS_DIR
from backend.data.llm_resolver import propose_alias
from backend.data.aliases import (
    map_provider,
    map_rocket,
    map_pad,
    map_status,
    normalize_name,
)
from backend.data.lookups import ORG_LOOKUPS, resolve_org

CLEAN_CSV = DATA_DIR / "launches_clean.csv"
NON_ORBITAL_CSV = DATA_DIR / "launches_non_orbital.csv"
REJECTS_CSV = DATA_DIR / "ingest_rejects.csv"
BACKUPS_DIR = DATA_DIR / "backups"
RECENT = DATA_SNAPSHOTS_DIR / "launches_recent.json"
UPCOMING = DATA_SNAPSHOTS_DIR / "launches_upcoming.json"

REJECT_FIELDNAMES = [
    "original_name",
    "provider",
    "rocket",
    "pad",
    "status",
    "net",
    "country_code",
    "reject_reason",
]


def _reject_key(row: dict) -> tuple[str, str]:
    name = (row.get("original_name") or row.get("name") or "").strip()
    net = (row.get("net") or "").strip()
    return (name, net)


def _load_existing_rejects(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, "r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))



def _load_snapshots() -> list[dict]:
    """Load all launch records from snapshots plus unresolved rejects for retry."""
    data = []
    seen: set[tuple[str, str]] = set()
    for path in (RECENT, UPCOMING):
        with open(path, encoding="utf-8") as fh:
            for item in json.load(fh).get("data", []):
                data.append(item)
                seen.add(((item.get("name") or "").strip(), (item.get("net") or "").strip()))

    for r in _load_existing_rejects(REJECTS_CSV):
        key = _reject_key(r)
        if not key[0] or not key[1] or key in seen:
            continue
        if r.get("status") in {"", "bounced"}:
            continue
        data.append({
            "name": r["original_name"],
            "provider": r.get("provider", ""),
            "rocket": r.get("rocket", ""),
            "pad": r.get("pad", ""),
            "status": r.get("status", ""),
            "net": r.get("net", ""),
            "country_code": r.get("country_code", ""),
        })
        seen.add(key)

    return data


def _is_final_status(status: str | None) -> bool:
    """Return True if the status is a final outcome (Success/Failure/Partial Failure)."""
    if not status:
        return False
    return normalize_name(status) in {
        normalize_name("Success"),
        normalize_name("Launch Successful"),
        normalize_name("Deployed"),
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
            writer = csv.DictWriter(tmp_fh, fieldnames=fieldnames, extrasaction="ignore")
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


_MISSING_TOKENS = {"", "-", "?", "n/a", "nan", "none", "unknown", "tbd"}
_GCAT_TAG_RE = re.compile(r"^\d{4}-(?:\d{3}|[EUF]\d{2})$", re.IGNORECASE | re.ASCII)


def _norm(value) -> str:
    """Normalize text for dedup: NFKC Unicode, collapsed whitespace, casefold, drop placeholders."""
    if value is None:
        return ""
    if isinstance(value, float) and value != value:  # NaN
        return ""
    text = unicodedata.normalize("NFKC", str(value))
    text = re.sub(r"[\ufeff\u200b\u200c\u200d]", "", text)
    text = re.sub(r"[\u2010-\u2015]", "-", text)
    text = " ".join(text.split()).casefold()
    return "" if text in _MISSING_TOKENS else text


def _parse_iso_date(raw) -> date | None:
    """Parse date/datetime, YYYY-MM-DD (or ISO timestamp), YYYY-M-D, or GCAT 'YYYY Mon D'."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, float) and raw != raw:  # NaN
        return None
    s = " ".join(str(raw).split())
    if not s or s.casefold() in _MISSING_TOKENS:
        return None
    # Strict ISO date prefix (rejects '2024-01-01junk')
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:$|[T ])", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    # GCAT raw format e.g. '2024 Jan  1' or '1957 Oct  4 1928:34'
    s_clean = re.sub(r"^(\d{4} [A-Za-z]{3,9}\s+\d{1,2})\s+\d{4}(?::\d{2})?$", r"\1", s)
    for fmt in ("%Y %b %d", "%Y %B %d"):
        try:
            return datetime.strptime(s_clean, fmt).date()
        except ValueError:
            pass
    return None


def _is_gcat_tag(tag) -> bool:
    if not isinstance(tag, str):
        return False
    return _GCAT_TAG_RE.fullmatch(tag.strip()) is not None


def _is_duplicate_row(row: dict, existing: list[dict]) -> bool:
    """Return True if row matches an existing launch by tag (+-1d) or (rocket, site_code) within +-1d."""
    r_tag = _norm(row.get("launch_tag"))
    r_date = _parse_iso_date(row.get("date"))
    r_rocket = _norm(row.get("rocket"))
    r_site = _norm(row.get("site_code"))

    for ex in existing:
        ex_tag = _norm(ex.get("launch_tag"))
        ex_date = _parse_iso_date(ex.get("date"))

        # Same normalized launch_tag (GCAT ID or LL2 name) within +-1 day (or exact if dates missing)
        if r_tag and ex_tag and r_tag == ex_tag:
            if (r_date and ex_date and abs((r_date - ex_date).days) <= 1) or (not r_date and not ex_date):
                return True

        # Two DIFFERENT GCAT catalog IDs must never be fuzzy-merged
        if r_tag and ex_tag and _is_gcat_tag(r_tag) and _is_gcat_tag(ex_tag) and r_tag != ex_tag:
            continue

        # Cross-source fuzzy match: same normalized (rocket, site_code) within +-1 day
        if r_date and ex_date and abs((r_date - ex_date).days) <= 1:
            ex_rocket = _norm(ex.get("rocket"))
            ex_site = _norm(ex.get("site_code"))
            if r_rocket and r_site and ex_rocket == r_rocket and ex_site == r_site:
                return True
    return False


def _dedup_launches(existing: list[dict], new_rows: list[dict]) -> list[dict]:
    """Deduplicate new rows against existing CSV rows and within the new batch."""
    seen = list(existing)
    result = []
    ordered = sorted(
        new_rows,
        key=lambda r: (
            0 if _is_gcat_tag(_norm(r.get("launch_tag"))) else 1,
            _parse_iso_date(r.get("date")) or date.max,
        ),
    )
    for row in ordered:
        if not _is_duplicate_row(row, seen):
            result.append(row)
            seen.append(row)
        else:
            print(
                f"  DEDUP SKIP: {row.get('launch_tag', '')!r} | {row.get('date', '')} | "
                f"{row.get('rocket', '')} | {row.get('site_code', '')}"
            )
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

            net_raw = item.get("net")
            if not str(status_raw or "").strip():
                rejected.append({
                    "original_name": item.get("name", ""),
                    "provider": provider_raw or "",
                    "rocket": rocket_raw or "",
                    "pad": pad_raw or "",
                    "status": "",
                    "net": net_raw or "",
                    "country_code": item.get("country_code") or "",
                    "reject_reason": "missing status",
                })
                continue

            if _parse_iso_date(net_raw) is None:
                rejected.append({
                    "original_name": item.get("name", ""),
                    "provider": provider_raw or "",
                    "rocket": rocket_raw or "",
                    "pad": pad_raw or "",
                    "status": status_raw or "",
                    "net": net_raw or "",
                    "country_code": item.get("country_code") or "",
                    "reject_reason": f"invalid net={net_raw!r}",
                })
                continue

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

            # Rescue 3: LLM-assisted alias resolution (proposes, code decides)
            if p is None or r is None or pa is None:
                from backend.data.aliases import PAD_ALIASES, PROVIDER_ALIASES, ROCKET_ALIASES
                ctx = {"provider": provider_raw, "rocket": rocket_raw, "pad": pad_raw, "country_code": item.get("country_code")}
                if r is None and rocket_raw:
                    cand, msg = propose_alias("rocket", rocket_raw, sorted(set(ROCKET_ALIASES.values())), ctx)
                    if cand:
                        r = cand
                        print(f"  [LLM] rocket {rocket_raw!r} -> {cand!r} ({msg})")
                    elif msg:
                        reject_reasons.append(f"rocket_llm={msg}")
                if p is None and provider_raw:
                    cand, msg = propose_alias("provider", provider_raw, sorted(set(PROVIDER_ALIASES.values())), ctx)
                    if cand:
                        p = cand
                        print(f"  [LLM] provider {provider_raw!r} -> {cand!r} ({msg})")
                    elif msg:
                        reject_reasons.append(f"provider_llm={msg}")
                if pa is None and pad_raw:
                    pad_map = {code: val for code, *val in ((v[0], v[1], v[2]) for v in PAD_ALIASES.values())}
                    cand, msg = propose_alias("pad", pad_raw, sorted(pad_map.keys()), ctx)
                    if cand:
                        pa = (cand, pad_map[cand][0], pad_map[cand][1])
                        print(f"  [LLM] pad {pad_raw!r} -> {cand!r} ({msg})")
                    elif msg:
                        reject_reasons.append(f"pad_llm={msg}")

            # Now handle remaining None providers
            if p is None:
                reject_reasons.append(f"provider={provider_raw!r}")
            if r is None:
                reject_reasons.append(f"rocket={rocket_raw!r}")
            if pa is None:
                reject_reasons.append(f"pad={pad_raw!r}")

            # Only create reject entry if any required field is still unmapped
            # after the Rocket Lab / CASC rescue checks above.
            has_rejection_reasons = p is None or r is None or pa is None

            if has_rejection_reasons:
                rejected.append({
                    "original_name": item.get("name", ""),
                    "provider": provider_raw or "",
                    "rocket": rocket_raw or "",
                    "pad": pad_raw or "",
                    "status": status_raw or "",
                    "net": net_raw or "",
                    "country_code": item.get("country_code") or "",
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
            net_raw = item.get("net")
            if _parse_iso_date(net_raw) is None:
                rejected.append({
                    "original_name": item.get("name", ""),
                    "provider": item.get("provider") or "",
                    "rocket": item.get("rocket") or "",
                    "pad": item.get("pad") or "",
                    "status": item.get("status") or "",
                    "net": net_raw or "",
                    "country_code": item.get("country_code") or "",
                    "reject_reason": f"invalid net={net_raw!r}",
                })
            else:
                # Add launch_tag and date from the item
                mapped.append({**mapped_launch, "launch_tag": item.get("name", ""), "date": net_raw})

    # Keys as saved in the rejects file (full net), taken before dedup so that
    # launches already in the clean CSV are cleared too.
    mapped_keys = {_reject_key({"original_name": m["launch_tag"], "net": m["date"]}) for m in mapped}

    existing_rows = _read_existing_launches_csv_path(CLEAN_CSV)
    mapped_deduped = _dedup_launches(existing_rows, mapped)

    if args.dry_run:
        dups = len(mapped) - len(mapped_deduped)
        print(f"Dry-run summary:")
        print(f"  Would map: {len(mapped_deduped)} launches to launches_clean.csv ({dups} duplicates skipped)")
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

    # --apply mode: already deduped above
    mapped = mapped_deduped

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

    # Alias bouncer: reject rows whose parent_org is not in the canonical archive
    canonical_orgs = {r.get("parent_org", "").strip() for r in existing_rows if r.get("parent_org", "").strip()}
    orbital_rows = []
    non_orbital_rows = []
    bounced = 0
    for r in full_rows:
        p_org = r.get("parent_org", "").strip()
        if canonical_orgs and p_org not in canonical_orgs:
            rejected.append({
                "original_name": r.get("launch_tag", ""),
                "provider": r.get("organisation", ""),
                "rocket": r.get("rocket", ""),
                "pad": r.get("site_code", ""),
                "status": "bounced",
                "net": r.get("date") or "",
                "country_code": "",
                "reject_reason": f"unknown parent_org={p_org!r} (add alias to lookups.py)",
            })
            bounced += 1
            continue
        if "haste" in (r.get("rocket", "").lower()):
            non_orbital_rows.append(r)
        else:
            orbital_rows.append(r)

    # Write orbital rows atomically (also creates backup)
    _write_clean_csv_atomic(orbital_rows, fieldnames)

    # Route suborbital (e.g. HASTE) rows to data/launches_non_orbital.csv
    if non_orbital_rows:
        non_orb_exists = NON_ORBITAL_CSV.exists()
        with open(NON_ORBITAL_CSV, "a", newline="", encoding="utf-8") as nfh:
            nw = csv.DictWriter(nfh, fieldnames=fieldnames, extrasaction="ignore")
            if not non_orb_exists:
                nw.writeheader()
            for r in non_orbital_rows:
                nw.writerow(r)

    # Merge & write persistent rejects CSV
    REJECTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    bounced_names = {r["original_name"].strip() for r in rejected if r["status"] == "bounced"}
    resolved_keys = {k for k in mapped_keys if k[0] not in bounced_names}
    merged: dict[tuple[str, str], dict] = {}
    for old_r in _load_existing_rejects(REJECTS_CSV):
        k = _reject_key(old_r)
        if k not in resolved_keys:
            merged[k] = old_r
    for new_r in rejected:
        merged[_reject_key(new_r)] = new_r
    final_rejects = list(merged.values())
    with open(REJECTS_CSV, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=REJECT_FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        for r in final_rejects:
            writer.writerow(r)

    print(f"Ingested {len(orbital_rows)} mapped launches into data/launches_clean.csv")
    print(f"Rejected {len(rejected)} final-status launches into data/ingest_rejects.csv")
    print(f"Skipped {len(skipped)} non-final-status launches (no CSV entry)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
 