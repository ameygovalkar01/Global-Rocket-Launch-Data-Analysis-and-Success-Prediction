"""GCAT organisation and country code lookup tables."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OrgLookup:
    name: str
    country: str
    flag_name: str


COUNTRY_NAMES: dict[str, str] = {
    "US": "United States",
    "SU": "Soviet Union",
    "RU": "Russia",
    "CN": "China",
    "GUF": "French Guiana",
    "J": "Japan",
    "IN": "India",
    "NZ": "New Zealand",
    "KI": "Kiribati",
    "IR": "Iran",
    "IL": "Israel",
    "TTPI": "Marshall Islands",
    "KE": "Kenya",
    "KP": "North Korea",
    "KR": "South Korea",
    "AU": "Australia",
    "DZ": "Algeria",
    "BR": "Brazil",
    "N": "Norway",
    "ESCN": "Spain (Canary Islands)",
    "UK": "United Kingdom",
    "Unknown": "Unknown",
}

# Top 40+ GCAT organisation codes by launch count mapped to readable names, countries, and flag-friendly labels.
ORG_LOOKUPS: dict[str, OrgLookup] = {
    "RVSN": OrgLookup("RVSN (Soviet Rocket Forces)", "Soviet Union", "Soviet Union"),
    "UNKS": OrgLookup("UNKS (Soviet Space Forces)", "Soviet Union", "Soviet Union"),
    "SPX": OrgLookup("SpaceX", "United States", "United States"),
    "CALT": OrgLookup("CASC (China)", "China", "China"),
    "AE": OrgLookup("Arianespace", "French Guiana", "France"),
    "SAST": OrgLookup("CASC / SAST", "China", "China"),
    "AFSSD": OrgLookup("USAF Space Systems (AFSSD)", "United States", "United States"),
    "VKSR": OrgLookup("Russian Aerospace Forces (VKS)", "Russia", "Russia"),
    "FKA": OrgLookup("Roscosmos (FKA)", "Russia", "Russia"),
    "GSFC": OrgLookup("NASA Goddard (GSFC)", "United States", "United States"),
    "SAMSO": OrgLookup("USAF SAMSO", "United States", "United States"),
    "JSC/MSFC": OrgLookup("NASA JSC / MSFC", "United States", "United States"),
    "ULAL": OrgLookup("ULA (Atlas / Lockheed)", "United States", "United States"),
    "ILSK": OrgLookup("ILS / Khrunichev", "Russia", "Russia"),
    "KHRU": OrgLookup("Khrunichev Space Center", "Russia", "Russia"),
    "ISRO": OrgLookup("ISRO", "India", "India"),
    "RLABN": OrgLookup("Rocket Lab (USA/NZ)", "New Zealand", "New Zealand"),
    "KVR": OrgLookup("Russian Military Space (KVR)", "Russia", "Russia"),
    "BLS": OrgLookup("Boeing Launch Services", "United States", "United States"),
    "VVKO": OrgLookup("Russian Aerospace Defence (VVKO)", "Russia", "Russia"),
    "GKLS": OrgLookup("Soviet / Russian military space forces", "Russia", "Russia"),
    "ULAB": OrgLookup("ULA (Delta / Boeing)", "United States", "United States"),
    "LERC": OrgLookup("NASA Lewis / Glenn (LeRC)", "United States", "United States"),
    "MDSSC": OrgLookup("McDonnell Douglas Space", "United States", "United States"),
    "AFSD": OrgLookup("USAF Space Division (AFSD)", "United States", "United States"),
    "RVSNR": OrgLookup("RVSN (Russia)", "Russia", "Russia"),
    "OSC": OrgLookup("Orbital Sciences (OSC)", "United States", "United States"),
    "MHI": OrgLookup("Mitsubishi Heavy Industries", "Japan", "Japan"),
    "AFBMD": OrgLookup("USAF Ballistic Missile Div.", "United States", "United States"),
    "LMA": OrgLookup("Lockheed Martin Astronautics", "United States", "United States"),
    "LARCN": OrgLookup("NASA Langley (LaRC)", "United States", "United States"),
    "EXPACE": OrgLookup("ExPace (CASIC)", "China", "China"),
    "NASDA": OrgLookup("NASDA (Japan)", "Japan", "Japan"),
    "STSM": OrgLookup("Starsem", "Russia", "Russia"),
    "ISAS": OrgLookup("ISAS (Japan)", "Japan", "Japan"),
    "MSFC": OrgLookup("NASA Marshall (MSFC)", "United States", "United States"),
    "ILSL": OrgLookup("ILS (Lockheed Martin)", "United States", "United States"),
    "UNKSR": OrgLookup("UNKS (Russia)", "Soviet Union", "Russia"),
    "XIDO": OrgLookup("Xi'an Space / Chinarocket", "China", "China"),
    "RAKA": OrgLookup("Rosaviakosmos (RAKA)", "Russia", "Russia"),
    "SEALP": OrgLookup("Sea Launch", "Kiribati", "International"),
    "LERC/AFSSD": OrgLookup("NASA LeRC / USAF AFSSD", "United States", "United States"),
    "10ADS": OrgLookup("USAF 10th Aerospace Defense", "United States", "United States"),
    "JAXA": OrgLookup("JAXA", "Japan", "Japan"),
    "KTRAS/RVSNR": OrgLookup("Kosmotras / RVSN", "Russia", "Russia"),
    "ZKYT": OrgLookup("CAS Space (Zhongke)", "China", "China"),
    "LERC/SAMSO": OrgLookup("NASA LeRC / USAF SAMSO", "United States", "United States"),
    "3SLS/AFSMC": OrgLookup("USAF 3rd Space Launch Sq.", "United States", "United States"),
    "ESA": OrgLookup("European Space Agency (ESA)", "French Guiana", "Europe"),
    "IRSA": OrgLookup("Iranian Space Agency (ISA)", "Iran", "Iran"),
    "GDCLS": OrgLookup("General Dynamics Commercial", "United States", "United States"),
    "EUROK": OrgLookup("Eurockot Launch Services", "Russia", "Russia"),
    "ISA": OrgLookup("Israel Space Agency", "Israel", "Israel"),
    "RSLP": OrgLookup("USAF Rocket Systems (RSLP)", "United States", "United States"),
    "LANDSP": OrgLookup("LandSpace", "China", "China"),
    "NGIS": OrgLookup("Northrop Grumman Innovation", "United States", "United States"),
    "CZHJ": OrgLookup("CZHJ", "China", "China"),
    "AFSSD/MSC": OrgLookup("USAF AFSSD / NASA MSC", "United States", "United States"),
    "CNES": OrgLookup("CNES", "French Guiana", "France"),
    "MVS": OrgLookup("OKB-1 / MVS (Early Soviet)", "Soviet Union", "Soviet Union"),
    "NRL": OrgLookup("US Naval Research Lab (NRL)", "United States", "United States"),
    "ABMA": OrgLookup("US Army Ballistic Missile (ABMA)", "United States", "United States"),
    "AFSMC": OrgLookup("USAF Space & Missile (AFSMC)", "United States", "United States"),
    "2SLS/AFSMC": OrgLookup("USAF 2nd Space Launch Sq.", "United States", "United States"),
    "ISRO/NSIL": OrgLookup("ISRO / NewSpace India", "India", "India"),
    "CGWIC/SAST": OrgLookup("CGWIC / SAST", "China", "China"),
    "CRA": OrgLookup("San Marco / ASI (Kenya)", "Kenya", "Italy"),
    "KCST": OrgLookup("KCST (North Korea)", "North Korea", "North Korea"),
    "KARI": OrgLookup("KARI (South Korea)", "South Korea", "South Korea"),
    "IRGC": OrgLookup("IRGC Aerospace (Iran)", "Iran", "Iran"),
    "ASTRV": OrgLookup("Astra Space", "United States", "United States"),
    "FFLY": OrgLookup("Firefly Aerospace", "United States", "United States"),
    "NOTS": OrgLookup("US Naval Ordnance Test (NOTS)", "United States", "United States"),
    "VORB": OrgLookup("Virgin Orbit", "United States", "United States"),
    "RLABU": OrgLookup("Rocket Lab (US)", "United States", "United States"),
    "ULAD": OrgLookup("ULA (Delta IV)", "United States", "United States"),
    "ELDO": OrgLookup("ELDO (Europa)", "Australia", "Europe"),
    "BO": OrgLookup("Blue Origin", "United States", "United States"),
    "KSC": OrgLookup("NASA Kennedy Space Center", "United States", "United States"),
}


def resolve_country(code: str | None) -> str:
    """Map a GCAT country_code to a readable country name (keeping unknown codes)."""
    if not code:
        return "Unknown"
    cleaned = str(code).strip()
    if not cleaned or cleaned.lower() == "nan":
        return "Unknown"
    return COUNTRY_NAMES.get(cleaned, cleaned)


def resolve_org(code: str | None) -> str:
    """Map a GCAT organisation code to a readable name (keeping unknown codes)."""
    if not code:
        return "Unknown"
    cleaned = str(code).strip()
    if not cleaned or cleaned.lower() == "nan":
        return "Unknown"
    entry = ORG_LOOKUPS.get(cleaned)
    return entry.name if entry else cleaned


def resolve_org_flag(code: str | None) -> str:
    """Return a flag-friendly country label for a GCAT organisation code."""
    if not code:
        return "Unknown"
    cleaned = str(code).strip()
    entry = ORG_LOOKUPS.get(cleaned)
    return entry.flag_name if entry else "Unknown"
