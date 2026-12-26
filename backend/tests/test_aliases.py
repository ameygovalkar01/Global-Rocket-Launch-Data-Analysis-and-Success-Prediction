"""Unit tests for the shared name-mapping layer (backend/data/aliases.py)."""

from __future__ import annotations

from backend.data.aliases import (
    PAD_ALIASES,
    PROVIDER_ALIASES,
    ROCKET_ALIASES,
    STATUS_ALIASES,
    map_pad,
    map_provider,
    map_rocket,
    map_status,
    normalize_name,
)


class TestNormalizeName:
    def test_none_returns_empty(self):
        assert normalize_name(None) == ""

    def test_empty_returns_empty(self):
        assert normalize_name("") == ""

    def test_casefold_and_collapse(self):
        assert normalize_name("  SpaceX   ") == "spacex"
        assert normalize_name("Falcon    9") == "falcon 9"

    def test_strips_punctuation(self):
        assert normalize_name("Avio S.p.A") == "avio s p a"
        assert normalize_name("Kuaizhou 1A") == "kuaizhou 1a"
        assert normalize_name("Soyuz 2.1b/Fregat") == "soyuz 2 1b fregat"
        assert normalize_name("Long March 2C") == "long march 2c"


class TestMapProvider:
    def test_known_mappings(self):
        assert map_provider("SpaceX") == "SPX"
        assert map_provider("ExPace") == "EXPACE"
        assert map_provider("CAS Space") == "ZKYT"
        assert map_provider("China Rocket Co. Ltd.") == "CZHJ"
        assert map_provider("Mitsubishi Heavy Industries") == "MHI"
        assert map_provider("Avio S.p.A") == "AVIO"
        assert map_provider("Russian Space Forces") == "GKLS"

    def test_case_insensitive(self):
        assert map_provider("spacex") == "SPX"
        assert map_provider("SPACEX") == "SPX"

    def test_unknown_returns_none(self):
        assert map_provider("Unknown Provider") is None
        assert map_provider("") is None
        assert map_provider(None) is None

    def test_ambiguous_providers_return_none(self):
        # Deliberately left unmapped per the "never guess" constraint.
        assert map_provider("China Aerospace Science and Technology Corporation") is None
        assert map_provider("Rocket Lab") is None
        assert map_provider("United Launch Alliance") is None
        assert map_provider("Space One") is None


class TestMapRocket:
    def test_known_mappings(self):
        assert map_rocket("Electron") == "Electron"
        assert map_rocket("Falcon 9") == "Falcon 9"
        assert map_rocket("Starship") == "Starship V3"
        assert map_rocket("Kinetica 1") == "Lijian-1"
        assert map_rocket("Long March 12") == "Chang Zheng 12"
        assert map_rocket("Long March 6A") == "Chang Zheng 6A"
        assert map_rocket("Long March 8A") == "Chang Zheng 8A"
        assert map_rocket("Long March 2C") == "Chang Zheng 2C"
        assert map_rocket("Long March 4B") == "Chang Zheng 4B"
        assert map_rocket("Smart Dragon 3") == "Zhishenxing-1"
        assert map_rocket("Atlas V N22") == "Atlas V N22"
        assert map_rocket("H3-30") == "H3-30S"
        assert map_rocket("KAIROS") == "Kairos"
        assert map_rocket("Kuaizhou 1A") == "Kuaizhou-1A"
        assert map_rocket("Soyuz 2.1b/Fregat") == "Soyuz-2-1B"
        assert map_rocket("Vega-C") == "Vega C"

    def test_case_insensitive(self):
        assert map_rocket("electron") == "Electron"
        assert map_rocket("STARSHIP") == "Starship V3"

    def test_unknown_returns_none(self):
        assert map_rocket("Unknown Rocket") is None
        assert map_rocket("") is None
        assert map_rocket(None) is None


