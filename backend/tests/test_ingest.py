"""Unit tests for ``backend.scripts.ingest_launches``.

Rules verified:
1. Non-final/ongoing/unknown statuses are skipped completely — NOT in CSV, NOT in rejects.
2. Only final-status launches with unmapped provider/rocket/pad go to ingest_rejects.csv.
"""

from __future__ import annotations
from unittest.mock import patch
import csv
import json
import os
import tempfile
from pathlib import Path

import pytest

from backend.config import DATA_DIR, DATA_SNAPSHOTS_DIR
from backend.scripts.ingest_launches import (
    _is_final_status,
    _map_launch,
    main,
)


class TestIsFinalStatus:
    """Rule 1 helper: verify status classification."""

    def test_success_is_final(self):
        assert _is_final_status("Success") is True

    def test_failure_is_final(self):
        assert _is_final_status("Failure") is True

    def test_partial_failure_is_final(self):
        assert _is_final_status("Partial Failure") is True

    def test_go_is_not_final(self):
        assert _is_final_status("Go") is False

    def test_tbc_is_not_final(self):
        assert _is_final_status("TBC") is False

    def test_tbd_is_not_final(self):
        assert _is_final_status("TBD") is False

    def test_hold_is_not_final(self):
        assert _is_final_status("Hold") is False

    def test_in_flight_is_not_final(self):
        assert _is_final_status("In Flight") is False

    def test_none_is_not_final(self):
        assert _is_final_status(None) is False


