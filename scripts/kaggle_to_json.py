"""Convert a Kaggle launch CSV into data/kaggle/launches.json (the format the frontend's fallback layer reads).

    python scripts/kaggle_to_json.py path/to/Space_Missions.csv

Works with the common "All Space Missions from 1957" layout (Company Name, Location, Datum, Detail, Status Mission)
and tries a few alternative column names. A launch counts as a failure for any status other than "Success"
(partial and prelaunch failures included, same rule as the model)."""
import csv, json, re, sys, pathlib
import logging
from datetime import datetime

logger = logging.getLogger("kaggle_to_json")

src = pathlib.Path(sys.argv[1])
out = pathlib.Path(__file__).resolve().parent.parent / 'frontend' / 'data' / 'kaggle' / 'launches.json'
out.parent.mkdir(parents=True, exist_ok=True)

def pick(row, *names):
    low = {k.strip().lower(): v for k, v in row.items()}
    for n in names:
        if n in low and low[n] not in (None, ''):
            return low[n].strip()
    return ''

def parse_date(s):
    s = re.sub(r'\s+UTC$', '', s.strip())
    for f in ('%a %b %d, %Y %H:%M', '%a %b %d, %Y', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y'):
        try:
            return datetime.strptime(s, f).strftime('%Y-%m-%d')
        except ValueError:
            pass
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', s)
    return m.group(0) if m else ''

rows = []
with open(src, newline='', encoding='utf-8-sig') as fh:
    for r in csv.DictReader(fh):
        date = parse_date(pick(r, 'datum', 'date', 'launch date'))
        org = pick(r, 'company name', 'company', 'organisation', 'organization', 'agency')
        loc = pick(r, 'location', 'launch site', 'site')
        detail = pick(r, 'detail', 'rocket', 'vehicle')
        rocket = detail.split('|')[0].strip() if detail else ''
        status = pick(r, 'status mission', 'mission status', 'status', 'outcome')
        if not (date and org and rocket):
            continue
        parts = [p.strip() for p in loc.split(',')]
        country = parts[-1] if len(parts) > 1 else pick(r, 'country') or 'Unknown'
        site = ', '.join(parts[:-1]) if len(parts) > 1 else loc
        rows.append([date, org, rocket, site or 'Unknown', country, 0 if status.lower() == 'success' else 1])

rows.sort(key=lambda x: x[0])
json.dump({'note': f'Converted from {src.name}', 'cols': ['date', 'org', 'rocket', 'site', 'country', 'failed'], 'rows': rows}, open(out, 'w'), separators=(',', ':'))
logger.info("%d launches -> %s", len(rows), out)