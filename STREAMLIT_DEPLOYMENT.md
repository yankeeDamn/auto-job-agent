# Streamlit Cloud deployment and international job matching

## Required configuration

The dashboard loads the candidate profile in this order:

1. Streamlit Secrets: `candidate_profile`
2. Environment variable `CANDIDATE_PROFILE_JSON` containing a JSON object
3. Local `profile.json` for local development

Do not commit `profile.json`, API keys, email passwords, resumes, or application history.

In Streamlit Community Cloud, open **App settings → Secrets** and add your verified profile. Example (replace every placeholder and keep only facts supported by your resume):

```toml
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
MAX_JOB_EVALUATIONS_PER_RUN = "24"

[candidate_profile]
name = "Yankee Majumder"
email = "YOUR_EMAIL"
phone = "YOUR_PHONE"
location = "Kolkata, India"
linkedin = "https://www.linkedin.com/in/yankee-majumder-6870ba134"
github = "https://github.com/yankeeDamn"
portfolio = "https://yankeedamn.github.io"
technical_content_profile = "https://nmimns.academia.edu/YankeeDamngithubio"
current_title = "Technical Team Lead (Nexthink SME & Digital Workplace)"
current_company = "Cognizant"
experience_years = 8
summary = "Nexthink Subject Matter Expert and Technical Team Lead with 8+ years of enterprise EUC and Digital Workplace experience. Specialises in Nexthink DEX proactive remediation, NQL investigations, Live Dashboards, Campaigns, signed PowerShell Remote Actions, endpoint onboarding and ServiceNow integration. Reported 25% reduction in L1 support ticket volume through proactive remediation workflows."
preferred_titles = [
  "Nexthink SME",
  "Nexthink Consultant",
  "Digital Employee Experience Engineer",
  "EUC Technical Lead",
  "Endpoint Engineering Lead",
  "Microsoft Intune Engineer",
  "Modern Workplace Engineer",
  "IT Operations Lead",
  "Technical Team Lead",
  "IT Automation Engineer"
]
skills = [
  "Nexthink Infinity",
  "Nexthink DEX",
  "NQL Investigations",
  "Nexthink Live Dashboards",
  "Microsoft Intune",
  "Omnissa Workspace ONE",
  "PowerShell",
  "ServiceNow Integration",
  "Azure / Entra ID",
  "Root Cause Analysis"
]
preferred_locations = [
  "Germany", "Canada", "Japan", "Netherlands", "Ireland",
  "France", "Sweden", "Denmark", "Spain", "Poland", "United Kingdom"
]
certifications = ["Nexthink Digital Employee Experience (DEX)", "Nexthink Amplify", "Generative AI"]
education = "B.Tech in Information Technology, MAKAUT, Kolkata (2012–2016)"
remote_preference = "remote"
notice_period = "90 days"

[[candidate_profile.experience]]
title = "Technical Team Lead (Nexthink SME & Digital Workplace)"
company = "Cognizant"
location = "Kolkata"
dates = "2022–Present"
bullets = [
  "Designed proactive DEX remediation workflows, engagement campaigns and self-healing playbooks; reduced L1 support ticket volume by 25%.",
  "Developed, signed and governed PowerShell Remote Actions for endpoint diagnostics and remediation.",
  "Configured Nexthink Infinity, NQL investigations, Live Dashboards, alerts, diagnostics and RBAC.",
  "Supported Collector deployment across Windows and VDI devices, connectivity validation and phased updates.",
  "Led RCA and cross-team escalations and supported identity, access and vulnerability management."
]

[[candidate_profile.experience]]
title = "Service Delivery Associate (EUC & Endpoint Engineering)"
company = "Unisys"
location = "India"
dates = "2018–2022"
bullets = [
  "Managed enterprise endpoint migration from Workspace ONE to Microsoft Intune.",
  "Led migration from One Identity Password Portal to Microsoft SSPR.",
  "Resolved complex EUC, operating system and connectivity escalations for global clients."
]

[candidate_profile.job_preferences]
primary_track = "Nexthink SME / Technical Team Lead"
secondary_track = "Enterprise AI adoption and IT automation"
countries = [
  "Germany", "Canada", "Japan", "All suitable European countries"
]
relocation_willing = true
remote_willing = true
hybrid_willing = true
visa_sponsorship = "either"
japanese_level = "basic"
minimum_annual_salary_inr = 1800000
notice_period_days = 90
```

### Profile editing

When the dashboard profile comes from Streamlit Secrets, it is read-only in the app. Edit it in Streamlit Cloud Secrets and reboot the app. Local development can continue using a private, git-ignored `profile.json`.

### International search

The discovery pipeline searches Germany, Canada, Japan and a selection of European markets (Netherlands, Ireland, France, Sweden, Denmark, Spain, Poland and the United Kingdom). Override the locations with a comma-separated `JOB_SEARCH_LOCATIONS` secret/environment variable. The run is capped by `MAX_JOB_EVALUATIONS_PER_RUN` to control API usage.

Results depend on job-board access, rate limits and each source's coverage. Sponsorship, salary and language requirements must be verified from the actual listing; missing data must not be interpreted as confirmed.

### Email configuration

Email credentials are optional and are not required for job discovery. If you enable email functionality, configure the relevant Gmail or SMTP secrets only after reviewing the app's email confirmation controls. Do not enable automatic application submission.

### Data persistence limitation

The current database implementation uses SQLite. Streamlit-hosted local files may not be durable across rebuilds or environment changes. This branch does not claim durable hosted history until a persistent database is configured and tested. Before relying on the hosted app as your sole application tracker, connect a managed database and migrate the SQLite schema/data with a reviewed migration.

## Deployment checklist

1. Add the secrets above with real, verified candidate data and API credentials.
2. Confirm `requirements.txt` installs on Streamlit Community Cloud.
3. Restart the app and confirm the missing-profile error disappears.
4. Run one controlled international discovery pass and inspect job URLs and match reasons.
5. Confirm jobs and activity remain available after a restart; if not, complete the persistent-database follow-up.
6. Do not merge or deploy this feature branch until the pull request and test results have been reviewed and approved.
