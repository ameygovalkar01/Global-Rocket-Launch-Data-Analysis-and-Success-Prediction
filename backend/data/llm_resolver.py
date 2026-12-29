"""LLM-assisted alias resolver with deterministic guardrails.

Follows the "LLM proposes, code decides" pattern:
1. For pads, require GCAT site metadata and LL2 country_code (fail closed).
2. Key pad cache entries by "<country_code>:<normalized_pad_name>".
3. Validate country match on BOTH cache hits and fresh LLM proposals.
4. Auto-cache only matches that pass canonical, confidence, and country gates.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

from backend.config import DATA_DIR
from backend.data.aliases import normalize_name

load_dotenv()

CACHE_PATH = DATA_DIR / "llm_aliases_cache.json"
QUARANTINE_PATH = DATA_DIR / "llm_quarantine.json"
GCAT_SITES_PATH = DATA_DIR / "gcat_sites.json"

# Normalize GCAT StateCode / LL2 ISO codes into common ISO-3 equivalents.
COUNTRY_CODE_MAP = {
    "US": "USA", "USA": "USA",
    "IN": "IND", "IND": "IND",
    "CN": "CHN", "CHN": "CHN",
    "J": "JPN", "JP": "JPN", "JPN": "JPN",
    "N": "NOR", "NO": "NOR", "NOR": "NOR",
    "RU": "RUS", "RUS": "RUS", "SU": "RUS",
    "F": "FRA", "FR": "FRA", "FRA": "FRA", "GF": "FRA", "GUF": "FRA",
    "NZ": "NZL", "NZL": "NZL",
    "KZ": "KAZ", "KAZ": "KAZ",
    "KR": "KOR", "KOR": "KOR",
    "KP": "PRK", "PRK": "PRK",
    "IL": "ISR", "ISR": "ISR",
    "IR": "IRN", "IRN": "IRN",
    "AU": "AUS", "AUS": "AUS",
    "GB": "GBR", "UK": "GBR", "GBR": "GBR",
}

# Explicit cross-border operator exceptions (GCAT StateCode != geographic ISO).
# Baikonur (GIK-5) is physically in Kazakhstan (KAZ) but operated by Russia (RUS).
SITE_ALLOWED_COUNTRIES: dict[str, set[str]] = {
    "GIK-5": {"RUS", "KAZ"},
    "TYU": {"RUS", "KAZ"},
}


class AliasProposal(BaseModel):
    canonical_value: Optional[str] = Field(
        description="Exact value from the provided canonical list, or null if no true match exists."
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0.")
    reason: str = Field(description="Short explanation citing why it matches (or why it is ambiguous/new).")


def _load_json(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"provider": {}, "rocket": {}, "pad": {}}


def _save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _load_gcat_sites() -> dict[str, dict]:
    if not GCAT_SITES_PATH.exists():
        return {}
    return json.loads(GCAT_SITES_PATH.read_text(encoding="utf-8"))


def _norm_country(code: Optional[str]) -> Optional[str]:
    if not code or not isinstance(code, str):
        return None
    cleaned = code.strip().upper()
    return COUNTRY_CODE_MAP.get(cleaned, cleaned)


def _check_pad_country(
    site_code: str,
    raw_country: str,
    gcat_sites: dict[str, dict],
) -> tuple[bool, Optional[str]]:
    if site_code not in gcat_sites:
        return False, f"unknown_gcat_site: {site_code} missing from gcat_sites.json"
    gcat_country = _norm_country(gcat_sites[site_code].get("country"))
    if not gcat_country:
        return False, f"missing_gcat_country: {site_code} has no StateCode"
    allowed = set(SITE_ALLOWED_COUNTRIES.get(site_code, set())) | {gcat_country}
    if raw_country not in allowed:
        return False, f"country_mismatch: LL2 country={raw_country} not in allowed={sorted(allowed)} for {site_code}"
    return True, None


def _get_client() -> Optional[genai.Client]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "paste-your-existing-key-here":
        return None
    return genai.Client(api_key=api_key)


def propose_alias(
    field_type: str,
    raw_name: str,
    canonical_values: list[str],
    context: Optional[dict] = None,
    threshold: float = 0.85,
) -> tuple[Optional[str], str]:
    norm_key = normalize_name(raw_name)
    if not norm_key:
        return None, "empty_name"

    ctx = context or {}
    gcat_sites: dict[str, dict] = {}
    raw_country: Optional[str] = None
    cache_key = norm_key

    # Fail closed for pads when site data or country code is missing.
    if field_type == "pad":
        gcat_sites = _load_gcat_sites()
        if not gcat_sites:
            reason = "missing_gcat_sites: gcat_sites.json not found"
            _record_quarantine(field_type, norm_key, raw_name, reason, 0.0)
            return None, f"quarantined ({reason})"

        raw_country = _norm_country(ctx.get("country_code"))
        if not raw_country:
            reason = "missing_country_code: LL2 pad context lacks country_code"
            _record_quarantine(field_type, norm_key, raw_name, reason, 0.0)
            return None, f"quarantined ({reason})"

        cache_key = f"{raw_country}:{norm_key}"

    cache = _load_json(CACHE_PATH)
    bucket = cache.setdefault(field_type, {})

    # Validate country match on cache hits too (blocks poisoned legacy cache).
    if cache_key in bucket:
        cached_val = bucket[cache_key]
        if field_type == "pad" and raw_country:
            ok, err = _check_pad_country(cached_val, raw_country, gcat_sites)
            if not ok:
                return None, f"quarantined (poisoned_cache: {err})"
            return cached_val, "llm_cache_hit"
        return None, f"quarantined (needs_review: cached={cached_val})"

    client = _get_client()
    if client is None:
        return None, "llm_disabled_no_key"

    site_metadata_block = ""
    if gcat_sites:
        subset = {code: gcat_sites[code] for code in canonical_values if code in gcat_sites}
        if subset:
            site_metadata_block = f"\nGCAT site metadata (from official sites table):\n{json.dumps(subset)}\n"

    prompt = f"""
