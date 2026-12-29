import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import backend.data.llm_resolver as llm_resolver


def _make_mock_client(payload: dict) -> MagicMock:
    client = MagicMock()
    client.interactions.create.return_value = SimpleNamespace(
        output_text=json.dumps(payload)
    )
    return client


def _patch_paths(monkeypatch, tmp_path, write_sites=True):
    cache_path = tmp_path / "cache.json"
    quarantine_path = tmp_path / "quarantine.json"
    sites_path = tmp_path / "gcat_sites.json"
    monkeypatch.setattr(llm_resolver, "CACHE_PATH", cache_path)
    monkeypatch.setattr(llm_resolver, "QUARANTINE_PATH", quarantine_path)
    monkeypatch.setattr(llm_resolver, "GCAT_SITES_PATH", sites_path)
    if write_sites:
        sites_path.write_text(
            json.dumps(
                {
                    "VSFBS": {"name": "Vandenberg Space Force Base", "country": "US"},
                    "TYSC": {"name": "Taiyuan Satellite Launch Center", "country": "CN"},
                    "TNSC": {"name": "Tanegashima Space Center", "country": "J"},
                    "GIK-5": {"name": "Baikonur Cosmodrome", "country": "RU"},
                    "XSC": {"name": "Xichang Satellite Launch Center", "country": "CN"},
                    "NARO": {"name": "Naro Space Center", "country": "KR"},
                }
            ),
            encoding="utf-8",
        )
    return cache_path, quarantine_path, sites_path


def test_missing_gcat_sites_quarantines_pad(monkeypatch, tmp_path):
    _, q_path, _ = _patch_paths(monkeypatch, tmp_path, write_sites=False)
    val, status = llm_resolver.propose_alias(
        "pad", "SLC-4E", ["VSFBS"], context={"country_code": "USA"}
    )
    assert val is None
    assert "missing_gcat_sites" in status
    assert not q_path.exists()


def test_poisoned_cache_is_blocked(monkeypatch, tmp_path):
    cache_path, q_path, _ = _patch_paths(monkeypatch, tmp_path)
    cache_path.write_text(
        json.dumps({"pad": {"IND:sounding rocket complex": "VSFBS"}, "provider": {}, "rocket": {}}),
        encoding="utf-8",
    )
    val, status = llm_resolver.propose_alias(
        "pad", "Sounding Rocket Complex", ["VSFBS"], context={"country_code": "IND"}
    )
    assert val is None
    assert "poisoned_cache" in status
    assert not q_path.exists()


def test_pad_cache_keys_do_not_collide_across_countries(monkeypatch, tmp_path):
    cache_path, _, _ = _patch_paths(monkeypatch, tmp_path)
    monkeypatch.setattr(
        llm_resolver,
        "_get_client",
        lambda: _make_mock_client({"canonical_value": "XSC", "confidence": 0.95, "reason": "Xichang LC-2"}),
    )
    val_cn, _ = llm_resolver.propose_alias("pad", "LC-2", ["XSC", "NARO"], context={"country_code": "CHN"})
    assert val_cn == "XSC"

    monkeypatch.setattr(
        llm_resolver,
        "_get_client",
        lambda: _make_mock_client({"canonical_value": "NARO", "confidence": 0.95, "reason": "Naro LC-2"}),
    )
    val_kr, _ = llm_resolver.propose_alias("pad", "LC-2", ["XSC", "NARO"], context={"country_code": "KOR"})
    assert val_kr == "NARO"

    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    assert cache["pad"]["CHN:lc 2"] == "XSC"
    assert cache["pad"]["KOR:lc 2"] == "NARO"


def test_japan_gcat_single_letter_code_j_passes(monkeypatch, tmp_path):
    _patch_paths(monkeypatch, tmp_path)
    monkeypatch.setattr(
        llm_resolver,
        "_get_client",
        lambda: _make_mock_client({"canonical_value": "TNSC", "confidence": 0.96, "reason": "Tanegashima"}),
    )
    val, status = llm_resolver.propose_alias("pad", "YLP-1", ["TNSC"], context={"country_code": "JPN"})
    assert val == "TNSC"
    assert "llm_auto_resolved" in status


def test_baikonur_gik5_accepts_kaz_and_rus(monkeypatch, tmp_path):
    _patch_paths(monkeypatch, tmp_path)
    monkeypatch.setattr(
        llm_resolver,
        "_get_client",
        lambda: _make_mock_client({"canonical_value": "GIK-5", "confidence": 0.97, "reason": "Baikonur"}),
    )
    val, _ = llm_resolver.propose_alias("pad", "31/6", ["GIK-5"], context={"country_code": "KAZ"})
    assert val == "GIK-5"
