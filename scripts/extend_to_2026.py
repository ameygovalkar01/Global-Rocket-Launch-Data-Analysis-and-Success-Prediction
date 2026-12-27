"""Extend the Kaggle history (ends 2022) up to today using Launch Library 2 /launch/previous/.

    python scripts/extend_to_2026.py                       # reads data/kaggle/launches.json, writes it back extended
    python scripts/extend_to_2026.py --from 2023-01-01     # change where the gap starts

Run it ONCE (or on a schedule), not on every page view: Launch Library 2 allows only 15 requests/hour,
so the script fetches 100 launches per request and waits when it gets HTTP 429. The output keeps the
same row format as kaggle_to_json.py: [date, org, rocket, site, country, failed].
NOT TESTED against the live API from my sandbox (no outbound access) - run it and check the printed sample row.
Output names are mapped to the Kaggle spellings; anything unmapped keeps the raw LL2 name, so check
data/kaggle/launches.json for duplicates such as two spellings of one agency."""
import argparse, json, pathlib, time, urllib.request, urllib.error
from datetime import date
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ap = argparse.ArgumentParser()
ap.add_argument('--from', dest='start', default='2023-01-01')
ap.add_argument('--file', default=str(pathlib.Path(__file__).resolve().parent.parent / 'frontend' / 'data' / 'kaggle' / 'launches.json'))
a = ap.parse_args()
path = pathlib.Path(a.file)

ORG = {'SpaceX': 'SpaceX', 'China Aerospace Science and Technology Corporation': 'CASC', 'Russian Federal Space Agency (ROSCOSMOS)': 'Roscosmos',
       'United Launch Alliance': 'ULA', 'Arianespace': 'Arianespace', 'Indian Space Research Organization': 'ISRO', 'Rocket Lab Ltd': 'Rocket Lab',
       'Japan Aerospace Exploration Agency': 'JAXA', 'Northrop Grumman': 'Northrop Grumman', 'National Aeronautics and Space Administration': 'NASA',
       'Mitsubishi Heavy Industries': 'MHI', 'Blue Origin': 'Blue Origin', 'Firefly Aerospace': 'Firefly'}
CTRY = {'USA': 'USA', 'RUS': 'Russia', 'CHN': 'China', 'FRA': 'France', 'GUF': 'France', 'IND': 'India', 'JPN': 'Japan', 'NZL': 'New Zealand',
        'KAZ': 'Kazakhstan', 'ISR': 'Israel', 'IRN': 'Iran', 'PRK': 'North Korea', 'KOR': 'South Korea', 'AUS': 'Australia'}

def get(url):
    while True:
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'rocket-launch-analytics-student-project'})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                logger.warning("rate limit hit, waiting 5 min ...")
                time.sleep(300)
                continue
            raise

old = json.load(open(path)) if path.exists() else {'cols': ['date', 'org', 'rocket', 'site', 'country', 'failed'], 'rows': []}
rows = [r for r in old['rows'] if r[0] < a.start]
url = f'https://ll.thespacedevs.com/2.3.0/launches/previous/?net__gte={a.start}&net__lte={date.today()}&limit=100&ordering=net&mode=normal'
n = 0
while url:
    page = get(url)
    for l in page['results']:
        st = (l.get('status') or {}).get('name', '')
        if st not in ('Launch Successful', 'Launch Failure', 'Launch was a Partial Failure'):
            continue            # skip TBD / in-flight / unknown outcomes
        prov = (l.get('launch_service_provider') or {}).get('name', '')
        pad = l.get('pad') or {}
        cc = (pad.get('location') or {}).get('country_code', '')
        rocket = ((l.get('rocket') or {}).get('configuration') or {}).get('name', '')
        if not (prov and rocket and l.get('net')):
            continue
        rows.append([l['net'][:10], ORG.get(prov, prov), rocket, pad.get('name') or 'Unknown', CTRY.get(cc, cc or 'Unknown'), 0 if st == 'Launch Successful' else 1])
        n += 1
    logger.info("%d launches so far", n)
    url = page.get('next')
    if url: time.sleep(5)       # be gentle; the 15/hour limit is enforced with the 429 wait above

rows.sort(key=lambda r: r[0])
old.update(rows=rows, note=(old.get('note', '') + f' | extended from Launch Library 2 since {a.start}').strip(' |'))
path.parent.mkdir(parents=True, exist_ok=True)
json.dump(old, open(path, 'w'), separators=(',', ':'))
logger.info("%d rows total, latest %s; sample new row: %s", len(rows), rows[-1][0], rows[-1])
