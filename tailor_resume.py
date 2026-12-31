"""Generate complete, factual tailored resumes in PDF and editable DOCX formats.

Resume generation is deliberately deterministic: job matching may use Gemini, but the
resume writer only reorders profile facts and never invents qualifications.
"""
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fpdf import FPDF
from docx import Document
from docx.shared import Inches, Pt
from profile_config import load_profile as load_candidate_profile

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _load_profile() -> dict[str, Any]:
    try:
        value = load_candidate_profile(ROOT / "profile.json")
        return value if isinstance(value, dict) else {}
    except (FileNotFoundError, ValueError):
        # Let the dashboard show a useful configuration error when the user tries
        # to generate a resume instead of crashing the whole app at import time.
        return {}


PROFILE: dict[str, Any] = _load_profile()
_PLAIN = str.maketrans({
    "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"', "\u2022": "-", "\u2026": "...",
})


def _safe(text: Any) -> str:
    return str(text or "").translate(_PLAIN).encode("latin-1", "replace").decode("latin-1")


def _slug(company: str, job_id: int) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", f"{company}_{job_id}").strip("_") or f"job_{job_id}"


def _rank_skills(skills: list[Any], jd_text: str) -> list[str]:
    """Rank existing skills by literal job-description relevance without inventing facts."""
    jd = (jd_text or "").casefold()
    normalized = [str(item).strip() for item in skills if str(item).strip()]
    return sorted(
        dict.fromkeys(normalized),
        key=lambda skill: (skill.casefold() in jd, sum(1 for token in re.findall(r"[a-z0-9+#.]+", skill.casefold()) if token in jd)),
        reverse=True,
    )


def _content(title: str, company: str, jd_text: str) -> dict[str, Any]:
    profile = PROFILE if isinstance(PROFILE, dict) else {}
    if not profile:
        raise ValueError("Candidate profile is not configured. Add candidate_profile in Streamlit Secrets or a private local profile.json.")
    name = str(profile.get("name") or "").strip()
    if not name:
        raise ValueError("Candidate profile is missing the name field.")
    experience = profile.get("experience")
    if not isinstance(experience, list) or not experience:
        raise ValueError("Candidate profile has no work history. Add verified [[candidate_profile.experience]] entries in Streamlit Secrets before generating a resume.")
    skills = _rank_skills(profile.get("skills") or [], jd_text)
    return {
        "name": name,
        "contact": [str(profile[k]).strip() for k in ("email", "phone", "location") if profile.get(k)],
        "links": [(label, str(profile[key]).strip()) for key, label in (
            ("linkedin", "LinkedIn"), ("github", "GitHub"), ("portfolio", "Portfolio"),
        ) if profile.get(key)],
        "summary": str(profile.get("summary") or "").strip(),
        "skills": skills,
        "experience": experience,
        "education": profile.get("education"),
        "certifications": profile.get("certifications") or [],
        "target": f"{title} at {company}".strip(" at"),
    }


def _sections(data: dict[str, Any]) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    if data["summary"]:
        sections.append(("PROFESSIONAL SUMMARY", [data["summary"]]))
    if data["skills"]:
        sections.append(("CORE SKILLS", [", ".join(data["skills"])]))
    experience_lines: list[str] = []
    for role in data["experience"]:
        if not isinstance(role, dict):
            continue
        heading = " | ".join(str(role[k]).strip() for k in ("title", "company", "location", "dates") if role.get(k))
        if heading:
            experience_lines.append(heading)
        for bullet in role.get("bullets", []) or []:
            if str(bullet).strip():
                experience_lines.append("- " + str(bullet).strip())
        if role.get("description") and not role.get("bullets"):
            experience_lines.append(str(role["description"]).strip())
        experience_lines.append("")
    sections.append(("PROFESSIONAL EXPERIENCE", experience_lines))
    if data["education"]:
        education = data["education"]
        if isinstance(education, list):
            education_lines = [str(item) for item in education if str(item).strip()]
        else:
            education_lines = [str(education).strip()]
        if education_lines:
            sections.append(("EDUCATION", education_lines))
    certs = [str(item).strip() for item in data["certifications"] if str(item).strip()]
    if certs:
        sections.append(("CERTIFICATIONS", certs))
    return sections


def _write_pdf(data: dict[str, Any], path: Path) -> None:
    pdf = FPDF()
    pdf.set_margins(16, 14, 16)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 17)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(0, 8, _safe(data["name"]))
    pdf.set_font("Helvetica", "", 9)
    contact = " | ".join(data["contact"])
    if contact:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 5, _safe(contact))
    if data["links"]:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 5, _safe(" | ".join(f"{label}: {url}" for label, url in data["links"])))
    pdf.ln(2)
    for heading, lines in _sections(data):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(0, 6, _safe(heading))
        pdf.set_font("Helvetica", "", 9.5)
        for line in lines:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(0, 5, _safe(line))
        pdf.ln(1)
    pdf.output(str(path))


def _write_docx(data: dict[str, Any], path: Path) -> None:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(9.5)
    doc.add_heading(data["name"], level=0)
    if data["contact"]:
        doc.add_paragraph(" | ".join(data["contact"]))
    if data["links"]:
        doc.add_paragraph(" | ".join(f"{label}: {url}" for label, url in data["links"]))
    for heading, lines in _sections(data):
        doc.add_heading(heading, level=1)
        for line in lines:
            if not line:
                continue
            if line.startswith("- "):
                doc.add_paragraph(line[2:], style="List Bullet")
            else:
                paragraph = doc.add_paragraph()
                run = paragraph.add_run(line)
                if heading == "PROFESSIONAL EXPERIENCE":
                    run.bold = True
    doc.save(path)


def generate_tailored_resume(job_id: int, title: str, company: str, jd_text: str) -> str:
    """Generate a complete PDF and editable DOCX; return the PDF path for compatibility."""
    output_dir = ROOT / "resumes"
    output_dir.mkdir(parents=True, exist_ok=True)
    data = _content(title, company, jd_text)
    slug = _slug(company, job_id)
    pdf_path = output_dir / f"{slug}.pdf"
    docx_path = output_dir / f"{slug}.docx"
    _write_pdf(data, pdf_path)
    _write_docx(data, docx_path)
    return str(pdf_path)


def resume_docx_path(job_id: int, company: str) -> Path:
    """Return the DOCX path paired with the generated PDF."""
    return ROOT / "resumes" / f"{_slug(company, job_id)}.docx"
