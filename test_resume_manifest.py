import tempfile
import unittest
from pathlib import Path

from resume_manifest import is_resume_current, write_resume_manifest


class ResumeManifestTests(unittest.TestCase):
    def test_resume_is_current_only_for_matching_profile_and_job(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = Path(folder) / "example.pdf"
            pdf.write_bytes(b"fake pdf")
            profile = {"name": "Test Candidate", "skills": ["Nexthink", "Intune"]}
            job = {"id": 4, "title": "DEX Engineer", "company": "Example", "description": "Endpoint role"}
            self.assertFalse(is_resume_current(pdf, job, profile))

            write_resume_manifest(pdf, job, profile)
            self.assertTrue(is_resume_current(pdf, job, profile))
            self.assertFalse(is_resume_current(pdf, job, {"name": "Test Candidate", "skills": ["Supply Chain"]}))
            self.assertFalse(is_resume_current(pdf, {**job, "title": "Supply Chain Analyst"}, profile))

    def test_missing_resume_is_not_current(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertFalse(is_resume_current(Path(folder) / "missing.pdf", {}, {}))


if __name__ == "__main__":
    unittest.main()
