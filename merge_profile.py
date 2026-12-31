"""Add work history from another JSON file into profile.json.

Usage:  python merge_profile.py profile_additions.json

Existing values are kept. Lists of skills, roles and certifications are combined;
work history and summary are replaced. The old profile is copied to backups/.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMBINE = ("skills", "preferred_titles", "certifications")
REPLACE = ("experience", "summary")


def merge(profile: dict, extra: dict) -> dict:
    merged = dict(profile)
    for key, value in extra.items():
        if key in COMBINE:
            items = list(merged.get(key) or []) + list(value)
            unique = {str(item).casefold(): item for item in reversed(items)}
            merged[key] = [
                item for item in dict.fromkeys(items) if unique[str(item).casefold()] == item
            ]
        elif key in REPLACE or not merged.get(key):
            merged[key] = value
    return merged


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    target = ROOT / "profile.json"
    original = target.read_text(encoding="utf-8-sig")
    extra = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    merged = merge(json.loads(original), extra)
    backups = ROOT / "backups"
    backups.mkdir(exist_ok=True)
    (backups / ".gitignore").write_text("*\n", encoding="utf-8")
    (backups / "profile.json").write_text(original, encoding="utf-8")
    target.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    print("profile.json updated. The previous version is in backups/.")


if __name__ == "__main__":
    main()
