"""Generate a concise, job-specific PDF resume from the real candidate profile."""

import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from fpdf import FPDF
from google import genai
from pydantic import BaseModel


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

with (ROOT / "profile.json").open("r", encoding="utf-8") as profile_file:
    PROFILE = json.load(profile_file)


class TailoredResume(BaseModel):
    summary: str
    top_skills: list[str]
    highlights: list[str]


def _safe(text: str) -> str:
    return text.encode("latin-1", "replace").decode("latin-1")


def generate_tailored_resume(
    job_id: int, title: str, company: str, jd_text: str
) -> str:
    """Generate and save a one-page tailored resume PDF."""
    output_dir = ROOT / "resumes"
    output_dir.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", f"{company}_{job_id}").strip("_")
    out_path = output_dir / f"{slug}.pdf"

    prompt = f"""
Tailor a concise 1-page resume for this job using ONLY factual details from the candidate profile.
Do NOT invent skills, companies, or years of experience.

Candidate Profile: {json.dumps(PROFILE)}
Target Role: {title} at {company}
Job Description: {(jd_text or '')[:3500]}

Return:
- summary: 3 crisp sentences matching the role
- top_skills: 6 to 8 relevant skills from the candidate's real skills list
- highlights: 4 strong experience bullets relevant to this role
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": TailoredResume,
        },
    )
    data = TailoredResume.model_validate_json(response.text)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=12)

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 8, _safe(PROFILE["name"]), ln=True)
    pdf.set_font("Helvetica", "", 10)
    contact = f"{PROFILE['email']} | {PROFILE['phone']} | {PROFILE['location']}"
    pdf.cell(0, 6, _safe(contact), ln=True)
    links = f"LinkedIn: {PROFILE['linkedin']} | GitHub: {PROFILE['github']}"
    pdf.cell(0, 6, _safe(links), ln=True)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "PROFESSIONAL SUMMARY", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 5, _safe(data.summary))
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "CORE SKILLS", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 5, _safe(", ".join(data.top_skills)))
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 11)
    experience = f"EXPERIENCE - {PROFILE['current_title']} at {PROFILE['current_company']}"
    pdf.cell(0, 7, _safe(experience), ln=True)
    pdf.set_font("Helvetica", "", 10)
    for bullet in data.highlights:
        pdf.multi_cell(0, 5, _safe(f"- {bullet}"))
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "EDUCATION", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _safe(PROFILE["education"]), ln=True)

    pdf.output(str(out_path))
    return str(out_path)
