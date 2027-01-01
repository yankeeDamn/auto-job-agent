"""Detect stale tailored resume files without storing candidate profile contents."""
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping


def _signature(job: Mapping[str, Any], profile: Mapping[str, Any]) -> str:
    payload = {
        "profile": dict(profile),
        "job": {
            key: job.get(key)
            for key in ("id", "title", "company", "description", "reasoning")
        },
    }
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _manifest_path(resume_path: str | Path) -> Path:
    return Path(resume_path).with_suffix(".meta.json")


def write_resume_manifest(
    resume_path: str | Path,
    job: Mapping[str, Any],
    profile: Mapping[str, Any],
) -> None:
    """Write a one-way fingerprint; never persist the profile itself."""
    manifest = {"signature": _signature(job, profile)}
    _manifest_path(resume_path).write_text(
        json.dumps(manifest), encoding="utf-8"
    )


def is_resume_current(
    resume_path: str | Path,
    job: Mapping[str, Any],
    profile: Mapping[str, Any],
) -> bool:
    """Return False for missing metadata, changed profile/job, or unreadable files."""
    path = Path(resume_path)
    if not path.is_file():
        return False
    try:
        manifest = json.loads(_manifest_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return False
    return manifest.get("signature") == _signature(job, profile)
