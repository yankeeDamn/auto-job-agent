# Daily pipeline: Windows setup

`daily_pipeline.py` finds jobs (score 65+), builds resumes for up to 5 NEW jobs
scoring 80+, writes `reports\daily_report_YYYY-MM-DD.md` and emails it to you.

## 1. One-time setup

In PowerShell, from the project folder:

```powershell
python -m venv venv                      # skip if you already have one
.\venv\Scripts\python.exe -m pip install python-dotenv google-genai pydantic fpdf2 ddgs python-jobspy streamlit
```

Keep `profile.json` in the project folder, and set these in `.env`:

```
GEMINI_API_KEY=...
GMAIL_ADDRESS=you@gmail.com
GMAIL_APP_PASSWORD=...
```

Run it once by hand and check that the email arrives:

```powershell
.\venv\Scripts\python.exe daily_pipeline.py
```

## 2. Schedule it for 8:00 AM

Change the first line to your project folder, then paste into PowerShell:

```powershell
$dir = "C:\path\to\auto-job-agent"
$action = New-ScheduledTaskAction -Execute "$dir\venv\Scripts\python.exe" -Argument "`"$dir\daily_pipeline.py`"" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Daily -At 8:00AM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "AutoJobAgent Daily" -Action $action -Trigger $trigger -Settings $settings
```

The task runs while you are signed in (a locked screen is fine). If the PC was
off at 8:00, it runs as soon as it can afterwards. Waking from sleep also needs
wake timers enabled in your Windows power plan.

## 3. Test and check

```powershell
Start-ScheduledTask -TaskName "AutoJobAgent Daily"
Get-ScheduledTaskInfo -TaskName "AutoJobAgent Daily"   # LastTaskResult 0 = success
Get-Content "$dir\logs\daily_pipeline.log" -Tail 30
```

A result of 1 means a step failed; see the log. To remove the task:

```powershell
Unregister-ScheduledTask -TaskName "AutoJobAgent Daily" -Confirm:$false
```

## Before turning on AUTO_OPEN_CHROME

It also needs `browser-use` (a version that still provides `BrowserConfig`) and
`langchain-google-genai`. "Stop before Submit" is only an instruction to the AI
browser agent, and Chrome may close when the script ends. Watch a manual run
first.
