import tempfile
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import db


class DashboardTests(unittest.TestCase):
    def test_discovery_drafts_email_and_status_filter(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "jobs.db"
            db.save_jobs([{
                "job_url": "https://jobs.test/1",
                "title": "Engineer",
                "company": "Test Company",
                "score": 88,
                "reasoning": "Relevant skills.",
                "cover_note": "Original note",
                "recruiter_email": "recruiter@company.test",
                "recruiter_email_subject": "Original subject",
                "recruiter_email_body": "Original body",
            }], database)
            original_init = db.initialize_db
            list_jobs = partial(db.list_jobs, db_path=database)
            list_applications = partial(db.list_applications, db_path=database)
            save_draft = partial(db.save_job_draft, db_path=database)
            record_application = partial(db.record_application, db_path=database)
            with (
                patch.object(db, "initialize_db", side_effect=lambda *args: original_init(database)),
                patch.object(db, "list_jobs", side_effect=list_jobs),
                patch.object(db, "list_applications", side_effect=list_applications),
                patch.object(db, "save_job_draft", side_effect=save_draft),
                patch.object(db, "record_application", side_effect=record_application),
                patch("search_and_score.run_discovery", return_value=2) as discovery,
                patch("apply_and_email.send_recruiter_email") as send,
                patch(
                    "apply_and_email.generate_email_draft",
                    return_value=("Generated subject", "Generated message"),
                ) as generate,
            ):
                app = AppTest.from_file("app.py", default_timeout=15).run()
                self.assertFalse(app.exception)
                cover = next(field for field in app.text_area if field.label == "Cover note for manual applications")
                recipient = next(field for field in app.text_input if field.label == "Recruiter email")
                self.assertEqual(cover.value, "Original note")
                self.assertEqual(recipient.value, "recruiter@company.test")
                self.assertTrue(any("Relevant skills." in element.value for element in app.markdown))

                next(button for button in app.button if button.label == "Search new jobs with Gemini").click().run()
                discovery.assert_called_once()
                self.assertEqual(discovery.call_args.kwargs["min_score"], 75)
                self.assertIn("Germany", discovery.call_args.kwargs["locations"])
                self.assertIn("Nexthink / DEX", discovery.call_args.kwargs["search_tracks"])
                self.assertFalse(app.exception)

                next(box for box in app.checkbox if box.label.startswith("I reviewed")).check()
                next(field for field in app.text_area if field.label == "Cover note for manual applications").set_value("Edited cover note")
                next(button for button in app.button if button.label == "Generate draft with Gemini").click().run()
                generate.assert_called_once()
                send.assert_not_called()
                self.assertFalse(app.exception)
                self.assertEqual(
                    next(field for field in app.text_input if field.label == "Subject").value,
                    "Generated subject",
                )
                self.assertEqual(
                    next(field for field in app.text_area if field.label == "Message").value,
                    "Generated message",
                )
                self.assertEqual(
                    next(field for field in app.text_area if field.label == "Cover note for manual applications").value,
                    "Edited cover note",
                )
                self.assertFalse(next(box for box in app.checkbox if box.label.startswith("I reviewed")).value)
                next(field for field in app.text_area if field.label == "Cover note for manual applications").set_value("Edited cover note")
                next(field for field in app.text_area if field.label == "Message").set_value("Edited message")
                next(button for button in app.button if button.label == "Save draft").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(db.list_jobs()[0]["cover_note"], "Edited cover note")
                self.assertEqual(db.list_jobs()[0]["recruiter_email_body"], "Edited message")

                next(button for button in app.button if button.label == "Send Email").click().run()
                send.assert_not_called()
                self.assertTrue(any("Confirm" in error.value for error in app.error))
                next(box for box in app.checkbox if box.label.startswith("I reviewed")).check()
                next(button for button in app.button if button.label == "Send Email").click().run()
                send.assert_called_once()
                self.assertFalse(app.exception)
                job = db.list_jobs()[0]
                self.assertEqual(job["status"], "EMAILED")
                self.assertEqual(job["cover_note"], "Edited cover note")
                self.assertEqual(job["recruiter_email_body"], "Edited message")

                next(button for button in app.button if button.label == "Skip job").click().run()
                self.assertEqual(db.list_jobs()[0]["status"], "SKIPPED")
                self.assertEqual(db.list_jobs()[0]["cover_note"], "Edited cover note")
                next(select for select in app.selectbox if select.label == "Filter by status").select("NEW").run()
                self.assertTrue(any("Showing **0**" in item.value for item in app.markdown))


if __name__ == "__main__":
    unittest.main()
