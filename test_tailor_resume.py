import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import tailor_resume


class ResumeGenerationTests(unittest.TestCase):
    def test_generates_complete_pdf_and_editable_docx_without_gemini(self):
        profile = {
            "name": "Test Candidate",
            "email": "candidate@example.test",
            "phone": "123456789",
            "location": "Kolkata, India",
            "linkedin": "https://linkedin.com/in/test",
            "portfolio": "https://example.test",
            "summary": "Digital workplace engineer.",
            "skills": ["Nexthink", "Intune", "PowerShell"],
            "experience": [
                {"title": "Lead Engineer", "company": "Company A", "dates": "2022-present",
                 "bullets": ["Built proactive remediation."]},
                {"title": "Engineer", "company": "Company B", "dates": "2018-2022",
                 "bullets": ["Supported endpoint migration."]},
            ],
            "education": "B.Tech in Information Technology",
            "certifications": ["Nexthink DEX"],
        }
        with tempfile.TemporaryDirectory() as folder, (
            patch.object(tailor_resume, "ROOT", Path(folder)),
            patch.object(tailor_resume, "PROFILE", profile),
        ):
            pdf_path = Path(tailor_resume.generate_tailored_resume(
                42, "Modern Workplace Engineer", "Example Corp",
                "Nexthink, Intune and PowerShell endpoint engineering",
            ))
            docx_path = tailor_resume.resume_docx_path(42, "Example Corp")
            self.assertTrue(pdf_path.is_file())
            self.assertGreater(pdf_path.stat().st_size, 500)
            self.assertTrue(docx_path.is_file())
            self.assertGreater(docx_path.stat().st_size, 500)
            from docx import Document
            text = "\\n".join(p.text for p in Document(docx_path).paragraphs)
            for expected in ("Company A", "Company B", "proactive remediation",
                             "endpoint migration", "B.Tech in Information Technology",
                             "Nexthink DEX", "https://example.test"):
                self.assertIn(expected, text)

    def test_missing_work_history_has_actionable_error(self):
        with patch.object(tailor_resume, "PROFILE", {"name": "Test Candidate"}):
            with self.assertRaisesRegex(ValueError, "no work history"):
                tailor_resume.generate_tailored_resume(1, "Engineer", "Company", "")


if __name__ == "__main__":
    unittest.main()