class TestMapPad:
    def test_confirmed_pads_are_mapped(self):
        assert map_pad("Space Launch Complex 40") == (
            "CC", "Cape Canaveral Air Station, Florida", "US"
        )
        assert map_pad("Space Launch Complex 41") == (
            "CC", "Cape Canaveral Air Station, Florida", "US"
        )
        assert map_pad("Space Launch Complex 4E") == (
            "VSFBS", "South Base, Vandenberg Space Force Base, California", "US"
        )
        assert map_pad("Orbital Launch Pad 2") == (
            "STB", "Starbase, Boca Chica Beach, Texas", "US"
        )
        assert map_pad("Rocket Lab Launch Complex 1A") == (
            "MAHIA", "Rocket Lab Launch Complex 1, Onenui Station, Mahia Peninsula", "NZ"
        )
        assert map_pad("Rocket Lab Launch Complex 1B") == (
            "MAHIA", "Rocket Lab Launch Complex 1, Onenui Station, Mahia Peninsula", "NZ"
        )
        assert map_pad("Rocket Lab Launch Complex 2 (Launch Area 0 C)") == (
            "MARS", "Mid-Atlantic Regional Spaceport, Wallops Island, Virginia", "US"
        )
        assert map_pad("Ariane Launch Area 1 (ELV)") == (
            "CSG", "Centre Spatial Guyanais, Kourou, Guyane Francaise", "GUF"
        )
        assert map_pad("Yoshinobu Launch Complex LP-2") == (
            "TNSC", "Tanegashima Space Center, Tanegashima, Nippon", "J"
        )
        assert map_pad("Commercial LC-1") == (
            "HCSLS", "Hainan Shangye Hangtian Fashe Chang (Hainan Commercial Space Launch Site)", "CN"
        )
        assert map_pad("Commercial LC-2") == (
            "HCSLS", "Hainan Shangye Hangtian Fashe Chang (Hainan Commercial Space Launch Site)", "CN"
        )
        assert map_pad("Launch Area 94 (SLS-2 / 603)") == (
            "JQ", "Jiuquan Space Center, Nei Monggol Zizhiqu, China", "CN"
        )
        assert map_pad("Launch Area 95A") == (
            "JQ", "Jiuquan Space Center, Nei Monggol Zizhiqu, China", "CN"
        )
        assert map_pad("Launch Complex 9A") == (
            "TYSC", "Taiyuan weixing fashe zhongxin", "CN"
        )
        assert map_pad("Haiyang offshore launch location") == (
            "ECS", "East China Sea launch zone", "CN"
        )

    def test_unmapped_pads_still_return_none(self):
        assert map_pad("Unknown Pad") is None
        assert map_pad("Space One Launch Pad") is None
        assert map_pad("Launch Complex 3 (LC-3/LA-1)") is None
        # "Yellow Sea (launch location 6)" is now mapped to ECS; test a truly unmapped pad instead.
        assert map_pad("Generic Offshore Platform") is None
        assert map_pad(None) is None
        assert map_pad("") is None

    def test_table_has_verified_pads(self):
        assert len(PAD_ALIASES) == 16


class TestMapStatus:
    def test_final_statuses(self):
        assert map_status("Success") == 0
        assert map_status("Failure") == 1
        assert map_status("Partial Failure") == 1

    def test_non_final_statuses_return_none(self):
        for status in ("Go", "TBC", "TBD", "Hold", "In Flight"):
            assert map_status(status) is None

    def test_unknown_returns_none(self):
        assert map_status("") is None
        assert map_status(None) is None
        assert map_status("Launch") is None


class TestTablesConsistency:
    def test_provider_table_values_are_real_org_codes(self):
        # Every mapped value must be a GCAT organisation code present in the CSV.
        import csv

        with open(
            "data/launches_clean.csv", newline="", encoding="utf-8"
        ) as fh:
            orgs = {row["organisation"] for row in csv.DictReader(fh)}
        for code in PROVIDER_ALIASES.values():
            assert code in orgs, f"{code!r} not in CSV organisations"

    def test_rocket_table_values_are_real_rocket_names(self):
        import csv

        with open(
            "data/launches_clean.csv", newline="", encoding="utf-8"
        ) as fh:
            rockets = {row["rocket"] for row in csv.DictReader(fh)}
        for rocket in ROCKET_ALIASES.values():
            assert rocket in rockets, f"{rocket!r} not in CSV rockets"

    def test_pad_table_values_are_real_csv_sites(self):
        # Every mapped pad tuple must match an exact CSV site row.
        import csv

        with open(
            "data/launches_clean.csv", newline="", encoding="utf-8"
        ) as fh:
            sites = {
                (row["site_code"], row["site_name"], row["country_code"])
                for row in csv.DictReader(fh)
            }
        for site in PAD_ALIASES.values():
            assert site in sites, f"{site!r} not in CSV sites"

    def test_status_table_only_final(self):
        assert STATUS_ALIASES[normalize_name("Success")] == 0
        assert STATUS_ALIASES[normalize_name("Failure")] == 1
        assert STATUS_ALIASES[normalize_name("Partial Failure")] == 1
        for non_final in ("Go", "TBC", "TBD", "Hold", "In Flight"):
            assert normalize_name(non_final) not in STATUS_ALIASES