You are resolving Launch Library 2 (LL2) {field_type} names to canonical GCAT values.

Raw LL2 {field_type} name: "{raw_name}"
Extra launch context: {json.dumps(ctx)}

Allowed canonical values:
{json.dumps(canonical_values)}
{site_metadata_block}
Rules:
- Return an exact string from the allowed canonical values ONLY if it is unambiguously the same real-world entity and country.
- If the entity is ambiguous (e.g. multiple possible organisations/sites), new, or not in the list, return canonical_value: null.
"""
    try:
        interaction = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": AliasProposal.model_json_schema(),
            },
        )
        proposal = AliasProposal.model_validate_json(interaction.output_text)
    except Exception as exc:
        return None, f"llm_error: {exc}"

    val = proposal.canonical_value
    if not val or val not in canonical_values:
        _record_quarantine(field_type, cache_key, raw_name, proposal.reason, proposal.confidence)
        return None, f"quarantined (no valid match): {proposal.reason}"

    if proposal.confidence < threshold:
        _record_quarantine(field_type, cache_key, raw_name, proposal.reason, proposal.confidence)
        return None, f"quarantined (low confidence {proposal.confidence:.2f}): {proposal.reason}"

    if field_type == "pad" and raw_country:
        ok, err = _check_pad_country(val, raw_country, gcat_sites)
        if not ok:
            reason = f"{err} (model reason: {proposal.reason})"
            return None, f"quarantined ({reason})"
    elif field_type in {"provider", "rocket"}:
        reason = f"needs_review ({proposal.confidence:.2f}): proposed={val} — {proposal.reason}"
        return None, f"quarantined ({reason})"

    bucket[cache_key] = val
    _save_json(CACHE_PATH, cache)
    return val, f"llm_auto_resolved ({proposal.confidence:.2f}): {proposal.reason}"


def _record_quarantine(
    field_type: str, key: str, raw_name: str, reason: str, confidence: float
) -> None:
    # Quarantine reasons are now returned directly and stored in data/ingest_rejects.csv.
    return None
