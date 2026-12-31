import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from profile_config import load_profile


class ProfileConfigTests(unittest.TestCase):
    def test_loads_local_profile_as_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            path.write_text(json.dumps({"skills": ["Nexthink"]}), encoding="utf-8")
            with patch.dict(os.environ, {"CANDIDATE_PROFILE_JSON": ""}, clear=False):
                profile = load_profile(path)
            self.assertEqual(profile["skills"], ["Nexthink"])

    def test_environment_json_overrides_local_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            path.write_text('{"skills": ["Local"]}', encoding="utf-8")
            with patch.dict(os.environ, {"CANDIDATE_PROFILE_JSON": '{"skills":["Protected"]}'}):
                profile = load_profile(path)
            self.assertEqual(profile["skills"], ["Protected"])

    def test_missing_profile_has_actionable_message(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "missing.json"
            with patch.dict(os.environ, {"CANDIDATE_PROFILE_JSON": ""}, clear=False):
                with self.assertRaisesRegex(FileNotFoundError, "Streamlit Secrets"):
                    load_profile(path)


if __name__ == "__main__":
    unittest.main()
