import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from apply_and_email import RecruiterDraft, generate_email_draft, send_recruiter_email


class RecruiterEmailTests(unittest.TestCase):
    def test_generates_draft_with_requested_model_and_minimal_profile(self):
        profile = {
            "name": "Test Candidate",
            "skills": ["Python"],
            "experience_years": 5,
            "email": "private@example.test",
            "phone": "private-phone",
        }
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("langchain_google_genai.ChatGoogleGenerativeAI") as llm,
        ):
            model = llm.return_value.with_structured_output.return_value
            model.invoke.return_value = RecruiterDraft(
                subject="Engineer role", body="I would like to discuss this role."
            )
            subject, body = generate_email_draft(
                {"title": "Engineer", "company": "Test Company"}, profile
            )
        self.assertEqual(llm.call_args.kwargs["model"], "gemini-3.5-flash-lite")
        self.assertEqual(llm.call_args.kwargs["api_key"].get_secret_value(), "test-key")
        prompt = model.invoke.call_args.args[0]
        self.assertIn("Python", prompt)
        self.assertNotIn(profile["email"], prompt)
        self.assertNotIn(profile["phone"], prompt)
        self.assertNotIn(profile["name"], prompt)
        self.assertEqual(subject, "Engineer role")
        self.assertTrue(body.endswith("Best regards,\nTest Candidate"))

    def test_generated_draft_rejects_empty_response(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("langchain_google_genai.ChatGoogleGenerativeAI") as llm,
        ):
            llm.return_value.with_structured_output.return_value.invoke.return_value = (
                RecruiterDraft(subject="", body="body")
            )
            with self.assertRaises(ValueError):
                generate_email_draft({}, {})

    def test_sends_supplied_resume_as_attachment(self):
        with tempfile.TemporaryDirectory() as folder:
            resume = Path(folder) / "resume.docx"
            resume.write_bytes(b"test document")
            with (
                patch.dict(os.environ, {
                    "GMAIL_ADDRESS": "sender@example.test",
                    "GMAIL_APP_PASSWORD": "abcd efgh",
                }),
                patch("apply_and_email.smtplib.SMTP_SSL") as smtp,
            ):
                send_recruiter_email(
                    "recruiter@example.test", "Job interest", "Hello", resume
                )
            server = smtp.return_value.__enter__.return_value
            server.login.assert_called_once_with("sender@example.test", "abcdefgh")
            message = server.send_message.call_args.args[0]
            attachment = next(message.iter_attachments())
            self.assertEqual(attachment.get_filename(), "resume.docx")
            self.assertEqual(attachment.get_payload(decode=True), b"test document")
            self.assertEqual(
                attachment.get_content_type(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )

    def test_missing_resume_does_not_send(self):
        with (
            patch.dict(os.environ, {
                "GMAIL_ADDRESS": "sender@example.test",
                "GMAIL_APP_PASSWORD": "password",
            }),
            patch("apply_and_email.smtplib.SMTP_SSL") as smtp,
            tempfile.TemporaryDirectory() as folder,
        ):
            with self.assertRaises(FileNotFoundError):
                send_recruiter_email(
                    "recruiter@example.test", "Subject", "Body", Path(folder) / "missing.pdf"
                )
            smtp.assert_not_called()


if __name__ == "__main__":
    unittest.main()
