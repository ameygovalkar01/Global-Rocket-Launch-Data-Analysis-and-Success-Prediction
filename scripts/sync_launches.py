import csv, json, urllib.request
from pathlib import Path

CSV_PATH = Path("data/launches_clean.csv")
PENDING_CSV = Path("data/pending_review.csv")
LL2_URL = "https://ll.thespacedevs.com/2.2.0/launch/previous/?lsp__name=SpaceX&limit=10"

PAD_MAP = {
    "Cape Canaveral Air Station": "CCSFS SLC-40",
    "CCSFS SLC-40": "CCSFS SLC-40",
    "Space Launch Complex 40": "CCSFS SLC-40",
    "SLC-40": "CCSFS SLC-40",
    "South Base": "Vandenberg SLC-4E",
    "Vandenberg SLC-4E": "Vandenberg SLC-4E",
    "Space Launch Complex 4E": "Vandenberg SLC-4E",
    "SLC-4E": "Vandenberg SLC-4E",
    "NASA John F. Kennedy Space Center": "KSC LC-39A",
    "Launch Complex 39A": "KSC LC-39A",
    "KSC LC-39A": "KSC LC-39A",
    "LC-39A": "KSC LC-39A",
    "Starbase": "Starbase",
    "Orbital Launch Mount A": "Starbase",
    "Orbital Launch Pad 2": "Starbase",
    "Suborbital Pad A": "Starbase",
    "Suborbital Pad B": "Starbase",
}

def resolve_pad(raw_pad: str) -> str | None:
    raw = (raw_pad or "").strip()
    if raw in PAD_MAP:
        return PAD_MAP[raw]
    for alias, clean in PAD_MAP.items():
        if alias.lower() in raw.lower():
            return clean
    return None

def main() -> None:
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        existing_rows = list(reader)

    existing_keys = set()
    for r in existing_rows:
        d = (r.get("date") or "").strip()
        m = (r.get("mission") or "").strip().lower()
        t = (r.get("launch_tag") or "").strip().lower()
        if m:
            existing_keys.add((d, m))
            if "|" in m:
                existing_keys.add((d, m.split("|", 1)[1].strip()))
        if t:
            existing_keys.add((d, t))

    req = urllib.request.Request(LL2_URL, headers={"User-Agent": "launch-analytics-sync/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        items = json.loads(resp.read().decode("utf-8")).get("results", [])

    to_append, quarantined, skipped = [], [], 0
    for item in items:
        name = (item.get("name") or "").strip()
        if "|" in name:
            rocket, tag = [p.strip() for p in name.split("|", 1)]
        else:
            rocket = ((item.get("rocket") or {}).get("configuration", {}).get("name", "Falcon 9"))
            tag = name
        date_str = (item.get("net") or "")[:10]
        if not date_str:
            continue
        if (date_str, tag.lower()) in existing_keys or (date_str, name.lower()) in existing_keys:
            skipped += 1
            continue
        pad_info = item.get("pad") or {}
        raw_pad = f"{pad_info.get('name', '')}, {pad_info.get('location', {}).get('name', '')}".strip(", ")
        clean_pad = resolve_pad(raw_pad)
        if not clean_pad:
            quarantined.append({"date": date_str, "mission": name, "raw_pad": raw_pad, "reason": "UNKNOWN PAD"})
            continue
        failed = "1" if "fail" in ((item.get("status") or {}).get("abbrev") or "").lower() else "0"
        row = {col: "" for col in fieldnames}
        clean_rocket = "Falcon 9" if "falcon 9" in rocket.lower() else ("Falcon Heavy" if "falcon heavy" in rocket.lower() else ("Starship" if "starship" in rocket.lower() else rocket))
        for k, v in [("launch_tag", name), ("date", date_str), ("year", date_str[:4]), ("organisation", "SPX"), ("parent_org", "SpaceX (USA)"), ("rocket", clean_rocket), ("mission", tag), ("site_name", clean_pad), ("country", "US"), ("failed", failed)]:
            if k in row:
                row[k] = v
        to_append.append(row)
        existing_keys.add((date_str, tag.lower()))

    if to_append:
        all_rows = existing_rows + to_append
        all_rows.sort(key=lambda r: (r.get("date") or ""))
        with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            w.writeheader()
            w.writerows(all_rows)
    if quarantined:
        with PENDING_CSV.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["date", "mission", "raw_pad", "reason"])
            w.writeheader()
            w.writerows(quarantined)
    print(f"Sync complete: skipped={skipped}, appended={len(to_append)}, quarantined={len(quarantined)}")

if __name__ == "__main__":
    main()
