"""Load candidate profile from protected hosting config or local development files."""

import json
import os
from pathlib import Path
from typing import Any, Mapping


def _plain(value: Any) -> Any:
    """Convert Streamlit's nested secret mappings into plain JSON-compatible values."""
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def _as_profile(value: Any) -> dict[str, Any] | None:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("Candidate profile configuration must be valid JSON.") from exc
    if isinstance(value, Mapping):
        profile = _plain(value)
        if profile:
            return profile
    return None


def load_profile(profile_path: str | Path | None = None) -> dict[str, Any]:
    """Prefer Streamlit Secrets, then environment JSON, then a local profile file."""
    try:
        import streamlit as st

        secret_profile = st.secrets.get("candidate_profile")
        profile = _as_profile(secret_profile)
        if profile:
            return profile
    except Exception:
        pass

    environment_profile = os.getenv("CANDIDATE_PROFILE_JSON", "").strip()
    if environment_profile:
        profile = _as_profile(environment_profile)
        if profile:
            return profile

    path = Path(profile_path) if profile_path else Path(__file__).with_name("profile.json")
    try:
        with path.open(encoding="utf-8") as handle:
            profile = json.load(handle)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            "Candidate profile is not configured. Add a [candidate_profile] section "
            "to Streamlit Secrets, set CANDIDATE_PROFILE_JSON, or provide a local "
            "profile.json file. Never commit personal profile data or API keys."
        ) from exc
    if not isinstance(profile, dict):
        raise ValueError("Candidate profile must be a JSON object.")
    return profile


def profile_is_secret_backed() -> bool:
    """Return True when an external configuration source supplies the profile."""
    if os.getenv("CANDIDATE_PROFILE_JSON", "").strip():
        return True
    try:
        import streamlit as st
        return bool(_as_profile(st.secrets.get("candidate_profile")))
    except Exception:
        return False

def get_setting(name: str, default: str = "") -> str:
    """Read a credential from environment variables or Streamlit Secrets."""
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        import streamlit as st
        value = st.secrets.get(name, default)
        return str(value).strip() if value is not None else default
    except Exception:
        return default
