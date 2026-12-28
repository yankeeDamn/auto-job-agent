"""Local Streamlit dashboard for finding and tracking job opportunities."""

import json
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv

import db
from apply_and_email import (
    build_email_draft,
    generate_email_draft,
    send_email,
    send_recruiter_email,
    launch_autofill,
)
from search_and_score import run_discovery, search_jobs
from tailor_resume import generate_tailored_resume


ROOT = Path(__file__).resolve().parent
PROFILE_PATH = ROOT / "profile.json"
RESUME_PATH = ROOT / "resume.docx"

load_dotenv(ROOT / ".env")
st.set_page_config(page_title="Job Search Assistant", page_icon="🔎", layout="wide")
db.initialize_db()


def load_profile() -> dict[str, Any]:
    try:
        with PROFILE_PATH.open(encoding="utf-8") as profile_file:
            profile = json.load(profile_file)
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not read profile.json: {exc}")
        return {}
    if not isinstance(profile, dict):
        st.error("profile.json must contain a JSON object.")
        return {}
    return profile


profile = load_profile()
st.title("Job Search Assistant")
st.caption("Discover and rank listings. Review every opportunity before applying.")

if not RESUME_PATH.is_file():
    st.info("Add your resume as `resume.docx` in this folder.")

if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))

with st.sidebar:
    st.header("Search")
    min_score = st.slider("Minimum Gemini match score", 50, 95, 75)
    st.caption(
        "Gemini discovery sends your profile and job descriptions to Google, "
        "and searches job boards and DuckDuckGo."
    )
    if st.button("Search new jobs with Gemini", type="primary", use_container_width=True):
        try:
            with st.spinner("Searching and evaluating jobs..."):
                count = run_discovery(min_score=min_score)
            st.session_state["notice"] = f"Added {count} new matching jobs."
            st.rerun()
        except Exception as exc:
            st.error(f"Discovery failed: {exc}")

    st.divider()
    st.subheader("Keyword search")
    search_term = st.text_input(
        "Job title or keywords",
        value=(profile.get("preferred_titles") or [""])[0],
        placeholder="e.g. Data Analyst",
    )
    location = st.text_input("Location", value=str(profile.get("location") or ""))
    remote_only = st.checkbox(
        "Remote only", value=str(profile.get("remote_preference", "")).casefold() == "remote"
    )
    results_wanted = st.number_input("Maximum results", min_value=1, max_value=100, value=25)
    if st.button("Search jobs", use_container_width=True):
        try:
            found = search_jobs(
                search_term,
                location,
                profile,
                results_wanted=int(results_wanted),
                is_remote=remote_only,
            )
            saved = db.save_jobs(found)
            st.session_state["search_message"] = (
                f"Found {len(found)} listings; saved or refreshed {saved}."
            )
        except Exception as exc:
            st.error(f"Job search failed: {exc}")
    if st.session_state.get("search_message"):
        st.success(st.session_state["search_message"])
    status_filter = st.selectbox(
        "Filter by status", ["ALL", "NEW", "READY_TO_SUBMIT", "AUTO_FILLED", "APPLIED", "EMAILED", "SKIPPED"]
    )

jobs = [
    job for job in db.list_jobs()
    if status_filter == "ALL" or job["status"] == status_filter
]
st.subheader("Matching opportunities")
st.write(f"Showing **{len(jobs)}** job(s).")
if not jobs:
    st.write("No listings match this filter. Run a search or change the filter.")
