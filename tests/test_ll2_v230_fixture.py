import json
from pathlib import Path
import scripts.sync_launches as sl


def test_ll2_v230_fixture_parses_cleanly():
    fixture = Path("tests/fixtures/ll2_v230_previous.json")
    data = json.loads(fixture.read_text(encoding="utf-8"))
    results = data.get("results", [])
    assert len(results) > 0

    for item in results:
        assert item.get("id")
        assert item.get("name")
        assert item.get("net")
        assert sl._normalize_date(item["net"])
        org_name = ((item.get("launch_service_provider") or {}).get("name") or "").strip()
        assert sl.resolve_org(org_name) is not None, f"Unmapped org: {org_name}"
        pad = item.get("pad") or {}
        raw_pad = f"{pad.get('name', '')}, {pad.get('location', {}).get('name', '')}".strip(", ")
        assert sl.resolve_pad(raw_pad) is not None, f"Unmapped pad: {raw_pad}"
