import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd

import db
import search_and_score


class DiscoveryTests(unittest.TestCase):
    def test_discovery_saves_matches_and_skips_duplicate_urls(self):
        response = {
            "match_score": 88,
            "reasoning": "Relevant experience.",
            "extracted_email": "invented@example.org",
            "cover_note": "A concise note.",
            "recruiter_email_subject": "Interest",
            "recruiter_email_body": "Hello.",
        }
        rows = pd.DataFrame([
            {
                "job_url": "https://www.linkedin.com/jobs/view/1",
                "title": "Engineer",
                "company": "Example",
                "description": "Contact recruiter@company.test",
                "site": "indeed",
            }
        ])
        client = SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: SimpleNamespace(text=json.dumps(response))
            )
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            profile_path = path / "profile.json"
            profile_path.write_text('{"skills": ["Python"]}', encoding="utf-8")
            database = path / "jobs.db"
            with (
                patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
                patch.object(search_and_score, "PROFILE_PATH", profile_path),
                patch.object(search_and_score, "init_db", lambda: db.init_db(database)),
                patch.object(search_and_score, "get_conn", lambda: db.get_conn(database)),
                patch("jobspy.scrape_jobs", return_value=rows),
                patch("ddgs.DDGS") as ddgs,
                patch("google.genai.Client", return_value=client),
            ):
                ddgs.return_value.__enter__.return_value.text.return_value = []
                self.assertEqual(search_and_score.run_discovery(min_score=90), 0)
                self.assertEqual(db.list_jobs(database), [])
                self.assertEqual(search_and_score.run_discovery(), 1)
                self.assertEqual(search_and_score.run_discovery(), 0)
            jobs = db.list_jobs(database)
            self.assertEqual(len(jobs), 1)
            self.assertEqual(jobs[0]["match_score"], 88)
            self.assertEqual(jobs[0]["recruiter_email"], "recruiter@company.test")
            self.assertEqual(jobs[0]["description"], "Contact recruiter@company.test")

    def test_only_allowlisted_job_urls_are_sent_to_gemini(self):
        response = {
            "match_score": 88,
            "reasoning": "Relevant experience.",
            "extracted_email": "",
            "cover_note": "A concise note.",
            "recruiter_email_subject": "Interest",
            "recruiter_email_body": "Hello.",
        }
        generate = Mock(return_value=SimpleNamespace(text=json.dumps(response)))
        client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
        results = [
            {"href": "https://www.linkedin.com/jobs/view/1", "title": "Engineer", "body": "recruiter@company.test"},
            {"href": "https://boards.greenhouse.io.evil.test/jobs/2", "title": "Spoof", "body": ""},
            {"href": "https://jobs.lever.co@evil.test/jobs/3", "title": "Userinfo spoof", "body": ""},
            {"href": "https://unrelated.test/jobs/4", "title": "Unrelated", "body": ""},
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            profile_path = path / "profile.json"
            profile_path.write_text('{"skills": ["Python"]}', encoding="utf-8")
            database = path / "jobs.db"
            with (
                patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
                patch.object(search_and_score, "PROFILE_PATH", profile_path),
                patch.object(search_and_score, "init_db", lambda: db.init_db(database)),
                patch.object(search_and_score, "get_conn", lambda: db.get_conn(database)),
                patch("jobspy.scrape_jobs", return_value=pd.DataFrame()),
                patch("ddgs.DDGS") as ddgs,
                patch("google.genai.Client", return_value=client),
            ):
                ddgs.return_value.__enter__.return_value.text.return_value = results
                with self.assertLogs("search_and_score", level="INFO") as logs:
                    self.assertEqual(search_and_score.run_discovery(), 1)
                self.assertTrue(
                    any("Found 3 raw jobs." in message for message in logs.output),
                    logs.output,
                )
            generate.assert_called_once()
            self.assertEqual(db.list_jobs(database)[0]["job_url"], results[0]["href"])

    def test_allowlist_matches_hostname_boundaries(self):
        allowed = [
            "https://boards.greenhouse.io/company/jobs/1",
            "https://job-boards.greenhouse.io/company/jobs/1",
            "https://jobs.lever.co/company/1",
            "https://jobs.ashbyhq.com/company/1",
            "https://www.linkedin.com/jobs/view/1",
            "https://in.indeed.com/viewjob?jk=1",
            "https://www.naukri.com/job-listings-1",
        ]
        blocked = [
            "https://boards.greenhouse.io.evil.test/job",
            "https://evil.test/?next=jobs.lever.co",
            "https://jobs.lever.co@evil.test/job",
            "javascript://linkedin.com",
            "//linkedin.com/jobs",
            "https://[invalid",
        ]
        for url in allowed:
            with self.subTest(url=url):
                self.assertTrue(search_and_score._is_allowed_job_url(url))
        for url in blocked:
            with self.subTest(url=url):
                self.assertFalse(search_and_score._is_allowed_job_url(url))

    def test_invalid_score_rejected_before_external_requests(self):
        with self.assertRaises(ValueError):
            search_and_score.run_discovery(101)

    def test_invalid_gemini_score_is_rejected(self):
        with self.assertRaises(ValueError):
            search_and_score.JobEvaluation(
                match_score=101,
                reasoning="",
                extracted_email="",
                cover_note="",
                recruiter_email_subject="",
                recruiter_email_body="",
            )



    def test_score_rewards_target_country_and_relevant_skills(self):
        profile = {
            "location": "Kolkata, India",
            "preferred_titles": ["Nexthink", "Digital Employee Experience Engineer"],
            "skills": ["Nexthink DEX", "NQL", "Microsoft Intune", "PowerShell"],
            "job_preferences": {
                "countries": ["Germany", "Canada", "Japan", "All suitable European countries"],
                "remote_willing": True
            }
        }
        job = {
            "title": "Senior Nexthink DEX Engineer",
            "location": "Berlin, Germany",
            "description": "Nexthink DEX, NQL investigations, Microsoft Intune and PowerShell."
        }
        self.assertGreaterEqual(search_and_score.score_job(job, profile), 85)

    def test_score_does_not_prefer_current_india_location_over_target_country(self):
        profile = {
            "location": "Kolkata, India",
            "preferred_titles": ["Nexthink SME"],
            "skills": ["Nexthink DEX"],
            "job_preferences": {"countries": ["Germany", "Canada", "Japan"]}
        }
        abroad = {"title": "Nexthink SME", "location": "Munich, Germany", "description": "Nexthink DEX"}
        india = {"title": "Nexthink SME", "location": "Kolkata, India", "description": "Nexthink DEX"}
        self.assertGreater(
            search_and_score.score_job(abroad, profile),
            search_and_score.score_job(india, profile),
        )

if __name__ == "__main__":
    unittest.main()