else:
    st.dataframe(
        [
            {
                "Match": f"{job['score']}%",
                "Title": job["title"],
                "Company": job["company"],
                "Location": job["location"],
                "Board": job["site"],
                "Posted": job["date_posted"],
                "Status": job["status"],
            }
            for job in jobs
        ],
        use_container_width=True,
        hide_index=True,
    )
    labels = {
        f"{job['title']} — {job['company'] or 'Unknown company'} "
        f"({job['score']}%) · {str(job['id'])[:8]}": job
        for job in jobs
    }
    selected_label = st.selectbox("Review a listing", list(labels))
    selected = labels[selected_label]
    if selected.get("job_url"):
        st.markdown(f"[Open listing]({selected['job_url']})")
    if selected.get("reasoning"):
        st.write(f"**Why it matches:** {selected['reasoning']}")
    with st.expander("Job description"):
        st.write(selected.get("description") or "No description was returned.")

    st.subheader("Application tracking and outreach")
    applied_col, skip_col = st.columns(2)
    with applied_col:
        st.write("Apply on the job site and submit the application yourself.")
        if st.button("Mark as applied"):
            db.record_application(selected["id"], "applied")
            st.session_state["notice"] = "Application recorded."
            st.rerun()
    with skip_col:
        if st.button("Skip job"):
            db.record_application(selected["id"], "skipped")
            st.session_state["notice"] = "Job marked as skipped."
            st.rerun()

    if selected.get("job_url") and st.button(
        "Auto-Fill Application (Chrome)", key=f"autofill_{selected['id']}"
    ):
        try:
            with st.spinner("Generating tailored PDF and opening Chrome..."):
                resume_path = generate_tailored_resume(
                    selected["id"],
                    selected["title"],
                    selected["company"],
                    selected.get("reasoning") or "",
                )
                launch_autofill(
                    selected["job_url"],
                    selected.get("cover_note") or "",
                    resume_path,
                )
            st.info("Form opened in Chrome. Review everything and click Submit manually.")
        except Exception as exc:
            st.error(f"Could not start Chrome auto-fill: {exc}")

    st.write("Review the recipient and message. Email is sent only after confirmation.")
    st.caption(
        "Gmail attaches resume.docx. Configured SMTP preserves the existing "
        "no-attachment email option."
    )
    subject, default_body = build_email_draft(selected, profile)
    subject_key = f"draft_subject_{selected['id']}"
    body_key = f"draft_body_{selected['id']}"
    confirm_key = f"confirm_email_{selected['id']}"
    pending_key = f"generated_email_{selected['id']}"
    st.session_state.setdefault(
        subject_key, selected.get("recruiter_email_subject") or subject
    )
    st.session_state.setdefault(
        body_key, selected.get("recruiter_email_body") or default_body
    )
    if pending_key in st.session_state:
        generated_subject, generated_body = st.session_state.pop(pending_key)
        st.session_state[subject_key] = generated_subject
        st.session_state[body_key] = generated_body
        st.session_state[confirm_key] = False
    with st.form(f"outreach_form_{selected['id']}"):
        cover_note = st.text_area(
            "Cover note for manual applications",
            value=selected.get("cover_note") or "",
        )
        recipient = st.text_input(
            "Recruiter email", value=selected.get("recruiter_email") or ""
        )
        email_subject = st.text_input("Subject", key=subject_key)
        email_body = st.text_area("Message", key=body_key, height=180)
        st.caption(
            "Generating a draft sends your skills, experience, education, current title, "
            "and job details to Google; it replaces the subject and message."
        )
        generate_clicked = st.form_submit_button("Generate draft with Gemini")
        email_method = st.radio(
            "Delivery method",
            ["Gmail (attach resume.docx)", "Configured SMTP (no attachment)"],
        )
        confirm_send = st.checkbox(
            "I reviewed the recipient, message, and attachment.", key=confirm_key
        )
        save_clicked = st.form_submit_button("Save draft")
        send_clicked = st.form_submit_button("Send outreach email")
    if generate_clicked:
        try:
            with st.spinner("Generating draft..."):
                st.session_state[pending_key] = generate_email_draft(selected, profile)
            st.rerun()
        except Exception as exc:
            st.error(f"Could not generate email draft: {exc}")
    if save_clicked or send_clicked:
        if send_clicked and not confirm_send:
            st.error("Confirm that you reviewed the email before sending.")
        else:
            try:
                db.save_job_draft(
                    selected["id"], cover_note, recipient.strip(), email_subject, email_body
                )
            except Exception as exc:
                st.error(f"Could not save draft; no email was sent: {exc}")
            else:
                if save_clicked:
                    st.success("Draft saved.")
                else:
                    try:
                        if email_method == "Gmail (attach resume.docx)":
                            send_recruiter_email(
                                recipient, email_subject, email_body, RESUME_PATH
                            )
                        else:
                            send_email(recipient, email_subject, email_body)
                    except Exception as exc:
                        st.error(f"Email could not be sent: {exc}")
                    else:
                        try:
                            db.record_application(
                                selected["id"],
                                "emailed",
                                notes=email_subject,
                                email_to=recipient.strip(),
                                email_subject=email_subject,
                                email_body=email_body,
                            )
                        except Exception as exc:
                            st.error(
                                "Email was sent, but activity could not be recorded. "
                                f"Do not resend without checking: {exc}"
                            )
                        else:
                            st.session_state["notice"] = "Email sent and activity recorded."
                            st.rerun()

with st.expander("Recent activity"):
    activity = db.list_applications()
    if activity:
        st.dataframe(
            [
                {
                    "Date": item["created_at"],
                    "Status": item["status"],
                    "Job": f"{item['title']} — {item['company']}",
                    "Recipient": item["email_to"],
                    "Notes": item["notes"],
                }
                for item in activity
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.write("No applications or outreach recorded yet.")
