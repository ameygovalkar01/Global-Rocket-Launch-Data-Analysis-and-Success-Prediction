import csv
import json
import re
import unicodedata
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CSV_PATH = Path("data/launches_clean.csv")
PENDING_CSV = Path("data/pending_review.csv")
LL2_URL = "https://ll.thespacedevs.com/2.2.0/launch/previous/?limit=30"

# ---------------------------------------------------------------------------
# Unicode & text normalization helpers
# ---------------------------------------------------------------------------
_TRANSLIT_MAP = str.maketrans({
    **{c: "-" for c in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"},
    "ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D",
})
_WS_RE = re.compile(r"\s+")


def _clean_text(text: str | None) -> str:
    """Strip invisible/format chars, fold diacritics via NFKD, transliterate ø/æ/ł/đ, normalize dashes & spaces."""
    if text is None:
        return ""
    s = unicodedata.normalize("NFKD", str(text))
    s = "".join(ch for ch in s if unicodedata.category(ch) not in ("Mn", "Cf"))
    s = s.translate(_TRANSLIT_MAP)
    s = _WS_RE.sub(" ", s).strip()
    return s


def normalize_text(text: str | None) -> str:
    """Casefold, strip punctuation, collapse whitespace."""
    cleaned = _clean_text(text).casefold()
    cleaned = "".join(ch if ch.isalnum() else " " for ch in cleaned)
    return _WS_RE.sub(" ", cleaned).strip()


# ---------------------------------------------------------------------------
# Organization mapping: word-boundary patterns -> (organisation, parent_org)
# ---------------------------------------------------------------------------
ORG_MAP: list[tuple[str, str, str]] = [
    (r"\bspacex\b|\bspx\b|\bspace exploration technologies\b", "SPX", "SpaceX (USA)"),
    (r"\brocket lab\b|\brlabn?\b", "RLABN", "Rocket Lab (USA/NZ)"),
    (r"\bchina academy of launch vehicle technology\b|\bcalt\b", "CALT", "CASC (China)"),
    (r"\bshanghai academy of spaceflight technology\b|\bsast\b", "SAST", "CASC (China)"),
    (r"\bchina aerospace science and technology\b|\bcasc\b", "CALT", "CASC (China)"),
    (r"\bcas space\b|\bzhongke\b|\bzkyt\b", "ZKYT", "CAS Space (Zhongke)"),
    (r"\bexpace\b", "EXPACE", "ExPace (CASIC)"),
    (r"\bchina rocket\b|\bchinarocket\b|\bczhj\b", "CZHJ", "CZHJ"),
    (r"\blandspace\b|\blandsp\b", "LANDSP", "LANDSP"),
    (r"\bgalactic energy\b|\bxido\b", "XIDO", "XIDO"),
    (r"\borienspace\b|\bdfk\b", "DFK", "DFK"),
    (r"\bi-space\b|\binterstellar glory\b|\bxjry\b", "XJRY", "XJRY"),
    (r"\bspace pioneer\b|\bbeijing tianbing\b|\btianb\b", "TIANB", "TIANB"),
    (r"\barianespace\b|^ae$", "AE", "Arianespace / ESA (Europe)"),
    (r"\bavio\b", "AVIO", "Arianespace / ESA (Europe)"),
    (r"\bunited launch alliance\b|\bula\b|^ulal$", "ULAL", "ULA (USA)"),
    (r"\bblue origin\b|\bblor\b", "BLOR", "BLOR"),
    (r"\bfirefly\b|\bffly\b", "FFLY", "FFLY"),
    (r"\bnorthrop grumman\b|\bngis\b", "NGIS", "Northrop Grumman / Orbital Sciences (USA)"),
    (r"\bnational aeronautics and space administration\b|\bnasa\b|\bmsfc\b", "MSFC", "NASA (USA)"),
    (r"\bindian space research organi[sz]ation\b|\bisro\b", "ISRO", "ISRO (India)"),
    (r"\bnewspace india\b|\bnsil\b", "NSIL", "ISRO (India)"),
    (r"\bskyroot\b|\bskyrt\b", "SKYRT", "SKYRT"),
    (r"\bjapan aerospace exploration agency\b|\bjaxa\b", "JAXA", "JAXA (Japan, incl. NASDA, ISAS, MHI)"),
    (r"\bmitsubishi heavy industries\b|\bmhi\b", "MHI", "JAXA (Japan, incl. NASDA, ISAS, MHI)"),
    (r"\bspace one\b|\bspone\b", "SPONE", "SPONE"),
    (r"\bkorea aerospace research institute\b|\bkari\b", "KARI", "KARI"),
    (r"\binnospace\b|\binnosp\b", "INNOSP", "INNOSP"),
    (r"\broscosmos\b|\brussian federal space agency\b|\bfka\b", "FKA", "Roscosmos (Russia)"),
    (r"\bkhrunichev\b|\bkhru\b", "KHRU", "Khrunichev / ILS Proton (Russia)"),
    (r"\brussian (?:space|aerospace) forces\b|\bvks\b|\bvvko\b", "VVKO", "Soviet / Russian military space forces"),
    (r"\bministr(?:y|er) of defen[cs]e of the russian\b|\bgkls\b", "GKLS", "Soviet / Russian military space forces"),
    (r"\bisrael aerospace industries\b|\biai\b|^isa$", "ISA", "ISA"),
    (r"\bislamic revolutionary guard corps\b|\biranian revolutionary guard\b|\birgc\b", "IRGC", "IRGC"),
    (r"\bisar aerospace\b|\bisar\b", "ISAR", "ISAR"),
    (r"\bgilmour\b|\bgilm\b", "GILM", "GILM"),
]

# ---------------------------------------------------------------------------
# Pad mapping – word-boundary regex -> (site_name, site_code, country_code)
# ---------------------------------------------------------------------------
PAD_MAP: list[tuple[str, tuple[str, str, str]]] = [
    (r"\bcape canaveral\b|\bslc-40\b|\bspace launch complex 40\b", ("Cape Canaveral Air Station, Florida", "CC", "US")),
    (r"\bvandenberg\b|\bslc-4e\b|\bspace launch complex 4e\b", ("South Base, Vandenberg Space Force Base, California", "VSFBS", "US")),
    (r"\bkennedy space center\b|\blc-39a\b|\blaunch complex 39a\b", ("NASA John F. Kennedy Space Center, Florida", "KSC", "US")),
    (r"\bstarbase\b|\bboca chica\b|\borbital launch mount a\b|\borbital launch pad 2\b|\bsuborbital pad [ab]\b", ("Starbase, Boca Chica Beach, Texas", "STB", "US")),
    (r"\bwallops\b|\bmid-atlantic regional spaceport\b|\brocket lab launch complex 2\b", ("Mid-Atlantic Regional Spaceport, Wallops Island, Virginia", "MARS", "US")),
    (r"\bkodiak\b|\bpacific spaceport complex\b", ("Pacific Spaceport Complex, Kodiak, Alaska", "KOD", "US")),
    (r"\bmahia\b", ("Rocket Lab Launch Complex 1, Onenui Station, Mahia Peninsula", "MAHIA", "NZ")),
    (r"\bkourou\b|\bfrench guiana\b|\bguiana space centre\b|\bguiana space center\b", ("Centre Spatial Guyanais, Kourou, Guyane Francaise", "CSG", "GUF")),
    (r"\bhainan commercial\b", ("Hainan Shangye Hangtian Fashe Chang (Hainan Commercial Space Launch Site)", "HCSLS", "CN")),
    (r"\bwenchang\b", ("Wenchang Space Center, Hainan", "WEN", "CN")),
    (r"\bjiuquan\b", ("Jiuquan Space Center, Nei Monggol Zizhiqu, China", "JQ", "CN")),
    (r"\btaiyuan\b", ("Taiyuan weixing fashe zhongxin", "TYSC", "CN")),
    (r"\bxichang\b", ("Xichang Space Center (Songlin), Sichuan, China", "XSC", "CN")),
    (r"\beast china sea\b", ("East China Sea launch zone", "ECS", "CN")),
    (r"\byellow sea\b", ("Huang Hai CZ-11 launch zone", "HHAI", "CN")),
    (r"\bsouth china sea\b", ("Yangjiang launch area", "YJ", "CN")),
    (r"\bhaiyang\b", ("Huang Hai CZ-11 launch zone", "HHAI", "CN")),
    (r"\byangjiang\b", ("Yangjiang launch area", "YJ", "CN")),
    (r"\bplesetsk\b", ("1-y Gosudarstvenniy Ispitatelniy Kosmodrom MO RF", "GIK-1", "RU")),
    (r"\bbaikonur\b", ("GIK-5, Baykonur, Kazakstan", "GIK-5", "RU")),
    (r"\bvostochny\b", ("Vostochniy, Svobodniy, Amurskaya Oblast', Rossiya", "VOST", "RU")),
    (r"\bsriharikota\b|\bsatish dhawan\b", ("Satish Dhawan Space Ctr, Sriharikota, Andhra Pradesh, India", "SHAR", "IN")),
    (r"\btanegashima\b", ("Tanegashima Space Center, Tanegashima, Nippon", "TNSC", "J")),
    (r"\buchinoura\b", ("Uchinoura Space Center, Kagoshima, Nippon", "KSCU", "J")),
    (r"\bspaceport kii\b|\bkii\b", ("Spaceport Kii, Kanagawa", "KII", "J")),
    (r"\bnaro space center\b|\bnaro\b(?!-fominsk)", ("Naro Space Center (Naro Uju Senteo),Oenaro I,GoHeung, Jeollanam-do,Korea", "NARO", "KR")),
    (r"\bpalmachim\b", ("Israeli Air Force Test Range, Palmachim Beach, Israel", "PALB", "IL")),
    (r"\bsemnan\b", ("Semnan missile launch site, Iran", "SEM", "IR")),
    (r"\bshahroud\b", ("Shahroud Missile Test Site, Iran", "SHAH", "IR")),
    (r"\bandoya\b", ("Andoya Rocket Range, Andoy, Nordland, Norge", "AND", "N")),
    (r"\bbowen orbital\b|\bbowen\b(?!\s+island)", ("Bowen Orbital Spaceport, Queensland", "BOWEN", "AU")),
    (r"\balcantara\b", ("CLA, Alcantara Space Center", "ALCA", "BR")),
    (r"\bkwajalein\b", ("US Army Kwajalein Atoll (USAKA), Marshall Islands", "KMR", "TTPI")),
]


def resolve_org(raw_org: str | None) -> tuple[str, str] | None:
    """Map LL2 lsp.name to (organisation, parent_org), or None if unknown."""
    low = _clean_text(raw_org).lower()
    if not low:
        return None
    for pattern, code, parent in ORG_MAP:
        if re.search(pattern, low):
            return code, parent
    return None


def normalize_rocket(rocket: str | None) -> str | None:
    """Canonical GCAT rocket name across all tracked agencies."""
    s = _clean_text(rocket)
    if not s:
        return None
    low = s.casefold()

    # SpaceX
    if re.search(r"\bfalcon\s*9(?!\d)", low):
        return "Falcon 9"
    if re.search(r"\bfalcon\s+heavy\b", low):
        return "Falcon Heavy"
    if re.search(r"\bstarship\b", low):
        if re.search(r"\bv3\b", low):
            return "Starship V3"
        if re.search(r"\bv2\b", low):
            return "Starship V2"
        return "Starship"

    # Rocket Lab
    if re.search(r"\belectron\b", low) and "dynamics" not in low:
        return "Electron"
    if re.search(r"\bhaste\b", low):
        return "HASTE"

    # China: Long March / Chang Zheng / CZ-
    m_lm = re.match(r"^(?:long march|chang zheng|cz)[\s\-]+([0-9a-z]+)", low)
    if m_lm:
        return f"Chang Zheng {m_lm.group(1).upper()}"

    if re.search(r"\bkinetica[\s\-]+1\b", low):
        return "Lijian-1"
    if re.search(r"\bkinetica[\s\-]+2\b", low):
        return "Lijian-2"
    if re.search(r"\bkuaizhou[\s\-]+1a\b", low):
        return "Kuaizhou-1A"
    if re.search(r"\bkuaizhou[\s\-]+11\b", low):
        return "Kuaizhou-11"
    if re.search(r"\bjielong[\s\-]+3\b|\bsmart\s+dragon[\s\-]+3\b", low):
        return "Jielong-3"
    if re.search(r"\bzhuque[\s\-]+2e\b", low):
        return "Zhuque-2E"
    if re.search(r"\bzhuque[\s\-]+3\b", low):
        return "Zhuque-3"
    if re.search(r"\bceres[\s\-]+1s\b", low):
        return "Gushenxing 1S"
    if re.search(r"\bceres[\s\-]+1\b|\bgushenxing[\s\-]+1\b", low):
        return "Gushenxing 1"
    if re.search(r"\bceres[\s\-]+2\b|\bgushenxing[\s\-]+2\b", low):
        return "Gushenxing-2"
    if re.search(r"\bgravity[\s\-]+1\b|\byinli[\s\-]+1\b", low):
        return "Yinli-1"
    if re.search(r"\bhyperbola[\s\-]+1\b|\bshuang quxian 1\b", low):
        return "Shuang Quxian 1"
    if re.search(r"\btianlong[\s\-]+3\b", low):
        return "Tianlong-3"

    # Russia
    if re.search(r"\bsoyuz[\s\-]+2\.1a\b|\bsoyuz-2-1a\b", low):
        return "Soyuz-2-1A"
    if re.search(r"\bsoyuz[\s\-]+2\.1b\b|\bsoyuz-2-1b\b", low):
        return "Soyuz-2-1B"
    if re.search(r"\bsoyuz[\s\-]+2\.1v\b|\bsoyuz-2-1v\b", low):
        return "Soyuz-2-1V"
    if re.search(r"\bangara\s+a5\b", low):
        return "Angara A5"
    if re.search(r"\bangara[\s\-]+1\.2\b", low):
        return "Angara-1.2"
    if re.search(r"\bproton-m\b", low):
        return "Proton-M"
    if re.search(r"\b[gq]aem[\s\-]+100\b", low):
        return "Qaem 100"

    # India (LVM3 before GSLV Mk II to avoid substring swallow)
    if re.search(r"\blvm[\s\-]*3\b|\bgslv\s+mk[\s\-]*(?:iii|3)\b", low):
        return "LVM3"
    if re.search(r"\bgslv\s+mk[\s\-]*(?:ii|2)\b", low):
        return "GSLV Mk II"
    if re.search(r"\bpslv-dl\b", low):
        return "PSLV-DL"
    if re.search(r"\bpslv-xl\b", low):
        return "PSLV-XL"

    # Europe / US / Japan / Korea / Australia
    if re.search(r"\bariane\s+62\b", low):
        return "Ariane 62"
    if re.search(r"\bariane\s+64\b", low):
        return "Ariane 64"
    if re.search(r"\bvega[\s\-]+c\b", low):
        return "Vega C"
    if re.search(r"\bnew\s+glenn\b", low):
        return "New Glenn 7x2"
    if re.search(r"\bfirefly\s+alpha\b|^alpha$", low):
        return "Firefly Alpha"
    if re.search(r"\batlas\s+v\s+551\b", low):
        return "Atlas V 551"
    if re.search(r"\bsls\s+block\s+1\b", low):
        return "SLS Block 1"
    if re.search(r"\bnuri\b|\bkslv-ii\b", low):
        return "Nuri"
    if re.search(r"\bkairos\b", low):
        return "Kairos"
    if re.search(r"\bspectrum\b", low):
        return "Spectrum"
    if re.search(r"\beris\b", low):
        return "Eris Block 1"
    if re.search(r"\bhanbit-nano\b", low):
        return "HANBIT-NANO"
    if re.search(r"\bvikram[\s\-]+(?:1|i)\b", low):
        return "Vikram-1"

    return None

def resolve_pad(raw_pad: str | None) -> tuple[str, str, str] | None:
    """Return (site_name, site_code, country_code) or None if unmapped/ambiguous."""
    low = _clean_text(raw_pad).lower()
    if not low:
        return None
    matches: dict[str, tuple[str, str, str]] = {}
    for pattern, mapped in PAD_MAP:
        if re.search(pattern, low):
            matches[mapped[0]] = mapped
    if len(matches) == 1:
        return next(iter(matches.values()))
    if len(matches) == 2 and any(v[1] == "HCSLS" for v in matches.values()) and any(v[1] == "WEN" for v in matches.values()):
        return next(v for v in matches.values() if v[1] == "HCSLS")
    return None


def _normalize_date(date: str | None) -> str:
    """Parse ISO or GCAT-style date string into YYYY-MM-DD (UTC)."""
    s = _clean_text(date)
    if not s:
        raise ValueError("Empty date")
    # ISO timestamp (e.g. 2026-12-31T23:59:00Z or 2027-01-01T05:29:00+05:30)
    try:
        iso = s[:-1] + "+00:00" if s.endswith("Z") else s
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        pass
    # Plain YYYY-MM-DD
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return s
    # GCAT-style e.g. '2026 Dec 31 2359'
    m = re.match(r"^(\d{4}\s+[A-Za-z]{3}\s+\d{1,2})", s)
    if m:
        return datetime.strptime(m.group(1), "%Y %b %d").strftime("%Y-%m-%d")
    raise ValueError(f"Unrecognized date: {date!r}")


def make_dedup_key(date: str, org: str, rocket: str, site: str) -> tuple[str, str, str, str]:
    """Canonical 4-part dedup key: (date_utc, org, normalized_rocket, canonical_site)."""
    d = _normalize_date(date)
    o = _clean_text(org).upper()
    r = normalize_rocket(rocket)
    s = _clean_text(site).upper()
    return (d, o, r, s)


# ---------------------------------------------------------------------------

SUBORBITAL_ROCKETS = {"haste"}


def classify_flight_profile(rocket: str) -> str:
    """Return 'suborbital' for known suborbital vehicles, else 'orbital'."""
    r = (rocket or "").strip().lower()
    if r in SUBORBITAL_ROCKETS or "haste" in r:
        return "suborbital"
    return "orbital"


def main() -> None:
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        existing_rows = list(reader)

    if "ll2_id" not in fieldnames:
        fieldnames = list(fieldnames) + ["ll2_id"]
    existing_ll2_ids = {(r.get("ll2_id") or "").strip() for r in existing_rows if (r.get("ll2_id") or "").strip()}
    existing_keys = set()
    for r in existing_rows:
        try:
            existing_keys.add(
                make_dedup_key(
                    (r.get("date") or "").strip(),
                    (r.get("organisation") or "").strip(),
                    (r.get("rocket") or "").strip(),
                    (r.get("site_name") or "").strip(),
                )
            )
        except ValueError:
            continue

    req = urllib.request.Request(LL2_URL, headers={"User-Agent": "launch-analytics-sync/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        items = json.loads(resp.read().decode("utf-8")).get("results", [])

    to_append, quarantined, skipped = [], [], 0
    for item in items:
        ll2_id = str(item.get("id") or "").strip()
        if ll2_id and ll2_id in existing_ll2_ids:
            skipped += 1
            continue
        name = (item.get("name") or "").strip()
        if "|" in name:
            rocket, tag = [p.strip() for p in name.split("|", 1)]
        else:
            rocket = ((item.get("rocket") or {}).get("configuration", {}).get("name", ""))
            tag = name

        raw_net = (item.get("net") or "").strip()
        try:
            date_str = _normalize_date(raw_net)
        except ValueError as exc:
            quarantined.append({"date": raw_net, "mission": name, "raw_pad": "", "reason": f"BAD DATE: {exc}"})
            continue

        raw_org = ((item.get("launch_service_provider") or {}).get("name") or "").strip()
        org_info = resolve_org(raw_org)
        if not org_info:
            quarantined.append({"date": date_str, "mission": name, "raw_pad": raw_org, "reason": "UNKNOWN ORG"})
            continue
        norm_org, parent_org = org_info

        pad_info = item.get("pad") or {}
        raw_pad = f"{pad_info.get('name', '')}, {pad_info.get('location', {}).get('name', '')}".strip(", ")
        pad_mapped = resolve_pad(raw_pad)
        if not pad_mapped:
            quarantined.append({"date": date_str, "mission": name, "raw_pad": raw_pad, "reason": "UNKNOWN PAD"})
            continue
        norm_site, site_code, country_code = pad_mapped

        norm_rocket = normalize_rocket(rocket)
        if not norm_rocket:
            quarantined.append({"date": date_str, "mission": name, "raw_pad": rocket, "reason": "UNKNOWN ROCKET"})
            continue
        dedup_key = make_dedup_key(raw_net, norm_org, norm_rocket, norm_site)
        if dedup_key in existing_keys:
            skipped += 1
            continue

        failed = "1" if "fail" in ((item.get("status") or {}).get("abbrev") or "").lower() else "0"
        row = {col: "" for col in fieldnames}
        row["launch_tag"] = name
        row["date"] = date_str
        row["year"] = date_str[:4]
        row["organisation"] = norm_org
        row["parent_org"] = parent_org
        row["rocket"] = norm_rocket
        row["mission"] = tag
        row["site_name"] = norm_site
        if "country_code" in row:
            row["country_code"] = country_code
        if "site_code" in row:
            row["site_code"] = site_code
        row["failed"] = failed
        if "flight_profile" in row:
            row["flight_profile"] = classify_flight_profile(row.get("rocket", ""))
        if "ll2_id" in row:
            row["ll2_id"] = ll2_id

        to_append.append(row)
        existing_keys.add(dedup_key)
        if ll2_id:
            existing_ll2_ids.add(ll2_id)

    if to_append:
        all_rows = existing_rows + to_append
        all_rows.sort(key=lambda r: (r.get("date") or ""))
        with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            w.writeheader()
            w.writerows(all_rows)

    if quarantined:
        with PENDING_CSV.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["date", "mission", "raw_pad", "reason"], lineterminator="\n")
            w.writeheader()
            w.writerows(quarantined)

    print(f"Sync complete: skipped={skipped}, appended={len(to_append)}, quarantined={len(quarantined)}")


if __name__ == "__main__":
    main()