class TestMapLaunchSkipsNonFinal:
    """Rule 1: non-final statuses return None and are silently skipped."""

    def test_go_skipped(self):
        item = {"provider": "SpaceX", "rocket": "Falcon 9", "pad": "SLC-40",
                "status": "Go", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_tbc_skipped(self):
        item = {"provider": "SpaceX", "rocket": "Falcon 9", "pad": "SLC-40",
                "status": "TBC", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_tbd_skipped(self):
        item = {"provider": "SpaceX", "rocket": "Falcon 9", "pad": "SLC-40",
                "status": "TBD", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_hold_skipped(self):
        item = {"provider": "SpaceX", "rocket": "Falcon 9", "pad": "SLC-40",
                "status": "Hold", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_in_flight_skipped(self):
        item = {"provider": "SpaceX", "rocket": "Falcon 9", "pad": "SLC-40",
                "status": "In Flight", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_none_status_skipped(self):
        item = {"provider": "SpaceX", "rocket": "Falcon 9", "pad": "SLC-40",
                "status": None, "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None


class TestMapLaunchRejectsUnmappedFinal:
    """Rule 2: final status + unmapped field → reject (returns None, caller routes to rejects)."""

    def test_unknown_provider_rejects(self):
        item = {"provider": "Unknown Provider", "rocket": "Falcon 9", "pad": "SLC-40",
                "status": "Success", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_unknown_rocket_rejects(self):
        item = {"provider": "SpaceX", "rocket": "Unknown Rocket", "pad": "SLC-40",
                "status": "Success", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_unknown_pad_rejects(self):
        item = {"provider": "SpaceX", "rocket": "Falcon 9", "pad": "Unknown Pad",
                "status": "Success", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_casc_ambiguous_rejects(self):
        item = {"provider": "China Aerospace Science and Technology Corporation",
                "rocket": "Long March 8A", "pad": "Commercial LC-1",
                "status": "Success", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None

    def test_rocket_lab_ambiguous_rejects(self):
        """Rocket Lab with any pad → map_provider returns None (ambiguous RLABN vs RLABU),
        so final-status launch is rejected."""
        item = {"provider": "Rocket Lab", "rocket": "Electron", "pad": "Rocket Lab Launch Complex 1A",
                "status": "Success", "net": "2026-12-25T00:00:00Z"}
        result = _map_launch(item)
        assert result is None


class TestIngestMainRules:
    """Integration-style tests for the main() function Rules 1 & 2."""

    def test_non_final_statuses_skipped_entirely(self, tmp_path, monkeypatch):
        """Non-final statuses must NOT appear in launches_clean.csv OR ingest_rejects.csv."""
        recent_tmp = tmp_path / "launches_recent.json"
        with open(recent_tmp, "w") as f:
            json.dump({"data": [
                {"name": "Launch A", "provider": "SpaceX", "rocket": "Falcon 9",
                 "pad": "Space Launch Complex 40", "status": "Go", "net": "2026-12-25T00:00:00Z"},
                {"name": "Launch B", "provider": "SpaceX", "rocket": "Falcon 9",
                 "pad": "Space Launch Complex 40", "status": "Success", "net": "2026-12-25T00:00:00Z"},
            ]}, f)
        upcoming_tmp = tmp_path / "launches_upcoming.json"
        with open(upcoming_tmp, "w") as f:
            json.dump({"data": []}, f)

        with patch("backend.scripts.ingest_launches.RECENT", recent_tmp), \
             patch("backend.scripts.ingest_launches.CLEAN_CSV", tmp_path / "launches_clean.csv"), \
             patch("backend.scripts.ingest_launches.REJECTS_CSV", tmp_path / "ingest_rejects.csv"), \
             patch("backend.scripts.ingest_launches.UPCOMING", upcoming_tmp):
            exit_code = main(argv=["--apply"])
            assert exit_code == 0

        # Read the CSV — only the final-status launch should be there
        with open(tmp_path / "launches_clean.csv") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 1
        # organisation is populated via resolve_org() from the mapped provider code
        assert rows[0]["organisation"] == "SPX"
        assert rows[0]["parent_org"] == "SpaceX (USA)"
        assert rows[0]["failed"] == "0"  # Success → failed=0

        # Read the rejects CSV — should be empty (the Go launch was skipped, not rejected)
        with open(tmp_path / "ingest_rejects.csv") as f:
            reader = csv.DictReader(f)
            reject_rows = list(reader)
        assert len(reject_rows) == 0, f"Expected 0 rejects, got {len(reject_rows)}: {reject_rows}"

    def test_final_with_unmapped_goes_to_rejects(self, tmp_path, monkeypatch):
        """Final status + unmapped provider → ingest_rejects.csv; NOT in launches_clean.csv."""
        recent_tmp = tmp_path / "launches_recent.json"
        with open(recent_tmp, "w") as f:
            json.dump({"data": [
                {"name": "Launch C", "provider": "Unknown Space Corp",
                 "rocket": "Unknown Rocket", "pad": "Unknown Pad",
                 "status": "Success", "net": "2026-12-25T00:00:00Z"},
            ]}, f)
        upcoming_tmp = tmp_path / "launches_upcoming.json"
        with open(upcoming_tmp, "w") as f:
            json.dump({"data": []}, f)

        with patch("backend.scripts.ingest_launches.RECENT", recent_tmp), \
             patch("backend.scripts.ingest_launches.CLEAN_CSV", tmp_path / "launches_clean.csv"), \
             patch("backend.scripts.ingest_launches.REJECTS_CSV", tmp_path / "ingest_rejects.csv"), \
             patch("backend.scripts.ingest_launches.UPCOMING", upcoming_tmp):
            exit_code = main(argv=["--apply"])
            assert exit_code == 0

        # CSV should be empty (no fully-mapped launches)
        with open(tmp_path / "launches_clean.csv") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 0, f"Expected 0 mapped rows in CSV, got {len(rows)}"

        # Rejects should have 1 entry
        with open(tmp_path / "ingest_rejects.csv") as f:
            reader = csv.DictReader(f)
            reject_rows = list(reader)
        assert len(reject_rows) == 1
        assert "Unknown Space" in reject_rows[0]["provider"]
        assert reject_rows[0]["status"] == "Success"

    def test_dry_run_shows_summary(self, tmp_path, monkeypatch):
        """--dry-run prints counts and does not modify files."""
        recent_tmp = tmp_path / "launches_recent.json"
        with open(recent_tmp, "w") as f:
            json.dump({"data": [
                {"name": "Launch D", "provider": "SpaceX", "rocket": "Falcon 9",
                 "pad": "Space Launch Complex 40", "status": "Go", "net": "2026-12-25T00:00:00Z"},
            ]}, f)

        with patch("backend.scripts.ingest_launches.RECENT", recent_tmp), \
             patch("backend.scripts.ingest_launches.CLEAN_CSV", tmp_path / "launches_clean.csv"), \
             patch("backend.scripts.ingest_launches.REJECTS_CSV", tmp_path / "ingest_rejects.csv"):
            exit_code = main(argv=["--dry-run"])
            assert exit_code == 0

        # No files should have been created
        assert not (tmp_path / "launches_clean.csv").exists()
        assert not (tmp_path / "ingest_rejects.csv").exists()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


def test_deployed_is_a_final_success():
    from backend.data.aliases import map_status
    from backend.scripts.ingest_launches import _is_final_status

    assert _is_final_status("Deployed")
    assert map_status("Deployed") == 0


def test_load_snapshots_retries_saved_rejects(tmp_path, monkeypatch):
    import json
    from backend.scripts import ingest_launches

    recent = tmp_path / "recent.json"
    upcoming = tmp_path / "upcoming.json"
    rejects = tmp_path / "ingest_rejects.csv"

    recent.write_text(json.dumps({"data": []}), encoding="utf-8")
    upcoming.write_text(json.dumps({"data": []}), encoding="utf-8")
    rejects.write_text(
        "original_name,provider,rocket,pad,status,net,country_code,reject_reason\n"
        "Old Rocket | Test Sat,TestOrg,TestRocket,TestPad,Success,2026-12-01T00:00:00Z,USA,unmapped\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(ingest_launches, "RECENT", recent)
    monkeypatch.setattr(ingest_launches, "UPCOMING", upcoming)
    monkeypatch.setattr(ingest_launches, "REJECTS_CSV", rejects)

    items = ingest_launches._load_snapshots()
    assert len(items) == 1
    assert items[0]["name"] == "Old Rocket | Test Sat"
    assert items[0]["net"] == "2026-12-01T00:00:00Z"
    assert items[0]["country_code"] == "USA"


def test_retried_reject_is_cleared_once_ingested(monkeypatch, tmp_path):
    import csv
    import json

    from backend.data.aliases import PAD_ALIASES
    from backend.scripts import ingest_launches as ing

    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({"data": []}), encoding="utf-8")
    clean = tmp_path / "clean.csv"
    clean.write_text(ing.CLEAN_CSV.read_text(encoding="utf-8"), encoding="utf-8")
    rejects = tmp_path / "rejects.csv"
    pad = next(k for k, v in PAD_ALIASES.items() if v[0] == "CC")
    rejects.write_text(
        ",".join(ing.REJECT_FIELDNAMES)
        + f"\nFalcon 9 | RETRY TEST,SpaceX,Falcon 9,{pad},Success,2019-01-02T01:02:03Z,USA,old\n",
        encoding="utf-8",
    )
    for name, value in {
        "RECENT": snapshot,
        "UPCOMING": snapshot,
        "CLEAN_CSV": clean,
        "REJECTS_CSV": rejects,
        "NON_ORBITAL_CSV": tmp_path / "non_orbital.csv",
        "BACKUPS_DIR": tmp_path / "backups",
    }.items():
        monkeypatch.setattr(ing, name, value)

    ing.main(["--apply"])

    assert "RETRY TEST" in clean.read_text(encoding="utf-8")
    with open(rejects, newline="", encoding="utf-8") as fh:
        assert list(csv.DictReader(fh)) == []
