# Auto-fill setup (Windows)

Auto-fill uses its own environment so it cannot disturb the dashboard or the
daily pipeline. In PowerShell, from the project folder:

```powershell
python -m venv venv-autofill
.\venv-autofill\Scripts\python.exe -m pip install -r requirements-autofill.txt
```

Google Chrome must be installed. `GEMINI_API_KEY` in `.env` is used.

## Using it

1. Open a job in **Review & Apply** and click **Auto-Fill Application (Chrome)**.
2. Chrome opens and the agent fills what it can. This takes a few minutes.
3. Check every field, fill in what was left empty, and click Submit yourself.
4. Close Chrome, then click **Mark as applied**.

Chrome stays open for up to 30 minutes after the agent finishes. The notes on
what was left empty appear in the PowerShell window straight away, and in the
dashboard after you close Chrome.

## Limits

- Use it on company career pages (Greenhouse, Lever, Ashby and similar). It is
  turned off for LinkedIn, Naukri and Indeed.
- It never gets your CTC, and it leaves unknown answers empty.
- The submit block works by recognising buttons. An unusual form, or one inside
  an embedded frame, could get past it, so watch the first few runs.
- Page contents and your profile details are sent to Google's Gemini.
- Leave `AUTO_OPEN_CHROME = False` in `daily_pipeline.py`: nobody is there to
  review a form at 8:00 AM.
