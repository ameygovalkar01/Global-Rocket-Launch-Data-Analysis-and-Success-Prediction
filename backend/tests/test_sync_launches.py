from scripts.sync_launches import normalize_rocket


def test_dedup_same_site_different_formats():
    variants = ["Falcon 9", "Falcon 9 Block 5", "Falcon 9Block 5"]
    normalized = {normalize_rocket(r) for r in variants}
    assert normalized == {"Falcon 9"}, f"Expected all variants to normalize to Falcon 9, got {normalized}"

    # Composite dedup key: (date, org, norm_rocket, site)
    keys = {
        ("2026-11-30", "SPX", normalize_rocket(r), "VSFBS")
        for r in variants
    }
    assert len(keys) == 1, f"Expected 1 dedup key, got {len(keys)}: {keys}"
